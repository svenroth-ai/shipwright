"""Parser for the AI-owned ``## Scenario paths`` table in a ``spec.md`` (intent pyramid, U1b).

The link from a key scenario (human text in ``intent.md``) to the FRs it passes
through lives on the AI side, so a mechanical FR split never touches the human
file (brief rev 11, section 3)::

    ## Scenario paths

    | SCN | FRs it passes |
    |---|---|
    | SCN-01 | FR-01.02, FR-01.05 |

One row per scenario; the FR cell is a comma, semicolon or space separated list.
A scenario may appear in several specs (the path crosses splits) and in several
rows: ``collect`` merges them.

The parser reports tokens verbatim and judges none: whether an SCN id or an FR id
is real is a cross-file question that audit group P answers. Pure, stdlib-only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
_TOKEN_SPLIT_RE = re.compile(r"[,;\s]+")
_HEADER_CELL_RE = re.compile(r"(?i)(scn|scenarios?)( id)?s?$")
_PAREN_RE = re.compile(r"\([^)]*\)")
_SEPARATOR_CELL_RE = re.compile(r"^:?-{2,}:?$|^$")
SECTION_TITLE = "scenario paths"


@dataclass(frozen=True)
class ScenarioPath:
    """One table row: the scenario cell and the FR tokens of its path (0-based source line)."""

    scn: str
    frs: tuple[str, ...]
    lineno: int


def _cells(line: str) -> list[str]:
    inner = line.strip()
    inner = inner[1:] if inner.startswith("|") else inner
    inner = inner[:-1] if inner.endswith("|") else inner
    return [c.strip() for c in inner.split("|")]


def id_tokens(cell: str) -> tuple[str, ...]:
    """The ids of a cell: parenthesised remarks and backticks dropped, split on commas, semicolons and spaces."""
    return tuple(t for t in _TOKEN_SPLIT_RE.split(_PAREN_RE.sub(" ", cell).replace("`", "")) if t)


def parse_scenario_paths(content: str) -> list[ScenarioPath]:
    """Every row of every ``Scenario paths`` section of a spec body, in file order.

    A row whose first cell is a header word (``SCN``, ``Scenario``) and the alignment row are skipped; the section ends at the next heading of the same or a higher level.
    Fenced code blocks are skipped; a parenthesised remark in the FR cell, e.g. ``FR-01.02 (login)``,
    is not a token. A row with fewer than two cells is a scenario with an empty path.
    """
    rows: list[ScenarioPath] = []
    level = 0          # heading level of the open section, 0 = none
    fenced = False
    for lineno, line in enumerate(content.lstrip("\ufeff").splitlines()):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        heading = _HEADING_RE.match(line)
        if heading:
            depth = len(heading.group(1))
            if heading.group(2).strip().lower() == SECTION_TITLE:
                level = depth
            else:
                level = 0     # any following heading ends the section, whatever its level
            continue
        if not level:
            continue
        if not line.strip().startswith("|"):
            continue
        cells = _cells(line)
        if all(_SEPARATOR_CELL_RE.match(c) for c in cells):
            if rows and rows[-1].lineno == lineno - 1:
                rows.pop()             # the row right above an alignment row is the header, however it is worded
            continue
        if _HEADER_CELL_RE.match(cells[0]):
            continue                   # a header worded as one (also covers a table without an alignment row)
        frs = id_tokens(cells[1]) if len(cells) > 1 else ()
        ids = id_tokens(cells[0])   # the SCN cell reads like the FR and CAP cells; several tokens stay raw so P5 reports them
        rows.append(ScenarioPath(scn=ids[0] if len(ids) == 1 else cells[0], frs=frs, lineno=lineno))
    return rows


def collect(rows: list[ScenarioPath]) -> dict[str, list[str]]:
    """SCN token -> its FR tokens across all rows (first-seen order, no repeats)."""
    merged: dict[str, list[str]] = {}
    for row in rows:
        known = merged.setdefault(row.scn, [])
        known.extend(fr for fr in row.frs if fr not in known)
    return merged


__all__ = ["ScenarioPath", "collect", "id_tokens", "parse_scenario_paths"]
