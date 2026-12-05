"""Markdown for the intent report: page one of the dashboard, the folds and the footer.

Intent pyramid U6b (brief section 6b): the first line of a report is one plain sentence with
the verdict and its caveat; gaps come before passes; detail goes into ``<details>``; build
metadata goes in a footer. **Page one** is every line of ``dashboard.md`` before
:data:`PAGE_ONE_MARKER`; the renderer is handed a line budget and keeps to it by construction
(fewer attention lines first, then only the capabilities that carry gaps, the full table folded
behind the marker), and a test pins the real number on this repository.

No facts are computed here: every number comes from ``intent_report.build_report``.
"""

from __future__ import annotations

from .intent_report import CROSS_CHECK_STALE_DAYS, PAGE_ONE_MAX_LINES, REPORT_VERSION

PAGE_ONE_MARKER = "<!-- intent-report:page-one-end -->"
_ATTENTION_CAP = 5
_IDS_SHOWN = 3
#: heading, blank, grade line, blank, verdict, blank (6), the table's two header lines, the blank after the table
_FIXED_LINES = 9
#: the attention block around its items: a heading line, a blank, and the blank after the last item
_ATTENTION_FRAME = 3


def _cell(text: object) -> str:
    from markdown_table import escape_cell  # noqa: PLC0415 - shared/scripts is on sys.path (compliance_report)

    return escape_cell(text)


def _label(cap: dict) -> str:
    return f"{cap['id']} {cap['name']}".strip()


def verdict_sentence(report: dict) -> str:
    """The one plain sentence under the grade line."""
    if not report["applicable"]:
        return f"**No capability table: {str(report['reason']).rstrip('.')}.**"
    s = report["summary"]
    loose = report["unassigned"]["frs_total"] - report["unassigned"]["frs_tested"]
    tail = (f" {loose} requirement{'s' if loose != 1 else ''} outside any declared capability "
            f"{'are' if loose != 1 else 'is'} not tested.") if loose else ""
    no_path = s.get("scenarios_without_path", 0)
    if no_path:
        tail += f" {no_path} key scenario{'s' if no_path != 1 else ''} {'have' if no_path != 1 else 'has'} no path through any requirement."
    if not s["capabilities"]:
        return f"**intent.md declares no capabilities yet.{tail}**"
    n, clear = s["capabilities"], s["capabilities_clear"]
    if clear == n:
        return f"**All {n} capabilities have every scenario proven and every requirement tested.{tail}**"
    left = n - clear
    return (f"**{clear} of {n} capabilities have every scenario proven and every requirement tested; "
            f"{left} {'needs' if left == 1 else 'need'} attention.{tail}**")


def _ids(gaps: list[dict]) -> str:
    shown = ", ".join(g["id"] for g in gaps[:_IDS_SHOWN])
    return shown + (f", +{len(gaps) - _IDS_SHOWN} more" if len(gaps) > _IDS_SHOWN else "")


def attention_line(cap: dict) -> str:
    """One line per capability with gaps: what is untested, what is unproven, what has no scenario."""
    parts = []
    frs = [g for g in cap["gaps"] if g["kind"] == "fr"]
    scn = [g for g in cap["gaps"] if g["kind"] == "scenario"]
    if frs:
        parts.append(f"{len(frs)} of {cap['frs_total']} requirements not tested ({_ids(frs)})")
    if scn:
        parts.append(f"{len(scn)} scenario{'s' if len(scn) != 1 else ''} not proven ({_ids(scn)})")
    if any(g["kind"] == "no_scenario" for g in cap["gaps"]):
        parts.append("no key scenario passes through it")
    return f"- **{_cell(_label(cap))}**: {'; '.join(parts)}"


def _table(caps: list[dict], unassigned: dict, *, pending: int = 0) -> list[str]:
    lines = ["| Capability | Scenarios proven | FRs covered | Open gaps |", "|---|---|---|---|"]
    for c in caps:
        lines.append(f"| {_cell(_label(c))} | {c['scenarios_proven']} of {c['scenarios_total']} "
                     f"| {c['frs_tested']} of {c['frs_total']} | {c['open_gaps']} |")
    if unassigned["frs_total"]:
        lines.append(f"| Unassigned (no capability in the FR table) | n/a "
                     f"| {unassigned['frs_tested']} of {unassigned['frs_total']} | {unassigned['frs_total'] - unassigned['frs_tested']} |")
    if pending:
        lines.append(f"| _{pending} more in the folded table below_ | | | |")
    return lines


