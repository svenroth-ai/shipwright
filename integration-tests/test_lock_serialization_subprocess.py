"""Cross-process lock serialization regression for iterate-entry append.

Promotes the security-audit subprocess probe into first-class CI.

The scenario that triggered this test in the v0.3.2 verification:
- A v0.2.x-shape project carries a ``iterate_history`` array with N rows
  (no ``_iterate_migration_state`` yet).
- Several appenders race into ``append_iterate_entry.py`` simultaneously -
  each one would notice the missing state and try to run the migration.

The racers re-run ONE iterate's append. ``append_iterate_entry.py`` installs
the project's ``shipwright_test_results.json`` as that run's immutable
evidence and refuses a results file naming another run; a tree holds one
current results file, so different runs never append to one tree at once
(parallel iterates each finalize in their own worktree). A re-run of the same
finalization is what can race on one tree (trg-3a4aaf03).

Invariants this test asserts:
1. Migration runs EXACTLY once (``_iterate_migration_state == "complete"``
   with ``_iterate_migration_quarantined_count == 0`` for clean data).
2. All legacy rows land in ``.shipwright/agent_docs/iterates/``.
3. The run lands as ONE entry file, and its evidence is installed by exactly
   one racer (atomic create-no-replace) with the results file's exact bytes.
4. ``shipwright_run_config.json`` is valid JSON at the end (no torn
   writes from interleaved atomic-rename operations).

Marked ``slow`` - excluded from the default ``uv run pytest`` run to
avoid the ~10-15s Windows cold-start budget on every commit. Run
explicitly via ``uv run pytest -m slow integration-tests/``.
"""
from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
APPEND_ITERATE = ROOT / "shared" / "scripts" / "tools" / "append_iterate_entry.py"
RUN_ID = "iterate-2026-04-24-race"
EVIDENCE = f"{RUN_ID}.test-results.json"


def _legacy_row(run_id: str, date: str) -> dict:
    return {
        "run_id": run_id,
        "date": date,
        "type": "bug",
        "complexity": "small",
        "branch": "main",
        "tests_passed": True,
    }


def _seed_legacy_project(project_root: Path, legacy_count: int) -> None:
    config = {
        "status": "complete",
        "iterate_history": [
            _legacy_row(
                f"iterate-2026-01-{(i % 28) + 1:02d}-legacy-{i:02d}",
                f"2026-01-{(i % 28) + 1:02d}T10:00:00Z",
            )
            for i in range(legacy_count)
        ],
    }
    (project_root / "shipwright_run_config.json").write_text(
        json.dumps(config, indent=2) + "\n", encoding="utf-8"
    )


def _seed_results(project_root: Path) -> bytes:
    """The current-run results file the append tool installs as evidence."""
    raw = json.dumps({"iterate_latest": {"run_id": RUN_ID}}, indent=2).encode() + b"\n"
    (project_root / "shipwright_test_results.json").write_bytes(raw)
    return raw


def _append_cmd(project_root: Path) -> list[str]:
    return [
        sys.executable,
        str(APPEND_ITERATE),
        "--project-root",
        str(project_root),
        "--run-id",
        RUN_ID,
        "--entry-json",
        json.dumps(
            {
                "type": "bug",
                "complexity": "small",
                "branch": "iterate/race",
                "tests_passed": True,
            }
        ),
    ]


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        cmd, cwd=str(ROOT), capture_output=True, text=True, timeout=60
    )


def _race(project_root: Path, racers: int) -> list[subprocess.CompletedProcess]:
    with ThreadPoolExecutor(max_workers=racers) as pool:
        results = list(pool.map(_run, [_append_cmd(project_root)] * racers))
    for i, r in enumerate(results):
        assert r.returncode == 0, (
            f"append #{i} failed: stdout={r.stdout!r} stderr={r.stderr!r}"
        )
    return results


def _assert_evidence_once(project_root: Path, results, raw: bytes) -> None:
    entries_dir = project_root / ".shipwright" / "agent_docs" / "iterates"
    assert (entries_dir / EVIDENCE).read_bytes() == raw
    created = [json.loads(r.stdout)["test_results_created"] for r in results]
    assert created.count(True) == 1, f"evidence must be created by exactly one racer: {created}"


def _entry_files(project_root: Path) -> list[Path]:
    entries_dir = project_root / ".shipwright" / "agent_docs" / "iterates"
    return sorted(p for p in entries_dir.iterdir()
                  if p.name.endswith(".json") and not p.name.endswith(".test-results.json"))


