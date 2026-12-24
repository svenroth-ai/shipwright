"""The ``candidate`` compliance scope's one precondition: nothing outside the release is dirty.

The release audit runs on the working tree BEFORE the release commit (agent-docs A1b). The tree is not clean then, it holds
what the release is about to commit; what it must NOT hold is a person's own work in progress, which would feed the audit
(and the committed record) with content the release does not ship. ``outside`` is the same rule as
``release_commit.unrelated_changes`` (the changelog plugin cannot be imported from here; a test pins that the two agree).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from . import release_locks


def _covers(spec: str, path: str) -> bool:
    return path == spec.rstrip("/") or path.startswith(spec.rstrip("/") + "/")


def _status_paths(porcelain_z: str) -> list[str]:
    """The paths of ``git status --porcelain -z`` (a rename or a copy names both sides)."""
    out, fields, i = [], porcelain_z.split("\0"), 0
    while i < len(fields):
        entry = fields[i]
        if len(entry) > 3:
            out.append(entry[3:])
            if "R" in entry[:2] or "C" in entry[:2]:
                i += 1
                if i < len(fields) and fields[i]:
                    out.append(fields[i])
        i += 1
    return out


def outside(porcelain_z: str, specs: list[str], prefix: str = "") -> list[str]:
    """The changed paths no release pathspec covers; a path outside the project's folder is never the release's."""
    def own(path: str) -> str | None:
        return path[len(prefix):] if path.startswith(prefix) else None
    return sorted({p for p in _status_paths(porcelain_z) if own(p) is None or not any(_covers(s, own(p)) for s in specs)})


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=60)


def refusal(root: Path, specs: list[str]) -> str | None:
    """Why the candidate scope refuses to run (``None``: it may). No pathspec, an unreadable tree or a dirty path outside it refuses."""
    if not specs:
        return "the candidate scope needs the release pathspec (--release-path): without it nothing says what is the release's"
    status = _git(root, "status", "--porcelain", "-z", "-uall")
    if status.returncode != 0:
        return "git could not say what is in the working tree"
    prefix = (_git(root, "rev-parse", "--show-prefix").stdout or "").strip()
    stray = outside(release_locks.strip(status.stdout, root), specs, prefix)
    if stray:
        return "the working tree has changes outside the release: " + ", ".join(stray[:10])
    return None
