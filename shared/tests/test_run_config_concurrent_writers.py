"""Concurrency regression for writers of ``shipwright_run_config.json``.

Pitfall #3 in docs/guide.md §8.5 names ``shipwright_run_config.json`` as
not multi-writer safe. v0.3.0 introduced the file-per-iterate refactor
to eliminate the iterate_history merge conflict, but the config file
itself is still written by at least two concurrent code paths:

- ``append_iterate_entry.py``  (F5c — file-per-iterate migration state)
- ``append_phase_history.py``  (phase-complete history append)

Both acquire the same lock (``shipwright_run_config.json.lock`` via
``shared/scripts/lib/file_lock.py``). This module exercises that
invariant: spawn both as real subprocesses against one temp project and
assert no lost update, no malformed JSON, no duplicate entries.

Bootstrap writers (``plugins/shipwright-project/scripts/write_run_config.py``
and ``plugins/shipwright-adopt/scripts/lib/config_writer.py``) do NOT
use the lock. That is semantically safe: both run once at project
creation / onboarding, never in parallel with iterate/phase appends.
This test does not cover them; the audit trail for this decision lives
in the v0.3.2 iterate plan.

Why the racing iterate writers share ONE run id: ``append_iterate_entry.py``
installs the project's ``shipwright_test_results.json`` as the run's immutable
evidence and refuses a results file naming another run. A project tree holds
one current results file, so two *different* runs can never append to one
tree at once - parallel iterates each append in their own worktree. What can
race on one tree is a re-run of the same finalization (F5c is re-runnable) and
the phase-history writer, and that is what these tests contend (trg-3a4aaf03).
"""
from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
APPEND_ITERATE = ROOT / "shared" / "scripts" / "tools" / "append_iterate_entry.py"
APPEND_PHASE = ROOT / "shared" / "scripts" / "tools" / "append_phase_history.py"


def _seed_results(project_root: Path, run_id: str) -> bytes:
    """The current-run results file the append tool installs as evidence."""
    raw = (json.dumps({"iterate_latest": {"run_id": run_id}}, indent=2) + "\n").encode()
    (project_root / "shipwright_test_results.json").write_bytes(raw)
    return raw


