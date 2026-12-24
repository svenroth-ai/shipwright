"""The two lock sidecars a release leaves behind itself, and the one rule for ignoring them (#1351).

``aggregate`` locks ``CHANGELOG.md`` and every event write locks ``shipwright_events.jsonl``; the lock helper never removes
its ``<file>.lock``. The four tree checks of a release pass their ``git status`` output through :func:`strip` first. Only an
UNTRACKED, EMPTY, regular file of one of these names at the project root is dropped: anything else is still a finding, and a
file that cannot be inspected stays in. Standard library only and no sibling import: the changelog plugin loads this file
by path.
"""

from __future__ import annotations

import stat
import subprocess
from pathlib import Path

NAMES = ("CHANGELOG.md.lock", "shipwright_events.jsonl.lock")


def _is_empty_file(path: Path) -> bool:
    try:
        info = path.lstat()
    except OSError:
        return False
    return stat.S_ISREG(info.st_mode) and info.st_size == 0


def _own_entries(root: Path, sep: str) -> set[str]:
    """The ``??`` entries that may be dropped, spelled by git itself (path from the top of the work tree, quoted as it quotes)."""
    empty = [name for name in NAMES if _is_empty_file(Path(root) / name)]
    if not empty:
        return set()
    argv = ["git", "status", "--porcelain", "-uall", *(["-z"] if sep == "\0" else []), "--", *empty]  # -uall: beats status.showUntrackedFiles=no
    try:
        done = subprocess.run(argv, cwd=root, capture_output=True, text=True, encoding="utf-8", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return set()
    if done.returncode != 0:
        return set()
    return {entry for entry in done.stdout.split(sep) if entry.startswith("?? ")}


def strip(porcelain: str, root: Path, *, sep: str = "\0") -> str:
    """``git status --porcelain`` output (``-z``, or lines with ``sep="\n"``) without the release's own lock sidecars.
    With ``-z`` pass git's output untrimmed: a rename record is two NUL-separated fields."""
    drop = _own_entries(root, sep)
    if not drop:
        return porcelain
    kept, fields = [], iter(porcelain.split(sep))
    for entry in fields:
        if entry not in drop:
            kept.append(entry)
            if sep == "\0" and ("R" in entry[:2] or "C" in entry[:2]):  # a rename's second name is a bare path, no record
                kept.append(next(fields, ""))
    return sep.join(kept)
