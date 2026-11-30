#!/usr/bin/env python3
"""Path half of the F0 diff-gated markers (``suite_gating``): glob matching and the
merge-base -> working-tree changed-file set. Split out to keep both modules under the
300-line budget; ``suite_gating`` owns config, decisions and how a unit is changed.
"""

from __future__ import annotations

import re
import subprocess  # nosec B404 - fixed argv, shell=False
from pathlib import Path
from typing import Any, Callable

BASE_REF = "origin/main"  # CI's compare ref (suite_coverage_rules._FALLBACK_BRANCH)


def glob_regex(pattern: str) -> re.Pattern[str]:
    """``**`` = any number of whole path segments, ``*``/``?`` stay inside one segment."""
    out, i, n = [], 0, len(pattern)
    while i < n:
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("^" + "".join(out) + "$")


def first_match(paths, patterns) -> tuple[str, str] | None:
    compiled = [(p, glob_regex(p)) for p in patterns]
    for path in sorted(paths):
        for raw, rx in compiled:
            if rx.match(path):
                return path, raw
    return None


def expand(root: Path, pattern: str) -> list[str]:
    """Repo-relative files matching ``pattern`` (walks only below its literal prefix)."""
    if not any(c in pattern for c in "*?"):  # a plain path: never walk the tree for it
        return [pattern] if (Path(root) / pattern).is_file() else []
    parts = pattern.split("/")
    literal = []
    for part in parts[:-1]:
        if any(c in part for c in "*?"):
            break
        literal.append(part)
    base = Path(root).joinpath(*literal)
    if not base.is_dir():
        return []
    rx = glob_regex(pattern)
    hits = []
    for path in base.rglob("*"):
        rel = path.relative_to(root).as_posix()
        if path.is_file() and "__pycache__" not in path.parts and rx.match(rel):
            hits.append(rel)
    return sorted(hits)


def changed_paths(root: Path, base_ref: str = BASE_REF,
                  runner: Callable[..., Any] = subprocess.run
                  ) -> tuple[frozenset[str] | None, str, str | None]:
    """Every path that differs between merge-base(base_ref, HEAD) and the working tree.

    Tracked changes (committed, staged and unstaged alike - the working tree is what F0
    tests), deletions, both sides of a rename (``--no-renames``) and untracked, non-ignored
    files. Returns ``(paths, "", merge_base)`` or ``(None, reason, None)``: never raises.
    """
    from scripts.tools.suite_worktree_diff import controlled_git_env  # one git env owner
    root = Path(root).resolve()

    def _git(*args: str) -> subprocess.CompletedProcess | None:
        try:
            return runner(  # nosec B603 - fixed argv, shell=False
                ["git", "-C", str(root), *args], cwd=str(root), env=controlled_git_env(),
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                shell=False, timeout=120)  # -z paths are raw UTF-8, never the console codepage
        except (OSError, subprocess.SubprocessError):
            return None

    top = _git("rev-parse", "--show-toplevel")  # triggers are repo-root relative, and so
    if (top is None or top.returncode != 0  # must be every path git prints back
            or Path((top.stdout or "").strip()).resolve() != root):
        return None, "project root is not the git top level", None
    base = _git("merge-base", base_ref, "HEAD")
    if base is None or base.returncode != 0 or not (base.stdout or "").strip():
        return None, f"no merge base with {base_ref}", None
    sha = base.stdout.strip()
    paths: set[str] = set()
    for argv in (("diff", "--name-only", "--no-renames", "-z", sha, "--"),
                 ("ls-files", "--others", "--exclude-standard", "-z")):
        proc = _git(*argv)
        if proc is None or proc.returncode != 0:
            return None, f"git {argv[0]} failed", None
        if "\ufffd" in (proc.stdout or ""):  # a path we cannot read could be a trigger
            return None, f"git {argv[0]} printed a path that is not UTF-8", None
        paths.update(p.replace("\\", "/") for p in (proc.stdout or "").split("\0") if p)
    return frozenset(paths), "", sha
