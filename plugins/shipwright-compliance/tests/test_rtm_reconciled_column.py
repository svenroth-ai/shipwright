"""cc3 (AR-05): the RTM's reconciliation status + readability, consuming BP-2 (reworked by U6a1).

Pins, in a separate file because ``test_rtm_generator.py`` is a frozen anti-ratchet baseline entry:

1. the status ``Needs re-verification`` keyed on the BP-2 reconciliation helper (the old
   ``Reconciled?`` column is folded into the one status, not a second signal);
2. age-alone NEVER flags (touched-and-tested-in-2020 stays ``Tested``);
3. the FR is a TITLE only (its ``Name``, at most 80 characters), never the description;
4. ``Last verified`` links the ``evt-`` evidence to its timeline anchor;
5. a legend decodes the columns.

The agreement test proves the status and the Control-Grade reconciliation dimension read the
SAME ``_reconciliation`` helper, so they can never disagree.
"""

from __future__ import annotations

from pathlib import Path

from scripts.lib._reconciliation import compute_reconciliation
from scripts.lib.data_collector import ComplianceData, RequirementInfo, WorkEvent
from scripts.lib.rtm_generator import generate
import pytest



def _data(tmp_path: Path, events, requirements=None) -> ComplianceData:
    data = ComplianceData(project_root=tmp_path, timestamp="2026-06-28T00:00:00Z")
    data.requirements = requirements or [
        RequirementInfo(id="FR-01.01", text="Login works", priority="Must", split="01-auth"),
    ]
    data.work_events = events
    return data


def _row(result: str, fr_id: str = "FR-01.01") -> str:
    rows = [l for l in result.splitlines() if l.startswith(f"| [{fr_id}]")]
    assert rows, f"{fr_id} coverage row missing"
    return rows[0]


def _status(row: str) -> str:
    """Cells: 1=Requirement 2=Status 3=Tests passing 4=Last verified 5=Scenario."""
    return row.split("|")[2].strip()


def _ev(eid, ts, *, frs=("FR-01.01",), passed=0, total=0, fr_impact=None, desc="work"):
    return WorkEvent(
        id=eid, timestamp=ts, source="iterate", description=desc,
        tests_passed=passed, tests_total=total,
        affected_frs=list(frs), fr_impact=fr_impact or {},
    )


# ---------------------------------------------------------------------------
# Reconciled? column
# ---------------------------------------------------------------------------

@pytest.mark.covers("FR-01.10/AC18")
class TestReconciliationStatus:
    def test_header_has_the_four_plain_columns(self, tmp_path: Path):
        result = generate(_data(tmp_path, [_ev("evt-00000001", "2026-06-01T00:00:00Z",
                                                passed=5, total=5)]))
        assert "| Requirement | Status | Tests passing | Last verified | Scenario |" in result
        for dropped in ("Reconciled?", "Last tested", "Verified By", "Priority"):
            assert dropped not in result

    def test_behavior_touch_reverified_is_tested(self, tmp_path: Path):
        result = generate(_data(tmp_path, [
            _ev("evt-aaaa1111", "2026-06-01T00:00:00Z", passed=5, total=5,
                fr_impact={"FR-01.01": "modify"}),
        ]))
        assert _status(_row(result)) == "Tested"

    def test_behavior_touch_unverified_needs_reverification(self, tmp_path: Path):
        result = generate(_data(tmp_path, [
            _ev("evt-bbbb2222", "2026-06-01T00:00:00Z", passed=0, total=0,
                fr_impact={"FR-01.01": "modify"}),
        ]))
        assert _status(_row(result)) == "Needs re-verification"

    def test_not_behavior_touched_is_just_tested(self, tmp_path: Path):
        result = generate(_data(tmp_path, [
            _ev("evt-cccc3333", "2026-06-01T00:00:00Z", passed=5, total=5),
        ]))
        assert _status(_row(result)) == "Tested"

    def test_age_alone_never_flags(self, tmp_path: Path):
        # A 2020 behavior change that WAS re-verified stays Tested forever. (AR-05 AC-1.)
        result = generate(_data(tmp_path, [
            _ev("evt-dddd4444", "2020-01-01T00:00:00Z", passed=3, total=3,
                fr_impact={"FR-01.01": "modify"}),
        ]))
        assert _status(_row(result)) == "Tested"
        assert "## Needs attention" not in result

    def test_later_test_reconciles_earlier_touch(self, tmp_path: Path):
        result = generate(_data(tmp_path, [
            _ev("evt-eeee5555", "2026-06-01T00:00:00Z", passed=0, total=0,
                fr_impact={"FR-01.01": "modify"}),
            _ev("evt-ffff6666", "2026-06-05T00:00:00Z", passed=8, total=8),
        ]))
        assert _status(_row(result)) == "Tested"

    def test_unreconciled_fr_is_listed_under_needs_attention(self, tmp_path: Path):
        result = generate(_data(tmp_path, [
            _ev("evt-77770000", "2026-06-01T00:00:00Z", passed=0, total=0,
                fr_impact={"FR-01.01": "modify"}),
        ]))
        block = result.split("## Needs attention")[1].split("##")[0]
        assert "FR-01.01" in block and "Needs re-verification" in block


