"""Append units to a running campaign loop (campaign dfp-generator, unit G8).

``autonomous_loop.py init`` answers ``resumed`` for an existing loop, even when every unit is finished, so nothing could ever add a unit to a
loop that had started. A generated conversion campaign needs exactly that: it starts with one unit (T0) and the rest exists only after the
operator has answered gate 1. ``add-units`` (a command of ``loop_claim.py``, logic here) appends the new units to a running loop.

**Three stores are kept in step**, because a unit lives in all of them: the unit spec file and the row in ``campaign.md``, the row in
``status.json`` (the loop loads its units from it), and the row in ``loop_state.json`` (what ``next-batch`` claims from). Everything runs under
``loop.lock``, the lock every ``loop_state.json`` writer holds; ``campaign_progress.py`` takes the same lock for its ``status.json`` writes
(:func:`status_lock`), so an ``update-status`` and an append cannot lose each other's update.

**An interrupted append leaves no half-written unit.** Each file is replaced atomically, and the order is: spec files, ``campaign.md``,
``status.json``, ``loop_state.json`` LAST. A unit becomes claimable only with that last write, when everything it needs already exists; a crash
before it leaves only inert rows that no reader claims from. Running the same append again heals them (a row already present with the same
content is kept, one with different content is refused), so a retry never needs a hand repair. The gate hold is cleared in the same write as
the rows (``gate_hold.clear_in_state``): there is no moment with the units missing and the hold gone, which would let the next
``next-batch`` finalize the loop.

Refused, with nothing written: not ``kind == "sub_iterate"``; a finalized loop (``next-batch`` refuses it for ever); an id already in the loop
(a duplicate, or a unit already claimed or finished); an id that collides with another when case-folded; an input unit that carries a
status other than ``pending`` or a claim; a ``depends_on`` that is not a list of ids; a graph the merged rows do not pass
(``campaign_graph.validate_dependency_graph``: unknown id, self edge, cycle, charset); a spec file that exists with other content.
The campaign status goes back from ``complete`` to ``active``: ``campaign_progress.py update-status`` marks it complete after the last unit.

Input (``--units-from FILE``): ``{"units": [{"id", "slug", "title", "depends_on": [...], "spec": "<markdown of the unit spec>"}]}``.
Exit codes: 0 appended · 1 refused or unreadable input · 6 ``loop.lock`` timeout.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from file_lock import LockTimeout, file_lock  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib.campaign_graph import id_charset_ok, validate_dependency_graph  # noqa: E402
from lib.gate_hold import clear_in_state, retry_on_permission_error  # noqa: E402
from lib.loop_state import _load_units_from, now_iso  # noqa: E402

__all__ = ["Refused", "add_units", "cmd_add_units", "register_parser", "status_lock"]

_UNIT_KEYS = {"id", "slug", "title", "depends_on", "spec"}
_CAMPAIGNS_REL = ".shipwright/planning/iterate/campaigns"


class Refused(Exception):
    """The append is refused; nothing was written."""


def loop_lock_for(campaign_dir) -> Path | None:
    """The ``loop.lock`` beside a campaign directory ``<root>/.shipwright/planning/iterate/campaigns/<slug>``, else ``None`` (any other layout)."""
    p = Path(campaign_dir).resolve()
    if "/".join(p.parts[-5:-1]) == _CAMPAIGNS_REL:
        return p.parents[3] / "loop.lock"
    return None


@contextmanager
def status_lock(campaign_dir, timeout_seconds: float = 30):
    """Hold ``loop.lock`` while ``status.json`` is read-modified-written (``campaign_progress.py``). No lock for a layout without a loop."""
    lock = loop_lock_for(campaign_dir)
    if lock is None:
        yield
        return
    with file_lock(lock, timeout_seconds=timeout_seconds):
        yield


def _read_json(path: Path) -> dict:
    return retry_on_permission_error(lambda: json.loads(path.read_text(encoding="utf-8")))


def _write_atomic(path: Path, text: str) -> None:
    """Replace ``path`` atomically; the bytes are flushed to disk first, so an earlier store is durable before a later one is written."""
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as fh:   # newline="": a unit spec is written byte for byte (the same text compares equal on a retry)
        fh.write(text)
        fh.flush()
        os.fsync(fh.fileno())
    retry_on_permission_error(lambda: tmp.replace(path))


def _spec_name(u: dict) -> str:
    return f"{u['id']}-{u['slug']}.md"


def _check_input(units: object) -> list[dict]:
    if not isinstance(units, list) or not units:
        raise Refused("the units must be a non-empty list")
    for u in units:
        if not isinstance(u, dict):
            raise Refused(f"each unit must be a JSON object, got {u!r}")
        extra = sorted(set(u) - _UNIT_KEYS)
        if extra:   # a "status" or a claim field would write a unit that was never pending
            raise Refused(f"unit {u.get('id')!r}: unknown or forbidden field(s) {', '.join(extra)} (a new unit is always pending and unclaimed)")
        if not (isinstance(u.get("id"), str) and id_charset_ok(u["id"]) and isinstance(u.get("slug"), str) and id_charset_ok(u["slug"])):
            raise Refused(f"unit {u.get('id')!r}: id and slug must pass the safe-path charset check")
        if not (isinstance(u.get("title"), str) and isinstance(u.get("spec"), str) and u["spec"].strip()):
            raise Refused(f"unit {u['id']!r}: title and spec (the unit spec markdown) are required text")
        deps = u.get("depends_on", [])
        if not isinstance(deps, list) or not all(isinstance(d, str) for d in deps):
            raise Refused(f"unit {u['id']!r}: depends_on must be a JSON list of string ids, got {deps!r}")
    for u in units:
        u["spec"] = u["spec"].replace("\r\n", "\n")   # one newline form, so a retry compares equal to what an earlier run wrote
    names = [_spec_name(u) for u in units]
    if len(set(names)) != len(names):
        raise Refused("two units collide on one spec file name (id and slug joined)")
    return units


def _spec_text(spec: Path) -> str | None:
    """A leftover spec file's text in one newline form; ``None`` when it is not UTF-8 (it then differs from any unit)."""
    try:
        return spec.read_bytes().decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError:
        return None


