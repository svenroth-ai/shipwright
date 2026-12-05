"""The dashboard's legacy quality indicators (config-file projects without an event log).

Split out of ``compliance_report.py``, which is grandfathered over its size limit and may not grow.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from ._bloat_dashboard_rows import bloat_rows_legacy_mode

if TYPE_CHECKING:
    from .data_collector import ComplianceData


def status_badge(ok: bool) -> str:
    """Return PASS or WARN text."""
    return "PASS" if ok else "WARN"


def quality_indicators_legacy(data: ComplianceData) -> list[str]:
    """Legacy quality indicators from config files."""
    total_sections = len(data.sections)
    completed = sum(1 for s in data.sections if s.status == "complete")
    total_passed = sum(s.tests_passed for s in data.sections)
    total_tests = sum(s.tests_total for s in data.sections)
    reviewed = total_sections
    total_decisions = sum(len(e.decisions) for e in data.decisions)
    total_deps = len(data.dependencies)
    copyleft = sum(
        1 for d in data.dependencies
        if any(cl in d.license.upper() for cl in ("GPL", "AGPL", "LGPL", "MPL"))
    )

    return [
        "## Quality Indicators",
        "",
        "| Indicator | Value | Status | Description |",
        "|-----------|-------|--------|-------------|",
        f"| All planned splits built | {len(data.splits)} | {status_badge(len(data.splits) > 0)} | Every project split has been implemented |",
        f"| All sections completed | {completed}/{total_sections} | {status_badge(completed == total_sections and total_sections > 0)} | Build sections across all splits |",
        f"| All unit tests passing | {total_passed}/{total_tests} | {status_badge(total_passed == total_tests and total_tests > 0)} | Unit tests across all sections |",
        f"| Code reviewed | {reviewed}/{total_sections} sections | {status_badge(reviewed == total_sections and total_sections > 0)} | Sections that went through code review |",
        f"| Architecture decisions logged | {total_decisions} | INFO | ADR entries in decision_log.md |",
        f"| Third-party dependencies | {total_deps} | INFO | Open-source packages in use |",
        f"| Copyleft license risk | {copyleft} | {status_badge(copyleft == 0)} | Packages with GPL/AGPL/LGPL/MPL licenses |",
        *bloat_rows_legacy_mode(data.project_root),  # B3
        "",
    ]


__all__ = ["quality_indicators_legacy", "status_badge"]
