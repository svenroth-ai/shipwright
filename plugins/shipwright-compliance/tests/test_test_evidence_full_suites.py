"""Only real full suites are listed under Full Suite Runs (intent pyramid U6a2, FR-01.10 AC19).

Split from test_test_evidence_synthesis.py, which sits at its bloat baseline.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.lib.data_collector import ComplianceData, WorkEvent
from scripts.lib.test_evidence import generate


class TestFullSuiteRunsAreReal:
    @pytest.mark.covers("FR-01.10")
    def test_only_real_full_suites_are_listed(self, tmp_path: Path):
        """U6a2: subset runs (< half of the largest run) and zero-test events are not full suites."""
        data = ComplianceData(project_root=tmp_path, timestamp="2026-05-21T00:00:00Z")
        data.work_events = [
            WorkEvent(id="ev-full", timestamp="2026-05-20T10:00:00Z", source="iterate",
                      description="full", tests_passed=1000, tests_total=1000),
            WorkEvent(id="ev-subset", timestamp="2026-05-21T10:00:00Z", source="iterate",
                      description="subset", tests_passed=40, tests_total=40),
            WorkEvent(id="ev-docs", timestamp="2026-05-22T10:00:00Z", source="iterate",
                      description="docs", tests_passed=0, tests_total=0),
        ]
        data.test_runs = []
        suite_section = generate(data).split("## Full Suite Runs")[1].split("\n## ")[0]
        assert "1000/1000" in suite_section
        assert "40/40" not in suite_section

    @pytest.mark.covers("FR-01.10")
    def test_rows_are_oldest_first_by_timestamp_not_log_order(self, tmp_path: Path):
        data = ComplianceData(project_root=tmp_path, timestamp="2026-05-21T00:00:00Z")
        data.work_events = [
            WorkEvent(id="ev-new", timestamp="2026-05-22T10:00:00Z", source="iterate",
                      description="newer", tests_passed=11, tests_total=11),
            WorkEvent(id="ev-old", timestamp="2026-05-20T10:00:00Z", source="iterate",
                      description="older", tests_passed=10, tests_total=10),
        ]
        data.test_runs = []
        section = generate(data).split("## Full Suite Runs")[1]
        assert section.index("10/10") < section.index("11/11")

    @pytest.mark.covers("FR-01.10")
    def test_single_recorded_run_is_the_full_suite(self, tmp_path: Path):
        """The cutoff is relative to the largest run: with one run recorded, that run is the baseline."""
        data = ComplianceData(project_root=tmp_path, timestamp="2026-05-21T00:00:00Z")
        data.work_events = [WorkEvent(id="ev-1", timestamp="2026-05-20T10:00:00Z", source="iterate",
                                      description="only", tests_passed=7, tests_total=7)]
        data.test_runs = []
        assert "7/7" in generate(data).split("## Full Suite Runs")[1]

    @pytest.mark.covers("FR-01.10")
    def test_a_large_partial_run_is_a_documented_limit(self, tmp_path: Path):
        """No event carries an explicit full-suite marker, so a partial run at or above half of the
        largest run IS listed (documented in hooks-and-pipeline.md); one below half is not."""
        data = ComplianceData(project_root=tmp_path, timestamp="2026-05-21T00:00:00Z")
        data.work_events = [
            WorkEvent(id="ev-a", timestamp="2026-05-20T10:00:00Z", source="iterate",
                      description="full", tests_passed=1000, tests_total=1000),
            WorkEvent(id="ev-b", timestamp="2026-05-21T10:00:00Z", source="iterate",
                      description="partial 60%", tests_passed=600, tests_total=600),
            WorkEvent(id="ev-c", timestamp="2026-05-22T10:00:00Z", source="iterate",
                      description="partial 49%", tests_passed=490, tests_total=490),
        ]
        data.test_runs = []
        section = generate(data).split("## Full Suite Runs")[1].split("\n## ")[0]
        assert "600/600" in section and "490/490" not in section
