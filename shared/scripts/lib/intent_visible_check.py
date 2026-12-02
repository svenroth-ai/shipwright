"""What a visible-text confirmation question must NOT contain (intent pyramid, U2b; used by ``intent_confirmation``).

The recorder counts the whole question text as shown. That only holds when the panel shows it all and shows it as written, so a
text that could hide part of itself is not accepted as evidence: HTML comment markers and tag starts (a Markdown/HTML panel may
swallow what sits between them), a lone carriage return or a control, format, bidi, zero-width or line-separator character (they
overwrite, reorder or hide characters), and a text longer than the shown-text limit (a panel may cut the end). Doubt review
rounds 1 and 2. Pure, stdlib-only.
"""

from __future__ import annotations

import re
import unicodedata

from lib.intent_markup import hiding_markup

VISIBLE_MAX_CHARS = 2200      # the conservative, unmeasured limit of a whole question text: the builder splits at it, the recorder trusts nothing above it
_LONE_CR = re.compile("\r(?!\n)")


def visible_problem(text: str) -> str | None:
    """Why ``text`` cannot count as fully shown as written, or ``None``."""
    if (hidden := hiding_markup(text)) is not None:
        return f"the question text holds {hidden}: content may be hidden or reworded"
    if _LONE_CR.search(text) or any(unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") and c not in "\n\t\r" for c in text):
        return "the question text holds a control, format or bidirectional character: content may be hidden or reordered"
    if len(text) > VISIBLE_MAX_CHARS:
        return f"the question text is longer than {VISIBLE_MAX_CHARS} characters: its end may be cut on screen"
    return None
