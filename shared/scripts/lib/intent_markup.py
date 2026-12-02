"""Text that could hide part of an intent line from a person reading it in a Markdown or HTML panel (intent pyramid, U2b; 3f-bis).

``intent.md`` is plain text, and so is the confirmation question that shows it. A link, an image, a reference definition (its title
can swallow later lines), a code span, an HTML tag or character reference, a backslash escape, or an invisible character can hide or
reword text in a rendered view while the stored line stays the same, so a person could confirm a sentence they never saw in full.

An ALLOWLIST rule, not a blacklist of known tricks: a line may not hold ``\\ < > &``, a backtick or a square bracket, except the one
final ``[status]`` marker, and no control, format, bidirectional, zero-width, variation-selector, filler or combining-overlay
character. Parentheses, colons and quotes stay legal. ``parse_intent`` refuses such an element line (a P0 finding) and
``visible_problem`` refuses such a question text. Pure, stdlib-only, no imports from the other intent modules.
"""

from __future__ import annotations

import re
import unicodedata

_STATUS_TAIL = re.compile(r"\s*\[(?:confirmed|assumption)\]\s*$")
_FORBIDDEN = re.compile(r"[\\<>&`\[\]]")
_INVISIBLE = ((0xFE00, 0xFE0F), (0xE0100, 0xE01EF), (0x3164, 0x3164), (0x115F, 0x115F), (0xFFA0, 0xFFA0), (0x180B, 0x180F),
              (0x034F, 0x034F), (0x0334, 0x0338))      # variation selectors, hangul/mongolian fillers, grapheme joiner, combining overlays


def _invisible(char: str) -> bool:
    if char in "\n\t\r":
        return False
    code = ord(char)
    return unicodedata.category(char) in ("Cc", "Cf", "Zl", "Zp") or any(lo <= code <= hi for lo, hi in _INVISIBLE)


def hiding_markup(text: str) -> str | None:
    """What ``text`` holds that a rendered view could hide or reword, or ``None``."""
    for line in text.split("\n"):
        found = _FORBIDDEN.search(_STATUS_TAIL.sub("", line, count=1))
        if found:
            return f"the character {found.group()!r} (markup can use it to hide or reword text)"
    if any(_invisible(c) for c in text):
        return "an invisible, control or bidirectional character"
    return None
