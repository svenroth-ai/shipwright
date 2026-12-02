"""Text that could hide part of an intent line from a person reading it in a Markdown or HTML panel (intent pyramid, U2b; 3f-bis).

``intent.md`` is plain text, and so is the confirmation question that shows it. A link, an image, a reference definition (its title
can swallow later lines), a code span, an HTML tag or character reference, a backslash escape, strikethrough or a math span, or an
invisible character can hide or reword text in a rendered view while the stored line stays the same, so a person could confirm a
sentence they never saw in full.

Two rules, both pure and stdlib-only, with no imports from the other intent modules. ``element_text_problem`` is a real ALLOWLIST for
an element's name and text: Unicode letters and digits, a space and the fixed punctuation ``. , : ; ( ) ' " - en-dash em-dash / ! ? %``;
everything else is refused (so ``$ ~ * _ | # ^ = +`` and every control, format, private-use, unassigned, combining, filler,
default-ignorable or right-to-left character are too). ``parse_intent`` applies it (a P0 finding). ``hiding_markup`` is the wider
check on a whole question text, which also holds the builder's own wrapping (a Stand line, quotes, a middle dot): it refuses markup
characters and every invisible or reordering character. ``visible_problem`` applies it.
"""

from __future__ import annotations

import re
import unicodedata

_STATUS_TAIL = re.compile(r"\[(?:confirmed|assumption)\]\s*$")      # no leading \s*: it backtracked quadratically on a long run of spaces
_FORBIDDEN = re.compile(r"[\\<>&`\[\]$~]")      # also a math span ($$) and strikethrough (~~)
_PUNCT = frozenset(".,:;()'\"-–—/!?% ")
_INVISIBLE = ((0xFE00, 0xFE0F), (0xE0080, 0xE0FFF), (0x3164, 0x3164), (0x115F, 0x1160), (0xFFA0, 0xFFA0), (0x180B, 0x180F),
              (0x17B4, 0x17B5), (0x16FE4, 0x16FE4), (0x2065, 0x2065), (0xFFF0, 0xFFF8), (0x034F, 0x034F), (0x0334, 0x0338))
# selectors, tags, fillers, other default-ignorable code points outside category Cf, grapheme joiner, combining overlays


def _invisible(char: str) -> bool:
    """A character a person cannot see, or one that reorders its neighbours (a line break and a tab are plain layout)."""
    if char in "\n\t\r":
        return False
    code = ord(char)
    return (unicodedata.category(char) in ("Cc", "Cf", "Cn", "Co", "Cs", "Zl", "Zp") or unicodedata.bidirectional(char) in ("R", "AL")
            or any(lo <= code <= hi for lo, hi in _INVISIBLE))


def element_text_problem(text: str) -> str | None:
    """Why an element's name or text is not plain text (letters, digits, space, ``. , : ; ( ) ' " - en/em-dash / ! ? %``), or ``None``."""
    for char in text:
        if _invisible(char) or not (unicodedata.category(char)[0] in "LN" or char in _PUNCT):
            return f"the character {char!r} (an element's text may hold only letters, digits, spaces and . , : ; ( ) ' \" - / ! ? %)"
    return None


def hiding_markup(text: str) -> str | None:
    """What a whole question ``text`` holds that a rendered view could hide or reword, or ``None``."""
    for line in text.split("\n"):
        found = _FORBIDDEN.search(_STATUS_TAIL.sub("", line, count=1))
        if found:
            return f"the character {found.group()!r} (markup can use it to hide or reword text)"
    if any(_invisible(c) for c in text):
        return "an invisible, control or bidirectional character"
    return None
