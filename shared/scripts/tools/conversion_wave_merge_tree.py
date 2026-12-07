"""The tree a test-removal unit's merge would produce, and the unit's run id read from its commits (campaign dfp-binding, unit G13).

The orchestrator's merge pins the unit's head, so it cannot first merge main into the branch. ``merged_commit`` builds the merge of the head into the fresh
main branch as a loose commit (no ref, no worktree, nothing pushed); the checker then judges exactly what the squash would put on main.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from conversion_report import Unusable

__all__ = ["merged_commit", "run_id_of"]

_IDENTITY = {"GIT_AUTHOR_NAME": "merge-tree-check", "GIT_AUTHOR_EMAIL": "check@invalid", "GIT_COMMITTER_NAME": "merge-tree-check",
             "GIT_COMMITTER_EMAIL": "check@invalid"}
_SHA = re.compile(r"^[0-9a-f]{40}\Z")


def _git(root: Path, *args: str) -> tuple[int, str]:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       stdin=subprocess.DEVNULL, env={**os.environ, **_IDENTITY}, timeout=120)
    return r.returncode, r.stdout.strip()


def merged_commit(root: Path, base: str, head: str) -> str:
    """A commit holding ``head`` merged into ``base``; a conflict is unusable (nothing was judged)."""
    code, out = _git(root, "merge-tree", "--write-tree", "--no-messages", base, head)
    tree = out.splitlines()[0] if out else ""
    if code != 0 or not _SHA.match(tree):
        raise Unusable("the unit's head does not merge cleanly into the current main branch: nothing was judged")
    code, sha = _git(root, "commit-tree", tree, "-p", base, "-p", head, "-m", "merge-tree check")
    if code != 0 or not _SHA.match(sha):
        raise Unusable("the merged tree could not be written")
    return sha


def run_id_of(root: Path, base: str, head: str) -> str:
    """The one ``Run-ID:`` trailer of the commits the unit adds."""
    code, out = _git(root, "log", f"{base}..{head}", "--format=%(trailers:key=Run-ID,valueonly)")
    found = sorted({line.strip() for line in out.splitlines() if line.strip()})
    if code != 0 or len(found) != 1:
        raise Unusable(f"the unit's commits name {len(found)} run ids in their Run-ID trailers: pass --run-id")
    return found[0]
