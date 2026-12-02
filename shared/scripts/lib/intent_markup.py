"""Markup that could hide part of an intent line from a person reading it in a Markdown or HTML panel (intent pyramid, U2b; 3f-bis).

``intent.md`` is plain text, and so is the confirmation question that shows it. A link target, an image, a reference definition,
a code span, an HTML comment or an HTML tag can hide or reword text in a rendered view while the stored line stays the same, so a
person could confirm a sentence they never saw in full. ``parse_intent`` refuses such an element line (a P0 finding) and
``visible_problem`` refuses such a question text. Pure, stdlib-only, no imports from the other intent modules.
"""

from __future__ import annotations

import re

_HIDING = (
    (re.compile(r"<!--|-->"), "an HTML comment marker"),
    (re.compile(r"<[A-Za-z/!?]"), "an HTML tag"),
    (re.compile(r"!\["), "an image"),
    (re.compile(r"\]\("), "a link target"),
    (re.compile(r"\[[^\]\n]+\]:\s*\S"), "a link reference definition"),
    (re.compile(r"`"), "a code span"),
)


def hiding_markup(text: str) -> str | None:
    """What ``text`` holds that a rendered view could hide or reword, or ``None``."""
    for pattern, what in _HIDING:
        if pattern.search(text):
            return what
    return None
