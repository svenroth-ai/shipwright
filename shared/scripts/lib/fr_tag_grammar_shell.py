"""``# @covers`` tags in shell test scripts (opt-in: ``traceability.shell_tests``).

A comment block containing ``# @covers FR-01.03`` (or ``FR-01.03/AC07``) binds to
the check on the line directly below it, ``check 'label' ...``. The test id is
``path::label``, the pair a JUnit ``<testcase file= name=>`` report carries. The
label must be literal text: one built from a variable cannot be matched to a
result, so it is reported as an invalid tag instead of bound. Any command name is
a check except the shell built-ins that merely take a string (``echo``, ``cd`` ...).
"""

from __future__ import annotations

import re

try:
    from .fr_tag_grammar import InvalidTag, ParseResult, TagHit, canonical_fr_ac
except ImportError:  # loaded by file path, no parent package
    from fr_tag_grammar import InvalidTag, ParseResult, TagHit, canonical_fr_ac  # type: ignore

_COVERS_RE = re.compile(r"^\s*#\s*@covers\s+(?P<ids>.+)$")
_COMMENT_RE = re.compile(r"^\s*#")
_ID_RE = re.compile(r"\bFR[\w./-]*")
# <command> 'label'  |  <command> "label without expansion"; the quotes must be the whole shell word
_CHECK_RE = re.compile(
    r"""^\s*(?!(?:echo|printf|cd|source|export|local|readonly|declare|trap|return|exit)\s)"""
    r"""[A-Za-z_][\w.-]*\s+(?:'(?P<single>[^']+)'|"(?P<double>[^"$`\\]+)")(?=\s|;|$)""")


def _label(check: re.Match | None) -> str | None:
    return (check.group("single") or check.group("double")) if check else None


def check_lines(source: str) -> list[tuple[str, str]]:
    """``(label, command)`` for every check line, tagged or not. ``command`` is the
    whole command (``\\`` continuations joined, whitespace collapsed) without its
    label, so a renamed or moved check can be recognised as the same one."""
    out: list[tuple[str, str]] = []
    lines = iter(source.splitlines())
    for line in lines:
        if _COMMENT_RE.match(line):  # Bash does not continue a comment over a trailing backslash
            continue
        while line.endswith("\\"):
            line = line[:-1] + " " + next(lines, "")
        check = _CHECK_RE.match(line)
        if check:
            out.append((_label(check), " ".join((line[:check.end()].split()[0] + " " + line[check.end():]).split())))
    return out


def parse_shell(source: str, path: str = "") -> ParseResult:
    hits: list[TagHit] = []
    invalid: list[InvalidTag] = []
    pending: list[str] = []
    number = 0
    for number, line in enumerate(source.splitlines(), 1):
        covers = _COVERS_RE.match(line)
        if covers:
            pending += _ID_RE.findall(covers.group("ids"))
            continue
        if _COMMENT_RE.match(line):
            continue
        label = _label(_CHECK_RE.match(line))
        for raw in pending:
            parsed = canonical_fr_ac(raw)
            where = f"{path}::{label}" if label else f"{path}::line {number}"
            if not parsed:
                invalid.append(InvalidTag(raw=raw, test=where))
            elif not label:
                invalid.append(InvalidTag(raw=raw, test=where, reason="no_literal_check_label"))
            else:
                hits.append(TagHit(parsed[0], f"{path}::{label}", "covers_comment", raw, parsed[1]))
        pending = []
    invalid += [InvalidTag(raw=raw, test=f"{path}::line {number}", reason="no_literal_check_label")
                for raw in pending]
    return ParseResult(tuple(hits), tuple(invalid))
