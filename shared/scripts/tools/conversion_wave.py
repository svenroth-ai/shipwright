#!/usr/bin/env python3
"""Stop rules, fix-wave checker, closure check and final report of a generated plugin conversion (campaign dfp-generator, unit G9).

    uv run shared/scripts/tools/conversion_wave.py stop    --observation FILE --definition FILE [--campaign-slug SLUG]
    uv run shared/scripts/tools/conversion_wave.py check   --unit Ww-W-02 --definition FILE --base REF --campaign-dir DIR --state FILE [--run-id ID] [--removals FILE] [--change FILE]
    uv run shared/scripts/tools/conversion_wave.py check   --unit Wt-T-01 --definition FILE --campaign-dir DIR --state FILE --run-id ID   (always against origin/main; exit 1 with fallback_later: write the row as later)
    uv run shared/scripts/tools/conversion_wave.py check   --unit Wt-T-01 --merge-tree HEAD_SHA --run-id ID --campaign-dir DIR --state FILE [--definition FILE]   (the orchestrator, step 3g; default: the definition extend recorded)
    uv run shared/scripts/tools/conversion_wave.py closure --definition FILE
    uv run shared/scripts/tools/conversion_wave.py final   --definition FILE [--out FILE] [--prs FILE]
    uv run shared/scripts/tools/conversion_wave.py host    (prints where this runs, the `host` of a savings measurement)

Common: ``--repo-root .`` (the worktree whose git facts are read), ``--use-pin``, ``--t0-dir DIR`` (default: the T0 folder), ``--campaign-slug`` (default ``dfp-<plugin>``),
``--campaign-dir DIR`` (the campaign folder holding ``decisions.*.json`` and ``status.json``; default: under ``--repo-root``) and ``--state FILE`` (``loop_state.json``).
Both of those are gitignored and live only in the campaign worktree: a unit runs in its own worktree, so it passes them explicitly, while ``--repo-root`` stays its own.

``stop`` prints the stops an observation raises (``lib.conversion_stops``); ``check`` reads one wave unit's change from git (``--base``) or from
``--change`` and prints the refusals (``lib.conversion_wave``); ``closure`` says whether every finding has an answer and every gate a decision;
``final`` renders the report (``lib.conversion_final``) and refuses to call the campaign closed while closure or a record is open. Files read beside
the decisions file (``--t0-dir``): ``removed/T-nn.json`` (a test-removal row, read from each unit's merge), ``weight.json``, ``probe_records.json``, ``savings.json`` (Tz writes ``tz``; the orchestrator measures ``after_wave`` after the last wave unit has merged, then runs ``final``), ``removed/W-nn.json`` (one row per removing wave unit, written by that unit), ``orphans.json`` (``{"orphans": [...]}``, written by Tz, empty when there are none; a missing file is an open point). From the
campaign folder: ``decisions.resolved.json`` (what the operator approved, written by ``extend``) and ``decisions.recorded.json``. ``check`` reads the
change as commit ``HEAD`` against the branch point: commit first, an uncommitted edit is not read. Exit 0 = clean / closed, 1 = a stop, refusal or open point, 2 = unusable input. Writes only ``--out``.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent
for _p in (_SCRIPTS, Path(__file__).resolve().parent):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from conversion_report import Unusable, t0_dir_for, _read_json as read_json  # noqa: E402
from conversion_wave_inputs import entries_with_aliases, fresh_export, opt, orphans, parse_json, rel_in, same_as_head, savings  # noqa: E402
from conversion_wave_final_tests import tests_section  # noqa: E402
from conversion_wave_merge_tree import recorded_definition  # noqa: E402
from conversion_wave_test_removal import facts_for as removal_facts  # noqa: E402
from lib import conversion_baseline, conversion_closing, conversion_closure, conversion_final, conversion_stops, conversion_wave, conversion_wave_collect  # noqa: E402
from lib import conversion_decisions, conversion_wave_removal  # noqa: E402
from lib.atomic_write import durable_atomic_write  # noqa: E402
from lib.conversion_decisions import weight_rows  # noqa: E402
from lib.conversion_definition import DefinitionError, load_definition  # noqa: E402
from lib.conversion_gate1_text import plain_language_problems  # noqa: E402
from lib.conversion_ids import is_removal_unit  # noqa: E402
from lib.conversion_removal_record import load_copy  # noqa: E402
from lib.conversion_weight_sources import entries_for  # noqa: E402
from lib.conversion_repo_view import ViewError, open_view  # noqa: E402
from lib.findings_disposition import titles  # noqa: E402


def _load(a):
    repo_root = Path(a.repo_root).resolve()
    d = load_definition(a.definition, a.repo_root, use_pin=a.use_pin)
    view = open_view(a.repo_root, d.get("base_commit") if a.use_pin else None)
    slug = a.campaign_slug or "dfp-" + str(d["plugin"]).removeprefix("shipwright-")
    t0 = t0_dir_for(d, repo_root, a.t0_dir)
    campaign = Path(a.campaign_dir).resolve() if a.campaign_dir else repo_root / ".shipwright" / "planning" / "iterate" / "campaigns" / slug
    return d, repo_root, view, (t0 if t0.is_absolute() else repo_root / t0), campaign


def _state_path(a, repo_root: Path) -> Path:
    return Path(a.state) if a.state else repo_root / ".shipwright" / "loop_state.json"


def _state(a, repo_root: Path) -> dict:
    path = _state_path(a, repo_root)
    if not path.is_file():
        raise Unusable(f"{path} does not exist: loop_state.json is gitignored and lives in the campaign worktree, so pass --state FILE")
    return read_json(path)


def _closure(d, repo_root, t0, campaign):
    findings = repo_root / d["findings_file"]
    if not findings.is_file():
        raise Unusable(f"the findings file {findings} does not exist")
    recorded = opt(campaign / "decisions.recorded.json")
    if recorded is None:
        raise Unusable(f"{campaign / 'decisions.recorded.json'} is missing: extend has not recorded the operator's answers")
    text = findings.read_text(encoding="utf-8")
    return text, recorded, conversion_closure.closure(text, recorded, read_json(t0 / "weight.json"))


def _merge_base(repo_root: Path, base: str) -> str:
    def git(*args):
        return subprocess.run(["git", "-C", str(repo_root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=60)
    r = git("merge-base", base, "HEAD")
    sha = r.stdout.strip()
    if r.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
        raise Unusable(f"cannot resolve the branch point of {base!r} and HEAD ({(r.stderr or r.stdout).strip()[:200]}): the checker will not fall back to the current tree")
    return sha


def _answers(campaign: Path) -> dict | None:
    """The operator's resolved answers, only when they equal what the recorded answers resolve to (one file rewritten alone is refused)."""
    recorded, resolved = opt(campaign / "decisions.recorded.json"), opt(campaign / "decisions.resolved.json")
    if resolved is None:
        return None
    if recorded is None:
        raise Unusable("decisions.resolved.json without decisions.recorded.json: the answers were not recorded by extend")
    if resolved.get("resolved") != conversion_decisions.resolve(recorded):
        raise Unusable("decisions.resolved.json does not match what decisions.recorded.json resolves to: one of the two answers files was edited alone")
    if resolved.get("panel_sha256") is not None:   # the panel record the Wt units were built from: the hashed copy or nothing
        resolved = {**resolved, "panel": load_copy(campaign, resolved["panel_sha256"])}
    return resolved


