"""The trace freeze of shipwright-grade (programme P9).

Before the operator's stop 2 there is no lock: the tree is unfrozen and the checks here only prove
that the freeze would bite. The lock files are written by ``shared/testkit/golden_lock.py``, which
reads ``REQUIRED`` from this file. Deleting the lock reads as "unfrozen"; only review stops that.
The live ``SKILL.md`` is not listed: the pinned copy is what the replay cites.
"""

from __future__ import annotations

import json
from pathlib import Path

import golden_lock as gl
import golden_trace as gt
import pytest

from . import GOLDEN_DIR, REPO_ROOT

pytestmark = pytest.mark.covers("FR-01.18")

TRACE_SUFFIX = ".trace.json"
HARNESS = "shared/testkit/golden_trace.py"
REQUIRED = (
    HARNESS, "shared/testkit/golden_lock.py", "shared/testkit/promise_hash.py", "shared/testkit/promise_lock.py",
    "conftest.py", "plugins/shipwright-grade/pyproject.toml", "plugins/shipwright-grade/tests/conftest.py",
    "plugins/shipwright-grade/conversion_definition.json",
    ".shipwright/planning/campaigns/dfp-grade-t0/inventory.json",
    "plugins/shipwright-grade/tests/golden/__init__.py",
    "plugins/shipwright-grade/tests/golden/conftest.py",
    "plugins/shipwright-grade/tests/golden/launcher.py",
    "plugins/shipwright-grade/tests/golden/world.py",
    "plugins/shipwright-grade/tests/golden/driver_replay.py",
    "plugins/shipwright-grade/tests/golden/scenarios.py",
    "plugins/shipwright-grade/tests/golden/oracle.py",
    "plugins/shipwright-grade/tests/golden/coverage_check.py",
    "plugins/shipwright-grade/tests/golden/coverage_map.json",
    "plugins/shipwright-grade/tests/golden/record_traces.py",
    "plugins/shipwright-grade/tests/golden/test_scenarios.py",
    "plugins/shipwright-grade/tests/golden/test_coverage_map.py",
    "plugins/shipwright-grade/tests/golden/test_trace_freeze.py",
    "plugins/shipwright-grade/tests/golden/pinned_prose/SKILL.md.pin",
    # unit Tp: the promise tests, their set-up, the promise list and the lock over the tests
    "plugins/shipwright-grade/tests/golden/promise_support.py",
    "plugins/shipwright-grade/tests/golden/test_promise_report.py",
    "plugins/shipwright-grade/tests/golden/test_promise_scoring.py",
    "plugins/shipwright-grade/tests/golden/test_promise_consent.py",
    "plugins/shipwright-grade/tests/golden/test_promises_meta.py",
    "plugins/shipwright-grade/tests/golden/promise_list.json",
    "plugins/shipwright-grade/tests/golden/promise.lock.json",
)


def tree_problems(repo_root: Path, golden_dir: Path) -> list[str]:
    """Everything wrong with the freeze of ``golden_dir``; ``[]`` for an unfrozen or untouched tree."""
    lock_path, deltas_path = golden_dir / gl.GOLDEN_LOCK, golden_dir / "approved_deltas.json"
    if not lock_path.is_file():
        return []
    lock = json.loads(lock_path.read_text(encoding="utf-8")).get("files", {})
    deltas = json.loads(deltas_path.read_text(encoding="utf-8")) if deltas_path.is_file() else []
    problems = gt.freeze_problems(repo_root, lock, deltas)
    problems += [f"{rel}: the harness itself is not frozen" for rel in REQUIRED if rel not in lock]
    problems += [f"{p.name}: a trace that is not in the lock" for p in sorted(golden_dir.rglob(f"*{TRACE_SUFFIX}"))
                 if p.relative_to(repo_root).as_posix() not in lock]
    return problems


def test_the_real_tree_respects_the_freeze():
    assert tree_problems(REPO_ROOT, GOLDEN_DIR) == []


def test_the_lock_writer_reads_this_list_and_every_file_exists():
    assert gl.required_files(Path(__file__)) == list(REQUIRED)
    assert HARNESS == gl.HARNESS and Path(__file__).name == gl.FREEZE_TEST
    assert [rel for rel in REQUIRED if not (REPO_ROOT / rel).is_file()] == []


def test_every_python_and_data_file_of_the_harness_is_listed():
    present = {p.relative_to(REPO_ROOT).as_posix() for p in GOLDEN_DIR.rglob("*")
               if p.is_file() and "__pycache__" not in p.parts
               and not p.name.endswith((TRACE_SUFFIX, ".lock.json")) and p.name != "approved_deltas.json"}
    assert sorted(present - set(REQUIRED)) == []


def _frozen_tree(tmp_path: Path) -> tuple[Path, Path]:
    golden = tmp_path / "plugins" / "p" / "golden"
    golden.mkdir(parents=True)
    rels = [*REQUIRED, f"plugins/p/golden/s1{TRACE_SUFFIX}"]
    for rel in rels:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("x = 1\n", encoding="utf-8")
    lock = {"version": 1, "files": {r: gt.file_sha256(tmp_path / r) for r in rels}}
    (golden / gl.GOLDEN_LOCK).write_text(json.dumps(lock), encoding="utf-8")
    return tmp_path, golden


def test_a_frozen_tree_fails_on_a_changed_or_an_added_trace(tmp_path):
    root, golden = _frozen_tree(tmp_path)
    assert tree_problems(root, golden) == []
    (golden / f"s1{TRACE_SUFFIX}").write_text("changed\n", encoding="utf-8")
    (golden / f"s2{TRACE_SUFFIX}").write_text("new\n", encoding="utf-8")
    problems = tree_problems(root, golden)
    assert any("s1.trace.json: changed" in p for p in problems) and any("s2.trace.json" in p for p in problems)
