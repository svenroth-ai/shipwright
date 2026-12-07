"""Repo-agnostic canonical-SHAPE gate for the doc inbox, and the closed dated lists.

Two rules, both shipped to every adopted repo via the plugin cache:

- a waiting inbox note for architecture / conventions reads
  ``- **<run_id|ADR-NNN>** (YYYY-MM-DD): <Impact> — <sentence>. → <pointer>``;
- ``## Architecture Updates`` / ``## Convention Updates`` / ``## Learnings`` of a doc FILE take no
  NEW dated bullet (agent-docs B1): notes go to the inbox (``write_doc_bullet.py``).

What those lists already hold is never judged (agent-docs B4).

Modes (as in check_agent_doc_budget):
- forward-only (default): only what the git base does not already hold. No base resolvable
  → no-op success (use --all for a full scan).
- full-corpus (--all): every waiting note, and every list line dated after the lists closed.

Exit 0 = clean/skipped, 1 = violations, 2 = usage error.

  uv run shared/scripts/tools/check_agent_doc_shape.py --project-root .
  uv run shared/scripts/tools/check_agent_doc_shape.py --all
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.agent_doc_budget import SECTIONS  # noqa: E402
from lib.doc_bullets import TARGETS  # noqa: E402
from lib.git_blob import GitReadError, blob_at  # noqa: E402
from lib.agent_doc_shape import SHAPE_TARGETS, dated_since, is_canonical, new_dated  # noqa: E402
# Reuse the sibling gate's git-base + inbox read helpers rather than duplicate them.
from tools.check_agent_doc_budget import resolve_base, waiting_notes  # noqa: E402
from tools.verifiers.stdio import ensure_utf8_stdout  # noqa: E402

_CLOSED = ("new dated bullet; these lists are closed (an old plugin or a merge may have added it): "
           "remove it and record the note with write_doc_bullet.py: ")


def _closed_list_violations(project_root: Path, base: str | None) -> list[tuple[str, str, str]]:
    """Dated bullets the doc FILES gained: vs ``base``, or (full corpus) dated after the lists closed."""
    out: list[tuple[str, str, str]] = []
    for filename, header in SECTIONS:
        try:
            text = (project_root / ".shipwright" / "agent_docs" / filename).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if base is None:
            found = dated_since(text, header)
        else:
            try:  # absent at base: every dated entry is new
                old = blob_at(project_root, base, f".shipwright/agent_docs/{filename}") or ""
            except GitReadError as exc:
                out.append((filename, header, f"the base copy could not be read, so nothing was compared: {exc}"))
                continue
            found = new_dated(text, old, header)
        out += [(filename, header, _CLOSED + v) for v in found]
    return out


def find_violations(
    project_root: Path, *, full_corpus: bool = False, base_ref: str = "",
) -> tuple[list[tuple[str, str, str]], str | None]:
    """Return ``(violations, base)``. ``violations`` = ``(filename, header, msg)``;
    ``base`` is the resolved git base (None in full-corpus mode or unresolvable)."""
    base = None if full_corpus else resolve_base(project_root, base_ref)
    if base is None and not full_corpus:
        return [], None
    unread: list[tuple[str, str, str]] = []
    try:
        notes = waiting_notes(project_root, base)
    except GitReadError as exc:
        notes = []
        unread = [("decision-drops/bullets", "(waiting notes)",
                   f"the base copy could not be read, so nothing was compared: {exc}")]
    violations = [(*TARGETS[n.target], f"{n.path.name}: {n.text[:100]}") for n in notes
                  if n.target in SHAPE_TARGETS and not is_canonical(n.text)]
    return unread + violations + _closed_list_violations(project_root, base), base


def main() -> int:
    ensure_utf8_stdout()  # report carries '—' / '→'; cp1252 console crashes otherwise
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--project-root", default=".", help="Project directory")
    parser.add_argument("--base", default="", help="Git ref to diff against (default: auto)")
    parser.add_argument("--all", action="store_true", help="Judge everything waiting, not only what is new")
    args = parser.parse_args()

    violations, base = find_violations(
        Path(args.project_root).resolve(), full_corpus=args.all, base_ref=args.base,
    )
    if not args.all and base is None:
        print("check_agent_doc_shape: no git base resolvable — skipped (use --all for a full scan)")
        return 0
    if violations:
        n = len(violations)
        print(f"agent-doc shape: {n} refused entr{'y' if n == 1 else 'ies'}. A note goes to the doc inbox; "
              "an architecture / convention note reads '- **<run_id|ADR-NNN>** (YYYY-MM-DD): <Impact> — "
              "<sentence>. → <pointer>' (no Campaign/sub_iterate/free-text anchor; references/F2.md):")
        for filename, header, msg in violations:
            print(f"  - {filename} '{header}': {msg}")
        return 1
    print("agent-doc entry shape: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
