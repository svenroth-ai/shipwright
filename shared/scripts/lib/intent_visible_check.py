"""What a visible-text confirmation question must NOT contain (intent pyramid, U2b; used by ``intent_confirmation``).

The recorder counts the whole question text as shown. That only holds when the panel shows it all and shows it as written, so a
text that could hide part of itself is not accepted as evidence: HTML comment markers (a Markdown/HTML panel may swallow what
sits between them), control, format, bidi and zero-width characters (they reorder or hide characters), and a text longer than
the shown-text limit (a panel may cut the end). Doubt review round 1. Pure, stdlib-only.
"""

from __future__ import annotations

import unicodedata

SHOWN_MAX_CHARS = 3000      # the same conservative, unmeasured limit the builder CLI names for a whole question


def visible_problem(text: str) -> str | None:
    """Why ``text`` cannot count as fully shown as written, or ``None``."""
    if "<!--" in text or "-->" in text:
        return "the question text holds an HTML comment marker: content may be hidden"
    if any(unicodedata.category(c) in ("Cc", "Cf") and c not in "\n\t\r" for c in text):
        return "the question text holds a control, format or bidirectional character: content may be hidden or reordered"
    if len(text) > SHOWN_MAX_CHARS:
        return f"the question text is longer than {SHOWN_MAX_CHARS} characters: its end may be cut on screen"
    return None
