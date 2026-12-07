"""Read a file of the PROJECT at a git revision, telling "not there" apart from "git failed".

Paths are relative to the project folder, not to the repository top (a project may live in a
subfolder): ``ls-tree`` resolves its pathspec against the working directory, and the blob is named
``<rev>:./<path>``.
"""

from __future__ import annotations

import subprocess
from pathlib import Path


class GitReadError(RuntimeError):
    """git could not answer; the caller must not read this as "the file does not exist"."""


def _git(project_root: Path | str, *args: str) -> str:
    try:
        done = subprocess.run(["git", "-C", str(project_root), *args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:
        raise GitReadError(f"git {args[0]} did not run: {exc}") from exc
    if done.returncode != 0:
        raise GitReadError(f"git {args[0]} failed: {done.stderr.strip()[:200]}")
    return done.stdout


def files_at(project_root: Path | str, rev: str, rel: str) -> list[str]:
    """Project-relative paths ``rel`` names at ``rev`` (``rel`` ending in ``/``: the folder's files)."""
    return [name for name in _git(project_root, "ls-tree", "--name-only", "-z", rev, "--", rel).split("\0") if name]


def blob_text(project_root: Path | str, rev: str, rel: str) -> str:
    """The content of a file known to exist at ``rev``. ``cat-file``, not ``show``: ``show <rev>:<path>``
    also stats the argument as a file and dies "Filename too long" on Windows."""
    return _git(project_root, "cat-file", "blob", f"{rev}:./{rel}")


def blob_at(project_root: Path | str, rev: str, rel: str) -> str | None:
    """The file at ``rev``, ``None`` when it is not there. Raises :class:`GitReadError` otherwise."""
    return blob_text(project_root, rev, rel) if files_at(project_root, rev, rel) else None
