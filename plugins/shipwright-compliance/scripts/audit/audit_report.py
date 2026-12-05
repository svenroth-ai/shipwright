"""Audit-report rendering (plan v7 Option Z, Step 9).

Takes an :class:`AuditReport` and produces:

1. A Markdown report (``.shipwright/compliance/audit-report.md``): a result sentence, the questions the
   audit asks, the failures as found / why / fix, the passes folded and everything that did not run
   in one folded line (``_audit_report_render``). A finding's ``source`` is kept in the JSON and shown
   on each failure.
2. A JSON payload (``.shipwright/compliance/audit-report.json``) with each
   finding's ``source`` field preserved. (Relocated from the repo root in
   iterate-2026-06-09 so the gitignore canon covers it; stdout stays the
   stable contract for automated callers.)

Rendering is pure / side-effect-free except for the ``write`` helper,
which commits both artifacts to disk.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from scripts.audit._audit_report_render import body
from scripts.audit.audit_detector import AuditReport
from scripts.lib.audit_freshness import mark_audit_report_stale


def format_generated(ran_at: str | None) -> str:
    """The ``Generated:`` stamp, derived from the run record (``report.ran_at``).

    The run record is the one source for "last run"; the wall clock is only the
    fallback for a hand-built report that never recorded one.
    """
    when = None
    if ran_at:
        try:
            when = datetime.fromisoformat(ran_at)
        except ValueError:
            when = None
    if when is None:
        when = datetime.now(timezone.utc)
    elif when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def render_markdown(
    report: AuditReport,
    *,
    project_root: Path | None = None,
) -> str:
    """Produce the Markdown form of the report.

    The three header lines stay exactly as they are (``audit_freshness`` inserts its staleness banner
    after ``Generated:`` and the optional ``Project:``, which shows the directory name, never a machine path); the rest is ``_audit_report_render.body``.
    """
    lines: list[str] = [
        "# Shipwright Detective Audit",
        "",
        f"Generated: {format_generated(report.ran_at)}",
    ]
    if project_root is not None:
        lines.append(f"Project: `{project_root.name}`")
    lines.extend(body(report.findings, report.groups_skipped, report.import_gate_error or "", report.fixes_applied))
    return "\n".join(lines).rstrip() + "\n"


def render_json(report: AuditReport) -> str:
    return json.dumps(report.to_dict(), indent=2, ensure_ascii=False) + "\n"


def write(
    report: AuditReport,
    project_root: Path,
    *,
    markdown: bool = True,
    json_out: bool = True,
) -> dict[str, Path]:
    """Persist the report(s) under ``project_root``. Returns {format: path}."""
    if not report.ran_at:
        # Mint once so the md and json can never disagree about when this ran.
        report.ran_at = datetime.now(timezone.utc).isoformat()
    paths: dict[str, Path] = {}
    if markdown:
        md_dir = project_root / ".shipwright" / "compliance"
        md_dir.mkdir(parents=True, exist_ok=True)
        md_path = md_dir / "audit-report.md"
        md_path.write_text(render_markdown(report, project_root=project_root),
                           encoding="utf-8")
        paths["md"] = md_path
    if json_out:
        # Under .shipwright/compliance/ (NOT repo root) since iterate-2026-06-09:
        # a transient detective artifact (regenerated each run, not in
        # audit_staleness.DOC_REGISTRY) belongs on a gitignored path so it never
        # leaks as `??`. Living under .shipwright/ lets the .shipwright/-scoped
        # gitignore canon re-exclude it, propagating the ignore to adopted repos.
        # The stdout JSON payload remains the stable contract for automated callers.
        json_dir = project_root / ".shipwright" / "compliance"
        json_dir.mkdir(parents=True, exist_ok=True)
        json_path = json_dir / "audit-report.json"
        json_path.write_text(render_json(report), encoding="utf-8")
        paths["json"] = json_path
        if not markdown:
            # An older md left behind must say so, not pose as the current run.
            mark_audit_report_stale(project_root)
    return paths
