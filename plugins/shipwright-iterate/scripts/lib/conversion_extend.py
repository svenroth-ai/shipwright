"""``conversion_campaign.py extend``: after gate 1, append the rest of the units to the held loop (campaign dfp-generator, unit G8).

The order, every step a refusal that writes nothing until the append itself:

1. the loop exists, is ``kind == "sub_iterate"``, is not finalized, holds the gate hold, and EVERY unit is ``merged`` (T0 with a ``merged_commit``
   that is an ancestor of this worktree's HEAD: the worktree holds T0's merged outputs, so the decisions command can read them). A loop with the
   panel unit Tq (G12) also needs Tq merged here with a sealed, sound ``panel.json``, or Tq ended without a merge ("panel not run");
   ``conversion_extend_panel`` holds the rules, and a unit list that removes tests is refused for a loop that predates the panel;
2. the campaign session lock is taken fresh under ``--session-id`` (``lib.campaign_session_lock``): a different live session refuses;
3. the answers are read ONCE: the bytes of the decisions file are copied to ``decisions.recorded.json`` (the campaign directory), validated there by
   ``conversion_report.py decisions --json`` (never regenerating the template), and the validated result, the check code (``t0_fingerprint``), the file's
   hash and ``--confirmed-by`` go into ``decisions.resolved.json`` together with the units built from it. A re-run after an interruption uses that record, not the
   live file (disposition lines edited after gate 1 change the live fingerprint);
4. every approval must be ``yes``: a ``no`` is valid input, and what it stops is this command (the plan rests on the truth table, the pins, the promise list,
   the model-run budget and the canary);
5. ``lib.add_units`` appends the units and clears the hold in one write, under ``loop.lock``.

The answers file is the operator's confirmation (P17a). Code cannot tell who wrote it: ``--confirmed-by`` (the operator's name, which the orchestrator passes
only after the operator said the file is theirs) is required and recorded. That is the limit of the guard, stated here and in the reference.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import conversion_campaign_units as cunits
import conversion_extend_units as eunits
from conversion_extend_panel import merged_panel, panel_failed, panel_pin, panel_problem, recorded_panel, removal_problem
from lib.add_units import LockTimeout, Refused, add_units  # LockTimeout of the module that raises it
from lib.conversion_decisions import APPROVALS, resolve
from lib.conversion_removal_record import PANEL_COPY, parse as parse_panel
from lib.campaign_session_lock import CampaignLockError, acquire
from lib.gate_hold import read_hold

__all__ = ["extend"]

RECORD = "decisions.resolved.json"
COPY = "decisions.recorded.json"


def _tmp_name() -> str:
    """The temp copy of the answers: one name per process, so two runs in one worktree never share (or delete) each other's copy."""
    return f"{COPY}.{os.getpid()}.tmp"


