"""Audit-report rendering tests (plan v7, Step 9)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
_REPO_ROOT = PLUGIN_ROOT.parents[1]
sys.path.insert(0, str(PLUGIN_ROOT))

from scripts.audit.audit_adapters import (  # noqa: E402
    SOURCE_DETECTIVE_ONLY,
    SOURCE_PREVENTIVE_RERUN,
    Finding,
)
from scripts.audit.audit_detector import AuditReport  # noqa: E402
from scripts.audit.audit_report import (  # noqa: E402
    render_json,
    render_markdown,
    write,
)


def _finding(**kw) -> Finding:
    defaults = dict(
        group="A", check_id="A2", name="demo", severity="LOW",
        source=SOURCE_DETECTIVE_ONLY, status="pass", detail="",
    )
    defaults.update(kw)
    return Finding(**defaults)


pytestmark = pytest.mark.covers("FR-01.10/AC23")


def _head(md: str, n: int) -> str:
    return "\n".join(md.splitlines()[:n])


def test_the_header_stays_exactly_as_the_freshness_banner_expects():
    md = render_markdown(AuditReport(ran_at="2026-12-05T10:00:00+00:00"), project_root=Path("/work/demo"))
    assert md.splitlines()[:4] == ["# Shipwright Detective Audit", "", "Generated: 2026-12-05 10:00:00 UTC",
                                   "Project: `demo`"]
    # the first line starting with "Generated:" is the stamp, nothing earlier mimics it
    assert [l for l in md.splitlines() if l.startswith("Generated:")] == ["Generated: 2026-12-05 10:00:00 UTC"]


def test_the_staleness_banner_lands_between_the_header_and_the_result(tmp_path):
    from scripts.lib.audit_freshness import mark_audit_report_stale

    write(AuditReport(findings=[_finding(group="C", status="fail", detail="x")], ran_at="2026-05-01T00:00:00+00:00"), tmp_path)
    assert mark_audit_report_stale(tmp_path)["stamped"] is True
    lines = (tmp_path / ".shipwright" / "compliance" / "audit-report.md").read_text(encoding="utf-8").splitlines()
    assert lines[0] == "# Shipwright Detective Audit" and lines[2].startswith("Generated:") and lines[3].startswith("Project:")
    assert "shipwright:audit-staleness:start" in "\n".join(lines[4:8])
    assert any(l.startswith("**1 check failed") for l in lines[8:])


def test_the_same_report_renders_to_the_same_bytes():
    report = AuditReport(findings=[_finding(group="C", status="fail", detail="a"), _finding(group="B")],
                         ran_at="2026-12-05T10:00:00+00:00", groups_skipped=[("D", "not-implemented")])
    assert render_markdown(report, project_root=Path("/p")) == render_markdown(report, project_root=Path("/p"))
    assert "/work" not in render_markdown(report, project_root=Path("/work/demo"))


def test_the_result_sentence_leads_and_counts_failures():
    report = AuditReport(findings=[
        _finding(group="C", check_id="C2", status="fail", detail="spec and plan disagree"),
        _finding(group="C", check_id="C3", status="pass"),
        _finding(group="F", check_id="F1", status="fail", detail="ADR 7 has no status"),
    ])
    first = [l for l in render_markdown(report).splitlines() if l.startswith("**")][0]
    assert first == "**2 checks failed, in 2 groups, out of 3 that ran.**"


def test_the_audit_asks_plain_questions_per_group():
    report = AuditReport(findings=[_finding(group="C", status="fail"), _finding(group="C"), _finding(group="F")])
    md = render_markdown(report)
    assert "## What this audit asks" in md
    assert "| C | Do the specs, plans and iterate records tell the same story? | 1 of 2 failed |" in md
    assert "| F | Are the architecture decision records well formed? | 1 passed |" in md


def test_every_registered_group_has_a_question_and_a_why():
    from scripts.audit import _registry, audit_detector
    from scripts.audit._audit_report_render import GROUPS

    _registry.register_all()
    assert set(audit_detector._GROUPS) <= set(GROUPS)
    assert all(q.endswith("?") and why for q, why in GROUPS.values())


def test_a_failure_reads_found_why_fix_in_that_order():
    cmd = '/shipwright-iterate --type change "reconcile C2"'
    md = render_markdown(AuditReport(findings=[_finding(group="C", check_id="C2", name="plan matches spec", status="fail",
                                                        detail="spec and plan disagree", suggested_iterate_cmd=cmd)]))
    section = md[md.index("### C2: plan matches spec"):]
    assert section.index("**Found:** spec and plan disagree") < section.index("**Why it matters:**") < section.index(f"**Fix:** `{cmd}`")


def test_a_failure_without_a_command_says_so_instead_of_leaving_the_fix_empty():
    md = render_markdown(AuditReport(findings=[_finding(status="fail", detail="d")]))
    assert "**Fix:** no command suggested" in md


def test_failures_come_before_passes_and_passes_are_folded():
    md = render_markdown(AuditReport(findings=[_finding(group="C", check_id="C3", status="pass"),
                                               _finding(group="C", check_id="C2", status="fail", detail="d")]))
    assert md.index("### C2:") < md.index("<summary>Passed (1)</summary>") < md.index("- C3 (C)")


def test_a_failed_check_is_never_folded_whatever_its_source():
    for source in (SOURCE_PREVENTIVE_RERUN, SOURCE_DETECTIVE_ONLY):
        md = render_markdown(AuditReport(findings=[_finding(check_id="X1", status="fail", source=source, detail="boom")]))
        assert "### X1:" in md and "Did not run" not in md


def test_skipped_checks_and_groups_are_one_folded_line_without_a_fix():
    cmd = '/shipwright-iterate --type change "reconcile"'
    md = render_markdown(AuditReport(
        findings=[_finding(check_id="C1", status="skip", detail="no spec", suggested_iterate_cmd=cmd),
                  _finding(check_id="C2", status="skip", detail="no plan", suggested_iterate_cmd=cmd)],
        groups_skipped=[("A", "not-implemented"), ("B", "not-implemented")]))
    fold = md[md.index("<summary>Did not run (4)</summary>"):]
    line = [l for l in fold.splitlines() if "group A" in l][0]
    assert "group A: not-implemented" in line and "C1: no spec" in line and "C2: no plan" in line
    assert "Suggested" not in md and cmd not in md
    assert md.count("<summary>Did not run") == 1


def test_when_nothing_ran_the_sentence_says_so_instead_of_all_zero_passed():
    md = render_markdown(AuditReport(findings=[_finding(check_id="C1", status="skip", detail="no spec")]))
    assert "No check ran." in md and "All 0" not in md


def test_a_question_row_with_a_failure_still_counts_what_did_not_run():
    md = render_markdown(AuditReport(findings=[_finding(group="C", check_id="C1", status="pass"),
                                               _finding(group="C", check_id="C2", status="fail", detail="d"),
                                               _finding(group="C", check_id="C3", status="skip", detail="s")]))
    assert "| 1 of 2 failed, 1 did not run |" in md


def test_an_advisory_stays_visible_with_its_fix():
    cmd = '/shipwright-iterate --type change "reconcile D5"'
    md = render_markdown(AuditReport(findings=[_finding(check_id="D5", status="pass", detail="advisory: drift",
                                                        suggested_iterate_cmd=cmd)]))
    assert "## Advisories" in md and f"Fix: `{cmd}`" in md
    assert "<summary>Passed" not in md          # an advisory is not folded away with the plain passes


def test_the_import_gate_error_is_the_first_failure():
    md = render_markdown(AuditReport(import_gate_error="symbol X missing",
                                     findings=[_finding(check_id="C2", status="fail", detail="d")]))
    assert md.index("symbol X missing") < md.index("### C2:")
    assert md.splitlines().count("## Failures") == 1
    assert "The audit did not run" in md


def test_an_empty_report_says_nothing_was_audited():
    md = render_markdown(AuditReport())
    assert "No checks were collected" in md and "_(no findings collected)_" in md


def test_fixes_applied_are_kept():
    md = render_markdown(AuditReport(fixes_applied=["restored X"]))
    assert "## Fixes Applied" in md and "- restored X" in md

def test_render_json_round_trip():
    report = AuditReport(findings=[
        _finding(source=SOURCE_PREVENTIVE_RERUN, status="fail"),
    ])
    parsed = json.loads(render_json(report))
    assert parsed["findings"][0]["source"] == SOURCE_PREVENTIVE_RERUN
    assert parsed["any_fail"] is True


def test_write_creates_both_artifacts(tmp_path):
    report = AuditReport(findings=[_finding(status="fail")])
    paths = write(report, tmp_path)
    assert set(paths) == {"md", "json"}
    assert paths["md"] == tmp_path / ".shipwright" / "compliance" / "audit-report.md"
    # JSON relocated from repo-ROOT under .shipwright/compliance/ (idle-main
    # hygiene, iterate-2026-06-09) so the .shipwright/-scoped gitignore canon can
    # re-exclude it; the ROOT file must no longer be produced.
    assert paths["json"] == tmp_path / ".shipwright" / "compliance" / "audit-report.json"
    assert not (tmp_path / "shipwright_audit_report.json").exists()
    assert paths["md"].exists()
    assert paths["json"].exists()
    # JSON is valid + preserves source field
    parsed = json.loads(paths["json"].read_text(encoding="utf-8"))
    assert parsed["findings"][0]["source"] == SOURCE_DETECTIVE_ONLY


def test_write_respects_format_flags(tmp_path):
    report = AuditReport()
    paths = write(report, tmp_path, markdown=False, json_out=True)
    assert set(paths) == {"json"}
    assert not (tmp_path / ".shipwright" / "compliance" / "audit-report.md").exists()


def test_audit_artifacts_gitignored_under_canon(tmp_path):
    """Empirical (touches_io_boundary): after a real write() in a git repo with
    the canon .gitignore installed, NEITHER audit artifact shows in `git status`
    — the canon re-excludes propagate the ignore to every adopted repo. Would
    FAIL pre-relocation (root json escapes the .shipwright/-scoped canon)."""
    if subprocess.run(["git", "--version"], capture_output=True).returncode != 0:
        if os.environ.get("CI", "").lower() in ("true", "1"):
            pytest.fail("git required for audit-report hygiene probe; install git")
        pytest.skip("git not available")
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=str(repo), check=True)
    template = _REPO_ROOT / "shared" / "templates" / "shipwright-gitignore.template"
    (repo / ".gitignore").write_text(template.read_text(encoding="utf-8"), encoding="utf-8")
    write(AuditReport(findings=[_finding(status="fail")]), repo)
    out = subprocess.run(
        ["git", "-C", str(repo), "status", "--porcelain", "-uall"],
        capture_output=True, text=True, encoding="utf-8",
    ).stdout
    assert "audit-report" not in out, f"audit artifacts leaked into git status:\n{out}"
    assert "shipwright_audit_report.json" not in out, f"root json leaked:\n{out}"


# ---------------------------------------------------------------------------
# End-to-end CLI integration
# ---------------------------------------------------------------------------


RUN_AUDIT = PLUGIN_ROOT / "scripts" / "audit" / "run_audit.py"


def test_run_audit_cli_writes_both_artifacts_by_default(tmp_path):
    (tmp_path / "shipwright_run_config.json").write_text("{}\n", encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(RUN_AUDIT),
         "--project-root", str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert result.returncode in (0, 1), result.stderr
    payload = json.loads(result.stdout)
    # ``written`` map points at the on-disk artifacts.
    assert "written" in payload
    assert "md" in payload["written"]
    assert "json" in payload["written"]
    md_path = tmp_path / payload["written"]["md"]
    assert md_path.exists()
    assert "# Shipwright Detective Audit" in md_path.read_text(encoding="utf-8")


def test_run_audit_cli_respects_json_only_format(tmp_path):
    (tmp_path / "shipwright_run_config.json").write_text("{}\n", encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(RUN_AUDIT),
         "--project-root", str(tmp_path), "--format", "json"],
        capture_output=True, text=True, encoding="utf-8",
    )
    assert result.returncode in (0, 1), result.stderr
    payload = json.loads(result.stdout)
    assert set(payload["written"]) == {"json"}
    assert not (tmp_path / ".shipwright" / "compliance" / "audit-report.md").exists()
