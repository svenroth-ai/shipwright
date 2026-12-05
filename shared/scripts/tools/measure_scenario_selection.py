#!/usr/bin/env python3
"""Measure the scenario selection (intent-pyramid U8a): its run times, and its fit on the last merged iterates.

    measure_scenario_selection.py time [--project-root DIR] [--json]
        run every bound scenario's tests (one pytest process per test root) and print the wall minutes
        of each: the numbers for ``minutes`` in shared/config/scenario_selection.json.
    measure_scenario_selection.py history [--count 20] [--base-ref origin/main] [--json]
        replay the selection on the last ``--count`` squash-merged iterates of ``--base-ref``: for each, the
        diff of that merge commit against its first parent (the pull request's own change), the scenarios the
        change reaches, the ones the selection takes and the minutes it needs.

``history`` answers the brief's question "how many scenarios and how long would the selection have taken on
real iterates". It uses TODAY's bindings and the code graph of the checked-out tree (the marks did not exist
when those iterates were merged), applied to each iterate's historical file list (a deleted file still reaches
by its own name, only the later hops depend on today's code). The cap and the budget hold by construction, so
the table prints the target column per row but the informative numbers are what they leave out (reached,
dropped, none reached, blind files).
It refuses to run while a bound scenario has no measured minutes.

Exit codes: ``0`` done (the table says whether the target holds) - ``2`` bad usage or config - ``3`` git
history unreadable - ``4`` a scenario's tests failed while being timed (the numbers would be wrong).
ASCII-only operator strings (cp1252 consoles).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess  # nosec B404 - fixed argv, shell=False
import sys
import time
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent
for _p in (str(_SCRIPTS), str(_SCRIPTS.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from scripts.tools.scenario_index import bind  # noqa: E402
from scripts.tools.scenario_reach import build_graph  # noqa: E402
from scripts.tools.scenario_select import runs_for, select  # noqa: E402
from scripts.tools.select_scenarios import CONFIG, ConfigError, load_config, tracked_files, unmeasured  # noqa: E402

_SQUASH = re.compile(r"\(#\d+\)\s*$")


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(  # nosec B603 - fixed argv, shell=False
        ["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8",
        errors="replace", shell=False, timeout=300)
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args[:2])} failed: {proc.stderr.strip()[:200]}")
    return proc.stdout


def last_iterates(root: Path, base_ref: str, count: int) -> list[tuple[str, str]]:
    """``(sha, subject)`` of the newest ``count`` squash merges (subject ends ``(#n)``) on ``base_ref``."""
    rows = [line.split("\t", 1) for line in _git(root, "log", "--first-parent", "-n", str(count * 6),
                                                  "--format=%H%x09%s", base_ref).splitlines() if "\t" in line]
    return [(sha, subject) for sha, subject in rows if _SQUASH.search(subject)][:count]


def merge_diff(root: Path, sha: str) -> list[str]:
    out = _git(root, "diff", "--name-only", "--no-renames", "-z", f"{sha}^", sha)
    return sorted(p.replace("\\", "/") for p in out.split("\0") if p)


def time_scenarios(root: Path, bound: dict, timeout_s: int = 1800) -> dict[str, float]:
    """Wall minutes of each scenario's bound tests; a red run raises (a timing of a failure proves nothing)."""
    out: dict[str, float] = {}
    for scn in sorted(bound):
        started = time.monotonic()
        for run in runs_for(bound[scn]):
            try:
                proc = subprocess.run(  # nosec B603 - fixed argv, shell=False
                    [sys.executable, "-m", "pytest", *run["args"], "-q", "-p", "no:cacheprovider"],
                    cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace",
                    shell=False, timeout=timeout_s)
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError(f"{scn}: pytest {run['root']} did not finish within {timeout_s} s") from exc
            if proc.returncode != 0:
                raise RuntimeError(f"{scn}: pytest {run['root']} exited {proc.returncode}\n{proc.stdout[-1500:]}")
        out[scn] = round((time.monotonic() - started) / 60, 2)
    return out


def replay(root: Path, base_ref: str, count: int, config: Path = CONFIG) -> dict:
    limits, unbound = load_config(config)
    files = tracked_files(root)
    bound, _broken = bind(root, [f for f in files if f.endswith(".py")])
    if unmeasured(bound, limits):
        raise ConfigError(f"no measured minutes for {', '.join(unmeasured(bound, limits))}: run 'time' first, a "
                          "history on the default minutes would show an artefact of the default")
    graph = build_graph(root, files)
    rows = []
    for sha, subject in last_iterates(root, base_ref, count):
        changed = merge_diff(root, sha)
        sel = select(changed, bound, graph, limits, frozenset(), unbound)
        rows.append({"commit": sha[:12], "subject": subject[:90], "changed_files": len(changed),
                     "reached": [r["scenario"] for r in sel["reached"]],
                     "selected": [s["scenario"] for s in sel["selected"]],
                     "minutes": sel["minutes_total"],
                     "dropped": [d["scenario"] for d in sel["dropped"]],
                     "blind": len(sel["blind"]),
                     "target_holds": len(sel["selected"]) <= limits.max_scenarios
                     and sel["minutes_total"] <= limits.budget_minutes,
                     "dropped_by_cap": sum("cap" in d["reason"] for d in sel["dropped"]),
                     "dropped_by_budget": sum("budget" in d["reason"] for d in sel["dropped"])})
    return {"limits": {"max_scenarios": limits.max_scenarios, "budget_minutes": limits.budget_minutes},
            "note": "the cap and the budget hold by construction; the informative numbers are reached, dropped, "
                    "none_reached and blind. FR ranking is off (no FR ids in a replay). Rows are squash-merged PRs.",
            "iterates": rows,
            "summary": {"iterates": len(rows),
                        "target_holds": sum(r["target_holds"] for r in rows),
                        "dropped_any": sum(bool(r["dropped"]) for r in rows),
                        "with_blind_files": sum(bool(r["blind"]) for r in rows),
                        "none_reached": sum(not r["reached"] for r in rows),
                        "reached_more_than_cap": sum(len(r["reached"]) > limits.max_scenarios for r in rows),
                        "max_minutes": max((r["minutes"] for r in rows), default=0.0),
                        "max_selected": max((len(r["selected"]) for r in rows), default=0)}}


def _table(rep: dict) -> str:
    lines = ["| commit | files | reached | picked | dropped | min | target | blind files |", "|---|---|---|---|---|---|---|---|"]
    for r in rep["iterates"]:
        lines.append(f"| {r['commit']} | {r['changed_files']} | {', '.join(r['reached']) or '-'} | "
                     f"{', '.join(r['selected']) or '-'} | {', '.join(r['dropped']) or '-'} | {r['minutes']} | "
                     f"{'yes' if r['target_holds'] else 'NO'} | {r['blind']} |")
    lines += ["", rep["note"]]
    return "\n".join(lines + ["", json.dumps(rep["summary"])])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mode", choices=["time", "history"])
    ap.add_argument("--project-root", default=".")
    ap.add_argument("--base-ref", default="origin/main")
    ap.add_argument("--config", default=str(CONFIG))
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    root = Path(args.project_root).resolve()
    try:
        if args.mode == "time":
            files = tracked_files(root)
            bound, _ = bind(root, [f for f in files if f.endswith(".py")])
            result = time_scenarios(root, bound)
            print(json.dumps(result, indent=2))
            return 0
        rep = replay(root, args.base_ref, args.count, Path(args.config))
    except ConfigError as exc:
        print(f"measure_scenario_selection: {exc}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"measure_scenario_selection: {exc}", file=sys.stderr)
        return 4 if args.mode == "time" else 3
    print(json.dumps(rep, indent=2) if args.json else _table(rep))
    return 0


if __name__ == "__main__":
    sys.exit(main())