def _refuse(message: str) -> int:
    print(f"conversion_campaign extend: refused, nothing written: {message}", file=sys.stderr)
    return 1


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def _write_json_atomic(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def _resume_problem(record: dict, campaign_dir: Path, definition: dict, slug: str, definition_ref: str, t0: Path, state: dict) -> str | None:
    """Why an earlier record cannot be trusted (or ``None``): its copy of the answers must hash as recorded and its units must be what the recorded answers build."""
    try:
        copy = (campaign_dir / COPY).read_bytes()
        inv = (t0 / "inventory.json").read_bytes()
        if hashlib.sha256(inv).hexdigest() != record.get("inventory_sha256"):
            return "T0's inventory.json is not the one the units were built from"
        built = eunits.units_after_gate(definition, slug, definition_ref, json.loads(inv.decode("utf-8-sig")), record["resolved"], record["expectations"],
                                       recorded_panel(record, campaign_dir, state, t0))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return f"cannot rebuild the units from the record: {type(exc).__name__}: {exc}"
    if hashlib.sha256(copy).hexdigest() != record.get("decisions_sha256"):
        return f"{COPY} no longer hashes as recorded"
    try:   # everything the record says about the answers is re-derived from the hashed copy, so an edited record cannot add or change a unit
        data = json.loads(copy.decode("utf-8-sig"))
        derived = (resolve(data), data.get("expectations", ""), data["t0_fingerprint"], all(data["approvals"].get(k) == "yes" for k in APPROVALS), data["approvals"].get("golden_edits") == "yes")
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        return f"{COPY} cannot be read back as answers ({type(exc).__name__}: {exc})"
    if derived != (record["resolved"], record["expectations"], record.get("check_code"), True, record["approvals"].get("golden_edits") == "yes"):
        return f"the answers in {RECORD} are not what {COPY} says (or an approval there is not yes)"
    if built != record.get("units"):
        return f"the units in {RECORD} are not what its recorded answers and T0's inventory build"
    return None


def _unmerged(state: dict) -> str | None:
    unmerged = sorted(str(u.get("id")) for u in state.get("units") or [] if u.get("status") != "merged" and not panel_failed(u))   # a panel that ended without a merge is "panel not run", not a blocker
    return f"unit(s) {', '.join(unmerged)} are not merged (a unit held for a merge timeout is reconciled first)" if unmerged else None


def _t0_merged_here(state: dict, repo_root: Path) -> str | None:
    """A reason the loop is not ready (or ``None``): every unit merged, T0's merge commit an ancestor of this worktree's HEAD."""
    if (why := _unmerged(state)) is not None:
        return why
    t0 = {str(u.get("id")).lower(): u for u in state.get("units") or []}.get("t0")
    if t0 is None or not t0.get("merged_commit"):
        return "T0 is not in the loop or carries no merged_commit"
    r = subprocess.run(["git", "-C", str(repo_root), "merge-base", "--is-ancestor", str(t0["merged_commit"]), "HEAD"], capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        return (f"this worktree does not hold T0's merge {t0['merged_commit']} (sync the campaign worktree to the merged main first; T0's outputs "
                "are read from it)")
    return None


def _lock(repo_root: Path, session_id: str) -> str | None:
    try:
        acquire(repo_root, session_id=session_id)
    except CampaignLockError as exc:
        return str(exc)
    return None


def _ready(state: dict, hold_at: object, t0_commit: object, tq_commit: object = None) -> str | None:
    """Under ``loop.lock``, the cheap checks made before it (the git ancestry check is not repeated: a lock holder must not wait on git):
    still the same hold, still every unit merged (a unit added in between is not), T0's and the panel unit's merges unchanged."""
    if panel_pin(state) != tq_commit:
        return "the panel unit's merged commit changed since the answers were checked; run extend again"
    if (read_hold(state) or {}).get("set_at") != hold_at:
        return "the gate hold changed since the answers were checked; run extend again"
    if (why := _unmerged(state)) is not None:
        return why
    if next((u.get("merged_commit") for u in state.get("units") or [] if str(u.get("id")).lower() == "t0"), None) != t0_commit:
        return "T0's merged commit changed since the answers were checked; run extend again"
    return None


def _validate(shared_scripts: Path, definition_file: str, repo_root: Path, t0_dir: Path, copy: Path, use_pin: bool) -> tuple[int, dict | str]:
    argv = [sys.executable, str(shared_scripts / "tools" / "conversion_report.py"), "decisions", "--definition", definition_file,
            "--repo-root", str(repo_root), "--t0-dir", str(t0_dir), "--file", str(copy), "--json", *(["--use-pin"] if use_pin else [])]
    r = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", timeout=300)
    try:
        return r.returncode, json.loads(r.stdout)
    except ValueError:
        return r.returncode, (r.stderr or r.stdout).strip()


def _record_answers(a: dict, campaign_dir: Path, raw: bytes) -> tuple[dict | None, str]:
    """Validate the one copy of the answers; ``(record, "")`` or ``(None, why not)``."""
    copy = campaign_dir / _tmp_name()   # published as COPY only after every check passed
    copy.write_bytes(raw)
    try:
        rc, out = _validate(a["shared_scripts"], a["definition_file"], a["repo_root"], a["t0_dir"], copy, a["use_pin"])
    except subprocess.TimeoutExpired:
        copy.unlink(missing_ok=True)
        raise
    if rc not in (0, 1) or not isinstance(out, dict) or "valid" not in out:
        copy.unlink(missing_ok=True)
        return None, f"the decisions command could not run (exit {rc}): {out}"
    if not out["valid"] or "resolved" not in out:
        copy.unlink(missing_ok=True)
        return None, "the decisions file is not valid:\n  " + "\n  ".join(out.get("problems", []))
    data = json.loads(raw.decode("utf-8-sig"))
    no = sorted(k for k in APPROVALS if data["approvals"].get(k) != "yes")   # the optional golden_edits question may be answered no
    if no:
        copy.unlink(missing_ok=True)
        return None, f"gate 1 approval(s) answered no: {', '.join(no)}. The plan rests on all five; answer again with yes, or abandon the campaign (gate_hold.py clear --reason ...)"
    return {"recorded_at": datetime.now(timezone.utc).isoformat(), "confirmed_by": a["confirmed_by"],
            "decisions_sha256": hashlib.sha256(raw).hexdigest(), "check_code": data["t0_fingerprint"], "approvals": data["approvals"],
            "expectations": data.get("expectations", ""), "resolved": out["resolved"]}, ""


def extend(*, definition: dict, repo_root: Path, definition_file: str, definition_ref: str, slug: str, confirmed_by: str, session_id: str,
           shared_scripts: Path, t0_dir: Path | None = None, decisions_file: Path | None = None, use_pin: bool = False) -> int:
    if not confirmed_by.strip():
        return _refuse("--confirmed-by names the operator who wrote the decisions file (it is their confirmation; an agent never writes it)")
    state_path = repo_root / ".shipwright" / "loop_state.json"
    campaign_dir = repo_root / ".shipwright" / "planning" / "iterate" / "campaigns" / slug
    if not state_path.is_file() or not campaign_dir.is_dir():
        return _refuse(f"no campaign {slug} in {repo_root} (run `init` first, in the campaign worktree)")
    state = _load_json(state_path)
    record_path = campaign_dir / RECORD
    if state.get("kind") != "sub_iterate" or state.get("finalized"):
        return _refuse("the loop is finalized or not a sub-iterate loop; a finalized loop can never be extended")
    if read_hold(state) is None:
        try:
            done = [u["id"] for u in _load_json(record_path)["units"]] if record_path.exists() else []
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return _refuse(f"the loop holds no gate hold and {RECORD} is unreadable ({exc}); delete it and {COPY} from the campaign directory")
        have = {str(u.get("id")) for u in state.get("units") or []}
        if done and all(i in have for i in done):   # an earlier run finished and its output was lost: report it as done
            print(json.dumps({"campaign": slug, "added": [], "already_extended": done, "gate_hold_cleared": True, "record": str(record_path)}, indent=2))
            return 0
        return _refuse("the loop holds no gate hold")
    try:
        why = _t0_merged_here(state, repo_root)
    except subprocess.TimeoutExpired:
        why = "git did not answer in time while checking T0's merge"
    if why is not None:
        return _refuse(why)
    hold_at = (read_hold(state) or {}).get("set_at")
    t0_commit = next((u.get("merged_commit") for u in state.get("units") or [] if str(u.get("id")).lower() == "t0"), None)
    t0 = t0_dir or repo_root / cunits.t0_dir(slug)
    if (why := panel_problem(state, repo_root, t0)) is not None:   # a loop with Tq: the panel merged here with a sealed, sound record, or it ended without a merge ("panel not run")
        return _refuse(why)
    tq_commit = panel_pin(state)
    if record_path.exists():   # an interrupted run: the session lock first (a refusal writes nothing), then the record
        if (why := _lock(repo_root, session_id)) is not None:
            return _refuse(why)   # an interrupted run: the recorded answers and units are used, the live file is not read again
        try:
            record = _load_json(record_path)
        except (OSError, ValueError) as exc:
            return _refuse(f"{RECORD} is unreadable ({exc}); delete it and {COPY} from the campaign directory and answer the gate again")
        if (why := _resume_problem(record, campaign_dir, definition, slug, definition_ref, t0, state)) is not None:
            return _refuse(f"{why}; delete {RECORD} and {COPY} from the campaign directory and extend again from the decisions file")
    else:
        src = decisions_file or t0 / "decisions.json"
        try:
            raw = src.read_bytes()
        except OSError as exc:
            return _refuse(f"cannot read the decisions file: {exc}")
        args = {"shared_scripts": shared_scripts, "definition_file": definition_file, "repo_root": repo_root, "t0_dir": t0, "use_pin": use_pin,
                "confirmed_by": confirmed_by.strip()}
        try:
            record, why = _record_answers(args, campaign_dir, raw)
        except subprocess.TimeoutExpired:
            record, why = None, "the decisions command did not answer in time"
        if record is None:
            return _refuse(why)
        tmp_copy = campaign_dir / _tmp_name()
        try:   # the units are built before anything is published or locked: operator text that cannot be quoted refuses here, writing nothing
            inv = (t0 / "inventory.json").read_bytes()   # read once: the bytes the units are built from are the bytes whose hash the record keeps
            record["inventory_sha256"] = hashlib.sha256(inv).hexdigest()
            record["definition"] = definition_ref   # read by the merge-time check of a test-removal unit (campaign step 3g)
            panel = merged_panel(state, t0)   # read once too: the Wt units are built from the bytes whose hash the record keeps
            if panel is not None:
                record["panel_sha256"] = hashlib.sha256(panel).hexdigest()
            record["units"] = eunits.units_after_gate(definition, slug, definition_ref, json.loads(inv.decode("utf-8-sig")), record["resolved"], record["expectations"],
                                                      None if panel is None else parse_panel(panel))
        except (OSError, ValueError, KeyError) as exc:
            tmp_copy.unlink(missing_ok=True)
            return _refuse(f"cannot build the units: {exc}" if isinstance(exc, ValueError) else f"cannot read T0's inventory: {type(exc).__name__}: {exc}")
        if (why := removal_problem(record["units"], campaign_dir, state)) is not None:   # before any lock or file: a refusal writes nothing
            tmp_copy.unlink(missing_ok=True)
            return _refuse(why)
        if (why := _lock(repo_root, session_id)) is not None:   # after the answers passed: a refused run leaves no copy and no lock behind
            tmp_copy.unlink(missing_ok=True)
            return _refuse(why)
        try:
            tmp_copy.replace(campaign_dir / COPY)
            if panel is not None:
                (campaign_dir / PANEL_COPY).write_bytes(panel)   # before the record: a record never names a copy that is not there
            _write_json_atomic(record_path, record)   # the one record, before the append
        except OSError as exc:
            tmp_copy.unlink(missing_ok=True)
            (campaign_dir / COPY).unlink(missing_ok=True)   # a half-published copy is removed: a re-run starts clean
            return _refuse(f"cannot write the record: {exc}")
    if (why := removal_problem(record["units"], campaign_dir, state)) is not None:
        return _refuse(why)
    try:
        out = add_units(state_path, campaign_dir, record["units"], clear_gate_hold=f"gate 1 answered; extended by {record['confirmed_by']}",
                        require=lambda st: _ready(st, hold_at, t0_commit, tq_commit))
    except Refused as exc:
        return _refuse(str(exc))
    except LockTimeout as exc:
        return _refuse(f"loop.lock timeout: {exc}")
    print(json.dumps({"campaign": slug, "added": out["added"], "campaign_status": out["campaign_status"], "gate_hold_cleared": True, "record": str(record_path)}, indent=2))
    return 0
