"""``git worktree add`` that survives one timeout (iterate worktree setup, which the campaign unit worktree also goes through).

On a busy Windows host ``git worktree add`` can run past the 15 s git timeout and be killed half-way, leaving an empty or nearly empty folder and often
the new branch behind; the next attempt then fails as a "collision" with its own leftovers (seen in campaign dfp-grade). :func:`add_worktree` retries
ONCE after it has removed exactly those leftovers: the half-made folder (only when it is empty or holds nothing but the ``.git`` link file, never real
content), the registration and the branch it created. **Ownership:** it deletes only what this call created: a folder or branch that existed BEFORE the
first attempt (another session's worktree) is never touched and the error is raised. Any other failure, and a second timeout, is raised unchanged. Known limit: on Windows the kill ends only the parent ``git``; a checkout child that outlives it can
still write into the folder, in which case the retry fails and says so (nothing is hidden).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from lib.worktree_isolation import GitError, branch_exists, run_git

__all__ = ["add_worktree", "is_timeout"]


def is_timeout(exc: BaseException) -> bool:
    """True when a git call was killed on its time limit: ``run_git`` re-raises ``subprocess.TimeoutExpired``; the soft variants word it ``timed out`` in a ``GitError``."""
    return isinstance(exc, subprocess.TimeoutExpired) or "timed out" in str(exc)


def _half_made(path: Path) -> bool:
    """A folder ``git worktree add`` left behind: absent, empty, or holding only the ``.git`` link file."""
    if not path.exists():
        return True
    if not path.is_dir():
        return False
    return {p.name for p in path.iterdir()} <= {".git"}


def _unlock_registration(main_root: Path, worktree_path: Path) -> None:
    """Drop the ``locked`` flag of the registration that points at ``worktree_path`` (git keeps a killed ``worktree add`` locked as "initializing", and ``prune`` skips a locked entry)."""
    common = run_git(["rev-parse", "--git-common-dir"], cwd=main_root, check=False).stdout.strip()
    base = (main_root / common) if common and not Path(common).is_absolute() else Path(common) if common else main_root / ".git"
    target = (worktree_path / ".git").resolve()
    for reg in (base / "worktrees").glob("*"):
        try:
            if Path((reg / "gitdir").read_text(encoding="utf-8").strip()).resolve() == target:
                (reg / "locked").unlink(missing_ok=True)
        except OSError:
            continue


def _clean_leftovers(main_root: Path, worktree_path: Path, branch: str, owned_branch: bool) -> bool:
    """Remove the half-made worktree and its branch; False (nothing more removed) when the folder holds real content. The branch goes only when ``owned_branch``."""
    if not _half_made(worktree_path):
        return False
    run_git(["worktree", "remove", "--force", "--force", str(worktree_path)], cwd=main_root, check=False)   # git keeps a half-made worktree locked ("initializing"): one --force is refused
    if worktree_path.exists():
        shutil.rmtree(worktree_path, ignore_errors=True)
    _unlock_registration(main_root, worktree_path)
    run_git(["worktree", "prune"], cwd=main_root, check=False)
    if owned_branch and branch_exists(main_root, branch):
        run_git(["branch", "-D", branch], cwd=main_root, check=False)
    return not worktree_path.exists()


def add_worktree(main_root: Path, worktree_path: Path, branch: str, base_ref: str) -> None:
    """Create ``worktree_path`` on a new ``branch`` off ``base_ref``; one retry after a timeout. Raises ``GitError`` (or the timeout) otherwise."""
    args = ["worktree", "add", str(worktree_path), "-b", branch, base_ref]
    pre_existing = worktree_path.exists() or branch_exists(main_root, branch)   # not ours: never cleaned up
    try:
        run_git(args, cwd=main_root)
        return
    except (GitError, subprocess.TimeoutExpired) as exc:
        try:
            cleaned = not pre_existing and is_timeout(exc) and _clean_leftovers(main_root, worktree_path, branch, True)
        except (GitError, subprocess.TimeoutExpired, OSError):
            cleaned = False   # the cleanup itself ran into the busy host: report the first error, change nothing more
        if not cleaned:
            raise
    run_git(args, cwd=main_root)
