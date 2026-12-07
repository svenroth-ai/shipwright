"""Repo-agnostic budget gate for the notes of the doc inbox and for CLAUDE.md.

Flags a waiting inbox note longer than ``ENTRY_MAX_CHARS`` (one line, "what + pointer"), plus
CLAUDE.md net growth above ``CLAUDE_MD_MAX_NEW_LINES`` (forward-only mode only; checked only when
CLAUDE.md exists both at the git base and in the worktree: creation/deletion is not accretion;
escape hatch ``SHIPWRIGHT_CLAUDE_MD_GROWTH_OK=1`` skips only the growth rule, with a visible note).
Runs in ANY project, the monorepo AND every adopted repo (it ships via the plugin cache).

It does NOT read what ``architecture.md`` / ``conventions.md`` already hold: their dated lists are
closed (agent-docs B1, ``check_agent_doc_shape`` refuses a new line there) and a project that still
has them is never failed for an old entry (agent-docs B4).

Modes:
- forward-only (default): only notes that are not already at the git base. The base is the
  ``merge-base`` of HEAD with ``--base`` (or, unset, the first resolvable of origin/HEAD,
  origin/main, origin/master, main, master). When no base is resolvable (no git / no remote) the
  check is a no-op success: use ``--all`` to force a full scan.
- full-corpus (``--all``): every waiting note.

Exit 0 = clean (or skipped), 1 = violations, 2 = usage error.

  uv run shared/scripts/tools/check_agent_doc_budget.py --project-root .
  uv run shared/scripts/tools/check_agent_doc_budget.py --all   # full scan
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.doc_bullets import TARGETS, Bullet, parse_bullet, pending  # noqa: E402
from lib.git_blob import GitReadError, blob_at, blob_text, files_at  # noqa: E402
from lib.agent_doc_budget import (  # noqa: E402
    CLAUDE_MD_MAX_NEW_LINES,
    ENTRY_MAX_CHARS,
    claude_md_over_growth,
)
from tools.verifiers.git_helpers import _run_git  # noqa: E402
from tools.verifiers.stdio import ensure_utf8_stdout  # noqa: E402

_BULLETS_REL = ".shipwright/agent_docs/decision-drops/bullets/"
_BASE_CANDIDATES = ("origin/HEAD", "origin/main", "origin/master", "main", "master")

# Escape hatch for a rare DELIBERATE large CLAUDE.md addition (e.g. a new
# governance section). Skips ONLY the net-growth rule — entry budgets are
# unaffected — and both the CLI and the F11 verifier surface the skip as a
# visible note, never silently.
GROWTH_OK_ENV = "SHIPWRIGHT_CLAUDE_MD_GROWTH_OK"


def claude_md_growth_overridden() -> bool:
    """True when the env escape hatch disables the CLAUDE.md growth rule."""
    return os.environ.get(GROWTH_OK_ENV, "") == "1"


def resolve_base(project_root: Path, ref: str = "") -> str | None:
    """The merge-base commit of HEAD with ``ref`` (or the first resolvable
    default-branch candidate). None when no base can be resolved."""
    candidates = (ref,) if ref else _BASE_CANDIDATES
    for cand in candidates:
        rc, out, _ = _run_git(project_root, "merge-base", "HEAD", cand)
        if rc == 0 and out.strip():
            return out.strip()
    return None


def waiting_notes(project_root: Path, base: str | None) -> list[Bullet]:
    """The inbox notes ``base`` does not already hold (every waiting one when ``base`` is None).
    Paths are the project's, which may be a subfolder. Raises :class:`GitReadError`."""
    notes = pending(project_root)[0]
    if base is None or not notes:
        return notes
    old = {(note.path.name, note.text) for path in files_at(project_root, base, _BULLETS_REL)
           if (note := parse_bullet(path.rsplit("/", 1)[-1], blob_text(project_root, base, path)))}
    return [n for n in notes if (n.path.name, n.text) not in old]


def find_violations(
    project_root: Path,
    *,
    full_corpus: bool = False,
    base_ref: str = "",
    max_chars: int = ENTRY_MAX_CHARS,
    check_claude_md: bool = True,
) -> tuple[list[tuple[str, str, str]], str | None]:
    """Return ``(violations, base)``. ``violations`` is a list of
    ``(filename, header, message)``. ``base`` is the resolved git base (None in
    full-corpus mode or when unresolvable)."""
    violations: list[tuple[str, str, str]] = []
    base = None if full_corpus else resolve_base(project_root, base_ref)
    if base is None and not full_corpus:
        return [], None
    try:
        notes = waiting_notes(project_root, base)
    except GitReadError as exc:
        notes = []
        violations.append(("decision-drops/bullets", "(waiting notes)",
                           f"the base copy could not be read, so nothing was compared: {exc}"))
    for note in notes:
        if len(note.text) > max_chars:
            violations.append((*TARGETS[note.target],
                               f"{len(note.text)} chars (> {max_chars}) in {note.path.name}: {note.text[:80]}…"))
    if full_corpus:
        return violations, None

    # CLAUDE.md net-growth rule (forward-only ONLY — growth is a diff concept).
    # Checked only when the file exists BOTH at base and in the worktree:
    # creation/deletion is not accretion, and any `git show` failure (path
    # absent at base, odd repo state) means skip, never block.
    if check_claude_md:
        claude_path = project_root / "CLAUDE.md"
        if claude_path.is_file():
            try:
                base_claude = blob_at(project_root, base, "CLAUDE.md")
            except GitReadError:
                base_claude = None
            if base_claude is not None:
                try:
                    current = claude_path.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    current = None  # unreadable worktree file → skip, never block
                if current is not None:
                    for v in claude_md_over_growth(current, base_claude):
                        violations.append(("CLAUDE.md", "(net growth)", v))
    return violations, base


def main() -> int:
    ensure_utf8_stdout()  # the report carries '…' / '→'; cp1252 console crashes otherwise
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project-root", default=".", help="Project directory")
    parser.add_argument("--base", default="", help="Git ref to diff against (default: auto)")
    parser.add_argument("--all", action="store_true", help="Judge every waiting note, not only the new ones")
    parser.add_argument("--max-chars", type=int, default=ENTRY_MAX_CHARS)
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    growth_overridden = claude_md_growth_overridden()
    violations, base = find_violations(
        project_root,
        full_corpus=args.all,
        base_ref=args.base,
        max_chars=args.max_chars,
        check_claude_md=not growth_overridden,
    )

    if args.all:
        print(f"CLAUDE.md growth (cap {CLAUDE_MD_MAX_NEW_LINES} lines): not "
              "evaluated in --all mode (diff-based, forward-only mode only)")
    elif growth_overridden:
        print(f"CLAUDE.md growth check skipped ({GROWTH_OK_ENV}=1)")

    if not args.all and base is None:
        print("check_agent_doc_budget: no git base resolvable — skipped (use --all for a full scan)")
        return 0

    if violations:
        n = len(violations)
        print(f"agent-doc budget: {n} violation{'' if n == 1 else 's'}. "
              f"Keep each note a one-line 'what + ADR pointer' (<= {args.max_chars} chars) "
              "and CLAUDE.md a terse invariant index; move detail to the ADR / "
              ".shipwright/planning/adr/ (see references/F2.md, references/reflection.md):")
        for filename, header, msg in violations:
            print(f"  - {filename} '{header}': {msg}")
        return 1

    print("agent-doc note budget: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
