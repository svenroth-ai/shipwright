"""Wording and placement of an inbox rule: pure functions of ``lib.doc_inbox`` (agent-docs B1)."""

from __future__ import annotations

import re
from pathlib import Path

from .agent_doc_budget import ENTRY_MAX_CHARS, entry_date
from .doc_bullets import Bullet, has_control

RULES_HEADING = "## Rules"
# Sections a release must never write into: the old dated lists and the generated profile block.
CLOSED_SECTIONS = ("architecture updates", "convention updates", "learnings", "architecture rules")

_PATH_TOKEN = re.compile(r"`([\w.\-]+(?:/[\w.\-]+)+\.[A-Za-z]{1,6})`")
_CHECKABLE = re.compile(r"\b(tests?|checks?|gates?|lint(?:er)?|hooks?|verifiers?|guards?)\b", re.IGNORECASE)
_POINTER = re.compile(r"\s*\[?→\s*(?:decision_log|archive|ADR|iterate-|run_id)[^→]*$")
_DATED_GROUP = re.compile(r"\(([^()]*?\d{4}-\d{2}-\d{2}[^()]*)\)")
_RUN_ID = re.compile(r"iterate-\d{4}-\d{2}-\d{2}-[\w-]+")
_BARE_DATE = re.compile(r" ?\(\d{4}-\d{2}-\d{2}\)")
_DATED_LINK = re.compile(r"\[([^\]]*)\]\(([^()]*\d{4}-\d{2}-\d{2}[^()]*)\)")
_SECTION_STOP = re.compile(r"^## (?:[^\n]*(?:Updates|Learnings)\s*$|Imported from )", re.IGNORECASE)


class InboxError(ValueError):
    """An answer cannot be recorded (unknown note, unknown answer, unusable text or section)."""


def rule_text(bullet: Bullet) -> str:
    """The note without its anchor, date, impact word and pointer: the default rule wording."""
    body = bullet.text[2:].strip()
    body = re.sub(r"^\*\*[^*]+\*\*\s*", "", body)
    body = re.sub(r"^\([^)]*\d{4}-\d{2}-\d{2}[^)]*\):?\s*", "", body)
    body = re.sub(r"^(?:Component|Data-flow|Convention) — ", "", body)
    if bullet.target == "learnings":
        body = re.sub(r"^[\w /\-]{1,30} — ", "", body)
    return _POINTER.sub("", body).strip() or bullet.text[2:].strip()


def undated(text: str) -> str:
    """``text`` without a parenthesised date, which the agent docs refuse; an undated text is returned as it is. A
    bare date goes, a run id stays as a ``[-> ...]`` pointer, a dated link keeps its target as code, other words move
    into square brackets; where parentheses are nested or unbalanced, all of them do."""
    def keep(match: re.Match) -> str:
        inner = match.group(1).strip()
        return f"[-> {inner}]" if _RUN_ID.fullmatch(inner) else f"[{inner}]"
    def dated(line: str) -> bool:  # the added ")": a mark appended later must not close an open group
        return entry_date(f"- {line})") is not None
    if not dated(text):
        return text
    text = _DATED_LINK.sub(r"\1 `\2`", text)
    text = _DATED_GROUP.sub(keep, _BARE_DATE.sub("", text)).strip()
    return text if not dated(text) else text.replace("(", "[").replace(")", "]")


def propose(project_root: Path, bullet: Bullet) -> tuple[str, str]:
    """A deterministic first suggestion. It is a hint for the person answering, never an answer."""
    named = _PATH_TOKEN.findall(bullet.text)
    if named and not any((Path(project_root) / p).exists() for p in named):
        return "delete", "every file it names is gone"
    if re.search(r"\bconstitution\b", bullet.text, re.IGNORECASE):
        return "constitution", "it talks about the constitution"
    if _CHECKABLE.search(bullet.text):
        return "check", "it names a test or check, so code may be able to hold it"
    return "rule", "no cheaper handling was detected"


def check_rule_text(text: str) -> str:
    """One line, within budget, no control characters, no HTML comment delimiters (they could open or
    close a generated block)."""
    text = text.replace("\t", " ")
    if has_control(text.strip()) or len(text.strip()) > ENTRY_MAX_CHARS or "<!--" in text or "-->" in text:
        raise InboxError(f"the rule text is one line of at most {ENTRY_MAX_CHARS} chars without control "
                         "characters or HTML comment marks")
    return " ".join(text.split())


def check_section(section: str) -> str:
    """The heading a rule goes under (default ``## Rules``); the closed sections are refused."""
    heading = section.strip() or RULES_HEADING
    closed = heading[3:].strip().lower() in CLOSED_SECTIONS or _SECTION_STOP.match(heading + " ")
    if not heading.startswith("## ") or has_control(heading) or closed:
        raise InboxError(f"a rule cannot go under {heading!r}: use a '## ' heading that is not an update list")
    return heading


def add_rule_line(text: str, heading: str, line: str) -> str:
    """``text`` with ``line`` at the end of ``heading``'s section (section created before the update
    lists when absent). Unchanged when the exact line is already there."""
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True)
    if any(ln.rstrip("\r\n") == line for ln in lines):
        return text
    own = next((i for i, ln in enumerate(lines) if ln.startswith("## Imported from ")), len(lines))  # not ours to edit
    start = next((i for i, ln in enumerate(lines[:own]) if ln.strip() == heading), None)
    if start is None:
        at = next((i for i, ln in enumerate(lines) if _SECTION_STOP.match(ln)), len(lines))
        head = "".join(lines[:at]).rstrip("\r\n")
        tail = "".join(lines[at:])
        block = heading + eol + eol + line + eol
        return (head + eol + eol if head else "") + block + (eol + tail if tail else "")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    at = end
    while at > start + 1 and not lines[at - 1].strip():
        at -= 1
    if not lines[at - 1].endswith(("\n", "\r")):
        lines[at - 1] += eol
    lead = [eol] if at == start + 1 else []
    return "".join(lines[:at] + lead + [line + eol] + lines[at:])
