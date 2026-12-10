"""The single Markdown token stream used for strict criterion-move evidence."""

from __future__ import annotations

import re
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import TYPE_CHECKING

from lib._criteria_text import BULLET_RE

if TYPE_CHECKING:
    from markdown_it.rules_inline.state_inline import StateInline
    from markdown_it.token import Token


class MoveProofError(RuntimeError):
    """Proof could not be evaluated; the gate must report a finding."""


@dataclass(frozen=True)
class Heading:
    title: str
    depth: int
    start: int
    stop: int


@dataclass(frozen=True)
class ProofDocument:
    lines: list[str]
    tokens: list[Token]
    block_tags: frozenset[str]
    front_end: int = 0

    def headings(self) -> dict[int, Heading]:
        """Top-level headings in token order, with their original line ranges."""
        return {
            i: Heading(self.tokens[i + 1].content.strip(), int(token.tag[1:]), *token.map)
            for i, token in enumerate(self.tokens)
            if token.type == "heading_open" and token.level == 0 and token.map
        }

    def structural_lines(self, *, retain_indented: bool = False) -> list[str]:
        """Mask only token ranges, retaining line indices and original wording."""
        visible = list(self.lines)
        visible[:self.front_end] = [""] * self.front_end
        opaque = {"fence", "html_block"}
        if not retain_indented:
            opaque.add("code_block")
        for token in self.tokens:
            if token.type in opaque and token.map:
                start, stop = token.map
                visible[start:stop] = [""] * (stop - start)
        return visible

    def source_proof_text(self) -> str:
        """Give the legacy criterion reader the same section boundaries for the source veto."""
        # Only bullet starts (including uncertain indented ones) can name an
        # AC. Never let other raw text supply a boundary to the legacy reader.
        visible = [line if BULLET_RE.match(line) else "" for line in self.structural_lines(retain_indented=True)]
        for heading in self.headings().values():
            title = " ".join(heading.title.splitlines())
            visible[heading.start] = f"{'#' * heading.depth} {title}"
        for i, token in enumerate(self.tokens):
            if not (i and token.type == "inline" and token.map and token.map[1] == token.map[0] + 1):
                continue
            parent = self.tokens[i - 1]
            if parent.type != "paragraph_open" or parent.level != 0:
                continue
            # The ordinary reader also accepts a standalone bold FR label.
            children = [t.type for t in token.children or () if t.type != "text" or t.content]
            if children == ["strong_open", "text", "strong_close"]:
                visible[token.map[0]] = self.lines[token.map[0]]
        return "\n".join(visible)


def _front_matter_end(lines: list[str]) -> int:
    """Shipwright front matter is a delimited metadata preamble, not Markdown."""
    if len(lines) < 3 or lines[0] != "---" or not re.match(r"^[\w-]+\s*:", lines[1]):
        return 0
    return next((i + 1 for i in range(2, len(lines)) if lines[i] in {"---", "..."}), 0)


def _unclosed_inline_comment(state: StateInline, silent: bool) -> bool:
    """Mark a dangling opener after escapes, code and complete HTML were tried."""
    end = state.pos + len("<!--")
    if end > state.posMax or not state.src.startswith("<!--", state.pos):
        return False
    if not silent:
        state.push("unclosed_inline_comment", "", 0)
    state.pos = end
    return True


