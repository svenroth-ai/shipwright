"""The ``## AC-Move-Map`` table: where a criterion went when its requirement was split (atomic-frs U2).

Splitting FR-01.11 moves some of its criteria into a new FR. The criterion keeps its number (``FR-01.11/AC21`` becomes
``FR-01.22/AC21``) but the FR part of its id changes, while old reports, decision notes and the append-only event log
keep naming the old id. This table is what keeps every old id resolvable, the way ``## FR-Fold-Map`` does for folded FRs::

    ## AC-Move-Map

    | Old id | New id |
    |---|---|
    | `FR-01.11/AC21` | `FR-01.22/AC21` |

Ids sit in backticks so a naive ``| FR-`` line filter (tests, scripts) never mistakes a row for a requirement row. Header cells must not start with ``ID`` (the FR-table readers treat a header whose first cell is ``ID`` as a
requirements table). Rows are append-only: a row is never edited or removed. Pure, stdlib only (ADR-045 loader safe).
"""

from __future__ import annotations

import re

__all__ = ["AC_ID", "MOVE_HEADING", "aliases", "moved_catalog", "parse_move_map", "real_moves", "render_section", "resolve_ac", "split_sources"]

MOVE_HEADING = "## AC-Move-Map"
AC_ID = re.compile(r"^FR-\d{2}\.\d{2}/AC\d{2,}$")
_HEADER = ("Old id", "New id")
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
# Consume inline escapes and complete code spans before recognising a comment
# opener. A closing backtick run must have exactly the opener's length.
_INLINE_MARK = re.compile(r"\\[<`\\]|(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)|(?P<comment><!--)")


def _comment_state(line: str, in_comment: bool) -> tuple[bool, bool]:
    """Return (line touches a comment, comment continues on the next line)."""
    offset = 0
    touched = in_comment
    while True:
        if in_comment:
            end = line.find("-->", offset)
            if end < 0:
                return True, True
            offset = end + 3
            in_comment = False
        else:
            opener = next((m for m in _INLINE_MARK.finditer(line, offset) if m.group("comment")), None)
            if opener is None:
                return touched, False
            offset = opener.end()
            touched = in_comment = True


def _proof_lines(lines: list[str]):
    fence = ""
    in_comment = False
    for line in lines:
        mark = _FENCE.fullmatch(line)
        if fence:
            if mark and mark[1].startswith(fence) and not mark[2].strip():
                fence = ""
            continue
        if not in_comment and mark and (mark[1][0] == "~" or "`" not in mark[2]):
            fence = mark[1]
            yield line  # a fence opener closes an open table
            continue
        comment_line, in_comment = _comment_state(line, in_comment)
        # Preserve a boundary rather than turning pieces of a commented line
        # into a heading or joining table rows across a hidden block.
        yield "" if comment_line else line


def parse_move_map(spec_text: str, *, strict: bool = False) -> dict[str, str]:
    """Read ``## AC-Move-Map``. Strict proof needs one complete, unambiguous table."""
    out: dict[str, str] = {}
    targets: set[str] = set()
    inside = found = closed = False
    table_rows = 0
    lines = (spec_text or "").splitlines()
    for line in (_proof_lines(lines) if strict else lines):
        if line.startswith("#"):
            inside = line.strip().lower() == MOVE_HEADING.lower()
            if strict and inside and found:
                raise ValueError("more than one AC-Move-Map section")
            found |= inside
            continue
        if not inside:
            continue
        if not line.startswith("|"):
            if strict and line.strip() and not out:
                raise ValueError("non-table text before a complete AC-Move-Map table")
            closed |= table_rows > 0  # prose may follow a complete table but cannot reopen it
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if strict:
            if closed or not line.rstrip().endswith("|") or line.count("|") != 3 or len(cells) != 2:
                raise ValueError("malformed AC-Move-Map table")
            table_rows += 1
            if table_rows == 1:
                if tuple(cells) != _HEADER:
                    raise ValueError("AC-Move-Map needs its Old id and New id header")
                continue
            if table_rows == 2:
                if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                    raise ValueError("AC-Move-Map needs a separator after its header")
                continue
            if not all(re.fullmatch(r"[^`]+|`[^`]+`", c) for c in cells):
                raise ValueError("malformed AC-Move-Map cell quoting")
        cells = [c.strip("`") for c in cells]
        if len(cells) >= 2 and AC_ID.match(cells[0]) and AC_ID.match(cells[1]):
            src, dst = cells[:2]
            if strict and (src in out or dst in targets):
                raise ValueError("ambiguous AC-Move-Map row")
            out[src] = dst
            targets.add(dst)
        elif strict:
            raise ValueError("malformed AC-Move-Map row")
    if strict and found and not out:
        raise ValueError("AC-Move-Map table has no move rows")
    return out


