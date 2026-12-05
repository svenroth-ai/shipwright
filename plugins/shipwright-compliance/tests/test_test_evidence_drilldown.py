"""Drill-down cells that must agree with the RTM status next to them (intent pyramid U6a2, FR-01.10 AC19).

Split from test_test_evidence.py, which sits at its bloat baseline.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.lib.data_collector import ComplianceData, RequirementInfo, WorkEvent
from scripts.lib.test_evidence import generate


def _data(tmp_path: Path, **event) -> ComplianceData:
    data = ComplianceData(project_root=tmp_path, timestamp="2026-04-06T00:00:00Z")
    data.work_events = [WorkEvent(id="ev-1", timestamp="2026-04-06T10:00:00Z", source="iterate",
                                  description="Add feature", affected_frs=["FR-01.01"], **event)]
    data.requirements = [RequirementInfo(id="FR-01.01", text="Login works", priority="Must", split="01-auth")]
    return data


def _row(data: ComplianceData) -> list[str]:
    row = next(l for l in generate(data).splitlines() if l.startswith("| FR-01.01"))
    return [c.strip() for c in row.strip("|").split("|")]


def _manifest(root: Path, node: dict) -> None:
    path = root / ".shipwright" / "compliance" / "test-traceability.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"schema_version": 4, "requirements": {"01::FR-01.01": {"id": "FR-01.01", **node}}}),
                    encoding="utf-8")


@pytest.mark.covers("FR-01.10")
class TestDrilldownAgreesWithTheRtm:
    def test_tagged_but_never_run_layer_is_not_a_gap(self, tmp_path: Path):
        """A real manifest is generated without a run: coverage MISSING, the link tagged and not_run."""
        _manifest(tmp_path, {"coverage": {"unit": "MISSING"}, "tests": {"unit": [{"executed": "not_run"}]}})
        cells = _row(_data(tmp_path, tests_passed=10, tests_total=10))
        assert cells[1] == "Tested" and cells[4] == "tagged, not run"

    def test_unrecognised_coverage_value_is_unknown_not_not_required(self, tmp_path: Path):
        _manifest(tmp_path, {"coverage": {"unit": "ok", "integration": "weird"}})
        assert _row(_data(tmp_path, tests_passed=10, tests_total=10))[4:7] == ["ok", "—", "n/a"]
