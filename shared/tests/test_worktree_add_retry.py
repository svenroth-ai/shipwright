"""``git worktree add`` retried once after a timeout, with only the half-made leftovers removed (learning 7 of dfp-grade)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib import worktree_add as wa  # noqa: E402
from lib.worktree_isolation import GitError  # noqa: E402


def _git(cwd, *a):
    subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "main"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    _git(r, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "--allow-empty", "-q", "-m", "init")
    return r


def _wire(monkeypatch, real, fail_first, leave, exc=None):
    """A run_git that kills the first ``worktree add`` as a timeout after ``leave()`` made the half-made state."""
    calls = {"add": 0}

    def fake(args, *, cwd, timeout=None, check=True):
        if args[:2] == ["worktree", "add"]:
            calls["add"] += 1
            if calls["add"] <= fail_first:
                leave(args)
                raise exc or GitError("git worktree timed out after 15s (process killed; a stale .git/index.lock may need clearing)")
        return real(args, cwd=cwd, check=check)
    monkeypatch.setattr(wa, "run_git", fake)
    return calls


@pytest.mark.covers("FR-01.11/AC153")
def test_one_timeout_leaves_an_empty_folder_and_a_branch_and_the_retry_succeeds(repo, monkeypatch):
    real = wa.run_git
    wt = repo / ".worktrees" / "s"

    def leave(args):
        wt.mkdir(parents=True)
        _git(repo, "branch", "iterate/s")
    calls = _wire(monkeypatch, real, 1, leave)
    wa.add_worktree(repo, wt, "iterate/s", "main")
    assert calls["add"] == 2 and (wt / ".git").exists()
    assert subprocess.run(["git", "-C", str(wt), "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip() == "iterate/s"


@pytest.mark.covers("FR-01.11/AC153")
def test_a_second_timeout_and_a_folder_with_real_content_and_another_failure_are_raised_unchanged(repo, monkeypatch):
    real = wa.run_git
    wt = repo / ".worktrees" / "s"
    calls = _wire(monkeypatch, real, 2, lambda args: wt.mkdir(parents=True, exist_ok=True))
    with pytest.raises(GitError, match="timed out"):
        wa.add_worktree(repo, wt, "iterate/s", "main")
    assert calls["add"] == 2                                                         # exactly one retry

    wt2 = repo / ".worktrees" / "keep"
    def leave(args):
        wt2.mkdir(parents=True)
        (wt2 / "work.txt").write_text("someone's file", encoding="utf-8")
    calls = _wire(monkeypatch, real, 1, leave)
    with pytest.raises(GitError):
        wa.add_worktree(repo, wt2, "iterate/keep", "main")
    assert calls["add"] == 1 and (wt2 / "work.txt").read_text(encoding="utf-8") == "someone's file"

    monkeypatch.setattr(wa, "run_git", lambda args, *, cwd, **k: (_ for _ in ()).throw(GitError("fatal: invalid reference: nope")))
    with pytest.raises(GitError, match="invalid reference"):
        wa.add_worktree(repo, repo / ".worktrees" / "x", "iterate/x", "nope")


@pytest.mark.covers("FR-01.11/AC153")
def test_a_folder_or_branch_that_existed_before_the_first_attempt_is_never_cleaned_up(repo, monkeypatch):
    real = wa.run_git
    wt = repo / ".worktrees" / "mine"
    _git(repo, "branch", "iterate/mine")                                            # another session's branch: not ours
    calls = _wire(monkeypatch, real, 1, lambda args: wt.mkdir(parents=True, exist_ok=True))
    with pytest.raises(GitError, match="timed out"):
        wa.add_worktree(repo, wt, "iterate/mine", "main")
    assert calls["add"] == 1
    assert "iterate/mine" in subprocess.run(["git", "-C", str(repo), "branch", "--list"], capture_output=True, text=True).stdout


@pytest.mark.covers("FR-01.11/AC153")
def test_a_half_made_worktree_that_git_left_locked_is_cleaned_with_its_branch_on_real_git(repo):
    wt = repo / ".worktrees" / "locked"
    wt.parent.mkdir(parents=True)
    _git(repo, "worktree", "add", str(wt), "-b", "iterate/locked", "main")
    _git(repo, "worktree", "lock", "--reason", "initializing", str(wt))              # what a killed ``worktree add`` leaves behind
    for child in list(wt.iterdir()):
        child.unlink() if child.is_file() else None
    assert wa._clean_leftovers(repo, wt, "iterate/locked", True)
    listing = subprocess.run(["git", "-C", str(repo), "worktree", "list"], capture_output=True, text=True).stdout
    assert "locked" not in listing and not wt.exists()
    assert "iterate/locked" not in subprocess.run(["git", "-C", str(repo), "branch", "--list"], capture_output=True, text=True).stdout


@pytest.mark.covers("FR-01.11/AC153")
def test_the_real_timeout_shape_of_run_git_is_retried(repo, monkeypatch):
    real = wa.run_git
    wt = repo / ".worktrees" / "t"
    calls = _wire(monkeypatch, real, 1, lambda args: (wt.mkdir(parents=True), _git(repo, "branch", "iterate/t")),
                  exc=subprocess.TimeoutExpired(["git", "worktree", "add"], 15))   # lib.git_base.run_git re-raises TimeoutExpired, not GitError
    wa.add_worktree(repo, wt, "iterate/t", "main")
    assert calls["add"] == 2 and (wt / ".git").exists()


@pytest.mark.covers("FR-01.11/AC153")
def test_a_second_real_timeout_is_raised_and_a_cleanup_that_times_out_does_not_hide_the_first_error(repo, monkeypatch):
    real = wa.run_git
    wt = repo / ".worktrees" / "u"
    boom = subprocess.TimeoutExpired(["git", "worktree", "add"], 15)
    calls = _wire(monkeypatch, real, 2, lambda args: wt.mkdir(parents=True, exist_ok=True), exc=boom)
    with pytest.raises(subprocess.TimeoutExpired):
        wa.add_worktree(repo, wt, "iterate/u", "main")
    assert calls["add"] == 2
    wt2 = repo / ".worktrees" / "v"
    monkeypatch.setattr(wa, "_clean_leftovers", lambda *a: (_ for _ in ()).throw(GitError("cleanup timed out")))
    calls = _wire(monkeypatch, real, 1, lambda args: wt2.mkdir(parents=True, exist_ok=True), exc=boom)
    with pytest.raises(subprocess.TimeoutExpired) as ei:
        wa.add_worktree(repo, wt2, "iterate/v", "main")
    assert ei.value is boom                                                          # the first error, not the cleanup's
    assert calls["add"] == 1                                                         # no retry on a half-cleaned state
