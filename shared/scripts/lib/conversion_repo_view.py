"""A read-only view of a repository: its working tree, or its tree at one commit.

Campaign dfp-generator, unit G4. ``conversion_definition`` checks facts (does this path exist, which FR ids does the
spec hold) against a *view*, so the same checks serve a live repository and a definition pinned to an older commit
(``base_commit``). The view only reads; it never writes and never runs anything but ``git cat-file|show|ls-tree``.

Callers pass repo-relative POSIX paths that already passed the schema's ``relpath`` pattern (no ``..``, no drive, no
glob). The working-tree view still refuses a path that resolves outside the root (a symlink), and the commit view
only accepts a 40-hex commit id, so neither can be steered at something else.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

__all__ = ["CommitView", "TreeView", "ViewError", "open_view"]

_SHA = re.compile(r"^[0-9a-f]{40}$")
_SKIP_DIRS = ("__pycache__", "node_modules", ".git")


class ViewError(Exception):
    """The view could not be opened or read (not a git repository, unknown commit)."""


def _walk(root: Path):
    for p in sorted(root.iterdir()):
        if p.name in _SKIP_DIRS or p.name in (".venv", ".worktrees"):
            continue
        if p.is_dir():
            yield from _walk(p)
        elif p.is_file():
            yield p


class TreeView:
    """The working tree under ``root``."""

    commit: str | None = None

    def __init__(self, root: Path | str):
        self.root = Path(root).resolve()

    def _at(self, rel: str) -> Path | None:
        """The path of ``rel`` when it exists with EXACTLY this spelling and stays inside the root, else None.

        The exact-spelling walk keeps a case-insensitive file system (Windows, macOS) from accepting a path that
        a Linux CI run would not find; the containment check refuses a link that points out of the repository.
        """
        cur = self.root
        for seg in rel.split("/"):
            if not cur.is_dir() or seg not in {c.name for c in cur.iterdir()}:
                return None
            cur = cur / seg
        real = cur.resolve()
        inside = real == self.root or self.root in real.parents
        return cur if inside and real.exists() else None   # a dangling link is no evidence

    def files(self) -> list[str]:
        """Every file of the tree (repo-relative, sorted): the tracked and the untracked-not-ignored ones when this is a git work tree, else a walk."""
        if getattr(self, "_files", None) is None:
            found = None
            if (self.root / ".git").exists():
                try:
                    done = subprocess.run(["git", "-C", str(self.root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"], capture_output=True,
                                          text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=60)
                    found = [n for n in done.stdout.split("\0") if n and (self.root / n).is_file()] if done.returncode == 0 else None
                except (OSError, subprocess.SubprocessError):
                    found = None
            if found is None:
                found = [p.relative_to(self.root).as_posix() for p in _walk(self.root)]
            self._files = sorted(found)
        return self._files

    def exists(self, rel: str) -> bool:
        return self._at(rel) is not None

    def is_dir(self, rel: str) -> bool:
        p = self._at(rel)
        return p is not None and p.is_dir()

    def read(self, rel: str) -> str | None:
        p = self._at(rel)
        if p is None or not p.is_file():
            return None
        return p.read_text(encoding="utf-8", errors="replace")

    def list_dir(self, rel: str) -> list[str]:
        p = self._at(rel)
        return sorted(c.name for c in p.iterdir()) if p is not None and p.is_dir() else []

    def grep_files(self, pattern: str, roots: list[str], suffix: str = ".py", literals: list[str] | None = None) -> list[str]:
        """Files under ``roots`` (repo-relative, sorted) ending in ``suffix`` whose text matches the regular expression ``pattern``."""
        rx, out = re.compile(pattern), []

        def walk(rel: str) -> None:
            p = self._at(rel)
            if p is None:
                return
            if p.is_dir():
                for n in sorted(c.name for c in p.iterdir()):
                    if n not in _SKIP_DIRS:
                        walk(f"{rel}/{n}")
            elif rel.endswith(suffix) and rx.search(p.read_text(encoding="utf-8", errors="replace")):
                out.append(rel)

        for r in roots:
            walk(r)
        return sorted(set(out))


class CommitView:
    """The tree of ``commit`` in the git repository at ``root``."""

    def __init__(self, root: Path | str, commit: str):
        if not _SHA.match(commit):
            raise ViewError(f"base_commit {commit!r} is not a full 40-character commit id")
        self.root = Path(root).resolve()
        self.commit = commit
        self._blobs: dict[str, str | None] = {}
        self._files: list[str] | None = None
        self._file_set: set[str] = set()
        if self._git("cat-file", "-t", f"{commit}^{{commit}}").returncode != 0:
            raise ViewError(f"commit {commit} is not available in the repository at {self.root} (shallow clone?)")

    def _git(self, *args: str) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=60)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ViewError(f"git could not be run in {self.root}: {exc}") from exc

    def _kind(self, rel: str) -> str | None:
        done = self._git("cat-file", "-t", f"{self.commit}:{rel}")
        return done.stdout.strip() if done.returncode == 0 else None

    def files(self) -> list[str]:
        """Every file of the commit's tree (repo-relative, sorted), from one ``git ls-tree``."""
        if self._files is None:
            done = self._git("ls-tree", "-r", "--name-only", "-z", self.commit)
            if done.returncode != 0:
                raise ViewError(f"git ls-tree failed in {self.root}: {(done.stderr or '').strip()[:200]}")
            self._files = sorted(n for n in done.stdout.split("\0") if n)
            self._file_set = set(self._files)
        return self._files

    def exists(self, rel: str) -> bool:
        return self._kind(rel) in ("blob", "tree")

    def is_dir(self, rel: str) -> bool:
        return self._kind(rel) == "tree"

    def read(self, rel: str) -> str | None:
        if rel in self._blobs:
            return self._blobs[rel]
        if not (self._files is not None and rel in self._file_set) and self._kind(rel) != "blob":   # a path the listing holds is a blob: one git call saved
            return None
        done = self._git("cat-file", "blob", f"{self.commit}:{rel}")   # the raw blob: no textconv
        text = done.stdout if done.returncode == 0 else None
        self._blobs[rel] = text   # a commit never changes: a scan that re-reads a file costs nothing the second time
        return text

    def list_dir(self, rel: str) -> list[str]:
        if self._kind(rel) != "tree":
            return []
        done = self._git("ls-tree", "--name-only", "-z", f"{self.commit}:{rel}")   # -z: no quoting of non-ASCII names
        return sorted(n for n in done.stdout.split("\0") if n) if done.returncode == 0 else []

    def grep_files(self, pattern: str, roots: list[str], suffix: str = ".py", literals: list[str] | None = None) -> list[str]:
        """As the working-tree view, from ONE ``git grep`` (a per-file read of whole test roots would be thousands of processes).

        ``literals`` (plain strings every match must contain one of; the callers pass them, a guess from regex source can pick a character class) are searched as fixed strings to find candidates; each candidate is
        then checked with ``re``, so the answer is the same as the working-tree view's.
        """
        rx = re.compile(pattern)
        done = self._git("grep", "-l", "-z", "-I", "-F", *[x for lit in (literals or _literals(pattern)) for x in ("-e", lit)], self.commit, "--", *[f"{r}/" for r in roots])
        if done.returncode not in (0, 1):   # 1 = no match; anything else is a failure, never an empty answer
            raise ViewError(f"git grep failed in {self.root}: {(done.stderr or '').strip()[:200]}")
        files = [n.split(":", 1)[1] for n in done.stdout.split("\0") if ":" in n]   # each hit is "<commit>:<path>"
        return sorted(f for f in files if f.endswith(suffix) and rx.search(self.read(f) or ""))


def _literals(pattern: str) -> list[str]:
    """Candidate filter for ``git grep -F``: the longest plain run of each top-level alternative of ``pattern``.

    Meant for the patterns these tools build (escaped names, ids, lookarounds), which have no optional group holding the only
    literal; a branch with no run of 3 characters falls back to "every file" (``re`` decides afterwards either way)."""
    runs = [max(re.findall(r"[A-Za-z0-9_-]{3,}", alt) or [""], key=len) for alt in pattern.split("|")]
    return [""] if "" in runs else runs


def open_view(root: Path | str, commit: str | None = None) -> TreeView | CommitView:
    """The working-tree view, or the view at ``commit`` when one is given."""
    return CommitView(root, commit) if commit else TreeView(root)