def parse_proof(text: str) -> ProofDocument:
    try:
        from markdown_it import MarkdownIt
        from markdown_it.common.html_blocks import block_names
    except ImportError as exc:
        raise MoveProofError(
            "Markdown move proof requires markdown-it-py==4.0.0 and mdurl==0.1.2; "
            "run verify_iterate_finalization.py or deliver_pr.py with uv and their inline dependencies"
        ) from exc

    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines[-1] == "":
        lines.pop()
    front_end = _front_matter_end(lines)
    parser = MarkdownIt("commonmark").enable("table")
    parser.inline.ruler.after("html_inline", "unclosed_inline_comment", _unclosed_inline_comment)
    # Allow an opening token at level 20 so hitting the cap is visible rather
    # than silently discarded by the parser's default nesting cutoff.
    parser.options["maxNesting"] = 21
    tokens = parser.parse("\n".join([""] * front_end + lines[front_end:]) + "\n")
    for token in tokens:
        if token.nesting == 1 and token.level >= 20:
            raise MoveProofError("Markdown move proof exceeds 20 levels of nesting")
        if token.type == "fence" and token.map:
            start, stop = token.map
            if stop - start - 1 == len(token.content.split("\n")) - 1:
                raise MoveProofError(f"unclosed Markdown fence before move proof at line {start + 1}")
        if token.type == "html_block" and token.content.lstrip().startswith("<!--") and "-->" not in token.content:
            raise MoveProofError("unclosed HTML comment before move proof")
    return ProofDocument(lines, tokens, frozenset(block_names), front_end)


_VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
_HTML_START = re.compile(r"^\s*</?([A-Za-z][\w-]*)(?=\s|/?>|$)")


class _HtmlContainers(HTMLParser):
    """Only a conservative veto for open type-6 containers, not a Markdown reader."""

    def __init__(self, block_tags: frozenset[str]):
        super().__init__(convert_charrefs=False)
        self.block_tags = block_tags
        self.open: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.block_tags and tag not in _VOID:
            self.open.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        if self.open and self.open[-1] == tag:
            self.open.pop()

    def feed_block(self, text: str) -> None:
        mark = _HTML_START.match(text)
        if mark and mark[1].lower() in self.block_tags and mark[1].lower() not in {"pre", "script", "style", "textarea"}:
            self.feed(text)


def move_section_lines(document: ProofDocument, heading_name: str) -> list[str]:
    """Rows a section claims, including paragraphs a malformed table may turn into."""
    rows: list[str] = []
    inside = False
    headings = document.headings()
    for i, token in enumerate(document.tokens):
        if i in headings:
            inside = headings[i].title.casefold() == heading_name.casefold()
        elif inside and token.level == 0 and token.type in {"table_open", "paragraph_open"} and token.map:
            rows.extend(document.lines[slice(*token.map)])
    return rows


def move_table_rows(document: ProofDocument, heading_name: str) -> list[str]:
    """Return one top-level table's original header, delimiter and row lines."""
    rows: list[str] = []
    inside = found = in_table = False
    comment_here = dangling_comment = False
    containers = _HtmlContainers(document.block_tags)
    headings = document.headings()
    for i, token in enumerate(document.tokens):
        if i in headings:
            inside = headings[i].title.casefold() == heading_name.casefold()
            if inside and found:
                raise ValueError("more than one AC-Move-Map section")
            found |= inside
            comment_here = False
        elif token.type == "html_block" and token.level == 0:
            containers.feed_block(token.content)
        elif token.type == "table_open" and token.level == 0 and inside:
            if containers.open or comment_here or dangling_comment:
                raise ValueError("AC-Move-Map follows an open HTML block or an inline comment")
            if rows:
                raise ValueError("more than one table in AC-Move-Map")
            in_table = True
        elif in_table and token.type == "tr_open" and token.map:
            row_at = token.map[0]
            rows.append(document.lines[row_at])
            if len(rows) == 1:
                rows.append(document.lines[row_at + 1])  # table rule verified the delimiter; retain its bytes
        elif in_table and token.type == "table_close" and token.level == 0:
            in_table = False
        elif token.type == "inline" and not in_table:
            for child in token.children or ():
                if child.type == "unclosed_inline_comment":
                    dangling_comment = True
                elif child.type == "html_inline" and child.content.startswith("<!--"):
                    comment_here = True
            if inside and rows and token.map and any(line.startswith("|") for line in document.lines[slice(*token.map)]):
                raise ValueError("detached AC-Move-Map table row")
    if found and not rows:
        raise ValueError("AC-Move-Map has no top-level table")
    return rows
