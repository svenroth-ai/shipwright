#!/usr/bin/env python3
"""Build the F5 record ``iterate_latest`` from report files, never from typed numbers.

F5 used to be a hand-written JSON the agent composed (counts, ledger, surface block).
An auto-mode classifier reads such a file as fabricated test results and blocks the
run. This tool derives every number from evidence that exists on disk:

* ``unit`` / ``e2e``: the reports staged by ``evidence_drop.py stage`` or
  ``stage_f0_evidence.py`` (``junit-NN.xml``, ``vitest.json``, ``playwright.json``
  under ``.shipwright/compliance/evidence/``). The provenance sidecar must name this
  run; a missing or foreign one fails closed.
* ``integration`` / ``pgtap`` / ``design_fidelity`` / ``smoke``: ``not_run`` here (staged evidence carries no layer name).
* ``surface_verification``: the block ``surface_verification.py`` wrote to
  ``.shipwright/runs/<run_id>/surface_verification.json`` (required at medium+).
* ``test_completeness``: the agent's judgement rows (``--ledger FILE``: behaviors with
  a disposition and evidence) are the only typed input. ``counts`` are computed, the
  rows are validated with the F11 rules (``_ledger_completeness``), and every test
  a ``tested`` row cites by ``::name`` must be a PASSED case in the staged junit.
  At trivial with no ``--ledger`` the one default row is recorded.

Writes ``iterate_latest`` into the test-results record, keeps every other top-level key
(``coverage.total`` is written by ``record_coverage_total.py``), then stamps
``source_state`` exactly as ``stamp_test_results.py`` does. A red layer, a missing
report or a rejected ledger exits 1 and writes nothing.

Exit codes: 0 written, 1 fail closed (nothing written), 2 usage.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SCRIPTS = Path(__file__).resolve().parents[1]
for _p in (str(_SCRIPTS.parent), str(_SCRIPTS), str(_SCRIPTS / "lib")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lib.atomic_write import durable_atomic_write  # noqa: E402
from lib.reason_codes import TRIVIAL_AUTO  # noqa: E402
from lib.shipwright_layout import LayoutError  # noqa: E402
from evidence_drop import evidence_dir, evidence_is_fresh, read_provenance  # noqa: E402
from tools import stamp_test_results  # noqa: E402
from tools.verifiers._ledger_completeness import _complete, _not_applicable  # noqa: E402
import shipwright_paths as _sp  # noqa: E402

_CITED = re.compile(r"::(test\w*)")
_PARAM = re.compile(r"\[.*\]$")


class BuildError(Exception):
    """A fail-closed condition; the message names what is missing or wrong."""


def _counts(passed: int, skipped: int, failed: int) -> dict[str, int]:
    return {"passed": passed, "skipped": skipped, "total": passed + skipped + failed}


def read_junit(path: Path) -> tuple[dict[str, int], set[str]]:
    """``(counts, names of PASSED cases)`` of one JUnit file; unreadable -> BuildError."""
    try:
        root = ET.fromstring(path.read_bytes())
    except (OSError, ET.ParseError) as exc:
        raise BuildError(f"{path}: unreadable JUnit report ({exc})") from exc
    passed = skipped = failed = 0
    names: set[str] = set()
    for tc in root.iter("testcase"):
        if tc.find("skipped") is not None:
            skipped += 1
        elif tc.find("failure") is not None or tc.find("error") is not None:
            failed += 1
        else:
            passed += 1
            names.add(_PARAM.sub("", tc.get("name") or ""))
    return {"passed": passed, "skipped": skipped, "failed": failed}, names


def _int(value: Any, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise BuildError(f"{label}: {value!r} is not a non-negative integer")
    return value


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise BuildError(f"{path}: unreadable JSON report ({exc})") from exc
    if not isinstance(data, dict):
        raise BuildError(f"{path}: not a JSON object")
    return data


def _layer(label: str, c: dict[str, int], *, partial_ok: bool = False) -> dict[str, Any]:
    if c["failed"]:
        raise BuildError(f"{label}: {c['failed']} failing test(s) in the report - a red run is not recorded")
    total = c["passed"] + c["skipped"]
    if total == 0 or c["passed"] == 0:
        raise BuildError(f"{label}: the report holds no passing test")
    status = "partial" if partial_ok and c["skipped"] else "passed"
    return {"status": status, **_counts(c["passed"], c["skipped"], 0)}


def collect_layers(root: Path, run_id: str) -> tuple[dict[str, Any], set[str]]:
    if not evidence_is_fresh(root, run_id):
        raise BuildError(
            f"no staged evidence for {run_id}: stage the F0 reports first (evidence_drop.py stage "
            "or stage_f0_evidence.py); a missing or foreign provenance sidecar never counts")
    d = evidence_dir(root)
    layers: dict[str, Any] = {}
    names: set[str] = set()
    unit = {"passed": 0, "skipped": 0, "failed": 0}
    listed = {e.get("name") for e in (read_provenance(root) or {}).get("reports", {}).get("junit", [])}
    on_disk = {p.name for p in d.glob("junit-*.xml")}
    if listed != on_disk:
        raise BuildError(f"junit reports on disk {sorted(on_disk)} differ from the provenance list {sorted(listed)}")
    for report in sorted(d.glob("junit-*.xml")):
        c, found = read_junit(report)
        names |= found
        for k in unit:
            unit[k] += c[k]
    vitest = d / "vitest.json"
    if vitest.is_file():
        v = _load_json(vitest)
        unit["passed"] += _int(v.get("numPassedTests", 0), "vitest numPassedTests")
        unit["failed"] += _int(v.get("numFailedTests", 0), "vitest numFailedTests")
        unit["skipped"] += (_int(v.get("numPendingTests", 0), "vitest numPendingTests")
                            + _int(v.get("numTodoTests", 0), "vitest numTodoTests"))
    if sum(unit.values()):
        layers["unit"] = _layer("unit", unit)
    pw = d / "playwright.json"
    if pw.is_file():
        s = _load_json(pw).get("stats")
        if not isinstance(s, dict):
            raise BuildError(f"{pw}: no stats block")
        layers["e2e"] = _layer("e2e", {
            "passed": _int(s.get("expected", 0), "playwright expected") + _int(s.get("flaky", 0), "playwright flaky"),
            "skipped": _int(s.get("skipped", 0), "playwright skipped"),
            "failed": _int(s.get("unexpected", 0), "playwright unexpected")}, partial_ok=True)
    if "unit" not in layers:
        raise BuildError("the staged evidence holds no unit report (junit-NN.xml or vitest.json)")
    return layers, names


def build_ledger(spec_path: Path | None, complexity: str, passed_names: set[str]) -> dict[str, Any]:
    if spec_path is None:
        if complexity != "trivial":
            raise BuildError(f"--ledger is required at {complexity}: only a trivial run takes the default row")
        return {"status": "n/a", "reason_code": TRIVIAL_AUTO}
    spec = _load_json(spec_path)
    if spec.get("status") == "n/a":
        block: dict[str, Any] = {k: v for k, v in spec.items() if k in ("status", "justification", "reason_code")}
        res = _not_applicable(block, complexity)
    else:
        rows = spec.get("behaviors")
        if not isinstance(rows, list):
            raise BuildError("ledger: behaviors must be a list")
        def disp(r: Any) -> str:
            return str(r.get("disposition", "")).strip().lower() if isinstance(r, dict) else ""
        tested = sum(1 for r in rows if disp(r) == "tested")
        untestable = sum(1 for r in rows if disp(r) == "untestable")
        block = {"status": "complete", "behaviors": rows,
                 "counts": {"testable": tested, "tested": tested, "untestable": untestable, "untested_testable": 0}}
        if isinstance(spec.get("enumeration_basis"), dict):
            block["enumeration_basis"] = spec["enumeration_basis"]
        res = _complete(block)
        missing = sorted({n for r in rows if disp(r) == "tested"
                          for n in _CITED.findall(str(r.get("evidence", ""))) if n not in passed_names})
        if res.ok and missing:
            raise BuildError(f"ledger: cited test(s) not among the PASSED cases of the staged reports: {missing}")
    if not res.ok:
        raise BuildError(f"ledger: {res.detail}")
    return block


def read_surface(root: Path, run_id: str, complexity: str) -> dict[str, Any] | None:
    path = root / ".shipwright" / "runs" / run_id / "surface_verification.json"
    if not path.is_file():
        if complexity in ("medium", "large"):
            raise BuildError(f"{path}: missing - run F0.5 (surface_verification.py) first; required at {complexity}")
        return None
    block = _load_json(path)
    if block.get("surface") != "none" and (block.get("exit_code") != 0 or not block.get("tests_run")):
        raise BuildError(f"surface_verification: exit_code={block.get('exit_code')!r} tests_run={block.get('tests_run')!r} - F0.5 did not pass")
    return block


def build(root: Path, run_id: str, complexity: str, ledger: Path | None, degraded: list[str]) -> dict[str, Any]:
    layers, names = collect_layers(root, run_id)
    latest: dict[str, Any] = {"run_id": run_id, "date": datetime.now(timezone.utc).strftime("%Y-%m-%d")}
    latest["unit"] = layers["unit"]
    latest["integration"] = layers.get("integration", {"status": "not_run"})
    latest["pgtap"] = layers.get("pgtap", {"status": "not_run"})
    latest["e2e"] = layers.get("e2e", {"status": "not_run"})
    latest["design_fidelity"] = {"status": "not_run"}
    latest["smoke"] = {"status": "not_run"}
    latest["degraded"] = degraded
    latest["test_completeness"] = build_ledger(ledger, complexity, names)
    surface = read_surface(root, run_id, complexity)
    if surface is not None:
        latest["surface_verification"] = surface
    return latest


def write_record(root: Path, run_id: str, latest: dict[str, Any]) -> Path:
    """Write ``iterate_latest`` keeping every other key, stamp it, roll back if anything fails."""
    try:
        target = _sp.path_for_write("test_results", root)
    except LayoutError as exc:
        raise BuildError(f"the test-results record cannot be located: {exc}") from exc
    before = target.read_bytes() if target.is_file() else None
    record: dict[str, Any] = {}
    if before is not None:
        try:
            loaded = json.loads(before.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BuildError(f"{target}: existing record is unreadable ({exc}); not replacing it") from exc
        if not isinstance(loaded, dict):
            raise BuildError(f"{target}: existing record is not a JSON object; not replacing it")
        record = loaded
    record["iterate_latest"] = latest
    try:
        durable_atomic_write(target, json.dumps(record, indent=2) + "\n")
        rc = stamp_test_results.main(["--project-root", str(root), "--run-id", run_id])
        failure = None if rc == 0 else f"stamping exited {rc}"
    except Exception as exc:  # noqa: BLE001 - any failure must leave no unstamped record behind
        failure = f"writing or stamping raised {exc!r}"
    if failure:
        if before is None:
            target.unlink(missing_ok=True)
        else:
            durable_atomic_write(target, before)
        raise BuildError(f"{failure}; record rolled back")
    return target


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build iterate_latest from report files (F5).")
    ap.add_argument("--project-root", default=".")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--complexity", required=True, choices=("trivial", "small", "medium", "large"))
    ap.add_argument("--ledger", default=None, help="JSON file: the agent's behaviors rows (judgement only)")
    ap.add_argument("--degraded", action="append", default=[], help="a degraded condition (text)")
    args = ap.parse_args(argv)
    root = Path(args.project_root).resolve()
    try:
        latest = build(root, args.run_id, args.complexity, Path(args.ledger) if args.ledger else None,
                       args.degraded)
    except BuildError as exc:
        print(f"build_test_results: FAIL - {exc}", file=sys.stderr)
        return 1
    try:
        target = write_record(root, args.run_id, latest)
    except BuildError as exc:
        print(f"build_test_results: FAIL - {exc}", file=sys.stderr)
        return 1
    print(json.dumps({"written": str(target), "unit": latest["unit"], "e2e": latest["e2e"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
