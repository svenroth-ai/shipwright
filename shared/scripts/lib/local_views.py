"""The two views a project no longer commits (agent-docs C1, decision 6c-6).

``session_handoff.md`` and ``triage_inbox.md`` are readable views the local producers rebuild. The canonical
ignore block now covers them; a project that still TRACKS them gets the removal STAGED (never committed: a
commit in a customer repository is the operator's call) by :func:`untrack_local_views`, right after the
gitignore self-heal at iterate worktree setup. The files stay on disk.

A staged removal must also survive the branch tooling: :func:`is_staged_untrack` is what the restore and the
run-written carry ask before they ``git checkout HEAD --`` a path, and :func:`hold_staged_untracks` /
:func:`restage_untracks` bracket the integrate merge, because git refuses a real merge while a deletion is
staged. Leaf module (no ``lib.derived_snapshots`` import: that module imports this one).
"""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

from lib.atomic_write import durable_atomic_write

__all__ = [
    "LOCAL_VIEWS",
    "SPARE_DIR",
    "committed_rule_covers",
    "hold_staged_untracks",
    "is_ignored",
    "is_staged_untrack",
    "is_untracked_view",
    "keep_view_untracked",
    "refresh_local_view",
    "restage_untracks",
    "untrack_local_views",
]

#: Kept congruent with ``lib.derived_snapshots`` (drift test: ``test_local_views.py``).
LOCAL_VIEWS: tuple[str, ...] = (
    ".shipwright/agent_docs/session_handoff.md",
    ".shipwright/agent_docs/triage_inbox.md",
)

#: Where the main checkout's copy is put aside: pulling the merged removal deletes the tracked file there.
SPARE_DIR = ".shipwright/runtime/untracked-views"


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=False)


def is_ignored(root: Path, rel: str) -> bool:
    """An ignore rule covers ``rel``, whether or not it is still in the index (``--no-index``)."""
    return _git(Path(root), "check-ignore", "-q", "--no-index", "--", rel).returncode == 0


def committed_rule_covers(root: Path, rel: str, commit: str = "HEAD") -> bool:
    """The rule that ignores ``rel`` is in a ``.gitignore`` that ``commit`` holds, unchanged since.

    The one condition for BOTH staging the removal and accepting it at F11: a local-only exclude or an
    uncommitted ignore line counts for neither.
    """
    found = _git(Path(root), "check-ignore", "--no-index", "-v", "--", rel)
    if found.returncode != 0 or "\t" not in found.stdout:
        return False
    source, _, pattern = found.stdout.split("\t", 1)[0].split(":", 2)
    if Path(source).is_absolute() or Path(source).name != ".gitignore" or pattern.startswith("!"):
        return False
    committed = _git(Path(root), "show", f"{commit}:./{source}")
    if committed.returncode != 0:
        return False
    try:
        current = (Path(root) / source).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    # Same file, so the same rule order: a negation present in only one of the two cannot be masked.
    lines = [line.strip() for line in committed.stdout.splitlines() if line.strip()]
    return pattern in lines and lines == [line.strip() for line in current.splitlines() if line.strip()]


#: Last line of a view the session end wrote; the checksum covers the text above it, so an edit ends the ownership.
SESSION_END_MARK = "<!-- written at session end, replaced at the next one while unedited: "


def _marked(body: str) -> str:
    body = body.rstrip("\n") + "\n"
    return f"{body}{SESSION_END_MARK}{hashlib.sha256(body.encode('utf-8')).hexdigest()[:16]} -->\n"


def refresh_local_view(root: Path, rel: str, content: str) -> bool:
    """A Stop hook rebuilds the view at its usual path, ONLY where git neither tracks nor sees it.

    In a project that still tracks it, writing would dirty the checkout. Git holds no copy of an untracked
    view, so only an absent file or the session end's own unedited output is written; anything else stays.
    Returns whether the file was written.
    """
    root = Path(root)
    try:
        if rel not in LOCAL_VIEWS or not is_untracked_view(root, rel):
            return False
        path = root / rel
        if path.exists():
            old = path.read_bytes().decode("utf-8", errors="replace").replace("\r\n", "\n")
            body = old[: old.rfind(SESSION_END_MARK)] if SESSION_END_MARK in old else None
            if body is None or old != _marked(body):
                return False
        path.parent.mkdir(parents=True, exist_ok=True)
        durable_atomic_write(path, _marked(content))
    except OSError:
        return False
    return True


def is_staged_untrack(root: Path, rel: str, status_pair: str) -> bool:
    """``status_pair`` is the porcelain pair of ``rel``: removed from the index, and ignored."""
    return status_pair == "D " and is_ignored(root, rel)


