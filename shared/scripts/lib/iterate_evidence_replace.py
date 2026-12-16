"""Explicit replace of a run's own, still unmerged test-results evidence.

Immutable evidence (``iterate_test_results``) refuses different bytes under the
same run name. A fix round after the first F5c legitimately produces different
bytes, so ``append_iterate_entry.py --replace`` may swap them, but only while
the evidence is not yet on the default branch.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from contextlib import suppress
from pathlib import Path

from .atomic_write import _fsync_parent_dir


def _git(project_root: Path, error: type[Exception], *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            ["git", "-C", str(project_root), *args],
            capture_output=True, text=True, timeout=30, check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise error(f"cannot check whether evidence is published: {exc}") from exc


def published_on_default_branch(project_root: Path, target: Path, error: type[Exception]) -> bool:
    """True when ``target`` is committed on the remote default branch.

    Fails closed: with an ``origin`` remote, the default branch (``origin/HEAD``,
    else ``origin/main``/``origin/master``) must resolve, or ``error`` is raised.
    Only a non-repo or a repo without ``origin`` (nothing can be published) is
    answered False. Reads local remote-tracking refs, which may lag a fetch.
    """
    inside = _git(project_root, error, "rev-parse", "--is-inside-work-tree")
    if inside.returncode != 0:
        if "not a git repository" in inside.stderr.lower():
            return False
        raise error(f"cannot check whether evidence is published: {inside.stderr.strip()}")
    listed = _git(project_root, error, "remote")
    if listed.returncode != 0:
        raise error(f"cannot list git remotes: {listed.stderr.strip()}")
    remotes = listed.stdout.split()
    if not remotes:
        return False
    if "origin" not in remotes:
        raise error(f"remotes {remotes} but none is named origin; cannot tell what is published")
    candidates = ["origin/main", "origin/master"]
    head = _git(project_root, error, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD")
    if head.returncode == 0 and head.stdout.strip():
        candidates.insert(0, head.stdout.strip())
    refs = [r for r in dict.fromkeys(candidates)
            if _git(project_root, error, "rev-parse", "--verify", "--quiet", f"{r}^{{commit}}").returncode == 0]
    if not refs:
        raise error("cannot resolve the remote default branch; run `git fetch origin && git remote set-head origin --auto` before --replace")
    try:
        rel = Path(target).resolve().relative_to(Path(project_root).resolve()).as_posix()
    except ValueError as exc:
        raise error(f"evidence path is outside the project: {target}") from exc
    return any(_git(project_root, error, "cat-file", "-e", f"{r}:./{rel}").returncode == 0 for r in refs)


def replace_evidence(
    project_root: Path, target: Path, raw: bytes, run_id: str, error: type[Exception]
) -> None:
    """Swap the run's evidence for ``raw`` (atomic, fsynced); the caller has checked it is unmerged."""
    temporary = None
    try:
        descriptor, temporary = tempfile.mkstemp(
            prefix=target.name + ".", suffix=".tmp", dir=str(target.parent)
        )
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
    except OSError as exc:
        raise error(f"cannot replace evidence for {run_id}: {exc}") from exc
    finally:
        if temporary is not None:
            with suppress(OSError):
                os.unlink(temporary)
    _fsync_parent_dir(target.parent)
