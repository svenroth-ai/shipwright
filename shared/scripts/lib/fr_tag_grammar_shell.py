"""``# @covers`` tags in shell test scripts (opt-in: ``traceability.shell_tests``).

A comment block containing ``# @covers FR-01.03`` (or ``FR-01.03/AC07``) binds to
the check on the line directly below it, ``check 'label' ...``. The test id is
``path::label``, the pair a JUnit ``<testcase file= name=>`` report carries. The
label must be literal text: one built from a variable cannot be matched to a
result, so it is reported as an invalid tag instead of bound.
"""

from __future__ import annotations

import re

try:
    from .fr_tag_grammar import InvalidTag, ParseResult, TagHit, canonical_fr_ac
except ImportError:  # loaded by file path, no parent package
    from fr_tag_grammar import InvalidTag, ParseResult, TagHit, canonical_fr_ac  # type: ignore

SHELL_SUFFIXES = (".sh",)

_COVERS_RE = re.compile(r"^\s*#\s*@covers\s+(?P<ids>.+)$")
_COMMENT_RE = re.compile(r"^\s*#")
_ID_RE = re.compile(r"\bFR[\w./-]*")
# <command> 'label'  |  <command> "label without expansion"
_CHECK_RE = re.compile(r"""^\s*[A-Za-z_][\w.-]*\s+(?:'(?P<single>[^']+)'|"(?P<double>[^"$`\\]+)")""")


def parse_shell(source: str, path: str = "") -> ParseResult:
    hits: list[TagHit] = []
    invalid: list[InvalidTag] = []
    pending: list[str] = []
    for line in source.splitlines():
        covers = _COVERS_RE.match(line)
        if covers:
            pending += _ID_RE.findall(covers.group("ids"))
            continue
        if _COMMENT_RE.match(line):
            continue
        check = _CHECK_RE.match(line)
        label = (check.group("single") or check.group("double")) if check else None
        for raw in pending:
            parsed = canonical_fr_ac(raw)
            if not parsed:
                invalid.append(InvalidTag(raw=raw, test=f"{path}::{label}" if label else ""))
            elif not label:
                invalid.append(InvalidTag(raw=raw, reason="no_literal_check_label"))
            else:
                hits.append(TagHit(parsed[0], f"{path}::{label}", "covers_comment", raw, parsed[1]))
        pending = []
    invalid += [InvalidTag(raw=raw, reason="no_literal_check_label") for raw in pending]
    return ParseResult(tuple(hits), tuple(invalid))
