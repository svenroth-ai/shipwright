"""What a visible-text confirmation question must NOT contain (intent pyramid, U2b; used by ``intent_confirmation``).

The recorder counts the whole question text as shown. That only holds when the panel shows it all and shows it as written, so a
text that could hide part of itself is not accepted as evidence: any character markup can use to hide or reword text and any
invisible character (``intent_markup``), a lone carriage return (it overwrites the line in a terminal), and a text longer than the
shown-text limit (a panel may cut the end). Doubt review rounds 1 to 3. Pure, stdlib-only.
"""

from __future__ import annotations

import re

from lib.intent_markup import hiding_markup

VISIBLE_MAX_CHARS = 2200      # the conservative, unmeasured limit of a whole question text: the builder splits at it, the recorder trusts nothing above it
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