def cmd_stop(a) -> int:
    obs = read_json(Path(a.observation))
    # the definition and the record are the authority: an observation may repeat them, never override them
    d, _repo, _view, _t0, campaign = _load(a)
    record = _answers(campaign) or {}   # no answers yet: nothing is approved, so no lock change is exempt
    truth = {"scope_frs": d["scope_frs"], "required": sorted(conversion_baseline.load_context(d, open_view(a.repo_root))["required"]),   # the current tree, never the pinned commit
             "approved_ids": conversion_wave.approved_ids(record.get("resolved", {})), "golden_dir": f"{d['plugin_root']}/tests/golden"}
    clash = sorted(k for k, v in truth.items() if k in obs and obs[k] != v)
    if clash:
        raise ValueError(f"the observation's {', '.join(clash)} differ from the definition and the recorded answers; leave them out and the command fills them in")
    obs.update(truth)
    stops = conversion_stops.evaluate(obs)
    print(json.dumps({"stops": stops}, indent=2))
    return 1 if stops else 0


def cmd_check(a) -> int:
    if a.merge_tree and not is_removal_unit(a.unit):
        raise Unusable("--merge-tree belongs to a test-removal unit (Wt-T-nn) only: any other unit is checked from its own commit")
    if a.merge_tree and not a.definition:
        a.definition = recorded_definition(Path(a.campaign_dir).resolve(), Path(a.repo_root).resolve())
    d, repo_root, view, t0, campaign = _load(a)
    record = _answers(campaign)
    if record is None:
        raise Unusable(f"{campaign / 'decisions.resolved.json'} is missing: the operator's answers are not recorded")
    _text, _rec, closed = _closure(d, repo_root, t0, campaign)
    state = _state(a, repo_root)
    if is_removal_unit(a.unit):   # a test-removal unit has its own rules: it may change nothing a fix may, and no lock change is ever exempt for it
        facts = removal_facts(a, d, repo_root, campaign, t0, state, record, closed["ok"])
        out = {**conversion_wave_removal.check(facts), "inputs": facts["inputs"]}
        print(json.dumps(out, indent=2))
        return 0 if out["ok"] else 1
    base = a.base or "origin/main"
    head = None if a.change else conversion_wave_collect.head_commit(repo_root)   # resolved once: the pull request carries this commit, not the working tree
    head_view = view if a.change else open_view(a.repo_root, head)
    if not a.change:   # everything the verdict reads from the repository must be what HEAD carries
        for path, what in ((Path(a.definition), "the definition"), (repo_root / d["findings_file"], "the findings file"), (t0 / "weight.json", "T0's weight list"),
                           *(((t0 / "probe_records.json", "the probe records"),) if (t0 / "probe_records.json").is_file() or head_view.read(rel_in(repo_root, str(t0 / "probe_records.json")) or "") is not None else ())):
            same_as_head(repo_root, head_view, path.resolve(), what)
    sha = _merge_base(repo_root, base) if not a.change else "change-file"   # where the unit branched off: later commits on the base are not the unit's change
    base_view = view if a.change else open_view(a.repo_root, sha)   # the baseline as it stood BEFORE the change: a removal deletes its own evidence at head
    golden = a.golden_dir or f"{d['plugin_root']}/tests/golden"
    try:
        t0_rel = (t0 if t0.is_absolute() else repo_root / t0).resolve().relative_to(repo_root).as_posix()
    except ValueError:
        raise Unusable(f"--t0-dir {t0} is not inside {repo_root}") from None
    weight_text = base_view.read(f"{t0_rel}/weight.json")   # T0's own result and the promise lock as they stood at the branch point: a unit cannot rewrite either to pass
    if weight_text is None:
        raise Unusable(f"{t0_rel}/weight.json does not exist at {sha[:9]}")
    lock_json = json.loads((base_view.read(f"{golden}/promise.lock.json") or "{}").lstrip("\ufeff"))
    ctx = {"resolved": record["resolved"], "entries": entries_with_aliases(weight_text, entries_for(d, base_view)), "t0_rel": t0_rel,
           "base_entries": entries_for(d, base_view), "definition_rel": rel_in(repo_root, a.definition), "findings_rel": d["findings_file"],
           "head_refs": [t for t in (head_view.read(src["path"]) for src in d["enforcement_sources"] if src.get("kind") != "hooks") if t],   # always the commit under review, even with --use-pin
           "baseline": conversion_baseline.load_context(d, base_view, a.required_check or None), "probes": parse_json(head_view.read(f"{t0_rel}/probe_records.json"), "probe_records.json at HEAD"),
           "probes_base": parse_json(base_view.read(f"{t0_rel}/probe_records.json"), "probe_records.json at the branch point"),
           "fresh_export": fresh_export(repo_root, d["plugin"], base_view, head_view) if a.unit.startswith("Wf-") else None,   # only a finding fix has the exception, so no other unit depends on the lookup
           "lock_tests": set(lock_json.get("promises", {})), "closure_ok": closed["ok"], "golden_dir": golden,
           "tz_merged": any(u.get("id") == "Tz" and u.get("status") == "merged" for u in state.get("units", []))}
    known = {n for e in ctx["base_entries"] if e.get("kind") == "ci_job" for n in (e["name"], *e.get("aliases", []))}
    unknown = sorted(set(a.required_check) - known)
    if unknown:
        raise Unusable(f"--required-check {', '.join(map(repr, unknown))} matches no ci.yml job (job key or reported check name): a name that matches nothing would silently weaken the check")
    change = read_json(Path(a.change)) if a.change else conversion_wave_collect.collect(repo_root, sha, head, a.unit, golden, a.run_id, a.removals, d, base_view, head_view)
    change.setdefault("unit", a.unit)
    # every flag that can weaken the verdict is echoed, so the printed result says what it was checked with
    inputs = {"base": base, "merge_base": sha, "head": head, "golden_dir": golden, "change": a.change or "git", "definition": a.definition, "t0_dir": t0_rel,
              "state": str(_state_path(a, repo_root)), "campaign_dir": str(campaign), "required_check": a.required_check or "every ci.yml job", "removals": a.removals,
              "run_id": a.run_id, "use_pin": a.use_pin}
    out = {**conversion_wave.check(change, ctx), "inputs": inputs}
    if a.change:
        out["attested"] = False   # the facts were written by the caller, not read from git: this exit code proves nothing about the repository
    print(json.dumps(out, indent=2))
    return 0 if out["ok"] else 1


