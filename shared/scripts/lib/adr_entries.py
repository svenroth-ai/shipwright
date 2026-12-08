#!/usr/bin/env python3
"""The entries of ``decision_log.md`` and which of them replace which.

One reading of the log for the users that must agree on which decisions are in
force: the writers (``lib/adr_supersede``), the index
(``lib/decision_log_index``) and the ``Superseded-by`` field that
``lib/adr_headers`` hands to check F3.

Line-anchored and fence-aware: a field is a line of its own
(``- **Status:** ...``), never a phrase inside a sentence, and nothing inside a
code fence is an entry or a field.
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass

_FENCE_RE = re.compile(r"^ {0,3}(?P<fence>`{3,}|~{3,})")
_COMPACT_RE = re.compile(r"^ {0,3}### (?P<kind>ADR|DR)-(?P<num>\d+[a-z]?):?\s*(?:[—–-]\s+)?(?P<title>.*?)\s*$")
_VERBOSE_RE = re.compile(
    r"^## (?P<kind>ADR)-(?P<num>\d+) \| (?P<date>.+?) \| (?P<title>.+?) \| Commit .+$"
)
_HEADING_RE = re.compile(r"^ {0,3}(?P<level>#{1,6})\s")
#: Field names used as sub-headings: part of the entry even at its heading's level.
_SUBSECTION_RE = re.compile(
    r"^ {0,3}#{3,6}\s+(?:Status|Date|Context|Decision|Consequences|Rationale|Rejected|Alternatives)\s*:?\s*$",
    re.IGNORECASE,
)
#: ``ADR-1``, ``ADR-1, ADR-2`` or ``ADR-1 and ADR-2``: the leading list only, so a
#: trailing "see ADR-9" never becomes a second target.
_ID_LIST = r"ADR-\d+(?:\s*(?:,|and)\s*ADR-\d+)*"
_ID_LIST_RE = re.compile(rf"^\**\s*(?P<ids>{_ID_LIST})", re.IGNORECASE)
_TITLE_MARKER_RE = re.compile(rf"\(supersedes\s+(?P<ids>{_ID_LIST})[^)]*\)", re.IGNORECASE)
ID_RE = re.compile(r"ADR-(\d+)", re.IGNORECASE)
_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
#: A template placeholder in ``Superseded-by`` says nothing replaces the entry.
_NO_VALUE_RE = re.compile(r"^[\s*_`()\[\]]*(?:none|n\s*/\s*a|[-–—]+)?[\s*_`()\[\].]*$", re.IGNORECASE)
#: An entry in one of these states was never in force, so it replaces nothing.
_NEVER_IN_FORCE = ("rejected", "proposed")

#: Status words that take a decision out of force.
RETIRED_STATUSES = ("superseded", "deprecated", "rejected")
STATUS_WORDS = ("proposed", "accepted") + RETIRED_STATUSES


def _field_re(name: str, bare_only_if: str = "") -> re.Pattern[str]:
    return re.compile(
        rf"^[ \t]*(?:[-*][ \t]+)?(?:\*\*{name}:\*\*|\*\*{name}\*\*[ \t]*:|{name}:{bare_only_if})"
        rf"[ \t]*(?P<value>.*?)\s*$",
        re.IGNORECASE,
    )


#: Without bold, a link line counts only when ids are all it says (plus a note in
#: parentheses), so "Supersedes: ADR-1 was considered." is prose.
_BARE_IDS = rf"(?=[ \t]*{_ID_LIST}[ \t]*(?:[.;]?[ \t]*$|\())"


#: A bold ``Status`` label is always the field. Without bold, only a line whose
#: value IS a status counts, so "Status: rejected requests get 429" is prose.
STATUS_RE = re.compile(
    r"^[ \t]*(?:[-*][ \t]+)?(?:\*\*Status:\*\*|\*\*Status\*\*[ \t]*:|Status:"
    r"(?=[ \t]*(?:proposed|accepted|rejected|superseded|deprecated)(?:[ \t]*$|[ \t]*[(.,;]|[ \t]+by\b)))"
    r"[ \t]*(?P<value>.*?)\s*$",
    re.IGNORECASE,
)
SUPERSEDED_BY_RE = _field_re("Superseded[- ]by", _BARE_IDS)
_SUPERSEDES_RE = _field_re("Supersedes", _BARE_IDS)
_DATE_FIELD_RE = _field_re("Date")
#: ``**Status**`` or ``### Status`` on a line of its own, the value below it.
STATUS_SECTION_RE = re.compile(r"^[ \t]*(?:\*\*Status\*\*|#{3,6}[ \t]+Status)[ \t]*:?\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class Entry:
    kind: str                      # "ADR" or "DR"
    num: str                       # the heading's own digits ("007", "045b")
    title: str
    start: int                     # 0-based heading line
    end: int                       # first line after the entry
    body: tuple[tuple[int, str], ...]  # (line index, text) outside code fences
    heading_date: str = ""

    @property
    def ref(self) -> str:
        return f"{self.kind}-{self.num}"

    @property
    def key(self) -> tuple[str, str]:
        return (self.kind, _norm(self.num))

    def values(self, pattern: re.Pattern[str]) -> list[str]:
        return [m.group("value") for _, line in self.body if (m := pattern.match(line))]

    @property
    def status(self) -> str:
        """First word of the entry's ``Status``, lowercase; ``""`` when unstated."""
        for pos, (_, line) in enumerate(self.body):
            m = STATUS_RE.match(line)
            if m:
                return first_word(m.group("value"))
            if STATUS_SECTION_RE.match(line):
                below = next((t for _, t in self.body[pos + 1:] if t.strip()), "")
                return first_word(below)
        return ""

    @property
    def date(self) -> str:
        for value in self.values(_DATE_FIELD_RE) + [self.heading_date]:
            found = _DATE_RE.search(value)
            if found:
                return found.group(0)
        return ""

    @property
    def superseded_by(self) -> tuple[str, ...]:
        """Ids named by ``Superseded-by`` lines. A line that names something other
        than an ``ADR-N`` is returned as its raw text, so F3 reports it; a
        placeholder (empty, none, n/a, dashes) counts as no field."""
        out: list[str] = []
        for value in self.values(SUPERSEDED_BY_RE):
            if not _NO_VALUE_RE.match(value):
                out += _ids(value) or [value]
        return tuple(out)

    @property
    def supersedes(self) -> tuple[str, ...]:
        """Ids from ``Supersedes`` lines plus the legacy title marker."""
        out = [i for value in self.values(_SUPERSEDES_RE) for i in _ids(value)]
        marker = _TITLE_MARKER_RE.search(self.title)
        if marker:
            out += [f"ADR-{n}" for n in ID_RE.findall(marker.group("ids"))]
        return tuple(out)


