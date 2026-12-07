"""The tree a test-removal unit's merge would produce, its definition and a cross-check of its run id (campaign dfp-binding, unit G13).

The orchestrator's merge pins the unit's head, so it cannot first merge main into the branch. ``merged_commit`` builds the merge of the head into the fresh
main branch as a loose commit (no ref, no worktree, nothing pushed); the checker then judges exactly what the squash would put on main.
The orchestrator gives the run id it minted itself; the commits' ``Run-ID`` trailers only cross-check it. The definition is the one ``extend`` recorded.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from conversion_report import Unusable, _read_json as read_json

__all__ = ["cross_check_run_id", "merged_commit", "recorded_definition"]

_IDENTITY = {"GIT_AUTHOR_NAME": "merge-tree-check", "GIT_AUTHOR_EMAIL": "check@invalid", "GIT_COMMITTER_NAME": "merge-tree-check",
             "GIT_COMMITTER_EMAIL": "check@invalid"}
_SHA = re.compile(r"^[0-9a-f]{40}\Z")
# per line over the whole message: git's trailer parser misses a Run-ID that a blank line separates from Co-Authored-By
_RUN_ID_LINE = re.compile(r"(?im)^Run-ID:[ \t]*(\S+)[ \t\r]*$")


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


def cross_check_run_id(root: Path, base: str, head: str, run_id: str) -> None:
    """Refuse a run id the unit's own commits contradict; commits without any ``Run-ID`` line say nothing."""
    code, out = _git(root, "log", f"{base}..{head}", "--format=%B")
    found = sorted(set(_RUN_ID_LINE.findall(out)))
    if code != 0 or (found and run_id not in found):
        raise Unusable(f"the unit's commits name other run ids in their Run-ID trailers ({', '.join(found) or 'unreadable'}) than {run_id}")


def recorded_definition(campaign_dir: Path, root: Path) -> str:
    """The definition file ``extend`` recorded, inside ``root`` (the unit's worktree)."""
    ref = read_json(campaign_dir / "decisions.resolved.json").get("definition")
    path = (root / ref).resolve() if isinstance(ref, str) and ref else None
    if path is None or root.resolve() not in path.parents:
        raise Unusable("decisions.resolved.json names no definition file inside the repository: pass --definition")
    return str(path)
