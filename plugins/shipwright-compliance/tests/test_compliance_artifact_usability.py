"""Usability iterate 2026-06-30 — navigable compliance artifacts.

New behaviors for test-evidence.md + traceability-matrix.md:
* AC-1 Test Progression Source → Verification Timeline row (cross-file).
* AC-2 Requirements Coverage `(iter)` → timeline row (same file).
* AC-3 per-FR in-document anchors.
* AC-4 Verification Timeline descending (newest first).
* AC-5 Verification Timeline FRs → coverage-row anchor.
* AC-6 commit → GitHub diff.
* AC-7 Event column prefers an authored `summary`.
* AC-9 honest unit-only note on the synthesized Full Suite Runs table.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from scripts.lib import event_display
from scripts.lib.data_collector import (
    ComplianceData,
    RequirementInfo,
    WorkEvent,
)
from scripts.lib.rtm_generator import generate as rtm_generate
from scripts.lib.test_evidence import generate as te_generate
import pytest



def _req(fr="FR-01.01", text="Login works", split="01-auth"):
    return RequirementInfo(id=fr, text=text, priority="Must", split=split)


def _ev(eid, ts, *, source="iterate", frs=("FR-01.01",), passed=5, total=5,
        desc="work", summary="", commit="", section=""):
    return WorkEvent(
        id=eid, timestamp=ts, source=source, description=desc, summary=summary,
        commit=commit, section=section, tests_passed=passed, tests_total=total,
        affected_frs=list(frs),
    )


def _data(tmp_path, events, reqs=None):
    d = ComplianceData(project_root=tmp_path, timestamp="2026-06-30T00:00:00Z")
    d.requirements = reqs or [_req()]
    d.work_events = events
    return d


def _timeline(out: str) -> str:
    return out.split("## Verification Timeline")[1]


def _cov_row(out: str, fr="FR-01.01") -> str:
    return next(l for l in out.splitlines() if l.startswith(f"| [{fr}]"))


def _git_init_with_remote(root: Path, url: str) -> None:
    subprocess.run(["git", "init"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "remote", "add", "origin", url], cwd=root,
                   check=True, capture_output=True)


# --- AC-7 event display name + summary round-trip ------------------------

class TestEventDisplayName:
    def test_prefers_summary(self):
        we = _ev("evt-12345678", "2026-06-01T00:00:00Z",
                 desc="raw technical text", summary="Plain human summary")
        assert event_display.event_display_name(we) == "Plain human summary"

    def test_falls_back_to_cleaned_description(self):
        we = _ev("evt-12345678", "2026-06-01T00:00:00Z", desc="iterate: fix the thing")
        assert event_display.event_display_name(we) == "fix the thing"

    def test_strips_iterate_fix_prefix(self):
        we = _ev("evt-12345678", "2026-06-01T00:00:00Z", desc="iterate fix: parse env")
        assert event_display.event_display_name(we) == "parse env"

    def test_falls_back_to_id_when_empty(self):
        we = _ev("evt-12345678", "2026-06-01T00:00:00Z", desc="")
        assert event_display.event_display_name(we) == "evt-12345678"

    def test_summary_round_trips_through_from_dict(self):
        we = WorkEvent.from_dict({
            "id": "evt-aaaa1111", "ts": "2026-06-01T00:00:00Z", "source": "iterate",
            "summary": "Readable one-liner", "description": "technical",
            "tests": {"passed": 1, "total": 1},
        })
        assert we.summary == "Readable one-liner"
        assert event_display.event_display_name(we) == "Readable one-liner"


# --- AC-1 Test Progression Source link -----------------------------------

class TestProgressionSourceLink:
    """AC-1 (U6a2): the Last verified cell of the per-requirement drill-down links the RTM timeline row."""

    @pytest.mark.covers("FR-01.10")
    def test_canonical_iterate_links_cross_file(self, tmp_path):
        out = te_generate(_data(tmp_path, [_ev("evt-7620210f", "2026-06-01T00:00:00Z")]))
        assert "[iter](traceability-matrix.md#evt-7620210f)" in out

    @pytest.mark.covers("FR-01.10")
    def test_noncanonical_id_stays_plain(self, tmp_path):
        out = te_generate(_data(tmp_path, [_ev("ev-x", "2026-06-01T00:00:00Z")]))
        assert "traceability-matrix.md#evt-" not in out


# --- AC-2 Requirements Coverage (iter) link + AC-3 anchor ----------------

class TestCoverageLinks:
    def test_iter_token_links_same_file(self, tmp_path):
        out = rtm_generate(_data(tmp_path, [_ev("evt-7620210f", "2026-06-01T00:00:00Z")]))
        assert "([iter](#evt-7620210f))" in _cov_row(out)

    def test_build_source_stays_plain(self, tmp_path):
        out = rtm_generate(_data(tmp_path, [
            _ev("evt-7620210f", "2026-06-01T00:00:00Z", source="build", section="01-auth"),
        ]))
        row = _cov_row(out)
        assert "(build)" in row
        assert "[iter]" not in row

    def test_row_carries_in_document_anchor_after_link(self, tmp_path):
        out = rtm_generate(_data(tmp_path, [_ev("evt-7620210f", "2026-06-01T00:00:00Z")]))
        row = _cov_row(out)
        assert '<a id="rtm-fr-0101"></a>' in row
        # anchor sits AFTER the requirement link so the row prefix stays `| [FR-…]`
        assert row.index("](") < row.index('<a id="rtm-fr-0101"')


# --- AC-4 Verification Timeline descending -------------------------------

class TestTimelineDescending:
    def test_newest_first(self, tmp_path):
        out = rtm_generate(_data(tmp_path, [
            _ev("evt-00000001", "2026-06-01T00:00:00Z", desc="older"),
            _ev("evt-00000002", "2026-06-10T00:00:00Z", desc="newer"),
        ]))
        body = _timeline(out)
        assert body.index("newer") < body.index("older")

    def test_malformed_ts_sorts_last(self, tmp_path):
        out = rtm_generate(_data(tmp_path, [
            _ev("evt-00000003", "2026-06-05T00:00:00Z", desc="valid"),
            _ev("evt-00000004", "not-a-date", desc="broken"),
        ]))
        body = _timeline(out)
        assert body.index("valid") < body.index("broken")


# --- U6a1 Verification Timeline folded per FR (newest 10) ------------------

@pytest.mark.covers("FR-01.10/AC18")
class TestTimelineFoldedPerFr:
    def test_one_details_block_per_requirement_with_events(self, tmp_path):
        out = rtm_generate(_data(tmp_path, [_ev("evt-00000001", "2026-06-01T00:00:00Z")]))
        body = _timeline(out)
        assert body.count("<details>") == body.count("</details>") == 1
        assert "<summary>FR-01.01 Login works — 1 event</summary>" in body

    def test_only_the_newest_ten_events_of_an_fr_are_shown(self, tmp_path):
        events = [_ev(f"evt-{i:08x}", f"2026-06-{i:02d}T00:00:00Z", desc=f"work-{i:02d}") for i in range(1, 13)]
        body = _timeline(rtm_generate(_data(tmp_path, events)))
        assert "work-12" in body and "work-03" in body
        assert "work-02" not in body and "work-01" not in body
        assert "showing 10 of 12" in body

    def test_an_event_touching_two_frs_is_anchored_once(self, tmp_path):
        reqs = [_req("FR-01.01"), _req("FR-01.02", "Logout works")]
        out = rtm_generate(_data(tmp_path, [
            _ev("evt-0000000a", "2026-06-01T00:00:00Z", frs=("FR-01.01", "FR-01.02")),
        ], reqs))
        assert out.count('<a id="evt-0000000a"></a>') == 1

    def test_an_event_for_an_undeclared_fr_has_no_block(self, tmp_path):
        out = rtm_generate(_data(tmp_path, [
            _ev("evt-00000001", "2026-06-01T00:00:00Z", frs=("FR-09.99",)),
        ]))
        assert "FR-09.99" not in out
        assert "## Verification Timeline" not in out

    def test_test_evidence_links_only_to_events_the_rtm_still_carries(self, tmp_path):
        events = [_ev(f"evt-{i:08x}", f"2026-06-{i:02d}T00:00:00Z") for i in range(1, 13)]
        out = te_generate(_data(tmp_path, events))
        assert "traceability-matrix.md#evt-0000000c" in out      # newest 10 kept
        assert "traceability-matrix.md#evt-00000001" not in out  # folded away: plain text