@pytest.mark.covers("FR-01.10/AC18")
class TestStatusAgreesWithHelper:
    def test_per_fr_status_matches_compute_reconciliation(self, tmp_path: Path):
        events = [
            _ev("evt-11110000", "2026-06-01T00:00:00Z", frs=["FR-01.01"], passed=9, total=9,
                fr_impact={"FR-01.01": "modify"}),                       # reconciled
            _ev("evt-22220000", "2026-06-02T00:00:00Z", frs=["FR-01.02"], passed=0, total=0,
                fr_impact={"FR-01.02": "modify"}),                       # needs re-verify
            _ev("evt-33330000", "2026-06-03T00:00:00Z", frs=["FR-01.03"], passed=4, total=4),  # untouched
        ]
        reqs = [
            RequirementInfo(id="FR-01.01", text="A", priority="Must", split="01-x"),
            RequirementInfo(id="FR-01.02", text="B", priority="Must", split="01-x"),
            RequirementInfo(id="FR-01.03", text="C", priority="Must", split="01-x"),
        ]
        rec = compute_reconciliation(events)
        result = generate(_data(tmp_path, events, requirements=reqs))
        for req in reqs:
            flagged = _status(_row(result, req.id)) == "Needs re-verification"
            assert flagged == (rec.status(req.id) == "needs_reverification")


@pytest.mark.covers("FR-01.10/AC18")
class TestReadability:
    def test_the_fr_is_a_title_not_the_description(self, tmp_path: Path):
        long_text = "The system SHALL render a very long description. " * 8
        result = generate(_data(
            tmp_path,
            [_ev("evt-aabb0011", "2026-06-01T00:00:00Z", passed=5, total=5)],
            requirements=[RequirementInfo(id="FR-01.01", text=long_text, name="Login with a link",
                                          priority="Must", split="01-auth")],
        ))
        row = _row(result)
        assert "Login with a link" in row
        assert "SHALL render" not in row

    def test_a_title_is_cut_at_80_characters(self, tmp_path: Path):
        result = generate(_data(
            tmp_path,
            [_ev("evt-aabb0011", "2026-06-01T00:00:00Z", passed=5, total=5)],
            requirements=[RequirementInfo(id="FR-01.01", text="x " * 100, priority="Must", split="01-a")],
        ))
        title = _row(result).split("|")[1].split("</a> ")[1].strip()
        assert len(title) == 80 and title.endswith("…")

    def test_last_verified_links_to_the_timeline_anchor(self, tmp_path: Path):
        result = generate(_data(tmp_path, [
            _ev("evt-12345678", "2026-06-01T00:00:00Z", passed=5, total=5, desc="do work"),
        ]))
        assert "2026-06-01 ([iter](#evt-12345678))" in _row(result)
        assert '<a id="evt-12345678">' in result  # matching timeline anchor

    def test_malformed_evt_id_not_linked(self, tmp_path: Path):
        result = generate(_data(tmp_path, [
            _ev("ev-1", "2026-06-01T00:00:00Z", passed=5, total=5),
        ]))
        assert "[iter](" not in _row(result)

    def test_legend_decodes_columns(self, tmp_path: Path):
        result = generate(_data(tmp_path, [
            _ev("evt-cafe0001", "2026-06-01T00:00:00Z", passed=5, total=5),
        ]))
        assert "**How to read this**" in result
        assert "passed/total" in result
        assert "not a penalty" in result          # Last verified is age-neutral


class TestNullReconciliationFallback:
    """In a minimal env where the BP-2 helper can't be imported, the column
    degrades to ``—`` (untouched) instead of crashing the whole RTM render."""

    def test_null_reconciliation_reads_untouched(self):
        from scripts.lib._rtm_reconciliation_render import _NullReconciliation

        null = _NullReconciliation()
        assert null.status("FR-01.01") == "untouched"
        assert null.unreconciled == set()

    def test_safe_wrapper_returns_usable_object(self):
        # Normal input yields a real Reconciliation with the expected status.
        from scripts.lib._rtm_reconciliation_render import _compute_reconciliation_safe

        rec = _compute_reconciliation_safe([
            _ev("evt-feed0001", "2026-06-01T00:00:00Z", passed=0, total=0,
                fr_impact={"FR-01.01": "modify"}),
        ])
        assert rec.status("FR-01.01") == "needs_reverification"
        assert rec.status("FR-09.99") == "untouched"