def _status_row(u: dict, campaign: str) -> dict:
    """The ``status.json`` row, key for key what ``campaign_init.init_campaign`` writes (a test pins the two together)."""
    return {"id": u["id"], "slug": u["slug"], "spec_path": f"{_CAMPAIGNS_REL}/{campaign}/sub-iterates/{_spec_name(u)}", "status": "pending",
            "commit": None, "branch": None, "tests_passed": None, "tests_total": None, "depends_on": list(u.get("depends_on") or []), "merged_commit": None}


def _pick(row: dict) -> dict:
    """The fields of a status row that say whether a leftover row is the same unit."""
    return {k: (list(row.get(k) or []) if k == "depends_on" else row.get(k)) for k in ("slug", "status", "spec_path", "depends_on")}


def _md_row(u: dict) -> str:
    title = " ".join(str(u["title"]).splitlines()).replace("\\", "\\\\").replace("|", "\\|").strip()   # every line break a reader splits on, not only \n
    return f"| {u['id']} | {u['slug']} | {title} | pending | {', '.join(u.get('depends_on') or [])} |\n"


def _with_md_rows(text: str, units: list[dict]) -> str:
    """``campaign.md`` with a row per unit not yet in the Sub-Iterates table, inserted after the table's last row."""
    lines = text.splitlines(keepends=True)
    head = next((i for i, ln in enumerate(lines) if ln.startswith("| ID |") and "Depends On" in ln), None)
    if head is None:
        raise Refused("campaign.md has no Sub-Iterates table (| ID | Slug | ... | Depends On |)")
    end = head + 1
    while end < len(lines) and lines[end].lstrip().startswith("|"):
        end += 1
    have = {ln.split("|")[1].strip().lower(): ln.strip() for ln in lines[head + 2:end] if ln.count("|") > 2}
    for u in units:   # a row of the same id with other content is a leftover of other units: refused, like a status row or a spec file
        if have.get(u["id"].lower(), _md_row(u).strip()) != _md_row(u).strip():
            raise Refused(f"campaign.md already holds a different row for {u['id']!r} (a leftover of an interrupted append with other units? re-run with the identical units, or remove the leftover rows by hand)")
    if end > head + 1 and not lines[end - 1].endswith("\n"):
        lines[end - 1] += "\n"
    return "".join(lines[:end] + [_md_row(u) for u in units if u["id"].lower() not in have] + lines[end:])