def resolve_ac(ac_id: str, moves: dict[str, str]) -> str:
    """Follow ``ac_id`` through the move map to where it lives now (a cycle or a missing row returns the last id reached)."""
    seen = {ac_id}
    while ac_id in moves and moves[ac_id] not in seen:
        ac_id = moves[ac_id]
        seen.add(ac_id)
    return ac_id


def real_moves(base: set[tuple[str, str]], head: set[tuple[str, str]], moves: dict[str, str]) -> dict[tuple[str, str], tuple[str, str]]:
    """``{(fr, ac) at head: (fr, ac) at base}`` for the map rows that look like what ``fr_split`` writes - THE one rule the gates share.

    A row counts only when the criterion keeps its AC number, the source is gone at head, the target did not exist at base,
    the target FR is new (absent at base) and no other source already claimed the target. Anything else (a hand-written row
    onto a living id, a renumbering, a merge into an existing FR) reads as an ordinary removal + addition, so a row cannot hide one."""
    base_frs = {fr for fr, _ in base}
    out: dict[tuple[str, str], tuple[str, str]] = {}
    for fr, ac in sorted(base):
        target = resolve_ac(f"{fr}/{ac}", moves).split("/", 1)
        new = (target[0], target[1]) if len(target) == 2 else (fr, ac)
        if new != (fr, ac) and new[1] == ac and new in head and (fr, ac) not in head and new not in base and new[0] not in base_frs and new not in out:
            out[new] = (fr, ac)
    return out


def moved_catalog(texts: dict[str, str], moves: dict[str, str]) -> dict[str, str]:
    """``texts`` (catalog keys ``FR-01.11.AC21``) re-keyed to where each criterion lives now, per ``moves`` (ids ``FR-01.11/AC21``)."""
    out = {}
    for key, text in texts.items():
        fr, _, ac = key.rpartition(".")
        out[resolve_ac(f"{fr}/{ac}", moves).replace("/", ".")] = text
    return out


def aliases(ac_key: str, moves: dict[str, str]) -> set[str]:
    """Every id the criterion ``ac_key`` (dotted, ``FR-01.11.AC21``) has ever carried or carries now, dotted, itself included."""
    fr, _, ac = ac_key.rpartition(".")
    final = resolve_ac(f"{fr}/{ac}", moves)
    ids = {a for a in {*moves, *moves.values()} if resolve_ac(a, moves) == final}
    return {a.replace("/", ".") for a in ids} | {ac_key}


def split_sources(fr_id: str, moves: dict[str, str]) -> tuple[str, ...]:
    """The requirements whose criteria an ``fr_split`` moved INTO ``fr_id`` (so their history is part of its story)."""
    return tuple(sorted({o.split("/")[0] for o, n in moves.items() if n.split("/")[0] == fr_id and o.split("/")[0] != fr_id}))


def render_section(moves: dict[str, str]) -> str:
    """The full section text for ``moves`` (ends with a newline)."""
    rows = "\n".join(f"| `{o}` | `{n}` |" for o, n in moves.items())
    return f"{MOVE_HEADING}\n\n| {_HEADER[0]} | {_HEADER[1]} |\n|---|---|\n{rows}\n"