def is_untracked_view(root: Path, rel: str) -> bool:
    """Not in the index and ignored: ``git add`` would refuse it, and nothing should re-add it."""
    return _git(Path(root), "ls-files", "--error-unmatch", "--", rel).returncode != 0 and is_ignored(root, rel)


def keep_view_untracked(root: Path, rel: str) -> bool:
    """Resolve a modify/delete merge conflict on a local view as "no longer tracked"; the file stays on disk.

    Git has by then written the version of the side that still tracked it, also over a local copy on the
    removing side. Those are the bytes that stay; the next producer run rebuilds the view.
    """
    if rel not in LOCAL_VIEWS or not is_ignored(root, rel):
        return False
    stages = {line.split()[2] for line in _git(Path(root), "ls-files", "-u", "--", rel).stdout.splitlines()}
    if not stages or {"2", "3"} <= stages:
        return False
    return _git(Path(root), "rm", "--cached", "-q", "-f", "--", rel).returncode == 0


def _spare(main_root: Path, rel: str) -> bool:
    """Copy the main checkout's file aside. ``True`` when there is nothing to keep or it is kept.

    An earlier copy with other content is never overwritten, and nothing is written where git would see it.
    """
    source = main_root / rel
    if not source.is_file():
        return True
    try:
        data = source.read_bytes()
        name = Path(rel).name
        target = main_root / SPARE_DIR / name
        if target.is_file() and target.read_bytes() != data:
            target = target.with_name(f"{Path(name).stem}-{hashlib.sha256(data).hexdigest()[:8]}.md")
        if not is_ignored(main_root, target.relative_to(main_root).as_posix()):
            return False
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    except OSError:
        return False
    return True


def untrack_local_views(worktree: Path, main_root: Path | None = None) -> dict[str, list[str]]:
    """Stage the removal of every tracked local view that a committed ignore rule covers. Returns ``{"staged": [], "skipped": []}``.

    Only ``git rm --cached``: the file stays on disk with its bytes, nothing is committed and nothing is
    forced. Does nothing while the index already holds staged changes (they are somebody's work), and leaves a
    view tracked when its spare copy cannot be written. Never raises for an expected condition.
    """
    root = Path(worktree)
    out: dict[str, list[str]] = {"staged": [], "skipped": []}
    try:
        wanted = [rel for rel in LOCAL_VIEWS
                  if _git(root, "ls-files", "--error-unmatch", "--", rel).returncode == 0 and is_ignored(root, rel)]
        out["skipped"] = [f"{rel} (the ignore rule is not committed)" for rel in wanted
                          if not committed_rule_covers(root, rel)]
        wanted = [rel for rel in wanted if committed_rule_covers(root, rel)]
        if not wanted:
            return out
        if _git(root, "diff", "--cached", "--quiet").returncode != 0:
            out["skipped"] += [f"{rel} (the index already holds staged changes)" for rel in wanted]
            return out
        for rel in wanted:
            if not _spare(Path(main_root or root), rel):
                out["skipped"].append(f"{rel} (no spare copy could be written)")
            elif _git(root, "rm", "--cached", "-q", "--", rel).returncode != 0:
                out["skipped"].append(f"{rel} (git rm --cached refused)")
            else:
                out["staged"].append(rel)
    except OSError as exc:
        out["skipped"].append(f"git could not run: {exc}")
    return out


def hold_staged_untracks(root: Path) -> dict[str, bytes | None]:
    """Before a merge: remember each staged removal (and the bytes on disk) and hand git a clean path.

    The bytes are also copied to :data:`SPARE_DIR` first, so a killed process loses nothing. A path that
    cannot be copied or made clean is left as it is, and the merge then reports it by name.
    """
    root = Path(root)
    held: dict[str, bytes | None] = {}
    for rel in LOCAL_VIEWS:
        lines = _git(root, "status", "--porcelain", "--", rel).stdout.splitlines()
        if not lines or not is_staged_untrack(root, rel, lines[0][:2]):
            continue
        path = root / rel
        try:
            content = path.read_bytes() if path.is_file() else None
        except OSError:
            continue
        if not _spare(root, rel):
            continue
        # The ignored file on disk is overwritten by the checkout; its bytes are held above and on disk.
        if _git(root, "checkout", "HEAD", "--", rel).returncode == 0:
            held[rel] = content
    return held


def restage_untracks(root: Path, held: dict[str, bytes | None]) -> list[str]:
    """After the merge (or its abort): stage the removal again and put the bytes back. Returns the failures."""
    root = Path(root)
    failed: list[str] = []
    for rel, content in held.items():
        removed = _git(root, "rm", "--cached", "-q", "-f", "--ignore-unmatch", "--", rel)
        try:
            if content is None:
                (root / rel).unlink(missing_ok=True)
            else:
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                (root / rel).write_bytes(content)
        except OSError:
            failed.append(rel)
            continue
        if removed.returncode != 0:
            failed.append(rel)
    return failed