def _plan(state: dict, status: dict, units: list[dict], sub_dir: Path) -> list[str]:
    """Every refusal, before anything is written."""
    own = f"/{sub_dir.parent.name}/sub-iterates/"
    listed = {str(r.get("id")).lower(): r for r in status.get("sub_iterates", [])}
    for r in state.get("units") or []:   # a sibling campaign directory under the same lock must not take this loop's units
        srow = listed.get(str(r.get("id")).lower())
        if srow is None or own not in str(srow.get("spec_path", "")).replace("\\", "/"):
            raise Refused(f"the campaign directory {sub_dir.parent} does not describe this loop (unit {r.get('id')!r} is not one of its units)")
    if state.get("kind") != "sub_iterate":
        raise Refused("only a kind == 'sub_iterate' loop can be extended")
    if state.get("finalized"):
        raise Refused("the loop is already finalized; a finalized loop can never be extended")
    held = (state.get("gate_hold") or {}).get("campaign") if isinstance(state.get("gate_hold"), dict) else None
    if held and held != sub_dir.parent.name:
        raise Refused(f"the loop's gate hold belongs to campaign {held!r}, not to the directory {sub_dir.parent.name!r}")
    rows = state.get("units") or []
    taken = {str(r.get("id")).lower(): r for r in rows}
    for u in units:
        row = taken.get(u["id"].lower())
        if row is not None:
            kind = "already in the loop" if row.get("status") == "pending" and row.get("attempt_id") is None else f"already claimed or finished (status {row.get('status')!r})"
            raise Refused(f"unit {u['id']!r} is {kind}; an append only adds new ids")
    merged = [{"id": r["id"], "depends_on": list(r.get("depends_on") or [])} for r in rows] + [{"id": u["id"], "depends_on": list(u.get("depends_on") or [])} for u in units]
    if (problems := validate_dependency_graph(merged)):
        raise Refused("the merged dependency graph is rejected: " + "; ".join(problems))
    by_id = {str(r.get("id")).lower(): r for r in status.get("sub_iterates", [])}
    for u in units:   # a row left by an interrupted append is healed, any other disagreement is refused
        old = by_id.get(u["id"].lower())
        if old is not None and _pick(old) != _pick(_status_row(u, str(status.get("campaign") or sub_dir.parent.name))):
            raise Refused(f"status.json already holds a different row for {u['id']!r} (a leftover of an interrupted append with other units? re-run with the identical units, or remove the leftover rows by hand)")
        spec = sub_dir / _spec_name(u)
        if spec.exists() and _spec_text(spec) != u["spec"]:
            raise Refused(f"{spec} exists with other content (a leftover of an interrupted append with other units? re-run with the identical units, or remove the leftover unit files and rows by hand); refusing to overwrite a unit spec")
    return [u["id"] for u in units]