def _seed_project(project_root: Path) -> None:
    (project_root / "shipwright_run_config.json").write_text(
        json.dumps(
            {
                "status": "complete",
                "phase_history": {},
                "iterate_history": [],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def _uv_subprocess(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=45,
    )


@pytest.mark.slow
@pytest.mark.covers("FR-01.11")
def test_iterate_and_phase_appends_are_serialized(tmp_path: Path) -> None:
    """Two concurrent writers produce a consistent config + one entry each."""
    project_root = tmp_path / "project"
    project_root.mkdir()
    _seed_project(project_root)
    raw = _seed_results(project_root, "iterate-2026-04-24-concurrent-writer")

    iterate_cmd = [
        sys.executable,
        str(APPEND_ITERATE),
        "--project-root",
        str(project_root),
        "--run-id",
        "iterate-2026-04-24-concurrent-writer",
        "--entry-json",
        json.dumps(
            {
                "type": "bug",
                "complexity": "small",
                "branch": "iterate/concurrent-writer",
                "tests_passed": True,
            }
        ),
    ]
    phase_cmd = [
        sys.executable,
        str(APPEND_PHASE),
        "--project-root",
        str(project_root),
        "--phase",
        "iterate",
        "--run-id",
        "phase-2026-04-24-concurrent-writer",
        "--entry-json",
        json.dumps({"status": "completed"}),
    ]

    with ThreadPoolExecutor(max_workers=2) as pool:
        fut_iterate = pool.submit(_uv_subprocess, iterate_cmd)
        fut_phase = pool.submit(_uv_subprocess, phase_cmd)
        iterate_result = fut_iterate.result()
        phase_result = fut_phase.result()

    assert iterate_result.returncode == 0, (
        f"iterate append failed:\nSTDOUT:{iterate_result.stdout}\n"
        f"STDERR:{iterate_result.stderr}"
    )
    assert phase_result.returncode == 0, (
        f"phase append failed:\nSTDOUT:{phase_result.stdout}\n"
        f"STDERR:{phase_result.stderr}"
    )

    # Config must be valid JSON (no torn write).
    config_text = (project_root / "shipwright_run_config.json").read_text("utf-8")
    config = json.loads(config_text)
    assert isinstance(config, dict)

    # Phase history gained exactly one iterate-bucket entry.
    phase_bucket = config.get("phase_history", {}).get("iterate", [])
    assert len(phase_bucket) == 1, (
        f"expected 1 phase entry, got {len(phase_bucket)}: {phase_bucket}"
    )
    assert phase_bucket[0].get("status") == "completed"
    assert phase_bucket[0].get("run_id") == "phase-2026-04-24-concurrent-writer"

    # Iterate entry landed as a file, not in the legacy array.
    entry_path = (
        project_root
        / ".shipwright"
        / "agent_docs"
        / "iterates"
        / "iterate-2026-04-24-concurrent-writer.json"
    )
    assert entry_path.exists(), "iterate entry file missing"
    entry = json.loads(entry_path.read_text("utf-8"))
    assert entry["run_id"] == "iterate-2026-04-24-concurrent-writer"
    # Its evidence: the seeded results file's exact bytes, installed by this one writer.
    evidence = entry_path.with_name("iterate-2026-04-24-concurrent-writer.test-results.json")
    assert evidence.read_bytes() == raw
    assert json.loads(iterate_result.stdout)["test_results_created"] is True

    # Migration flipped the iterate-side state.
    assert config.get("_iterate_migration_state") == "complete"


RERUN_ID = "iterate-2026-04-24-rerun"


def _iterate_cmd(project_root: Path, run_id: str) -> list[str]:
    return [
        sys.executable, str(APPEND_ITERATE),
        "--project-root", str(project_root),
        "--run-id", run_id,
        "--entry-json", json.dumps({"type": "bug", "complexity": "small",
                                    "branch": "iterate/rerun", "tests_passed": True}),
    ]


def _phase_cmd(project_root: Path, run_id: str) -> list[str]:
    return [
        sys.executable, str(APPEND_PHASE),
        "--project-root", str(project_root),
        "--phase", "iterate",
        "--run-id", run_id,
        "--entry-json", json.dumps({"status": "completed"}),
    ]


@pytest.mark.slow
@pytest.mark.covers("FR-01.11")
def test_many_iterate_writers_dont_corrupt_config(tmp_path: Path) -> None:
    """Three re-runs of one iterate's append racing three phase appends: no torn
    JSON, no lost phase entry, one iterate entry, its evidence installed exactly once."""
    project_root = tmp_path / "project"
    project_root.mkdir()
    _seed_project(project_root)
    raw = _seed_results(project_root, RERUN_ID)

    phase_ids = ["phase-2026-04-24-alpha", "phase-2026-04-24-bravo", "phase-2026-04-24-charlie"]
    cmds = [_iterate_cmd(project_root, RERUN_ID) for _ in range(3)]
    cmds += [_phase_cmd(project_root, rid) for rid in phase_ids]
    with ThreadPoolExecutor(max_workers=len(cmds)) as pool:
        results = list(pool.map(_uv_subprocess, cmds))

    for r, cmd in zip(results, cmds):
        assert r.returncode == 0, f"{cmd[1]} failed:\nSTDOUT:{r.stdout}\nSTDERR:{r.stderr}"

    config = json.loads((project_root / "shipwright_run_config.json").read_text("utf-8"))
    assert config.get("_iterate_migration_state") == "complete"
    assert config.get("iterate_history") == []  # legacy array stays empty (backward-compat shim)
    bucket = config.get("phase_history", {}).get("iterate", [])
    assert sorted(e.get("run_id") for e in bucket) == phase_ids, f"lost or doubled phase entry: {bucket}"

    entry_dir = project_root / ".shipwright" / "agent_docs" / "iterates"
    assert sorted(p.name for p in entry_dir.iterdir()) == [
        f"{RERUN_ID}.json", f"{RERUN_ID}.test-results.json"]
    assert (entry_dir / f"{RERUN_ID}.test-results.json").read_bytes() == raw
    created = [json.loads(r.stdout)["test_results_created"] for r in results[:3]]
    assert created.count(True) == 1, f"evidence must be created by exactly one writer: {created}"
