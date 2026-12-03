#!/usr/bin/env python3
"""Stop rules, fix-wave checker, closure check and final report of a generated plugin conversion (campaign dfp-generator, unit G9).

    uv run shared/scripts/tools/conversion_wave.py stop    --observation FILE --definition FILE [--campaign-slug SLUG]
    uv run shared/scripts/tools/conversion_wave.py check   --unit Ww-W-02 --definition FILE --base REF [--run-id ID] [--removals FILE] [--change FILE]
    uv run shared/scripts/tools/conversion_wave.py closure --definition FILE
    uv run shared/scripts/tools/conversion_wave.py final   --definition FILE [--out FILE] [--prs FILE]

Common: ``--repo-root .``, ``--use-pin``, ``--t0-dir DIR`` (default: the T0 folder), ``--campaign-slug`` (default ``dfp-<plugin>``).

``stop`` prints the stops an observation raises (``lib.conversion_stops``); ``check`` reads one wave unit's change from git (``--base``) or from
``--change`` and prints the refusals (``lib.conversion_wave``); ``closure`` says whether every finding has an answer and every gate a decision;
``final`` renders the report (``lib.conversion_final``) and refuses to call the campaign closed while closure or a record is open. Files read beside
the decisions file (``--t0-dir``): ``weight.json``, ``probe_records.json``, ``savings.json``, ``orphans.json`` (``{"orphans": [...]}``). From the
campaign folder: ``decisions.resolved.json`` (what the operator approved, written by ``extend``) and ``decisions.recorded.json``. The loop state is
``.shipwright/loop_state.json``. Exit 0 = clean / closed, 1 = a stop, refusal or open point, 2 = unusable input. Writes only ``--out``.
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
from lib import conversion_baseline, conversion_closure, conversion_final, conversion_stops, conversion_wave, conversion_wave_collect  # noqa: E402
from lib import conversion_decisions  # noqa: E402
from lib.conversion_decisions import weight_rows  # noqa: E402
from lib.conversion_definition import DefinitionError, load_definition  # noqa: E402
from lib.conversion_gate1_text import plain_language_problems  # noqa: E402
from lib.conversion_weight_sources import entries_for  # noqa: E402
from lib.conversion_repo_view import ViewError, open_view  # noqa: E402
from lib.findings_disposition import titles  # noqa: E402


def _opt(path: Path) -> dict | None:
    return read_json(path) if path.is_file() else None


def _load(a):
    repo_root = Path(a.repo_root).resolve()
    d = load_definition(a.definition, a.repo_root, use_pin=a.use_pin)
    view = open_view(a.repo_root, d.get("base_commit") if a.use_pin else None)
    slug = a.campaign_slug or "dfp-" + str(d["plugin"]).removeprefix("shipwright-")
    t0 = t0_dir_for(d, repo_root, a.t0_dir)
    return d, repo_root, view, (t0 if t0.is_absolute() else repo_root / t0), repo_root / ".shipwright" / "planning" / "iterate" / "campaigns" / slug


def _closure(d, repo_root, t0, campaign):
    findings = repo_root / d["findings_file"]
    if not findings.is_file():
        raise Unusable(f"the findings file {findings} does not exist")
    recorded = _opt(campaign / "decisions.recorded.json")
    if recorded is None:
        raise Unusable(f"{campaign / 'decisions.recorded.json'} is missing: extend has not recorded the operator's answers")
    text = findings.read_text(encoding="utf-8")
    return text, recorded, conversion_closure.closure(text, recorded, read_json(t0 / "weight.json"))


def _merge_base(repo_root: Path, base: str) -> str:
    def git(*args):
        return subprocess.run(["git", "-C", str(repo_root), *args], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    r = git("merge-base", base, "HEAD")
    sha = r.stdout.strip()
    if r.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
        raise Unusable(f"cannot resolve the branch point of {base!r} and HEAD ({(r.stderr or r.stdout).strip()[:200]}): the checker will not fall back to the current tree")
    return sha


def _rel_in(repo_root: Path, given: str) -> str | None:
    try:
        return Path(given).resolve().relative_to(repo_root).as_posix()
    except ValueError:
        return None


def _answers(campaign: Path) -> dict | None:
    """The operator's resolved answers, only when they equal what the recorded answers resolve to (one file rewritten alone is refused)."""
    recorded, resolved = _opt(campaign / "decisions.recorded.json"), _opt(campaign / "decisions.resolved.json")
    if resolved is None:
        return None
    if recorded is None:
        raise Unusable("decisions.resolved.json without decisions.recorded.json: the answers were not recorded by extend")
    if recorded is not None and resolved.get("resolved") != conversion_decisions.resolve(recorded):
        raise Unusable("decisions.resolved.json does not match what decisions.recorded.json resolves to: one of the two answers files was edited alone")
    return resolved


def cmd_stop(a) -> int:
    obs = read_json(Path(a.observation))
    # the definition and the record are the authority: an observation may repeat them, never override them
    d, repo_root, view, _t0, campaign = _load(a)
    record = _answers(campaign) or {}   # no answers yet: nothing is approved, so no lock change is exempt
    truth = {"scope_frs": d["scope_frs"], "required": sorted(conversion_baseline.load_context(d, view)["required"]),
             "approved_ids": conversion_wave.approved_ids(record.get("resolved", {})), "golden_dir": f"{d['plugin_root']}/tests/golden"}
    clash = sorted(k for k, v in truth.items() if k in obs and obs[k] != v)
    if clash:
        raise ValueError(f"the observation's {', '.join(clash)} differ from the definition and the recorded answers; leave them out and the command fills them in")
    obs.update(truth)
    stops = conversion_stops.evaluate(obs)
    print(json.dumps({"stops": stops}, indent=2))
    return 1 if stops else 0


