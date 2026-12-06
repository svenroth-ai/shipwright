#!/usr/bin/env python3
"""The conversion tools, driven by a plugin definition (campaign dfp-generator, unit G5).

    uv run shared/scripts/tools/conversion_tools.py <command> --definition <file> [--repo-root .] [--use-pin] [--json]

Commands:
  inventory --data <inventory.json> [--refresh]   check the inventory of the prose sections, truth table, subprocess map
  coverage                                         every AC of scope_frs and every scenario is asserted by some test
  pins seed                                        test files that name a prose path (only the first guess, P11)
  pins break [--commit SHA] [--only-from FILE] [--baseline] [--pytest-cmd CMD] [--expect-files N --expect-tests N]
                                                   P11 "break the prose": replace the prose by a placeholder in a throwaway
                                                   worktree and run the test roots one pytest process at a time. HEAVY on whole
                                                   roots; ``--only-from`` (a JSON with ``pinned_files``) runs only those files; ``--baseline`` first runs
                                                   the same selection unbroken and drops the tests that already fail there.
  weight [--required-check NAME ...]               the gates, verifiers, checks and hooks, each with its anchor or flagged
                                                   "weight without a promise"; shared ones are never removable
  binding [--check] [--orphans FILE]               one class per test (orphan, bound, gate_or_hook, uncertain, module_anchored,
                                                   candidate) and the chain requirement -> capability, criterion -> test; exit 0
                                                   when the data is written, with --check exit 1 while the chain has a gap

``--use-pin`` reads the facts at the definition's ``base_commit`` (fixtures). Exit 0 clean, 1 findings (inventory problems,
uncovered ACs, a pin count that differs from ``--expect-*``), 2 unusable input. Only ``inventory --refresh`` and nothing else writes
(the data file named by ``--data``); ``pins break`` writes only inside a throwaway worktree.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
import time
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from lib import conversion_binding, conversion_coverage, conversion_inventory, conversion_pins  # noqa: E402
from lib.conversion_definition import DefinitionError, load_definition  # noqa: E402
from lib.conversion_repo_view import ViewError, open_view  # noqa: E402
from lib.conversion_weight import weight_inventory  # noqa: E402
from tools.suite_host_resources import heavy_test_slot  # noqa: E402


def _emit(data, as_json: bool, lines: list[str]) -> None:
    print(json.dumps(data, indent=2, sort_keys=True) if as_json else "\n".join(lines))


def _inventory(a, d, view) -> int:
    path = Path(a.data)
    try:
        inv = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print(f"conversion_tools: cannot read {path}: {exc}", file=sys.stderr)
        return 2
    if a.refresh:
        new = conversion_inventory.refresh(inv, d, view)
        before = {(e.get("file"), e.get("path")): e.get("hash") for e in inv.get("sections", [])}
        for e in new["sections"]:   # say what the re-pin blessed: the operator reviews exactly these
            old = before.get((e["file"], e["path"]), "-")
            if old != e["hash"]:
                print(f"refresh: {'added' if old == '-' else 're-pinned'} {e['file']} :: {e['path']}", file=sys.stderr)
        path.write_text(json.dumps(new, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        inv = new
    errs = conversion_inventory.check(inv, d, view)
    _emit({"problems": errs}, a.json, errs or ["inventory consistent"])
    return 1 if errs else 0


def _coverage(a, d, view) -> int:
    rep = conversion_coverage.coverage(d, view)
    lines = [f"AC {k}: {len(v)} test file(s)" for k, v in rep["acs"].items()] + [f"uncovered AC: {k}" for k in rep["uncovered_acs"]] \
        + [f"uncovered scenario: {k}" for k in rep["uncovered_scenarios"]] + [f"scope FR with no AC in the spec: {k}" for k in rep["no_acs_found"]]
    _emit(rep, a.json, lines)
    return 1 if rep["uncovered_acs"] or rep["uncovered_scenarios"] or rep["no_acs_found"] else 0


def _pins(a, d, view) -> int:
    if a.what == "seed":
        files = conversion_pins.seed(d, view)
        _emit({"seed": files}, a.json, files)
        return 0
    only = None
    if a.only_from:
        only = sorted(json.loads(Path(a.only_from).read_text(encoding="utf-8"))["pinned_files"])
    # a heavy local test run takes a slot of the host pool before any timeout starts (the rule F0 follows)
    with heavy_test_slot(Path(a.repo_root).resolve(), purpose="conversion-pins", run_id=f"conversion-pins-{d['plugin']}"):
        commit = a.commit or (d.get("base_commit") if a.use_pin else "HEAD")   # a live definition breaks HEAD, a pinned one its commit
        rep = conversion_pins.break_and_run(d, a.repo_root, commit, only, baseline=a.baseline,
                                        pytest_cmd=[p.strip(chr(34)) for p in shlex.split(a.pytest_cmd, posix=os.name != "nt")] if a.pytest_cmd else None)
    named = [f"already failing before the break (not a pin): {f}: {', '.join(t)}" for f, t in rep.get("baseline_failed", {}).items()]
    _emit(rep, a.json, [f"{f}: {len(t)}" for f, t in rep["pinned_files"].items()] + named + [f"{rep['tests']} failing tests in {rep['files']} files"])
    short = (a.expect_files is not None and rep["files"] != a.expect_files) or (a.expect_tests is not None and rep["tests"] != a.expect_tests)
    return 1 if short else 0


def _weight(a, d, view) -> int:
    rep = weight_inventory(d, view, set(a.required_check))
    lines = [f"{'WEIGHT' if e['weight_without_promise'] else 'ok    '} {'shared ' if e['shared'] else '       '}{e['id']}  {', '.join(e['anchors'])}"
             for e in rep["entries"]]
    _emit(rep, a.json, lines + [json.dumps(rep["counts"])])
    return 0


def _binding(a, d, view) -> int:
    started = time.monotonic()
    orphans = json.loads(Path(a.orphans).read_text(encoding="utf-8-sig")).get("orphans", []) if a.orphans else []
    data = conversion_binding.analyse(d, view, orphans=orphans)
    print(f"conversion_tools: binding analysed {data['counts']['tests']} tests in {time.monotonic() - started:.1f}s", file=sys.stderr)
    c, stops = data["counts"], conversion_binding.blocking(data)
    lines = [f"{data['files']['test_files']} test files, {c['tests']} tests: " + ", ".join(f"{n} {k}" for k, n in c["classes"].items()),
             f"bound: {c['bound_conditional']} conditional, {c['covered_but_skipped']} covered but skipped; shielded only by dynamic reach: {c['shielded_by_dynamic_reach']}",
             *[f"BLOCKS: {s}" for s in stops]]
    _emit(data, a.json, lines)
    return 1 if (a.check and stops) else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=["inventory", "coverage", "pins", "weight", "binding"])
    ap.add_argument("--check", action="store_true", help="binding: exit 1 while a requirement has no capability or a criterion has no test that runs")
    ap.add_argument("--orphans", help="binding: orphans.json (the operator's orphan list), when one exists")
    ap.add_argument("what", nargs="?", choices=["seed", "break"], help="for 'pins'")
    ap.add_argument("--definition", required=True)
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--use-pin", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--data")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--commit")
    ap.add_argument("--only-from")
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--pytest-cmd", help="how to start pytest in the worktree (default: uv run --extra dev python -m pytest)")
    ap.add_argument("--expect-files", type=int)
    ap.add_argument("--expect-tests", type=int)
    ap.add_argument("--required-check", action="append", default=[])
    a = ap.parse_args(argv)
    if (a.command == "pins") != (a.what is not None) or (a.command == "inventory" and not a.data):
        ap.error("'pins' needs seed|break; 'inventory' needs --data")
    try:
        d = load_definition(a.definition, a.repo_root, use_pin=a.use_pin)
        view = open_view(a.repo_root, d.get("base_commit") if a.use_pin else None)
        return {"inventory": _inventory, "coverage": _coverage, "pins": _pins, "weight": _weight, "binding": _binding}[a.command](a, d, view)
    except (DefinitionError, ViewError, ValueError, OSError, RuntimeError, KeyError, TypeError, AttributeError) as exc:
        print(f"conversion_tools: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
