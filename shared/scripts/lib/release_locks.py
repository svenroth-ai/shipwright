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


def _own_entries(root: Path) -> set[str]:
    """The ``??`` entries that may be dropped, named as porcelain names them: from the top of the work tree."""
    empty = [name for name in NAMES if _is_empty_file(Path(root) / name)]
    if not empty:
        return set()
    try:
        done = subprocess.run(["git", "rev-parse", "--show-prefix"], cwd=root, capture_output=True, text=True,
                              encoding="utf-8", timeout=30)
    except (OSError, subprocess.SubprocessError):
        return set()
    if done.returncode != 0:
        return set()
    return {f"?? {done.stdout.strip()}{name}" for name in empty}


def strip(porcelain: str, root: Path, *, sep: str = "\0") -> str:
    """``git status --porcelain`` output (``-z``, or lines with ``sep="\n"``) without the release's own lock sidecars."""
    drop = _own_entries(root)
    if not drop:
        return porcelain
    if sep == "\n":  # without -z git quotes a path that holds a space
        drop |= {f'?? "{entry[3:]}"' for entry in drop}
    kept, fields = [], iter(porcelain.split(sep))
    for entry in fields:
        if entry not in drop:
            kept.append(entry)
            if sep == "\0" and ("R" in entry[:2] or "C" in entry[:2]):  # a rename's second name is a bare path, no record
                kept.append(next(fields, ""))
    return sep.join(kept)
