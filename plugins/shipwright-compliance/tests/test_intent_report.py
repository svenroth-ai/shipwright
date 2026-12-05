"""The intent report (intent pyramid U6b): the grade line, the capability table, page one, the json.

The numbers and the contradiction are computed by code, so they are pinned here by code:
the grade line states its own contradiction ("A, but the cross-check is 121 days old and
failed"), a capability's counts follow the RTM's own status, page one never exceeds its line
budget however many capabilities there are, and the json validates against the published shape.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.lib._grade_types import DimensionResult, GradeReport
from scripts.lib._intent_report_render import PAGE_ONE_MARKER, page_one, page_one_lines
from scripts.lib.audit_disclosure import ABSENT, INVALID, VALID, AuditFreshness, AuditRecord, record_audit_run
from scripts.lib.compliance_report import generate, generate_file, render
from scripts.lib.data_collector import ComplianceData, RequirementInfo, WorkEvent
from scripts.lib.intent_report import (
    PAGE_ONE_MAX_LINES,
    REPORT_RELPATH,
    build_report,
    cross_check,
    cross_check_issue,
    grade_block,
    unpublishable,
    validate_report,
)

_AS_OF = "2026-12-05T10:00:00+00:00"


def _grade(letter="A", score=92.4, dims=()) -> GradeReport:
    return GradeReport(gradeable=letter != "?", score=score if letter != "?" else None, grade=letter,
                       verdict="v", band_label="band", dimensions=list(dims))


def _checked(ran_at: str, verdict: str = "pass") -> AuditFreshness:
    rec = AuditRecord(ran_at, verdict, "full", {})
    return AuditFreshness(VALID, rec, rec)


@pytest.mark.covers("FR-01.10/AC20")
class TestGradeLine:
    """The contradiction is computed from the audit record and the dimensions, never written by hand."""

    def test_a_good_grade_over_a_stale_failed_cross_check_says_so(self):
        check = cross_check(_checked("2026-08-06T00:00:00+00:00", "fail"), _AS_OF)
        block = grade_block(_grade("A"), check)
        assert block["line"] == "Grade A (92/100), but the cross-check is 121 days old and failed."
        assert block["contradicts"] is True
        assert block["score"] == 92        # floored, as the control block shows it

    def test_a_bad_grade_next_to_a_bad_cross_check_is_consistent_not_a_contradiction(self):
        check = cross_check(_checked("2026-08-06T00:00:00+00:00", "fail"), _AS_OF)
        block = grade_block(_grade("F", 49.9), check)
        assert block["line"] == "Grade F (49/100); the cross-check is 121 days old and failed."
        assert block["contradicts"] is False

    def test_a_good_grade_over_a_recent_pass_has_no_caveat(self):
        check = cross_check(_checked("2026-12-02T00:00:00+00:00"), _AS_OF)
        block = grade_block(_grade("A"), check)
        assert block["line"] == "Grade A (92/100); the cross-check passed 3 days ago."
        assert (block["contradicts"], block["issues"]) == (False, [])

    def test_stale_but_passed_and_failed_but_recent_are_each_named(self):
        old = cross_check(_checked("2026-08-06T00:00:00+00:00"), _AS_OF)
        assert cross_check_issue(old) == "the cross-check is 121 days old"
        recent_fail = cross_check(_checked("2026-12-04T00:00:00+00:00", "fail"), _AS_OF)
        assert cross_check_issue(recent_fail) == "the cross-check failed"

    def test_the_stale_threshold_is_thirty_days_exclusive(self):
        assert cross_check_issue(cross_check(_checked("2026-11-05T00:00:00+00:00"), _AS_OF)) is None      # 30 days
        assert cross_check_issue(cross_check(_checked("2026-11-04T00:00:00+00:00"), _AS_OF)) == "the cross-check is 31 days old"

    @pytest.mark.parametrize(("freshness", "state", "issue"), [
        (AuditFreshness(ABSENT), "never_run", "no cross-check has ever run"),
        (AuditFreshness(INVALID), "unknown", "the cross-check record is unreadable"),
        (AuditFreshness(VALID, AuditRecord("2026-12-01T00:00:00+00:00", "pass", "A", {}), None),
         "partial_only", "no cross-check has covered the whole project"),
    ])
    def test_never_unknown_and_partial_only_stay_three_different_sentences(self, freshness, state, issue):
        check = cross_check(freshness, _AS_OF)
        assert check["state"] == state and cross_check_issue(check) == issue

    def test_a_partial_run_never_displaces_the_last_full_one(self):
        full = AuditRecord("2026-08-06T00:00:00+00:00", "fail", "full", {})
        partial = AuditRecord("2026-12-04T00:00:00+00:00", "pass", "A", {})
        check = cross_check(AuditFreshness(VALID, partial, full), _AS_OF)
        assert (check["last_run"], check["age_days"], check["verdict"]) == ("2026-08-06", 121, "fail")

    def test_a_dimension_with_a_gap_contradicts_a_good_grade(self):
        dim = DimensionResult("sec", "Security", 1.0, 0.5, "anchor", "5 open")
        fresh = cross_check(_checked("2026-12-04T00:00:00+00:00"), _AS_OF)
        block = grade_block(_grade("B", dims=[dim]), fresh)
        assert block["line"] == "Grade B (92/100), but Security shows a gap."
        two = grade_block(_grade("B", dims=[dim, dim]), fresh)
        assert "2 dimensions show a gap" in two["line"]

    def test_not_gradeable_is_named_not_scored(self):
        block = grade_block(_grade("?"), cross_check(AuditFreshness(ABSENT), _AS_OF))
        assert block["line"].startswith("Not gradeable; ") and block["score"] is None and block["contradicts"] is False


# --- a fixture project: capabilities, scenarios, requirements, events -------

def _intent(n_caps: int) -> str:
    caps = "\n".join(f"- CAP-{i:02d} Name {i}: Capability {i}. [assumption]" for i in range(1, n_caps + 1))
    scns = "\n".join(f"- SCN-{i:02d}: Scenario {i}. [assumption]" for i in range(1, n_caps + 1))
    return (f"---\nintent_version: 1\nproduct: Demo\n---\n\n## Intent\n\n- INT-01: Demo. [assumption]\n\n"
            f"## Capabilities\n\n{caps}\n\n## Key scenarios\n\n{scns}\n")


def _spec(n: int) -> str:
    rows = "\n".join(f"| SCN-{i:02d} | FR-01.{i:02d} |" for i in range(1, n + 1))
    return f"# Spec\n\n## Scenario paths\n\n| SCN | FRs it passes |\n|---|---|\n{rows}\n"


def _project(tmp_path: Path, n_caps: int = 3) -> Path:
    plan = tmp_path / ".shipwright" / "planning"
    (plan / "01-a").mkdir(parents=True)
    (plan / "intent.md").write_text(_intent(n_caps), encoding="utf-8")
    (plan / "01-a" / "spec.md").write_text(_spec(n_caps), encoding="utf-8")
    return tmp_path


def _req(i: int, cap: str):
    return RequirementInfo(id=f"FR-01.{i:02d}", text="t", name=f"Title {i}", priority="Must", split="01-a",
                           spec_path=".shipwright/planning/01-a/spec.md", capability=cap)


def _ev(i: int, frs):
    return WorkEvent(id=f"evt-{i:08x}", timestamp="2026-06-01T00:00:00Z", source="iterate", description=f"w{i}",
                     tests_passed=5, tests_total=5, affected_frs=list(frs))


def _data(root: Path, n_caps: int, tested: set[int], *, extra_reqs=()) -> ComplianceData:
    data = ComplianceData(project_root=root, timestamp="2026-12-05T10:00:00+00:00")
    data.requirements = [_req(i, f"CAP-{i:02d}") for i in range(1, n_caps + 1)] + list(extra_reqs)
    data.work_events = [_ev(i, [f"FR-01.{i:02d}"]) for i in sorted(tested)]
    return data


@pytest.mark.covers("FR-01.10/AC20")
def test_counts_follow_the_rtm_status_and_a_scenario_is_proven_only_when_its_whole_path_is(tmp_path):
    root = _project(tmp_path)
    (root / ".shipwright" / "planning" / "01-a" / "spec.md").write_text(
        _spec(3).replace("| SCN-03 | FR-01.03 |", "| SCN-03 | FR-01.03, FR-01.01 |"), encoding="utf-8")
    report = build_report(_data(root, 3, {1, 2}))
    caps = {c["id"]: c for c in report["capabilities"]}
    assert (caps["CAP-01"]["frs_tested"], caps["CAP-01"]["frs_total"]) == (1, 1)
    assert caps["CAP-03"]["frs_tested"] == 0 and caps["CAP-03"]["open_gaps"] == 2    # FR untested + SCN-03 unproven
    scn = {s["id"]: s for s in report["scenarios"]}
    assert scn["SCN-01"]["proven"] and scn["SCN-02"]["proven"]
    assert not scn["SCN-03"]["proven"] and scn["SCN-03"]["blocking"] == ["FR-01.03"]
    assert scn["SCN-03"]["capabilities"] == ["CAP-01", "CAP-03"]                   # derived through the FRs, never stored
    assert caps["CAP-01"]["scenarios_total"] == 2 and caps["CAP-01"]["scenarios_proven"] == 1
    assert report["summary"] == {"capabilities": 3, "capabilities_clear": 1, "scenarios": 3, "scenarios_proven": 2,
                                 "frs": 3, "frs_tested": 2}


@pytest.mark.covers("FR-01.10/AC20")
def test_a_capability_no_scenario_passes_through_counts_one_gap(tmp_path):
    root = _project(tmp_path)
    (root / ".shipwright" / "planning" / "01-a" / "spec.md").write_text(_spec(2), encoding="utf-8")   # no path for CAP-03
    cap3 = {c["id"]: c for c in build_report(_data(root, 3, {1, 2, 3}))["capabilities"]}["CAP-03"]
    assert cap3["scenarios_total"] == 0 and cap3["open_gaps"] == 1
    assert cap3["gaps"] == [{"kind": "no_scenario", "id": "CAP-03", "detail": "no key scenario passes through it"}]


@pytest.mark.covers("FR-01.10/AC20")
def test_requirements_without_a_capability_are_counted_apart(tmp_path):
    root = _project(tmp_path)
    loose = RequirementInfo(id="FR-01.09", text="t", name="Loose", priority="Must", split="01-a",
                            spec_path=".shipwright/planning/01-a/spec.md", capability="")
    report = build_report(_data(root, 3, {1, 2, 3}, extra_reqs=[loose]))
    assert report["unassigned"] == {"frs_total": 1, "frs_tested": 0, "frs": ["FR-01.09"]}
    assert "| Unassigned (no capability in the FR table) | n/a | 0 of 1 | 1 |" in "\n".join(page_one(report, 40)[0])


@pytest.mark.covers("FR-01.10/AC20")
def test_the_report_validates_against_the_published_shape_and_a_broken_one_does_not(tmp_path):
    report = render(_data(_project(tmp_path), 3, {1}))[1]
    assert validate_report(report) == []
    assert validate_report({**report, "report_version": 2}) != []
    assert validate_report({k: v for k, v in report.items() if k != "grade"}) != []
    assert validate_report({**report, "cross_check": {**report["cross_check"], "state": "sometimes"}}) != []
    assert validate_report({**report, "new_key_a_later_version_adds": 1}) == []     # additive: unknown keys are fine


@pytest.mark.covers("FR-01.10/AC20")
def test_page_one_holds_the_budget_for_one_capability_and_for_a_hundred(tmp_path):
    for n_caps in (1, 3, 9, 25, 100):
        root = _project(tmp_path / f"p{n_caps}", n_caps)
        text, report = render(_data(root, n_caps, set(range(1, n_caps, 2))))
        assert PAGE_ONE_MARKER in text.splitlines()
        assert page_one_lines(text) <= PAGE_ONE_MAX_LINES, n_caps
        assert report["page_one"] == {"max_lines": PAGE_ONE_MAX_LINES, "lines": page_one_lines(text)}


@pytest.mark.covers("FR-01.10/AC20")
def test_a_short_budget_keeps_the_gap_rows_and_folds_the_full_table(tmp_path):
    root = _project(tmp_path, 25)
    report = build_report(_data(root, 25, set(range(1, 25, 2))))
    shown, folded = page_one(report, 16)
    assert len(shown) <= 16 and len(folded) == 2 + 25
    assert any("more in the folded table below" in line for line in shown)
    assert all(f"CAP-{i:02d}" in "\n".join(folded) for i in (1, 25))


@pytest.mark.covers("FR-01.10/AC20")
def test_the_grade_line_and_the_verdict_sentence_open_page_one(tmp_path):
    text = generate(_data(_project(tmp_path), 3, {1, 2, 3}))
    body = text.splitlines()
    at = body.index("## Intent Report")
    assert body[at + 2].startswith("> **Grade ") and body[at + 4].startswith("**")
    assert "| CAP-01 Name 1 | 1 of 1 | 1 of 1 | 0 |" in text
    assert "**All 3 capabilities have every scenario proven and every requirement tested.**" in text


@pytest.mark.covers("FR-01.10/AC20")
def test_detail_is_folded_and_the_build_metadata_is_the_footer(tmp_path):
    text = generate(_data(_project(tmp_path), 3, {1}))
    marker = text.index(PAGE_ONE_MARKER)
    assert text.count("<details>") == text.count("</details>") >= 3
    assert text.index("<summary>Control verdict") > marker
    assert text.rstrip().splitlines()[-1].startswith("_Intent report v1")


@pytest.mark.covers("FR-01.10/AC20")
def test_two_renders_are_byte_identical(tmp_path):
    data = _data(_project(tmp_path), 5, {1, 3})
    assert render(data) == render(data)


@pytest.mark.covers("FR-01.10/AC20")
def test_without_an_intent_the_dashboard_keeps_its_grade_line_and_there_is_no_json(tmp_path):
    data = ComplianceData(project_root=tmp_path, timestamp="2026-12-05T10:00:00+00:00")
    text, report = render(data)
    assert report["applicable"] is False and "no .shipwright/planning/intent.md" in report["reason"]
    assert "**No capability table: no .shipwright/planning/intent.md (no intent declared).**" in text
    assert "| Capability |" not in text
    generate_file(tmp_path, data)
    assert not (tmp_path / REPORT_RELPATH).exists()


@pytest.mark.covers("FR-01.10/AC20")
def test_an_intent_that_does_not_parse_is_not_applicable_and_says_why(tmp_path):
    root = _project(tmp_path)
    (root / ".shipwright" / "planning" / "intent.md").write_text("not an intent\n", encoding="utf-8")
    report = build_report(_data(root, 3, {1}))
    assert report["applicable"] is False and report["reason"].startswith("intent.md does not parse")


@pytest.mark.covers("FR-01.10/AC20")
def test_generate_file_writes_the_json_beside_the_dashboard_and_removes_a_stale_one(tmp_path):
    root = _project(tmp_path)
    data = _data(root, 3, {1})
    record_audit_run(root, statuses=["fail"], any_fail=True, ran_at="2026-08-06T00:00:00+00:00")
    generate_file(root, data)
    path = root / REPORT_RELPATH
    on_disk = json.loads(path.read_text(encoding="utf-8"))
    assert on_disk["cross_check"] == {"state": "checked", "last_run": "2026-08-06", "age_days": 121, "verdict": "fail"}
    assert validate_report(on_disk) == [] and b"\r" not in path.read_bytes()
    (root / ".shipwright" / "planning" / "intent.md").unlink()
    generate_file(root, _data(root, 3, {1}))
    assert not path.exists()

@pytest.mark.covers("FR-01.10/AC20")
def test_the_pair_carries_one_generated_stamp_and_the_dashboard_is_written_first(tmp_path, monkeypatch):
    root = _project(tmp_path)
    data = _data(root, 3, {1})
    order: list[str] = []
    import scripts.lib.compliance_report as cr
    real = cr.load_shared_lib("atomic_write").durable_atomic_write

    def spy(path, payload):
        order.append(Path(path).name)
        real(path, payload)

    monkeypatch.setattr(cr.load_shared_lib("atomic_write"), "durable_atomic_write", spy)
    generate_file(root, data)
    assert order == ["dashboard.md", "intent-report.json"]
    dash = (root / ".shipwright" / "compliance" / "dashboard.md").read_text(encoding="utf-8")
    on_disk = json.loads((root / REPORT_RELPATH).read_text(encoding="utf-8"))
    assert f"Generated: {on_disk['generated']}" in dash.splitlines()


@pytest.mark.covers("FR-01.10/AC20")
def test_a_report_that_breaks_its_shape_fails_the_run_before_either_file_is_replaced(tmp_path, monkeypatch):
    root = _project(tmp_path)
    generate_file(root, _data(root, 3, {1}))
    dash = root / ".shipwright" / "compliance" / "dashboard.md"
    before = (dash.read_bytes(), (root / REPORT_RELPATH).read_bytes())
    import scripts.lib.compliance_report as cr
    monkeypatch.setattr(cr, "unpublishable", lambda report: ["capabilities: broken"])
    with pytest.raises(ValueError, match="published shape"):
        generate_file(root, _data(root, 3, {1, 2}))
    assert (dash.read_bytes(), (root / REPORT_RELPATH).read_bytes()) == before


@pytest.mark.covers("FR-01.10/AC20")
def test_unpublishable_names_a_real_shape_problem_and_ignores_a_missing_validator(tmp_path):
    report = build_report(_data(_project(tmp_path), 3, {1}))
    assert unpublishable(report) == []
    assert unpublishable({**report, "capabilities": "nope"})
    assert unpublishable({"applicable": False}) == []


@pytest.mark.covers("FR-01.10/AC20")
def test_the_report_is_replaced_atomically_not_written_in_place(tmp_path):
    root = _project(tmp_path)
    generate_file(root, _data(root, 3, {1}))
    leftovers = [p.name for p in (root / ".shipwright" / "compliance").iterdir() if p.name.endswith(".tmp")]
    assert leftovers == []

@pytest.mark.covers("FR-01.10/AC20")
def test_intent_text_with_markup_or_pipes_is_refused_by_the_parser_and_never_reaches_the_page(tmp_path):
    root = _project(tmp_path, 1)
    hostile = "- CAP-01 Evil | x |: a | b <script>alert(1)</script>. [assumption]"
    intent = root / ".shipwright" / "planning" / "intent.md"
    intent.write_text(_intent(1).replace("- CAP-01 Name 1: Capability 1. [assumption]", hostile), encoding="utf-8")
    text, report = render(_data(root, 1, {1}))
    assert report["applicable"] is False and "does not parse" in report["reason"]
    assert "<script>" not in text and "| CAP-01" not in text

@pytest.mark.covers("FR-01.10/AC20")
def test_a_requirement_under_an_undeclared_capability_is_counted_apart_and_named_in_the_verdict(tmp_path):
    root = _project(tmp_path, 2)
    data = _data(root, 2, {1, 2}, extra_reqs=[_req(9, "CAP-42")])
    text, report = render(data)
    assert report["unassigned"]["frs"] == ["FR-01.09"] and report["unassigned"]["frs_tested"] == 0
    page = text.split(PAGE_ONE_MARKER)[0]
    assert "1 requirement outside any declared capability is not tested." in page
    assert "All 2 capabilities" in page            # the capability claim itself stays true


@pytest.mark.covers("FR-01.10/AC20")
def test_an_unreadable_intent_gives_a_fixed_reason_without_the_exception_text(tmp_path, monkeypatch):
    import scripts.lib.intent_report as ir
    root = _project(tmp_path, 1)

    def boom(_root):
        raise PermissionError(r"C:\Users\someone\secret\intent.md")

    monkeypatch.setattr(ir.load_shared_lib("intent_parser"), "read_intent", boom)
    text, report = render(_data(root, 1, {1}))
    assert report["reason"] == "intent.md could not be read" and "someone" not in text
    assert ir._plain("a | <b>*x*</b>\n`c`") == "a b x /b c"


@pytest.mark.covers("FR-01.10/AC20")
def test_a_gap_detail_carries_no_markdown_link(tmp_path):
    import scripts.lib.intent_report as ir
    assert ir._status_token("Open finding \u2192 [trg-1](x.md)") == "Open finding"
    assert ir._status_token("Never verified") == "Never verified"
