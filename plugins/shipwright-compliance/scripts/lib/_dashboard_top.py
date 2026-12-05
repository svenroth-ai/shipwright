"""The top of ``dashboard.md``: title, provenance, then page one (the intent report).

Split out of ``compliance_report.py`` (grandfathered over its size limit, so it may not grow).
Everything before :data:`~scripts.lib._intent_report_render.PAGE_ONE_MARKER` is page one and
stays within :data:`~scripts.lib.intent_report.PAGE_ONE_MAX_LINES` lines; the old control block,
security, quality and review sections follow, folded.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ._intent_report_render import PAGE_ONE_MARKER, fold, page_one
from ._provenance import provenance_lines
from .intent_report import PAGE_ONE_MAX_LINES

if TYPE_CHECKING:
    from .data_collector import ComplianceData


def dashboard_top(data: ComplianceData, report: dict) -> list[str]:
    """Title, provenance header, profile and scope, the intent report, the marker (and the folded full table when page one had to shorten it)."""
    run_config = data.configs.get("run", {})
    head = [
        "# Compliance Dashboard",
        "",
        *provenance_lines(data),
        f"Profile: {run_config.get('profile', 'unknown')}",
        f"Scope: {run_config.get('scope', 'unknown')}",
        "",
    ]
    section, overflow = page_one(report, PAGE_ONE_MAX_LINES - len(head))
    return [*head, *section, PAGE_ONE_MARKER, "", *fold("All capabilities", overflow)]


__all__ = ["dashboard_top"]
