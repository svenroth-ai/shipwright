"""Edge cases of the intent report that page one must not hide (intent pyramid U6b)."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.lib._intent_report_render import PAGE_ONE_MARKER, footer_lines, page_one, verdict_sentence
from scripts.lib.compliance_report import render
from scripts.lib.data_collector import ComplianceData, RequirementInfo, WorkEvent
from scripts.lib.intent_report import build_report, validate_report


def _project(tmp_path: Path, scenarios: int, paths: int) -> Path:
    plan = tmp_path / ".shipwright" / "planning"
    (plan / "01-a").mkdir(parents=True)
    scns = "\n".join(f"- SCN-{i:02d}: Scenario {i}. [assumption]" for i in range(1, scenarios + 1))
    (plan / "intent.md").write_text(
        "---\nintent_version: 1\nproduct: Demo\n---\n\n## Intent\n\n- INT-01: Demo. [assumption]\n\n"
        f"## Capabilities\n\n- CAP-01 Build: Build it. [assumption]\n\n## Key scenarios\n\n{scns}\n", encoding="utf-8")
    rows = "\n".join(f"| SCN-{i:02d} | FR-01.01 |" for i in range(1, paths + 1))
    (plan / "01-a" / "spec.md").write_text(
        f"# Spec\n\n## Scenario paths\n\n| SCN | FRs it passes |\n|---|---|\n{rows}\n", encoding="utf-8")
    return tmp_path


def _data(root: Path) -> ComplianceData:
    data = ComplianceData(project_root=root, timestamp="2026-12-05T10:00:00+00:00")
    data.requirements = [RequirementInfo(id="FR-01.01", text="t", name="T", priority="Must", split="01-a",
                                         spec_path=".shipwright/planning/01-a/spec.md", capability="CAP-01")]
    data.work_events = [WorkEvent(id="evt-00000001", timestamp="2026-06-01T00:00:00Z", source="iterate",
                                  description="w", tests_passed=5, tests_total=5, affected_frs=["FR-01.01"])]
    return data


@pytest.mark.covers("FR-01.10/AC20")
def test_a_key_scenario_without_a_path_is_counted_and_named_in_the_verdict(tmp_path):
    root = _project(tmp_path, scenarios=2, paths=1)
    text, report = render(_data(root))
    assert report["summary"]["scenarios_without_path"] == 1 and validate_report(report) == []
    assert "1 key scenario has no path through any requirement." in text.split(PAGE_ONE_MARKER)[0]


@pytest.mark.covers("FR-01.10/AC20")
def test_every_scenario_with_a_path_adds_no_clause(tmp_path):
    report = build_report(_data(_project(tmp_path, scenarios=2, paths=2)))
    assert report["summary"]["scenarios_without_path"] == 0
    assert "no path" not in verdict_sentence(report)


@pytest.mark.covers("FR-01.10/AC20")
def test_the_smallest_budget_that_fits_the_fixed_lines_is_held(tmp_path):
    report = build_report(_data(_project(tmp_path, scenarios=1, paths=1)))
    lines, folded = page_one(report, 10)
    assert len(lines) <= 10 and not folded


@pytest.mark.covers("FR-01.10/AC20")
def test_a_reason_that_ends_in_a_full_stop_gets_no_double_stop(tmp_path):
    report = build_report(_data(_project(tmp_path, scenarios=1, paths=1)))
    sentence = verdict_sentence({**report, "applicable": False, "reason": "intent.md does not parse: bad line."})
    assert sentence.endswith("bad line.**") and ".." not in sentence


@pytest.mark.covers("FR-01.10/AC20")
def test_a_missing_schema_file_is_a_problem_not_a_crash(tmp_path, monkeypatch):
    import scripts.lib.intent_report as ir

    monkeypatch.setattr(ir, "schema_path", lambda: tmp_path / "gone.json")
    problems = validate_report({"report_version": 1})
    assert problems and "cannot be read" in problems[0]

@pytest.mark.covers("FR-01.10/AC20")
def test_an_intent_without_capabilities_still_names_untested_requirements_and_pathless_scenarios(tmp_path):
    root = _project(tmp_path, scenarios=2, paths=1)
    intent = root / ".shipwright" / "planning" / "intent.md"
    intent.write_text(intent.read_text(encoding="utf-8").replace("- CAP-01 Build: Build it. [assumption]\n", ""),
                      encoding="utf-8")
    data = _data(root)
    data.work_events = []                                    # FR-01.01 is now outside any declared capability and untested
    text, report = render(data)
    assert report["applicable"] and report["summary"]["capabilities"] == 0
    page = text.split(PAGE_ONE_MARKER)[0]
    assert "intent.md declares no capabilities yet." in page
    assert "1 requirement outside any declared capability is not tested." in page
    assert "1 key scenario has no path through any requirement." in page


@pytest.mark.covers("FR-01.10/AC20")
def test_the_footer_says_page_one_ends_at_the_marker(tmp_path):
    text, _ = render(_data(_project(tmp_path, scenarios=1, paths=1)))
    assert "everything before the page-one marker, at most 40 lines" in text

@pytest.mark.covers("FR-01.10/AC20")
def test_a_hand_typo_in_intent_md_costs_the_report_not_the_dashboard(tmp_path):
    from scripts.lib.compliance_report import generate_file
    root = _project(tmp_path, scenarios=1, paths=1)
    intent = root / ".shipwright" / "planning" / "intent.md"
    intent.write_text(intent.read_text(encoding="utf-8").replace("- CAP-01 Build: Build it. [assumption]",
                                                                 "- CAP-1 Build: Build it. [asumption]"), encoding="utf-8")
    report = build_report(_data(root))
    assert report["applicable"] is False and report["reason"].startswith("intent.md breaks its format")
    path = generate_file(root, _data(root))                # no exception: the dashboard is still written
    assert path.is_file() and not (root / ".shipwright" / "compliance" / "intent-report.json").exists()

@pytest.mark.covers("FR-01.10/AC20")
def test_the_footer_names_the_twin_file_only_when_there_is_one(tmp_path):
    applicable = build_report(_data(_project(tmp_path, scenarios=1, paths=1)))
    assert "machine-readable twin `intent-report.json`" in " ".join(footer_lines(applicable))
    footer = " ".join(footer_lines({**applicable, "applicable": False}))
    assert "intent-report.json" in footer and "no `intent-report.json`" in footer and "twin" not in footer
    assert "computed by code from `intent.md`" not in footer

@pytest.mark.covers("FR-01.10/AC20")
def test_a_lock_on_the_report_file_is_a_warning_and_the_dashboard_stays_current(tmp_path, monkeypatch, capsys):
    import scripts.lib.compliance_report as cr
    root = _project(tmp_path, scenarios=1, paths=1)

    def locked(*_args):
        raise PermissionError("sharing violation")

    monkeypatch.setattr(cr, "write_report", locked)
    path = cr.generate_file(root, _data(root))
    assert path.is_file() and "intent-report.json was not written (PermissionError)" in capsys.readouterr().err


@pytest.mark.covers("FR-01.10/AC20")
def test_an_unreadable_schema_file_does_not_stop_the_dashboard(tmp_path, monkeypatch):
    import scripts.lib.compliance_report as cr
    import scripts.lib.intent_report as ir
    root = _project(tmp_path, scenarios=1, paths=1)
    monkeypatch.setattr(ir, "schema_path", lambda: tmp_path / "gone.json")
    assert cr.generate_file(root, _data(root)).is_file()