@pytest.mark.slow
@pytest.mark.covers("FR-01.11")
def test_four_parallel_appends_against_legacy_array(tmp_path: Path) -> None:
    """4 concurrent appenders → migration runs once, legacy rows + the run land cleanly."""
    project_root = tmp_path / "project"
    project_root.mkdir()
    _seed_legacy_project(project_root, legacy_count=4)
    raw = _seed_results(project_root)

    results = _race(project_root, racers=4)

    # Config is still valid JSON.
    config_path = project_root / "shipwright_run_config.json"
    config = json.loads(config_path.read_text("utf-8"))

    # Migration ran to completion exactly once with zero quarantine.
    assert config.get("_iterate_migration_state") == "complete"
    assert config.get("_iterate_migration_quarantined_count") == 0
    # Legacy array cleared (backward-compat shim, empty list).
    assert config.get("iterate_history") == []

    # Entry dir holds 4 legacy + 1 new = 5 distinct entry files.
    names = [p.name for p in _entry_files(project_root)]
    assert f"{RUN_ID}.json" in names, f"missing new entry file; got {names}"
    legacy_files = [f for f in names if f.startswith("iterate-2026-01-")]
    assert len(legacy_files) == 4, (
        f"expected 4 legacy entry files, got {len(legacy_files)}: {legacy_files}"
    )
    assert len(names) == 5, f"unexpected entry files: {names}"

    # Each entry file is valid JSON with the expected run_id.
    for p in _entry_files(project_root):
        payload = json.loads(p.read_text("utf-8"))
        assert payload["run_id"] == p.stem, (
            f"run_id/filename mismatch: {payload['run_id']!r} vs {p.stem!r}"
        )
    _assert_evidence_once(project_root, results, raw)


#: Holds the run_config lock until a line arrives on stdin (argv[1] = project root).
_HOLDER = (
    "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[2])\n"
    "from lib import shipwright_paths as sp\n"
    "from lib.file_lock import file_lock\n"
    "with file_lock(sp.lock_for('run_config', Path(sys.argv[1])), timeout_seconds=10):\n"
    "    print('held', flush=True)\n"
    "    sys.stdin.readline()\n"
)


@pytest.mark.slow
@pytest.mark.covers("FR-01.11")
def test_an_appender_waits_for_the_run_config_lock(tmp_path: Path) -> None:
    """Deterministic, unlike the races above (whose same-run writers could leave identical state
    even unserialized): while another process holds the lock, an appender writes nothing and
    times out; once released, the same append lands."""
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / "shipwright_run_config.json").write_text(
        json.dumps({"status": "complete", "iterate_history": []}) + "\n", encoding="utf-8")
    _seed_results(project_root)
    entry = project_root / ".shipwright" / "agent_docs" / "iterates" / f"{RUN_ID}.json"
    holder = subprocess.Popen(
        [sys.executable, "-c", _HOLDER, str(project_root), str(ROOT / "shared" / "scripts")],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "held"
        blocked = _run([*_append_cmd(project_root), "--lock-timeout", "1"])
        assert blocked.returncode == 1 and "could not acquire" in blocked.stderr, blocked.stderr
        assert not entry.exists(), "an appender wrote while another process held the lock"
        assert not (entry.parent / EVIDENCE).exists(), "evidence was installed outside the lock"
    finally:
        try:
            holder.communicate("\n", timeout=30)
        except subprocess.TimeoutExpired:
            holder.kill()
            holder.communicate()
            raise
    assert holder.returncode == 0
    done = _run(_append_cmd(project_root))
    assert done.returncode == 0, done.stderr
    assert entry.is_file()


@pytest.mark.slow
@pytest.mark.covers("FR-01.11")
def test_parallel_appends_on_clean_project(tmp_path: Path) -> None:
    """No legacy array → still serializes; no migration side-effects."""
    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / "shipwright_run_config.json").write_text(
        json.dumps({"status": "complete", "iterate_history": []}, indent=2) + "\n",
        encoding="utf-8",
    )
    raw = _seed_results(project_root)

    results = _race(project_root, racers=3)

    config = json.loads(
        (project_root / "shipwright_run_config.json").read_text("utf-8")
    )
    # Migration still flips to complete (covers the empty-array path).
    assert config.get("_iterate_migration_state") == "complete"
    assert config.get("_iterate_migration_quarantined_count") == 0

    assert [p.name for p in _entry_files(project_root)] == [f"{RUN_ID}.json"]
    _assert_evidence_once(project_root, results, raw)