def fold(title: str, lines: list[str]) -> list[str]:
    """Wrap a block in ``<details>``; an empty block yields nothing."""
    if not lines:
        return []
    return ["<details>", f"<summary>{title}</summary>", "", *lines, "", "</details>", ""]


def page_one(report: dict, budget: int) -> tuple[list[str], list[str]]:
    """``(lines of the section, lines to fold behind the marker)`` within ``budget`` lines.

    Order of what gives way when the budget is short: the attention list shrinks first, then
    goes; then the table shows only the capabilities with the most open gaps and the full table
    is folded. The heading, grade line and verdict sentence always stay.
    """
    head = ["## Intent Report", "", f"> **{report['grade']['line']}**", "", verdict_sentence(report), ""]
    if not report["applicable"] or not report["capabilities"]:
        return head, []
    caps, loose = report["capabilities"], report["unassigned"]
    extra = 1 if loose["frs_total"] else 0
    ranked = sorted((c for c in caps if c["open_gaps"]), key=lambda c: (-c["open_gaps"], c["id"]))
    avail = budget - _FIXED_LINES - len(caps) - extra
    fold_rows: list[str] = []
    table_caps, pending, room = caps, 0, max(avail - _ATTENTION_FRAME, 0)
    if avail < 0:                                     # not even the table fits: the gap-bearing rows only, the rest folded
        shown = max(budget - _FIXED_LINES - extra - 1, 0)         # -1: the "more in the folded table" row
        table_caps = (ranked + [c for c in caps if not c["open_gaps"]])[:shown]
        pending = len(caps) - len(table_caps)
        fold_rows = _table(caps, loose)
        room = 0
    items = ranked[:min(_ATTENTION_CAP, room)]
    out = [*head, *_table(table_caps, loose, pending=pending), ""]
    if items:
        more = f" ({len(items)} of {len(ranked)} shown)" if len(ranked) > len(items) else ""
        out += [f"**Needs attention**{more}", "", *[attention_line(c) for c in items], ""]
    return out, fold_rows


def footer_lines(report: dict) -> list[str]:
    """The build metadata, last in the file; without an intent it only says what still holds."""
    if not report["applicable"]:
        return ["---", "", "_No capability table and no `intent-report.json`: the grade line is computed from the control "
                f"dimensions and the committed audit record, and a cross-check older than {CROSS_CHECK_STALE_DAYS} days is "
                f"called stale. Page one is everything before the page-one marker, at most {PAGE_ONE_MAX_LINES} lines._", ""]
    return [
        "---",
        "",
        f"_Intent report v{REPORT_VERSION}, computed by code from `intent.md`, the FR tables' `Capability` column, "
        "the `## Scenario paths` tables, each requirement's RTM status, the control-grade dimensions and the committed audit record; "
        "machine-readable twin `intent-report.json` (shape `shared/schemas/intent_report.schema.json`). "
        "Covered = status Tested in the traceability matrix; a scenario is proven when every requirement on "
        "its path is Tested; an open gap is an untested requirement, an unproven scenario, or a capability "
        f"no scenario passes through. A cross-check older than {CROSS_CHECK_STALE_DAYS} days is called stale. "
        f"Page one is everything before the page-one marker, at most {PAGE_ONE_MAX_LINES} lines._",
        "",
    ]


def page_one_lines(markdown: str) -> int:
    """How many lines come before :data:`PAGE_ONE_MARKER` (all of them when there is no marker)."""
    lines = markdown.splitlines()
    return lines.index(PAGE_ONE_MARKER) if PAGE_ONE_MARKER in lines else len(lines)


def fill_page_one(report: dict, markdown: str) -> dict:
    """Record on the report how long page one really is."""
    report["page_one"] = {"max_lines": PAGE_ONE_MAX_LINES, "lines": page_one_lines(markdown)}
    return report


__all__ = ["PAGE_ONE_MARKER", "attention_line", "fill_page_one", "fold", "footer_lines", "page_one",
           "page_one_lines", "verdict_sentence"]
