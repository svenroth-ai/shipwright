"""What a visible-text confirmation question must NOT contain (intent pyramid, U2b; used by ``intent_confirmation``).

The recorder counts the whole question text as shown. That only holds when the panel shows it all and shows it as written, so a
text that could hide part of itself is not accepted as evidence: any character markup can use to hide or reword text and any
invisible character (``intent_markup``), a lone carriage return (it overwrites the line in a terminal), and a text longer than the
shown-text limit (a panel may cut the end). Doubt review rounds 1 to 3. Pure, stdlib-only.
"""

from __future__ import annotations

import re

from lib.intent_markup import hiding_markup

# Measured 2026-12-05 in the Claude Code terminal (operator screenshot): the question panel shows the first 2000 characters of the
# question text and then "..."; a 2043-character question lost its last line. 1980 keeps a margin for the ellipsis. The builder splits at
# it and the recorder trusts nothing above it (one definition, imported by both).
VISIBLE_MAX_CHARS = 1980
_LONE_CR = re.compile("\r(?!\n)")


def visible_problem(text: str) -> str | None:
    """Why ``text`` cannot count as fully shown as written, or ``None``."""
    if (hidden := hiding_markup(text)) is not None:
        return f"the question text holds {hidden}: content may be hidden or reworded"
    if _LONE_CR.search(text):
        return "the question text holds a lone carriage return: it can overwrite a line"
    if len(text) > VISIBLE_MAX_CHARS:
        return f"the question text is longer than {VISIBLE_MAX_CHARS} characters: its end may be cut on screen"
    return None