def add_units(state_path: Path, campaign_dir: Path, units: list[dict], *, clear_gate_hold: str | None = None, timeout_seconds: float = 30,
              require=None) -> dict:
    """Append ``units`` to the loop under ``loop.lock``; ``{"added": [...], "campaign_status": ..., "gate_hold_cleared": ...}``.

    Raises :class:`Refused` (nothing written) or ``LockTimeout``. ``clear_gate_hold`` (a reason) clears the hold in the same write.
    ``require(state)`` (optional) runs under the lock on the state about to be extended and returns a reason to refuse, or ``None``: a caller's
    readiness check made before the lock cannot go stale between the check and the write.
    """
    units = _check_input(units)
    state_path, campaign_dir = Path(state_path), Path(campaign_dir)
    expected = loop_lock_for(campaign_dir)
    if expected is not None and expected != (state_path.parent / "loop.lock").resolve():   # update-status would lock another file than this append
        raise Refused(f"the loop state {state_path} and the campaign directory {campaign_dir} do not share one loop.lock ({expected}); an append and a status update could not exclude each other")
    with file_lock(state_path.parent / "loop.lock", timeout_seconds=timeout_seconds):
        try:
            state, status = _read_json(state_path), _read_json(campaign_dir / "status.json")
            md_text = (campaign_dir / "campaign.md").read_text(encoding="utf-8")
        except (OSError, ValueError) as exc:
            raise Refused(f"cannot read the campaign stores: {exc}") from exc
        if require is not None and (why := require(state)) is not None:
            raise Refused(why)
        added = _plan(state, status, units, campaign_dir / "sub-iterates")
        sub_dir = campaign_dir / "sub-iterates"
        sub_dir.mkdir(parents=True, exist_ok=True)
        campaign = str(status.get("campaign") or campaign_dir.name)
        new_md = _with_md_rows(md_text, units)   # may refuse: before the first write
        known = {str(r.get("id")).lower() for r in status.get("sub_iterates", [])}
        new_rows = [_status_row(u, campaign) for u in units if u["id"].lower() not in known]
        loop_rows = _load_units_from(None, "sub_iterate", text=json.dumps({"sub_iterates": [_status_row(u, campaign) for u in units]}))
        state["units"] = [*state["units"], *loop_rows]
        state.setdefault("units_appended", []).append({"at": now_iso(), "ids": added})
        try:
            cleared = clear_in_state(state, clear_gate_hold) if clear_gate_hold else None
        except ValueError as exc:   # no hold to clear: refused before the first write
            raise Refused(str(exc)) from exc
        status["sub_iterates"] = [*status.get("sub_iterates", []), *new_rows]
        if status.get("status") == "complete":
            status["status"] = "active"   # update-status marked it complete after the last unit; there is work again
        # 1. spec files, 2. campaign.md, 3. status.json: all inert until 4. the loop row makes a unit claimable
        for u in units:
            _write_atomic(sub_dir / _spec_name(u), u["spec"])
        if new_md != md_text:
            _write_atomic(campaign_dir / "campaign.md", new_md)
        _write_atomic(campaign_dir / "status.json", json.dumps(status, indent=2, ensure_ascii=False))
        _write_atomic(state_path, json.dumps(state, indent=2, ensure_ascii=False))
    return {"added": added, "campaign_status": status.get("status"), "gate_hold_cleared": cleared}


def cmd_add_units(args: argparse.Namespace) -> int:
    try:
        data = json.loads(Path(args.units_from).read_text(encoding="utf-8-sig"))
        units = data.get("units") if isinstance(data, dict) else None
        out = add_units(Path(args.state), Path(args.campaign_dir), units, clear_gate_hold=args.clear_gate_hold)
    except Refused as exc:
        print(f"ERROR: add-units refused, nothing written: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"ERROR: add-units: {exc}", file=sys.stderr)
        return 1
    except LockTimeout as exc:
        print(json.dumps({"error": "lock_timeout", "detail": str(exc)}), file=sys.stderr)
        return 6
    print(json.dumps(out))
    return 0


def register_parser(sub) -> None:
    p = sub.add_parser("add-units", help="Append new units to a running loop (three stores, under loop.lock)")
    p.add_argument("--state", required=True)
    p.add_argument("--campaign-dir", required=True)
    p.add_argument("--units-from", required=True, help='JSON file {"units": [{id, slug, title, depends_on, spec}]}')
    p.add_argument("--clear-gate-hold", default=None, metavar="REASON", help="clear the gate hold in the same write, naming the reason")
