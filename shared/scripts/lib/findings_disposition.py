"""Findings disposition: which findings of a campaign FINDINGS file still have no recorded answer.

Campaign dfp-generator, unit G3. A conversion campaign's findings report is a markdown file
(``.shipwright/planning/campaigns/<campaign>-FINDINGS.md``). Every finding in it gets ONE answer line:

    Disposition: <finding-id>: <value>[; <value>...]

The format is pinned in ``docs/plugin-conversion-rules.md`` ("Findings disposition format"). This module
only READS a file; it never writes, moves or rewrites one. Pure functions, stdlib only.

What is a finding: a table row whose first cell is a finding id, or a list item that starts with the id in bold
(``- **D27: ...``, ``- **D31 (...)``). An id is ``D<n>`` (the pilot's numbering) or ``F-<nn>`` / ``W-<nn>`` (finding and
weight rows of a generated campaign). A finding is CLOSED when it has exactly one ``Disposition:`` line and every
value on it is well formed; anything else (no line, two lines, an unknown value, an empty value) is OPEN. ``assigned`` (a unit or card owns it, maybe unshipped), ``deferred``
and ``operator_decisions`` list the closed findings whose answer includes ``later`` or free-text operator words, so a
blocking caller can show them apart (the text is never checked against a record; ids of units, PRs and cards are not looked up). A
``Disposition:`` line whose id is not a finding of the file is reported as ``orphans`` (a typo must not close nothing
silently). The answer's own words are never judged: only its shape.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

__all__ = ["RETIRE_REASONS", "VALUES", "Report", "analyse", "malformed_hint", "retire_findings", "titles"]

_ID = r"(?:D\d+|[FW]-\d+)"
_ROW = re.compile(rf"^\s*\|\s*({_ID})\s*\|")
_BULLET = re.compile(rf"^\s*[-*]\s+\*\*({_ID})\b")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_LINE = re.compile(rf"^\s*(?:[-*]\s+)?Disposition:\s*({_ID})\s*:\s*(.*?)\s*$")

_NOTE = r"(?:\s*\([^()]*(?:\([^()]*\)[^()]*)*\))?"      # one optional parenthetical, one level of nesting
#: The six values and the shape each must have. ``;`` separates values, so no value or note holds one.
VALUES: dict[str, re.Pattern[str]] = {
    "unit": re.compile(rf"^unit\s+[A-Za-z0-9][A-Za-z0-9._/-]*{_NOTE}$"),
    "pr": re.compile(rf"^PR\s+#\d+(?:\s*,\s*#\d+)*{_NOTE}$"),
    "accepted": re.compile(rf"^accepted{_NOTE}$"),
    "operator decision": re.compile(r"^operator decision:\s*\S.*$"),
    "card": re.compile(rf"^card\s+[A-Za-z0-9][A-Za-z0-9._-]*{_NOTE}$"),
    "later": re.compile(rf"^later{_NOTE}$"),
}


@dataclass
class Report:
    """The state of one findings file."""

    findings: list[str] = field(default_factory=list)          # in file order, each id once
    closed: list[str] = field(default_factory=list)
    open: list[str] = field(default_factory=list)              # no line, or a line with a malformed value
    malformed: dict[str, list[str]] = field(default_factory=dict)   # id -> the value texts that did not parse
    orphans: list[str] = field(default_factory=list)           # Disposition lines naming no finding of the file
    repeated_ids: list[str] = field(default_factory=list)      # an id that heads two findings (always open: one line cannot answer both)
    duplicates: list[str] = field(default_factory=list)        # findings with two or more lines (always open)
    deferred: list[str] = field(default_factory=list)          # closed findings with a ``later`` value
    assigned: list[str] = field(default_factory=list)          # closed findings handed to a ``unit`` or a ``card`` (owned, maybe not shipped)
    errors: list[str] = field(default_factory=list)            # the file could not be read in full (a fence that never closes)
    operator_decisions: list[str] = field(default_factory=list)  # closed findings answered by an ``operator decision:`` (free text)

    def as_dict(self) -> dict:
        return {"total": len(self.findings), "closed": len(self.closed), "open": list(self.open),
                "malformed": {k: list(v) for k, v in self.malformed.items()}, "orphans": list(self.orphans),
                "duplicates": list(self.duplicates), "repeated_ids": list(self.repeated_ids), "deferred": list(self.deferred),
                "operator_decisions": list(self.operator_decisions),
                "assigned": list(self.assigned), "errors": list(self.errors)}


def _values(text: str) -> list[str]:
    return [part.strip() for part in text.split(";")]


#: The four reasons a finding may be of severity ``retire`` (P17a, retire amendment); one per finding, each with evidence.
RETIRE_REASONS = {"a": "compensates a weakness the current models no longer have", "b": "duplicates a code gate or another rule",
                  "c": "never used or never fired (counts from records or transcripts)", "d": "contradicts another rule"}
_RETIRE = re.compile(r"\bSeverity:\s*retire\b\s*(?:\(([^()]*)\))?", re.IGNORECASE)
_EVIDENCE = re.compile(r"\bEvidence:\s*\S", re.IGNORECASE)


def _blocks(text: str) -> dict[str, list[str]]:
    """``{finding id: its lines}`` (the bullet or row line and everything up to the next finding), outside code fences, answer lines left out."""
    out: dict[str, list[str]] = {}
    current = ""
    fence = ""
    for raw in text.splitlines():
        fm = _FENCE.match(raw)
        if fm and not fence:
            fence = fm.group(1)
        elif fence:
            if fm and fm.group(1)[0] == fence[0] and len(fm.group(1)) >= len(fence) and not fm.group(2).strip():
                fence = ""
        elif _LINE.match(raw):
            continue
        elif m := _ROW.match(raw) or _BULLET.match(raw):
            current = m.group(1)
            out.setdefault(current, []).append(raw)
        elif current:
            out.setdefault(current, []).append(raw)
    return out


def retire_findings(text: str) -> tuple[dict[str, str], list[str]]:
    """``({finding id: reason letter}, problems)`` for the findings of severity ``retire`` (``Severity: retire (c)``).

    A retire finding proposes to strike an instruction, a gate, a test or a behaviour before the conversion converts it. It needs exactly one reason
    of ``RETIRE_REASONS`` in the parenthesis and an ``Evidence:`` line; without either it is listed in ``problems`` and not returned, so it can never
    be taken along by mistake. Whether the thing is one that must never be a candidate (a guard on an irreversible or outward action, a security
    check, something a confirmed intent element needs, a required CI check) is a judgement the code cannot make; the gate-1 text asks the operator."""
    found: dict[str, str] = {}
    problems: list[str] = []
    for fid, lines in _blocks(text).items():
        marks = [m for line in lines if (m := _RETIRE.search(line))]
        if not marks:
            continue
        if not re.fullmatch(r"F-\d{2,4}", fid):   # the retire unit is built per F-nn; a pilot-style id cannot be taken along
            problems.append(f"{fid}: only a finding named F-nn can be of severity retire")
            continue
        reason = (marks[0].group(1) or "").strip().lower()
        if len(marks) > 1:
            problems.append(f"{fid}: more than one `Severity: retire` line; a finding has one severity and one reason")
        elif reason not in RETIRE_REASONS:
            problems.append(f"{fid}: `Severity: retire` needs one reason in parentheses, a, b, c or d (for example `Severity: retire (c)`), got {reason!r}")
        elif not any(_EVIDENCE.search(line) for line in lines):
            problems.append(f"{fid}: a retire finding needs an `Evidence:` line (counts, the gate or rule it duplicates, or the rule it contradicts)")
        else:
            found[fid] = reason
    return found, problems


def malformed_hint(values: list[str]) -> str:
    """Why a value may be malformed when the cause is the separator: ``;`` splits a line into values, so one inside a parenthetical cuts the
    parenthetical in two and leaves fragments with an unbalanced bracket. Empty when no fragment looks cut."""
    cut = [v for v in values if v.count("(") != v.count(")")]
    return (f" (the fragment(s) {', '.join(repr(v) for v in cut)} look cut by a `;`: it separates values and must not appear inside a "
            "parenthetical, write `,` or `-` there)") if cut else ""


def valid_value(value: str) -> bool:
    """True when ``value`` has the shape of one of the six allowed dispositions."""
    return any(rx.match(value) for rx in VALUES.values())


def analyse(text: str) -> Report:
    """Read one findings file's text and return which findings are closed and which are open."""
    findings: list[str] = []
    seen: set[str] = set()
    repeated: list[str] = []
    answers: dict[str, list[list[str]]] = {}
    fence = ""                                                  # the opening run of ` or ~ while inside a code block
    for raw in text.splitlines():
        fm = _FENCE.match(raw)
        if fm and not fence:
            fence = fm.group(1)
            continue
        if fence:                                               # an example in a code block is not a finding or an answer
            if fm and fm.group(1)[0] == fence[0] and len(fm.group(1)) >= len(fence) and not fm.group(2).strip():
                fence = ""                                      # closes only with the same character, as long, no text after it
            continue
        m = _LINE.match(raw)
        if m:
            answers.setdefault(m.group(1), []).append(_values(m.group(2)))
            continue
        m = _ROW.match(raw) or _BULLET.match(raw)
        if m and m.group(1) not in seen:
            seen.add(m.group(1))
            findings.append(m.group(1))
        elif m and m.group(1) not in repeated:
            repeated.append(m.group(1))
    report = Report(findings=findings, repeated_ids=repeated)
    if fence:                                                # everything after the stray fence was skipped: say so, never "clean"
        report.errors.append("a code fence is never closed; the findings after it were not read")
    for fid in findings:
        lines = answers.get(fid, [])
        bad = [v for vals in lines for v in vals if not valid_value(v)]
        if len(lines) > 1:
            report.duplicates.append(fid)
        if len(lines) == 1 and not bad and fid not in repeated:
            report.closed.append(fid)
            if any(VALUES["later"].match(v) for v in lines[0]):
                report.deferred.append(fid)
            if any(VALUES["unit"].match(v) or VALUES["card"].match(v) for v in lines[0]):
                report.assigned.append(fid)
            if any(v.startswith("operator decision:") for v in lines[0]):
                report.operator_decisions.append(fid)
        else:
            report.open.append(fid)
            if bad:
                report.malformed[fid] = bad
    report.orphans = sorted(set(answers) - seen)
    return report


def titles(text: str) -> dict[str, str]:
    """``{finding id: its first line of words}`` in file order, read the same way :func:`analyse` finds findings (G7: the gate-1 document)."""
    out: dict[str, str] = {}
    fence = ""
    for raw in text.splitlines():
        fm = _FENCE.match(raw)
        if fm and not fence:
            fence = fm.group(1)
        elif fence:
            if fm and fm.group(1)[0] == fence[0] and len(fm.group(1)) >= len(fence) and not fm.group(2).strip():
                fence = ""
        elif (m := _ROW.match(raw) or _BULLET.match(raw)) and m.group(1) not in out:
            rest = raw[m.end():].split("|")[0] if raw.lstrip().startswith("|") else raw[m.end():]   # a table row: its second cell
            out[m.group(1)] = re.sub(r"\s+", " ", re.sub(r"[*`]", " ", rest)).strip(" :-.")[:160] or m.group(1)
    return out