def cmd_check(a) -> int:
    d, repo_root, view, t0, campaign = _load(a)
    record = _answers(campaign)
    if record is None:
        raise Unusable(f"{campaign / 'decisions.resolved.json'} is missing: the operator's answers are not recorded")
    _text, _rec, closed = _closure(d, repo_root, t0, campaign)
    state = read_json(Path(a.state) if a.state else repo_root / ".shipwright" / "loop_state.json")
    base = a.base or "origin/main"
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
    ctx = {"resolved": record["resolved"], "entries": {e["id"]: e for e in json.loads(weight_text.lstrip("\ufeff"))["entries"]}, "t0_rel": t0_rel,
           "base_entries": entries_for(d, base_view), "definition_rel": _rel_in(repo_root, a.definition),
           "head_refs": [t for t in (view.read(src["path"]) for src in d["enforcement_sources"] if src.get("kind") != "hooks") if t],
           "baseline": conversion_baseline.load_context(d, base_view, a.required_check or None), "probes": _opt(t0 / "probe_records.json"),
           "lock_tests": set(lock_json.get("promises", {})), "closure_ok": closed["ok"],
           "tz_merged": any(u.get("id") == "Tz" and u.get("status") == "merged" for u in state.get("units", []))}
    change = read_json(Path(a.change)) if a.change else conversion_wave_collect.collect(repo_root, sha, a.unit, golden, a.run_id, a.removals, d, base_view, open_view(a.repo_root))
    change.setdefault("unit", a.unit)
    out = {**conversion_wave.check(change, ctx), "inputs": {"base": base, "merge_base": sha, "golden_dir": golden, "change": "change-file" if a.change else "git"}}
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
    state = read_json(Path(a.state) if a.state else repo_root / ".shipwright" / "loop_state.json")
    given = read_json(Path(a.prs)) if a.prs else {}
    prs = {u["id"]: given.get(u["id"]) or _pr_of(repo_root, u.get("merged_commit")) or "none recorded" for u in state["units"]}
    status = _opt(campaign / "status.json") or {}
    results = {u["id"]: (u.get("tests_passed"), u.get("tests_total")) for u in status.get("sub_iterates", []) if u.get("tests_total")}
    known = {wid: x["entry"] for wid, x in (recorded.get("weight") or {}).items() if isinstance(x, dict) and x.get("entry")}
    orphans = (_opt(t0 / "orphans.json") or {}).get("orphans", [])
    doc, problems = conversion_final.render(plugin=d["plugin"], units=state["units"], prs=prs, results=results, findings_text=text, titles=titles(text), closure=closed,
                                            resolved=record.get("resolved") or {"findings": {}, "weight": {}}, rows=weight_rows(weight, known),
                                            savings=_opt(t0 / "savings.json"), orphans=orphans, probes=_opt(t0 / "probe_records.json"))
    for problem in plain_language_problems(doc):
        print(f"conversion_wave: plain-language warning: {problem}", file=sys.stderr)
    if a.out:
        Path(a.out).write_text(doc, encoding="utf-8")
    else:
        sys.stdout.write(doc)
    return 1 if problems else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["stop", "check", "closure", "final"])
    ap.add_argument("--definition")
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--use-pin", action="store_true")
    ap.add_argument("--t0-dir")
    ap.add_argument("--campaign-slug")
    ap.add_argument("--state", help="loop_state.json (default <repo-root>/.shipwright/loop_state.json)")
    ap.add_argument("--observation", help="stop: the observation JSON")
    ap.add_argument("--unit", help="check: the wave unit id, Wf-F-nn or Ww-W-nn")
    ap.add_argument("--base", help="check: the ref the change is read against (default origin/main)")
    ap.add_argument("--run-id")
    ap.add_argument("--removals", help="check: a JSON list [{row, promise_test?}] naming the row a deletion belongs to")
    ap.add_argument("--change", help="check: a ready change JSON instead of reading git")
    ap.add_argument("--golden-dir")
    ap.add_argument("--required-check", action="append", default=[], help="check: a required check name (repeatable); without any, every ci.yml job counts as required")
    ap.add_argument("--out", help="final: write the report here")
    ap.add_argument("--prs", help="final: JSON {unit id: PR number text}; default is read from the merge commit subject")
    a = ap.parse_args(argv)
    need = {"stop": a.observation and a.definition, "check": a.unit and a.definition, "closure": a.definition, "final": a.definition}
    if not need[a.command]:
        ap.error(f"{a.command} needs " + {"stop": "--observation and --definition", "check": "--unit and --definition", "closure": "--definition", "final": "--definition"}[a.command])
    try:
        return {"stop": cmd_stop, "check": cmd_check, "closure": cmd_closure, "final": cmd_final}[a.command](a)
    except (DefinitionError, ViewError, Unusable, ValueError, OSError, RuntimeError, KeyError, TypeError, AttributeError) as exc:
        print(f"conversion_wave: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for _stream in (sys.stdout, sys.stderr):
        _stream.reconfigure(encoding="utf-8")
    sys.exit(main())