def has_supersede_marker(title: str) -> bool:
    """Whether a title retires an earlier decision by itself: ``(supersedes ADR-N)``."""
    return _TITLE_MARKER_RE.search(title) is not None


def _norm(num: str) -> str:
    return num.lstrip("0") or "0"


def first_word(value: str) -> str:
    found = re.search(r"[A-Za-z]+", re.sub(r"~~.*?~~", "", value))  # struck-through text is withdrawn
    return found.group(0).lower() if found else ""


def _ids(value: str) -> list[str]:
    listed = _ID_LIST_RE.match(value.strip())
    return [f"ADR-{n}" for n in ID_RE.findall(listed.group("ids"))] if listed else []


def id_key(ref: str) -> tuple[str, str]:
    kind, _, num = ref.upper().partition("-")
    return (kind, _norm(num.lower()))


def parse_entries(content: str) -> list[Entry]:
    """Every decision entry of the log, in file order (parsed once per content)."""
    return list(_parse(content))


@functools.lru_cache(maxsize=4)
def _parse(content: str) -> tuple[Entry, ...]:
    """Read the log.

    An entry ends at the next entry heading or the next heading of its own level
    or higher. Both heading forms are read (``### ADR-N: Title`` / ``### DR-N``
    and the older ``## ADR-N | date | section | Commit x``).
    """
    lines = content.splitlines()
    outside: list[bool] = []
    fence = ""
    for line in lines:
        mark = _FENCE_RE.match(line)
        run = mark.group("fence") if mark else ""
        if fence:
            outside.append(False)
            if run and run[0] == fence[0] and len(run) >= len(fence):
                fence = ""
        else:
            outside.append(not run)
            fence = run

    heads: list[tuple[int, int, re.Match[str]]] = []
    for i, line in enumerate(lines):
        if not outside[i]:
            continue
        compact = _COMPACT_RE.match(line)
        verbose = None if compact else _VERBOSE_RE.match(line)
        if compact or verbose:
            heads.append((i, 3 if compact else 2, compact or verbose))

    entries: list[Entry] = []
    for pos, (start, level, match) in enumerate(heads):
        limit = heads[pos + 1][0] if pos + 1 < len(heads) else len(lines)
        end = limit
        for i in range(start + 1, limit):
            heading = _HEADING_RE.match(lines[i]) if outside[i] else None
            if heading and len(heading.group("level")) <= level and not _SUBSECTION_RE.match(lines[i]):
                end = i
                break
        entries.append(Entry(
            kind=match.group("kind"), num=match.group("num"), title=match.group("title").strip(),
            start=start, end=end,
            body=tuple((i, lines[i]) for i in range(start + 1, end) if outside[i]),
            heading_date=match.groupdict().get("date") or "",
        ))
    return tuple(entries)


def successors(entries: list[Entry]) -> dict[tuple[str, str], list[str]]:
    """``{entry key: [refs that replace it]}`` from both sides of the link.

    The replaced entry's own ``Superseded-by`` counts wherever the successor
    sits. A ``Supersedes`` field or title marker counts only from an entry
    BELOW its target in the file, so a mis-numbered earlier entry cannot retire
    a later one, and never from a rejected or proposed entry.
    """
    position = {e.key: i for i, e in enumerate(entries)}
    out: dict[tuple[str, str], list[str]] = {}

    def add(key: tuple[str, str], ref: str) -> None:
        refs = out.setdefault(key, [])
        if id_key(ref) not in [id_key(r) for r in refs]:
            refs.append(ref)

    for entry in entries:
        for ref in entry.superseded_by:
            if ID_RE.fullmatch(ref):
                add(entry.key, ref)
    for i, entry in enumerate(entries):
        if entry.status in _NEVER_IN_FORCE:
            continue
        for ref in entry.supersedes:
            key = id_key(ref)
            if key == entry.key or position.get(key, -1) >= i:
                continue
            add(key, entry.ref)
    return out
