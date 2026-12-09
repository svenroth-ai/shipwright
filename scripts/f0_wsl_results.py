"""MAINTAINER TOOL (not shipped): copy one WSL F0 run's artefacts back to the Windows tree.

Provenance rules (an old or foreign run must never pass for this one):
- a published evidence dir is taken only when it is NEWER than a start marker written just before
  this run's command AND its manifest names this run id; the copied manifest is parsed strictly again
  on Windows (run id must match);
- a suite repo that copied no evidence dir is an ERROR, never a silent green;
- an existing Windows file is never overwritten (reported instead), with one exception: cards a suite
  run filed into the TRACKED ``.shipwright/triage.jsonl`` (git lists no tracked file as "other") are
  appended back, line by line, skipping lines the Windows file already holds.
Entries come back as ``main:<rel>`` (under the main root) or ``wt:<rel>`` (under the worktree).
"""
from __future__ import annotations

import json
import re
import shlex
from pathlib import Path

from f0_wsl_io import BASE, MARKERS, ROOTDIR, wpath, wsl


TRIAGE_REL = ".shipwright/triage.jsonl"
REWRITE_SUFFIXES = {".json", ".xml", ".info", ".lcov"}  # manifests, vitest/playwright/cobertura, lcov


def append_triage(path: Path, lines: list[str]) -> bool:
    """Append the cards the WSL run filed; a line the file already holds is skipped. True if any was added."""
    have = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    new = [x for x in dict.fromkeys(lines) if x.strip() and x not in have]
    if not new:
        return False
    sep = "" if not have or path.read_bytes().endswith(b"\n") else "\n"
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(sep + "\n".join(new) + "\n")
    return True


def copy_back(name: str, run_id: str, token: str, main_root: Path, repo: Path, suite: bool, skip: tuple[str, ...] = ()) -> tuple[list[str], list[str]]:
    dst_main, dst_wt = shlex.quote(wpath(main_root)), shlex.quote(wpath(repo))
    pat = shlex.quote(f'"run_id": "{run_id}"')
    skipcase = "|".join(shlex.quote(x) for x in skip) or "''"  # already brought back by --collect
    script = f"""set -u; M={BASE}/{name}; W={BASE}/{name}-runs/{run_id}-{token}; MARK="{MARKERS}/{run_id}-{token}"; err=0
[ -f "$MARK" ] || {{ echo "ERR start marker missing"; exit 1; }}
if [ {1 if suite else 0} = 1 ]; then
  for d in "$M"/.shipwright/runs/f0-evidence/published/*/; do
    [ -f "$d/manifest.json" ] && [ "$d" -nt "$MARK" ] && grep -qF -- {pat} "$d/manifest.json" || continue
    n=$(basename "$d"); t={dst_main}/.shipwright/runs/f0-evidence/published/$n
    if [ -e "$t" ]; then echo "ERR exists on Windows: $t"; err=1; continue; fi
    mkdir -p "$t" && cp -a -- "$d/." "$t/" && echo "MOVED main:.shipwright/runs/f0-evidence/published/$n" || {{ echo "ERR copy $n"; err=1; }}
  done
fi
cd "$W" || {{ echo "ERR missing worktree"; exit 1; }}
git ls-files --others --exclude-standard -z | grep -zEv '(^|/)(node_modules|[.]venv|__pycache__|[.]pytest_cache|[.]ruff_cache|[.]cache)(/|$)' > "$MARK.lst" || true
while IFS= read -r -d '' f; do
  case "$f" in {skipcase}) continue;; esac
  if [ -e {dst_wt}/"$f" ]; then echo "ERR exists on Windows: $f"; err=1; continue; fi
  mkdir -p {dst_wt}/"$(dirname "$f")" && cp -a -- "$f" {dst_wt}/"$f" && echo "MOVED wt:$f" || {{ echo "ERR copy $f"; err=1; }}
done < "$MARK.lst"
git --no-pager diff --no-color --no-ext-diff -U0 HEAD -- {TRIAGE_REL} | grep -a '^+[^+]' | sed 's/^+/TRIAGE /' || true
rm -f "$MARK" "$MARK.lst"; exit $err
"""
    r = wsl(script)
    moved = [x[6:] for x in r.stdout.splitlines() if x.startswith("MOVED ")]
    errors = [x[4:] for x in r.stdout.splitlines() if x.startswith("ERR ")]
    if r.returncode and not errors:
        errors.append(r.stderr.strip() or "copy-back failed")
    try:
        if append_triage(repo / TRIAGE_REL, [x[7:] for x in r.stdout.splitlines() if x.startswith("TRIAGE ")]):
            moved.append(f"wt:{TRIAGE_REL}")
    except OSError as exc:
        errors.append(f"triage cards not appended: {exc}")
    if suite:
        dirs = [m[5:] for m in moved if m.startswith("main:.shipwright/runs/f0-evidence/published/")]
        if not dirs:
            errors.append("no published evidence of this run found in the mirror (suite did not publish?)")
        for rel in dirs:
            try:
                manifest = json.loads((main_root / rel / "manifest.json").read_text(encoding="utf-8"))
                got = manifest.get("run_id") if isinstance(manifest, dict) else "not an object"
            except (OSError, ValueError, AttributeError) as exc:
                got = f"unreadable ({exc.__class__.__name__})"
            if got != run_id:
                errors.append(f"copied manifest {rel} names run {got!r}, expected {run_id!r}")
    return moved, errors


def rewrite_paths(main_root: Path, repo: Path, home: str, name: str, run_id: str, token: str, moved: list[str]) -> list[str]:
    """Linux absolute paths in copied JSON would dangle on Windows: rewrite this run's worktree prefix to
    the Windows worktree and the mirror prefix to the main root. Only files copied by THIS run, strict UTF-8."""
    if not home.startswith("/"):
        return ["HOME unknown: manifests not rewritten"]
    wt_prefix = f"{home}/{ROOTDIR}/{name}-runs/{run_id}-{token}"
    mirror_prefix = f"{home}/{ROOTDIR}/{name}/"
    problems: list[str] = []
    for entry in moved:
        root_kind, _, rel = entry.partition(":")
        base = (main_root if root_kind == "main" else repo) / rel
        files = [base] if base.is_file() else sorted(base.rglob("*.json")) if base.is_dir() else []
        for f in files:
            if f.suffix not in REWRITE_SUFFIXES:
                continue
            try:
                text = f.read_bytes().decode("utf-8")  # bytes: line endings stay exactly as the report wrote them
                new = re.sub(re.escape(wt_prefix) + r"(?![\w.-])", lambda _m: str(repo).replace("\\", "/"), text)
                new = new.replace(mirror_prefix, str(main_root).replace("\\", "/") + "/")
                if new != text:
                    f.write_bytes(new.encode("utf-8"))
            except (OSError, UnicodeDecodeError) as exc:
                problems.append(f"not rewritten ({exc.__class__.__name__}): {f}")
    return problems
