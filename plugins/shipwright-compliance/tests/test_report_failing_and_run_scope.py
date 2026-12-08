"""A recorded failure is named, a diff-selected run is told apart, an unreadable history is marked.

FR-01.10: AC27 (failing status + legend), AC19 (diff-selected runs), AC26 (the generator side of
the lines the refresh refuses on).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.lib import change_history
from scripts.lib._change_activity import ai_share_line
from scripts.lib._control_block import latest_tests_row
from scripts.lib._latest_suite import full_suite_events
from scripts.lib.collectors.change_history import collect_events
from scripts.lib.data_collector import ComplianceData, RequirementInfo, WorkEvent
from scripts.lib.rtm_generator import generate as rtm
from scripts.lib.test_evidence import generate as evidence

from history_marker import AI_SHARE_UNAVAILABLE, CHANGE_HISTORY_UNAVAILABLE


def _event(i: str, passed: int, total: int, **kw) -> WorkEvent:
    return WorkEvent(id=i, timestamp=f"2026-05-{i[-2:]}T10:00:00Z", source="iterate", description=i,
                     affected_frs=["FR-01.01"], tests_passed=passed, tests_total=total, **kw)


def _data(tmp_path: Path, *events: WorkEvent) -> ComplianceData:
    data = ComplianceData(project_root=tmp_path, timestamp="2026-05-30T00:00:00Z")
    data.requirements = [RequirementInfo(id="FR-01.01", text="Do it", priority="Must", split="01")]
    data.work_events = list(events)
    data.test_runs = []
    return data


@pytest.mark.covers("FR-01.10/AC27")
def test_a_recorded_failure_is_named_in_both_documents_with_a_legend(tmp_path: Path):
    data = _data(tmp_path, _event("ev-01", 7, 10, tests_skipped=1))
    for text in (rtm(data), evidence(data)):
        assert "Failing: 2 tests in the latest run" in text
        assert "Status words:" in text
    assert "1 with failing tests" in rtm(data)


@pytest.mark.covers("FR-01.10/AC27")
def test_a_gap_without_a_skip_count_is_not_called_a_failure(tmp_path: Path):
    text = rtm(_data(tmp_path, _event("ev-01", 7, 10)))
    assert "Failing:" not in text.split("Status words:")[0]
    assert "| Tested |" in text


@pytest.mark.covers("FR-01.10/AC19")
def test_a_diff_selected_run_is_marked_and_never_a_full_suite(tmp_path: Path):
    full = _event("ev-01", 1000, 1000, tests_scope="full")
    diff = _event("ev-02", 900, 900, tests_scope="diff")
    assert [e.id for e in full_suite_events([full, diff])] == ["ev-01"]

    data = _data(tmp_path, full, diff)
    text = evidence(data)
    assert "900/900 (diff run)" in text
    assert "900/900" not in text.split("## Full Suite Runs")[1]
    assert "900/900 (diff run)" in rtm(data)


@pytest.mark.covers("FR-01.10/AC19")
def test_a_diff_run_does_not_raise_the_half_of_largest_bar(tmp_path: Path):
    huge_diff = _event("ev-01", 5000, 5000, tests_scope="diff")
    legacy = _event("ev-02", 100, 100)
    assert [e.id for e in full_suite_events([huge_diff, legacy])] == ["ev-02"]


@pytest.mark.covers("FR-01.10/AC19")
def test_only_diff_runs_is_said_not_shown_as_no_tests(tmp_path: Path):
    only = _event("ev-01", 5, 5, tests_scope="diff")
    assert "only diff-selected runs" in latest_tests_row([only])
    assert "no full run recorded" in evidence(_data(tmp_path, only))


@pytest.mark.covers("FR-01.10/AC19")
def test_the_marker_is_read_from_the_event(tmp_path: Path):
    event = WorkEvent.from_dict({"id": "e", "tests": {"passed": 1, "total": 1, "scope": "diff"}})
    assert event.tests_scope == "diff"
    assert WorkEvent.from_dict({"id": "e", "tests": {"passed": 1, "total": 1}}).tests_scope == ""


@pytest.mark.covers("FR-01.10/AC26")
def test_the_generators_write_exactly_the_lines_the_refresh_refuses(tmp_path: Path):
    data = _data(tmp_path, _event("ev-01", 1, 1))
    data.commits = []
    assert CHANGE_HISTORY_UNAVAILABLE in change_history.generate(data).split("\n")
    assert ai_share_line(data) == AI_SHARE_UNAVAILABLE


@pytest.mark.covers("FR-01.10/AC27")
def test_stale_proof_does_not_hide_a_recorded_failure(tmp_path: Path):
    tested = _event("ev-01", 7, 10, tests_skipped=1, spec_impact="add")
    changed = _event("ev-02", 0, 0, spec_impact="modify", intent="change")
    text = rtm(_data(tmp_path, tested, changed))
    assert "Needs re-verification · Failing: 2 tests in the latest run" in text
    assert "1 with failing tests" in text
    assert "1 needing re-verification" in text


@pytest.mark.covers("FR-01.10/AC19")
def test_an_amended_diff_run_stays_a_diff_run_for_the_reports(tmp_path: Path):
    log = tmp_path / "shipwright_events.jsonl"
    log.write_text("".join(json.dumps(e) + "\n" for e in (
        {"type": "work_completed", "id": "evt-1", "ts": "2026-05-01T10:00:00Z",
         "tests": {"passed": 1, "total": 2, "scope": "diff"}},
        {"type": "event_amended", "id": "evt-2", "amends": "evt-1", "ts": "2026-05-02T10:00:00Z",
         "fields": {"tests": {"passed": 2, "total": 2}}},
    )), encoding="utf-8")
    (event,), _, _ = collect_events(tmp_path)
    assert (event.tests_passed, event.tests_scope) == (2, "diff")
    assert full_suite_events([event]) == []
