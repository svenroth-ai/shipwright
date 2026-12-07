"""Limits and parsing helpers for the always-loaded agent docs.

Single source of truth for the "one-line pointer" limit of a doc note, the CLAUDE.md growth cap,
and the parser of the three dated lists (``## Architecture Updates`` / ``## Convention Updates`` /
``## Learnings``). The lists are closed (agent-docs B1) and their content is no longer judged (B4):
the budget gate applies the limit to the notes waiting in the doc inbox.

Consumed by ``tools/check_agent_doc_budget.py`` (and through it the F11 gate), the closed-list
check of ``tools/check_agent_doc_shape.py``, ``lib/doc_bullets.py`` and ``write_doc_bullet.py``.

All functions are pure (no I/O); the CLI / verifier own the git + file reads.
"""

from __future__ import annotations

import re
from datetime import date

# One-line "what + pointer". 600 chars ≈ a self-contained sentence plus a key
# surface path and an ADR pointer — generous vs. the typical ~100-300 char
# compact entry, tight enough to forbid the multi-hundred-word paragraphs.
ENTRY_MAX_CHARS = 600

# CLAUDE.md net-growth cap per iterate. CLAUDE.md has no stable entry grammar
# to parse (DO-NOT blocks are free-form prose), so whole-file net growth is the
# enforceable proxy: 30 lines admits a legitimate new section (~20-26 lines,
# e.g. the plain-language-questions rule) but blocks the multi-hundred-line
# inline-rationale dumps that bloated adopted repos' CLAUDE.md files.
CLAUDE_MD_MAX_NEW_LINES = 30

# (filename, section header) of the three closed dated lists a project may still hold.
SECTIONS: tuple[tuple[str, str], ...] = (
    ("architecture.md", "## Architecture Updates"),
    ("conventions.md", "## Convention Updates"),
    ("conventions.md", "## Learnings"),
)

# A date appearing INSIDE parentheses — either bare ``(2026-06-13)`` or embedded
# in a run-id slug ``(iterate-2026-06-13-foo)`` / ``(2026-06-11, iterate …)``. The
# run-id ALWAYS carries the date, so matching paren-enclosed dates closes the
# hole that exempted the bold-lead Learnings format. A prose date NOT inside
# parens is ignored on purpose, so a content date deep in the rule text can't
# false-trigger enforcement on an otherwise-undated entry.
_PAREN_DATE_RE = re.compile(r"\([^)]*?(\d{4})-(\d{2})-(\d{2})[^)]*?\)")

# Leading bold anchor (``- **run_id**`` / ``- **ADR-NNN**``) used to tell whether two
# bullets are the same entry. Anchored to the START and shape-restricted: a bold span
# elsewhere may be prose quoting another entry's anchor
# (iterate-2026-09-12-agent-doc-budget-anchor-falsematch).
_LEADING_BOLD_ANCHOR_RE = re.compile(
    r"^- \*\*(iterate-\d{4}-\d{2}-\d{2}-[a-z0-9-]+|ADR-\d{3,4})\*\*"
)


def iter_entries(text: str, section_header: str) -> list[str]:
    """Yield each top-level ``- `` bullet block under ``section_header``.

    An entry is a top-level ``- `` bullet at column 0 plus its continuation
    lines (deeper indentation / blank lines) up to the next top-level bullet or
    the next ``## `` heading. Returns the joined entry text (trailing whitespace
    stripped) for each entry.
    """
    lines = text.splitlines()
    start = None
    for i, ln in enumerate(lines):
        if ln.strip() == section_header:
            start = i + 1
            break
    if start is None:
        return []
    entries: list[str] = []
    cur: list[str] | None = None
    for ln in lines[start:]:
        if ln.startswith("## "):
            break
        if ln.startswith("- "):
            if cur is not None:
                entries.append("\n".join(cur).rstrip())
            cur = [ln]
        elif cur is not None:
            cur.append(ln)
    if cur is not None:
        entries.append("\n".join(cur).rstrip())
    return entries


def entry_date(entry: str) -> date | None:
    """First paren-enclosed ``YYYY-MM-DD`` in ``entry`` (bare OR run-id slug).

    Returns ``None`` for a genuinely undated entry (no parenthesised date).
    """
    for m in _PAREN_DATE_RE.finditer(entry):
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            continue
    return None


def entry_anchor(entry: str) -> str:
    """A stable identity for an entry.

    Prefers a LEADING run_id/ADR-NNN bold anchor (``- **run_id**`` /
    ``- **ADR-NNN**``) — a bold span anywhere else in the entry never
    qualifies, even one that looks like an anchor, because it may just be prose
    quoting another entry's own anchor form. Falls back to the first 60 chars
    of the bullet body — the case for the date-lead Learnings form
    (``- (2026-06-13) phase — …``) and for any entry with no leading anchor.
    """
    m = _LEADING_BOLD_ANCHOR_RE.match(entry)
    if m:
        return m.group(1)
    body = entry[2:].strip() if entry.startswith("- ") else entry.strip()
    return body[:60]


def claude_md_over_growth(
    current_text: str,
    base_text: str,
    max_new_lines: int = CLAUDE_MD_MAX_NEW_LINES,
) -> list[str]:
    """Net CLAUDE.md line growth above ``max_new_lines`` (forward-only).

    Pure text comparison — the caller owns git resolution, existence checks
    (creation/deletion is not accretion → don't call), and any env override.
    ``splitlines()`` on both sides keeps CRLF/LF and trailing-newline-only
    differences from counting as growth. Shrink or equal never flags.
    """
    growth = len(current_text.splitlines()) - len(base_text.splitlines())
    if growth <= max_new_lines:
        return []
    return [
        f"+{growth} lines net growth (> {max_new_lines}) — CLAUDE.md is "
        f"always-loaded orientation; state each invariant as one line + an ADR "
        f"pointer and move the rationale into the ADR it cites"
    ]
