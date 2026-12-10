"""One line-preserving structural view for strict criterion-move evidence.

This is not a renderer. Recognise the top-level spec grammar, keeping the
original line indices for exact body comparison. Opaque blocks and comments
cannot contribute headings, bullets or table rows. Inline examples stay text.
"""

from __future__ import annotations

import re

_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
# Exact-length backtick runs can span lines in one paragraph, not a block
# boundary. Match escapes and complete spans before looking for HTML comments.
_INLINE = re.compile(r"\\[<`\\]|(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)|(?P<comment><!--)", re.DOTALL)
_STANDALONE = re.compile(r" {0,3}(?:#{1,6}(?:\s|$)|\||<a(?:\s|>))")
_BLOCK_START = re.compile(r" {0,3}(?:<!--|(?:[-*+]|\d{1,9}[.)])\s)")


def _without_comments(text: str, in_comment: bool) -> tuple[str, bool]:
    parts: list[str] = []
    offset = 0
    while True:
        if in_comment:
            closing = text.find("-->", offset)
            end = len(text) if closing < 0 else closing + 3
            # A hole cannot join visible fragments into a different token.
            parts.append(re.sub(r"[^\n]", " ", text[offset:end]))
            if closing < 0:
                return "".join(parts), True
            offset, in_comment = end, False
        else:
            opener = next((m for m in _INLINE.finditer(text, offset) if m.group("comment")), None)
            if opener is None:
                parts.append(text[offset:])
                return "".join(parts), False
            parts.append(text[offset:opener.start()])
            offset, in_comment = opener.start(), True


def proof_lines(lines: list[str]) -> list[str]:
    """Mask non-structural source without changing the number of lines."""
    out: list[str] = []
    paragraph: list[str] = []
    fence = ""
    in_comment = False

    def flush() -> None:
        nonlocal in_comment
        if paragraph:
            visible, in_comment = _without_comments("\n".join(paragraph), in_comment)
            out.extend(visible.split("\n"))
            paragraph.clear()

    for line in lines:
        mark = _FENCE.fullmatch(line)
        if fence:
            if mark and mark[1].startswith(fence) and not mark[2].strip():
                fence = ""
            out.append("")
            continue
        fence_start = mark and (mark[1][0] == "~" or "`" not in mark[2])
        standalone = not line.strip() or _STANDALONE.match(line)
        if fence_start or standalone or _BLOCK_START.match(line):
            flush()
        if fence_start and not in_comment:
            fence = mark[1]
            out.append("")
            continue
        paragraph.append(line)
        if standalone:
            flush()
    flush()
    return out
