"""A second iterate in the same session must not erase the first run's pointer.

``iterate_active/<session_id>.json`` stays last-writer-wins (every consumer reads
it by session id); ``write_run_pointer`` also keeps one copy per run under
``iterate_active/by_run/`` so a resolver that knows the run id still finds it.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lib.run_pointer_by_run import run_pointer_path
from lib.worktree_isolation import prune_stale_run_pointers, read_run_pointer, write_run_pointer


def _write(main: Path, run_id: str, worktree: Path) -> None:
    write_run_pointer(main, run_id=run_id, slug=run_id, branch=f"iterate/{run_id}",
                      worktree_path=worktree, session_id="sess-1")


@pytest.mark.covers("FR-01.29/AC28")
def test_two_runs_in_one_session_keep_one_pointer_each(tmp_path: Path):
    wt_a, wt_b = tmp_path / "wt-a", tmp_path / "wt-b"
    wt_a.mkdir(), wt_b.mkdir()
    _write(tmp_path, "iterate-2026-12-18-a", wt_a)
    _write(tmp_path, "iterate-2026-12-18-b", wt_b)

    assert read_run_pointer(tmp_path, "sess-1")["run_id"] == "iterate-2026-12-18-b"  # last writer wins, unchanged
    first = json.loads(run_pointer_path(tmp_path, "iterate-2026-12-18-a").read_text(encoding="utf-8"))
    assert first["worktree_path"] == str(wt_a)
    assert first["session_id"] == "sess-1"


@pytest.mark.covers("FR-01.29/AC28")
def test_per_run_copy_is_invisible_to_the_flat_pointer_scan(tmp_path: Path):
    wt = tmp_path / "wt"
    wt.mkdir()
    _write(tmp_path, "iterate-2026-12-18-a", wt)
    flat = sorted(p.name for p in (tmp_path / ".shipwright" / "iterate_active").glob("*.json"))
    assert flat == ["sess-1.json"]


@pytest.mark.covers("FR-01.29/AC28")
def test_prune_removes_the_per_run_copy_of_a_gone_worktree(tmp_path: Path):
    wt = tmp_path / "wt"
    wt.mkdir()
    _write(tmp_path, "iterate-2026-12-18-a", wt)
    wt.rmdir()
    assert prune_stale_run_pointers(tmp_path) == 2
    assert not run_pointer_path(tmp_path, "iterate-2026-12-18-a").exists()


@pytest.mark.covers("FR-01.29/AC28")
def test_per_run_copy_does_not_switch_off_the_no_iterate_fast_path(tmp_path: Path):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "mark_span_state", Path(__file__).resolve().parent.parent / "scripts" / "hooks" / "_mark_implementation_span_state.py")
    state = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(state)
    (tmp_path / ".git").mkdir()
    wt = tmp_path / "wt"
    wt.mkdir()
    assert state.no_active_iterate_fast_check(tmp_path) is True
    _write(tmp_path, "iterate-2026-12-18-a", wt)
    assert state.no_active_iterate_fast_check(tmp_path) is False  # a live session pointer exists
    (tmp_path / ".shipwright" / "iterate_active" / "sess-1.json").unlink()
    assert state.no_active_iterate_fast_check(tmp_path) is True  # only the per-run copy is left


@pytest.mark.covers("FR-01.29/AC28")
def test_retiring_a_run_also_removes_its_per_run_copy(tmp_path: Path):
    from lib.run_pointer_retirement import retire_run_pointer

    wt = tmp_path / "wt"
    wt.mkdir()
    _write(tmp_path, "iterate-2026-12-18-a", wt)
    assert retire_run_pointer(tmp_path, "iterate-2026-12-18-a") is True
    assert not run_pointer_path(tmp_path, "iterate-2026-12-18-a").exists()


@pytest.mark.covers("FR-01.29/AC28")
def test_a_non_object_pointer_file_does_not_stop_pruning(tmp_path: Path):
    wt = tmp_path / "wt"
    wt.mkdir()
    _write(tmp_path, "iterate-2026-12-18-a", wt)
    (tmp_path / ".shipwright" / "iterate_active" / "by_run" / "stray.json").write_text("[]", encoding="utf-8")
    wt.rmdir()
    assert prune_stale_run_pointers(tmp_path) == 2  # the stray file is skipped, both real pointers go
