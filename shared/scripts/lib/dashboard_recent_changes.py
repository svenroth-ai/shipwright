"""The "Recent Changes" table of ``build_dashboard.md``, capped (agent-docs C1, decision 6c-6).

The dashboard is committed at each release, so its history rows are bounded: the newest
:data:`RECENT_CHANGES_CAP` iterations. The heading keeps the full count. Moved out of the grandfathered
``tools/update_build_dashboard.py``.
"""

from __future__ import annotations

from event_classification import normalize_intent
from markdown_table import escape_cell
from tests_block import skip_suffix  # shared skip-vs-fail SSOT (the caller puts shared/scripts/lib on sys.path)

__all__ = ["RECENT_CHANGES_CAP", "recent_changes_lines"]

RECENT_CHANGES_CAP = 20


def recent_changes_lines(iterate_events: list[dict], cell_or_dash) -> list[str]:
    """``iterate_events`` oldest first; renders newest first, at most the cap."""
    if not iterate_events:
        return []
    total = len(iterate_events)
    shown = f", newest {RECENT_CHANGES_CAP} shown" if total > RECENT_CHANGES_CAP else ""
    lines = [
        f"## Recent Changes ({total} iterations{shown})",
        "",
        "| Type | Description | Tests | Commit | FRs | Date |",
        "|------|-------------|-------|--------|-----|------|",
    ]
    for we in list(reversed(iterate_events))[:RECENT_CHANGES_CAP]:
        # Normalize the Type token: a handful of historical events leaked a
        # free-text description into `intent`; adopted repos seed it from git
        # conventional-commit types. See shared/scripts/event_classification.
        intent = normalize_intent(we.get("intent"))
        desc = cell_or_dash(we.get("description"))
        tests = we.get("tests") or {}
        new_str = f"+{tests.get('new', 0)} new, " if tests.get("new") else ""
        tests_cell = f"{new_str}{tests.get('passed', 0)}/{tests.get('total', 0)}{skip_suffix(tests)}"
        commit = cell_or_dash(we.get("commit"))[:7]
        # FRs column: prefer affected_frs; fall back to change_type tag
        # (docs/tooling/compliance/infra) so non-FR iterates show their
        # classification instead of an empty cell. See Iterate C.1.
        affected = we.get("affected_frs") or []
        if affected:
            frs = ", ".join(affected[:3])
        else:
            frs = we.get("change_type") or ""
        date = (we.get("ts") or "")[:10]
        lines.append(
            f"| {escape_cell(intent)} | {escape_cell(desc)} | {escape_cell(tests_cell)} "
            f"| {escape_cell(commit)} | {escape_cell(frs)} | {escape_cell(date)} |"
        )
    lines.append("")
    return lines
