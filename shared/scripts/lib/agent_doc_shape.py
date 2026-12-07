"""Canonical shape of a doc note, and the closed dated lists of the agent docs.

An architecture / convention note waiting in the doc inbox reads:

    - **<anchor>** (YYYY-MM-DD): <Impact> — <sentence>. → <pointer>

where ``<anchor>`` is a run_id (``iterate-YYYY-MM-DD-slug``) OR an ``ADR-NNN``. Anchors that are
neither (Campaign, sub_iterate, a free-text title) are rejected. A learnings note uses a date-first
grammar and has no shape rule.

Since agent-docs B1 the three dated lists take NO new line: :func:`new_dated` refuses one that
appears in a doc file itself (an old plugin, a hand edit, a union merge). Since B4 what a list
already holds is not judged.

All functions are pure (no I/O); the CLI / F11 verifier own the git + file reads.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date

from .agent_doc_budget import entry_date, iter_entries

# Inbox targets whose notes carry the canonical anchor grammar (``learnings`` is date-first).
SHAPE_TARGETS: tuple[str, ...] = ("architecture", "conventions")

# Canonical head: a run_id (iterate-YYYY-MM-DD-slug) or ADR-NNN anchor, a bare
# parenthesised date, then ": ". Campaign / sub_iterate / free-text anchors fail.
_CANON_HEAD = re.compile(
    r"^- \*\*(?:iterate-\d{4}-\d{2}-\d{2}-[a-z0-9-]+|ADR-\d{3,4})\*\* "
    r"\(\d{4}-\d{2}-\d{2}\): "
)
_IMPACT_SEP = " — "  # "<Impact> — <sentence>" (em-dash, U+2014)
# The pointer must resolve to a real target — a bare arrow ("→ anything") is not
# enough (external-review OpenAI #1). Accepts "→ decision_log (…)" / "→ archive".
_POINTER_RE = re.compile(r"→\s*(?:decision_log|archive)")


def is_canonical(entry: str) -> bool:
    """True iff ``entry``'s bullet matches the canonical changelog grammar.

    Checks the first line's ``anchor (date):`` head, an ``<Impact> — `` separator
    in the body, and a ``→`` pointer somewhere in the entry. Shape only — it does
    NOT judge whether the sentence is a good summary.
    """
    first = entry.splitlines()[0] if entry else ""
    if not _CANON_HEAD.match(first):
        return False
    body = first.split("): ", 1)[1] if "): " in first else ""
    if _IMPACT_SEP not in body:
        return False
    return _POINTER_RE.search(entry) is not None


# ``architecture_impact`` → the display word in "<Impact> — …".
_IMPACT_WORD = {"component": "Component", "data-flow": "Data-flow", "convention": "Convention"}


def render_canonical_bullet(
    anchor: str, entry_date: str, impact: str, summary: str, pointer: str
) -> str:
    """Render a canonical changelog bullet — the form ``is_canonical`` accepts.

    SSoT for producing (not just validating) the grammar, so the direct
    ``write_decision_log`` path emits exactly what the gate enforces. Collapses ALL
    whitespace (incl. embedded newlines) to single spaces so a multi-line summary
    can't inject a second Markdown bullet, and strips a trailing period so we never
    emit "…thing.." before the arrow (external-review OpenAI #5). ``impact`` outside
    the three canonical values renders verbatim.
    """
    impact_word = _IMPACT_WORD.get(impact, impact)
    sentence = " ".join(summary.split()).rstrip(".").strip()
    return f"- **{anchor}** ({entry_date}): {impact_word} — {sentence}. → {pointer}"


def _fmt(entry: str) -> str:
    return entry.splitlines()[0][:100] if entry else "(empty)"


# Full-corpus cutoff for the "no new dated bullet" rule; entries before it are the old stock. A week
# after the change, because branches in flight still carry the old instructions.
CLOSED_FROM = date(2026, 12, 14)


def new_dated(current_text: str, base_text: str, section_header: str) -> list[str]:
    """The dated bullets the section GAINED: counted per date, so rewording an existing line is not new
    and one more line of any date (a union merge included) is. Names the lines whose text changed."""
    old = [e for e in iter_entries(base_text, section_header) if entry_date(e)]
    now = [e for e in iter_entries(current_text, section_header) if entry_date(e)]
    excess = Counter(map(entry_date, now)) - Counter(map(entry_date, old))
    same = Counter(old)
    changed = []
    for e in now:
        if same[e]:
            same[e] -= 1
        else:
            changed.append(e)
    added = []
    for e in reversed(changed):
        if excess[entry_date(e)]:
            excess[entry_date(e)] -= 1
            added.append(_fmt(e))
    return added[::-1]


def dated_since(text: str, section_header: str, since: date = CLOSED_FROM) -> list[str]:
    """Dated bullets of the section on/after ``since`` (full-corpus form of :func:`new_dated`)."""
    return [_fmt(e) for e in iter_entries(text, section_header) if (entry_date(e) or date.min) >= since]
