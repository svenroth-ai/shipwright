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


_FOOTER_LINE = re.compile(r"[A-Za-z0-9-]+[ \t]*:.*")
_RUN_ID_LINE = re.compile(r"Run-ID[ \t]*:(.*)", re.IGNORECASE)
_CO_AUTHOR = re.compile(r"Co-Authored-By[ \t]*:.*", re.IGNORECASE)


def _values(fields: list[str]) -> list[str]:
    return [match[1].strip() for field in fields if (match := _RUN_ID_LINE.fullmatch(field))]


def _unfold_paragraph(block: str) -> list[str]:
    fields: list[str] = []
    for line in block.split("\n"):
        if _FOOTER_LINE.fullmatch(line):
            fields.append(line)
        elif fields and line.startswith((" ", "\t")):
            fields[-1] += " " + line.strip()
        else:
            return []  # prose, not a metadata paragraph
    return fields


def _split_footer_run_ids(message: str) -> list[str]:
    # Git reads normal trailers. Also look immediately above a terminal, separate
    # co-author paragraph (possibly with sign-offs), as emitted by some F6 commits.
    paragraphs = re.split(r"\n[ \t]*\n", message.rstrip("\n"))
    saw_co_author = False
    for block in reversed(paragraphs[1:]):
        fields = _unfold_paragraph(block)
        ids = _values(fields)
        if ids or not any(_CO_AUTHOR.fullmatch(field) for field in fields):
            return ids if saw_co_author else []
        saw_co_author = True
    return []


def cross_check_run_id(root: Path, base: str, head: str, run_id: str) -> None:
    """Refuse any contradictory footer on the unit branch; an absent footer says nothing."""
    code, out = _git(root, "log", "-z", "--format=%H%x00%(trailers:key=Run-ID,unfold)%x00%B", f"{base}..{head}", "--")
    fields = out.split("\x00")
    if code != 0 or fields[-1] or len(fields) % 3 != 1 or any(not _SHA.fullmatch(sha) for sha in fields[:-1:3]):
        raise Unusable("could not read the unit's commit messages for the Run-ID cross-check")
    for sha, trailers, message in zip(fields[:-1:3], fields[1::3], fields[2::3]):
        for found in _values(trailers.split("\n")) + _split_footer_run_ids(message):
            if found != run_id:
                raise Unusable(f"commit {sha[:12]} has Run-ID {found[:120]!r} in its footer; expected {run_id}")


def recorded_definition(campaign_dir: Path, root: Path) -> str:
    """The definition file ``extend`` recorded, inside ``root`` (the unit's worktree)."""
    ref = read_json(campaign_dir / "decisions.resolved.json").get("definition")
    path = (root / ref).resolve() if isinstance(ref, str) and ref else None
    if path is None or root.resolve() not in path.parents:
        raise Unusable("decisions.resolved.json names no definition file inside the repository: pass --definition")
    return str(path)
