"""Retention stubs for ``scripts/repair_decision_log.py`` (maintainer tool, not shipped).

A stub keeps the heading and the fields its readers use. A field is whatever
``lib/adr_entries`` reads as one, in any spelling it accepts, so the tool and the
parser cannot disagree about what a line says; a kept field that wraps onto a
second line refuses the item instead of losing the rest.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "shared" / "scripts"))

# Private names of the parser, imported on purpose: its rules are the only ones.
from lib.adr_entries import (  # noqa: E402
    _DATE_FIELD_RE, _FENCE_RE, _SUPERSEDES_RE, STATUS_RE, SUPERSEDED_BY_RE, Entry, _field_re, id_key,
    parse_entries, successors,
)

FINISHED_WORK = ("split", "baseline", "wrap-up", "clarify", "upkeep")
_LINKS = (SUPERSEDED_BY_RE, _SUPERSEDES_RE)
_COMMIT_RE = _field_re("Commit")
#: What readers still need from a stub: supersession, the index (date), the plan
#: and build gates (Section), F11 and the WebUI (Run-ID), the long-form record
#: (Details) and a recorded commit hash.
_KEPT = (*_LINKS, _DATE_FIELD_RE, _field_re("Section"), _field_re("Run-ID"), _field_re("Details"), _COMMIT_RE)
_HASH = re.compile(r"[\s`*]*[0-9a-f]{7,40}\b")
#: A line that opens something new, so it does not continue the field above it.
_NEW_BLOCK = re.compile(r"^(?:[-*]\s|#|\*\*)")


class PlanError(ValueError):
    """The plan cannot be applied to this log. Nothing was written."""


def one(content: str, ref: str) -> tuple[int, Entry]:
    found = [(i, e) for i, e in enumerate(parse_entries(content)) if e.key == id_key(ref)]
    if len(found) != 1:
        raise PlanError(f"{ref} appears {len(found)} times as an entry of the log, expected once")
    return found[0]


def eol_of(line: str) -> str:
    return "\r\n" if line.endswith("\r\n") else "\n"


def is_stub(entry: Entry) -> bool:
    """Retired and only fields are left, so two stubs may well read alike."""
    return entry.status in ("superseded", "deprecated") and all(
        any(p.match(t) for p in (STATUS_RE, *_KEPT))
        for _, t in entry.body if t.strip() not in ("", "---"))


def _status_for(content: str, entry: Entry, klass: str) -> str:
    if klass == "superseded":
        if entry.status != "superseded" or not entry.superseded_by:
            raise PlanError(f"stubs: the log does not mark {entry.ref} superseded; link it first or keep its body")
        return "superseded"
    if klass not in FINISHED_WORK:
        raise PlanError(f"stubs: unknown class {klass!r}, expected superseded or one of {FINISHED_WORK}")
    entries = parse_entries(content)
    if successors(entries).get(entry.key) or entry.status not in ("", "accepted", "deprecated"):
        raise PlanError(f"stubs: {entry.ref} is not in force; class {klass} is for a record of finished work")
    named_by = [e.ref for e in entries
                if e.key != entry.key and entry.key in [id_key(r) for r in e.superseded_by if r[:4] == "ADR-"]]
    if entry.supersedes or named_by:
        raise PlanError(f"stubs: {entry.ref} replaces an earlier decision {named_by}, so it is a decision")
    return "deprecated"


def _kept_lines(entry: Entry) -> list[str]:
    kept: list[str] = []
    for pos, (at, text) in enumerate(entry.body):
        if not any(p.match(text) for p in _KEPT):
            continue
        commit = _COMMIT_RE.match(text)
        if commit and not _HASH.match(commit["value"]):
            continue
        below = entry.body[pos + 1] if pos + 1 < len(entry.body) else (None, "")
        if below[0] == at + 1 and below[1].strip() not in ("", "---") and not _NEW_BLOCK.match(below[1]):
            raise PlanError(f"stubs: {entry.ref} has a field that wraps onto the next line: {text!r}")
        kept.append(text)
    return kept


def stub_entry(content: str, ref: str, klass: str) -> str:
    _, entry = one(content, ref)
    lines = content.splitlines(keepends=True)
    if any(_FENCE_RE.match(line) for line in lines[entry.start:entry.end]):
        raise PlanError(f"stubs: {entry.ref} holds a code block; read it and keep it")
    if any("Plan Design Decision" in t for _, t in entry.body):
        raise PlanError(f"stubs: {entry.ref} is a plan design decision; its text de-duplicates the next recording")
    status = _status_for(content, entry, klass)
    kept = _kept_lines(entry)
    end = entry.end
    while end > entry.start + 1 and lines[end - 1].strip() in ("", "---"):
        end -= 1
    eol = eol_of(lines[entry.start] if lines[entry.start].endswith("\n") else lines[0])
    first = [t for t in kept if any(p.match(t) for p in _LINKS)]
    block = [f"- **Status:** {status}", *first, *(t for t in kept if t not in first)]
    heading = lines[entry.start].rstrip("\r\n") + eol
    return "".join(lines[:entry.start] + [heading] + [line + eol for line in block] + lines[end:])