def cmd_closure(a) -> int:
    d, repo_root, _view, t0, campaign = _load(a)
    out = _closure(d, repo_root, t0, campaign)[2]
    print(json.dumps(out, indent=2))
    return 0 if out["ok"] else 1


def _pr_of(repo_root: Path, commit: str | None) -> str | None:
    if not commit:
        return None
    if not re.fullmatch(r"[0-9a-fA-F]{7,64}", commit):   # a loop-state value is data: never let it read as a git option
        return None
    r = subprocess.run(["git", "-C", str(repo_root), "log", "-1", "--format=%s", commit], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=60)
    m = re.search(r"\(#(\d+)\)\s*$", r.stdout.strip()) if r.returncode == 0 else None
    return f"#{m.group(1)}" if m else None


def cmd_final(a) -> int:
    d, repo_root, _view, t0, campaign = _load(a)
    text, recorded, closed = _closure(d, repo_root, t0, campaign)
    record = _answers(campaign)
    if record is None:
        raise Unusable(f"{campaign / 'decisions.resolved.json'} is missing: the operator's answers are not recorded")
    weight = read_json(t0 / "weight.json")
    measured = savings(t0)
    state = _state(a, repo_root)
    given = read_json(Path(a.prs)) if a.prs else {}
    prs = {u["id"]: given.get(u["id"]) or _pr_of(repo_root, u.get("merged_commit")) or "none recorded" for u in state["units"]}
    status = opt(campaign / "status.json") or {}
    results = {u["id"]: (u.get("tests_passed"), u.get("tests_total")) for u in status.get("sub_iterates", []) if u.get("tests_total")}
    known = {wid: x["entry"] for wid, x in (recorded.get("weight") or {}).items() if isinstance(x, dict) and x.get("entry")}
    orphan_list = orphans(t0)
    doc, problems = conversion_final.render(plugin=d["plugin"], units=state["units"], prs=prs, results=results, findings_text=text, titles=titles(text), closure=closed,
                                            resolved=record.get("resolved") or {"findings": {}, "weight": {}}, rows=weight_rows(weight, known),
                                            savings=measured, orphans=orphan_list, probes=opt(t0 / "probe_records.json"),
                                            tests=tests_section(d, repo_root, t0, state["units"], prs, record),
                                            closing=conversion_closing.section(d["plugin"], _view.exists(f"{d['plugin_root']}/tests/golden/golden.lock.json")))
    for problem in plain_language_problems(doc):
        print(f"conversion_wave: plain-language warning: {problem}", file=sys.stderr)
    if a.out:
        durable_atomic_write(Path(a.out), doc)
    else:
        sys.stdout.write(doc)
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["stop", "check", "closure", "final", "host"])
    ap.add_argument("--definition")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--use-pin", action="store_true")
    ap.add_argument("--t0-dir")
    ap.add_argument("--campaign-slug")
    ap.add_argument("--state", help="loop_state.json of the campaign worktree (gitignored: a unit worktree does not hold it; default <repo-root>/.shipwright/loop_state.json)")
    ap.add_argument("--campaign-dir", help="the campaign folder with decisions.recorded.json, decisions.resolved.json and status.json (default: under --repo-root)")
    ap.add_argument("--observation", help="stop: the observation JSON")
    ap.add_argument("--unit", help="check: the wave unit id, Wf-F-nn, Ww-W-nn or Wt-T-nn")
    ap.add_argument("--base", help="check: the ref the change is read against (default origin/main)")
    ap.add_argument("--run-id")
    ap.add_argument("--merge-tree", help="check, Wt units only: the pinned head; judge the tree its merge into origin/main would produce")
    ap.add_argument("--removals", help="check: a JSON list [{row, promise_test?}] naming the row a deletion belongs to")
    ap.add_argument("--change", help="check: a ready change JSON instead of reading git")
    ap.add_argument("--golden-dir")
    ap.add_argument("--required-check", action="append", default=[], help="check: a required check name (repeatable); without any, every ci.yml job counts as required")
    ap.add_argument("--out", help="final: write the report here")
    ap.add_argument("--prs", help="final: JSON {unit id: PR number text}; default is read from the merge commit subject")
    a = ap.parse_args(argv)
    if a.command == "host":   # the word a savings measurement records for where the test run time was taken (windows-native, wsl, ...)
        print(conversion_closure.current_host())
        return 0
    need = {"stop": a.observation and a.definition, "check": a.unit and (a.definition or (a.merge_tree and a.campaign_dir)), "closure": a.definition, "final": a.definition}
    if not need[a.command]:
        ap.error(f"{a.command} needs " + {"stop": "--observation and --definition", "check": "--unit and --definition", "closure": "--definition", "final": "--definition"}[a.command])
    try:
        return {"stop": cmd_stop, "check": cmd_check, "closure": cmd_closure, "final": cmd_final}[a.command](a)
    except (DefinitionError, ViewError, Unusable, ValueError, OSError, RuntimeError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        print(f"conversion_wave: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        _stream.reconfigure(encoding="utf-8")
    sys.exit(main())
