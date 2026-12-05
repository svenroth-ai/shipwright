"""The grade line of the intent report (intent pyramid U6b): the contradiction is computed, never written by hand."""

from __future__ import annotations

import pytest

from scripts.lib._grade_types import DimensionResult, GradeReport
from scripts.lib.audit_disclosure import ABSENT, INVALID, VALID, AuditFreshness, AuditRecord
from scripts.lib.intent_report import cross_check, cross_check_issue, grade_block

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
