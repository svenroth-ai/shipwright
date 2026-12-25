"""Bring a campaign unit's specification into the unit worktree.

Campaign folders are ignored by the managed ``.gitignore`` block, so only the
campaign worktree holds the specification, while the review pin needs it as a
committed file of the unit branch. The copy keeps the same relative path.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from .review_subject import is_unit_spec


def _common_dir(root: Path) -> Path | None:
    done = subprocess.run(["git", "-C", str(root), "rev-parse", "--git-common-dir"],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)
    return (root / done.stdout.strip()).resolve() if done.returncode == 0 else None


def _tracked(root: Path, spec: str) -> bool:
    done = subprocess.run(["git", "-C", str(root), "--literal-pathspecs", "ls-tree", "--name-only",
                           "HEAD", "--", spec], capture_output=True, timeout=60)
    return bool(done.stdout.strip())


def take_unit_spec(root: Path, spec_path: str) -> tuple[str, bool]:
    """Return ``(repo-relative spec, not_yet_committed)``; copy it in when it is elsewhere."""
    given = (root / spec_path).resolve()
    parts = given.as_posix().split("/")
    anchor = len(parts) - 1 - parts[::-1].index(".shipwright") if ".shipwright" in parts else 0
    spec, source = "/".join(parts[anchor:]), Path("/".join(parts[:anchor]) or "/")
    if given == root / spec:
        return spec, is_unit_spec(spec) and given.is_file() and not _tracked(root, spec)
    if not is_unit_spec(spec) or not given.is_file():
        raise ValueError("expected a campaign sub-iterate specification")
    if _common_dir(source) is None or _common_dir(source) != _common_dir(root):
        raise ValueError("the unit specification comes from outside this repository")
    target, data = root / spec, given.read_bytes()
    if target.resolve() != target:
        raise ValueError("the unit specification path is redirected")
    # A fresh checkout may hold the committed copy with CRLF; that is the same specification.
    if target.exists() and target.read_bytes().replace(b"\r\n", b"\n") != data.replace(b"\r\n", b"\n"):
        raise ValueError("the unit worktree already holds a specification that differs; keep the reviewed one "
                         "for this attempt, or delete the copy if it was never committed")
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return spec, not _tracked(root, spec)
