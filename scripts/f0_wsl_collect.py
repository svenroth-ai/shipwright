"""MAINTAINER TOOL (not shipped): bring named report files of a WSL run back to the Windows worktree.

``--collect <path-or-glob>`` (relative to the repo root, repeatable). Why it exists: Node repos write their
evidence (vitest/playwright JSON, lcov, cobertura) to git-IGNORED paths with ABSOLUTE Linux paths inside, which
neither the untracked-file copy nor the F11 cross-layer / diff-coverage readers can use. A collected file is
copied to the same relative path (an older file of an earlier run is replaced), only when it is NEWER than this
run's start marker, and ``rewrite_paths`` then turns the Linux worktree prefix into the Windows one.
A pattern that matches no fresh file is an error: an explicit request never degrades to silence.
"""
from __future__ import annotations

import re
import shlex
from pathlib import Path

from f0_wsl_io import BASE, MARKERS, wpath, wsl

PATTERN = re.compile(r"[A-Za-z0-9._/*?-]+")


def valid_pattern(p: str) -> bool:
    return bool(PATTERN.fullmatch(p)) and not p.startswith("/") and ".." not in p.split("/")


def collect_back(name: str, run_id: str, token: str, repo: Path, patterns: list[str]) -> tuple[list[str], list[str]]:
    """Returns (moved entries ``wt:<rel>``, errors). Runs BEFORE copy_back, which removes the start marker."""
    if not patterns:
        return [], []
    dst = shlex.quote(wpath(repo))
    pats = " ".join(shlex.quote(p) for p in patterns)
    script = f"""set -u; W={BASE}/{name}-runs/{run_id}-{token}; MARK="{MARKERS}/{run_id}-{token}"; err=0
[ -f "$MARK" ] || {{ echo "ERR start marker missing"; exit 1; }}
cd "$W" || {{ echo "ERR missing worktree"; exit 1; }}
shopt -s globstar nullglob
for pat in {pats}; do
  hit=0
  for f in $pat; do
    case "$f" in node_modules/*|*/node_modules/*) continue;; esac
    [ -f "$f" ] && [ "$f" -nt "$MARK" ] || continue
    git ls-files --error-unmatch -- "$f" >/dev/null 2>&1 && continue  # never overwrite a tracked file
    hit=1; mkdir -p {dst}/"$(dirname "$f")" && cp -a -- "$f" {dst}/"$f" && echo "MOVED wt:$f" || {{ echo "ERR copy $f"; err=1; }}
  done
  [ "$hit" = 1 ] || {{ echo "ERR --collect $pat matched no file written by this run"; err=1; }}
done
exit $err
"""
    r = wsl(script)
    moved = [x[6:] for x in r.stdout.splitlines() if x.startswith("MOVED ")]
    errors = [x[4:] for x in r.stdout.splitlines() if x.startswith("ERR ")]
    if r.returncode and not errors:
        errors.append(r.stderr.strip() or "collect failed")
    return moved, errors
