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
    assert prune_stale_run_pointers(tmp_path) == 1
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
    assert prune_stale_run_pointers(tmp_path) == 1  # the stray file is skipped; the session pointer is counted, its copy goes too


@pytest.mark.covers("FR-01.29/AC28")
def test_a_failing_per_run_write_leaves_the_session_pointer_as_it_was(tmp_path: Path, monkeypatch):
    import lib.worktree_isolation as isolation

    wt = tmp_path / "wt"
    wt.mkdir()
    _write(tmp_path, "iterate-2026-12-18-a", wt)

    def _boom(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr(isolation, "write_by_run_pointer", _boom)
    with pytest.raises(OSError):
        _write(tmp_path, "iterate-2026-12-18-b", wt)
    assert read_run_pointer(tmp_path, "sess-1")["run_id"] == "iterate-2026-12-18-a"


@pytest.mark.covers("FR-01.29/AC28")
def test_the_hooks_own_copy_of_the_path_resolves_what_write_run_pointer_wrote(tmp_path: Path):
    """The hook may not import lib (ADR-044); this pins its mirrored path and field names to the writer."""
    import importlib.util
    import subprocess

    spec = importlib.util.spec_from_file_location(
        "review_unit_root_contract",
        Path(__file__).resolve().parent.parent.parent / "plugins" / "shipwright-build" / "scripts" / "hooks" / "review_unit_root.py")
    unit_root = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(unit_root)
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    main = tmp_path / "main"
    main.mkdir()
    subprocess.run([*git, "init", "-q"], cwd=main, check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "i"], cwd=main, check=True)
    wt = tmp_path / "wt"
    subprocess.run([*git, "worktree", "add", "-q", "-b", "wt", str(wt)], cwd=main, check=True)
    _write(main, "iterate-2026-12-18-a", wt)
    _write(main, "iterate-2026-12-18-b", wt)  # replaces the session pointer
    assert unit_root._session_worktree(main, "iterate-2026-12-18-a", "sess-1") == wt.resolve()


@pytest.mark.covers("FR-01.29/AC28")
def test_retiring_one_run_never_removes_a_copy_that_names_another_run(tmp_path: Path):
    from lib.run_pointer_by_run import retire_by_run_pointer

    wt = tmp_path / "wt"
    wt.mkdir()
    _write(tmp_path, "iterate-2026-12-18-a", wt)
    path = run_pointer_path(tmp_path, "iterate-2026-12-18-a")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["run_id"] = "iterate-2026-12-18-other"
    path.write_text(json.dumps(data), encoding="utf-8")
    retire_by_run_pointer(tmp_path, "iterate-2026-12-18-a")
    assert path.exists()


@pytest.mark.covers("FR-01.29/AC28")
@pytest.mark.parametrize("names_this_worktree", [True, False])
def test_confirmation_teardown_removes_the_per_run_copy_only_with_the_session_pointer(tmp_path: Path, names_this_worktree: bool):
    import subprocess

    from lib.intent_confirm_run import teardown

    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    main = tmp_path / "main"
    main.mkdir()
    subprocess.run([*git, "init", "-q"], cwd=main, check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "i"], cwd=main, check=True)
    wt, other = tmp_path / "wt", tmp_path / "other"
    other.mkdir()
    subprocess.run([*git, "worktree", "add", "-q", "-b", "wt", str(wt)], cwd=main, check=True)
    _write(main, "iterate-2026-12-18-a", wt if names_this_worktree else other)
    assert teardown(main, wt, "wt", "sess-1") == []
    assert run_pointer_path(main, "iterate-2026-12-18-a").exists() is (not names_this_worktree)
    assert (main / ".shipwright" / "iterate_active" / "sess-1.json").exists() is (not names_this_worktree)
