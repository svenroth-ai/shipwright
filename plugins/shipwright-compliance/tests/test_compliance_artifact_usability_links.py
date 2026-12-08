"""Commit links, suite note, anchors and UTC dates (split from ``test_compliance_artifact_usability.py``)."""

from __future__ import annotations

from pathlib import Path
from scripts.lib import event_display
from scripts.lib._rtm_links import (
    commit_cell,
    fr_anchor_id,
    resolve_repo_url,
    utc_date,
)
from scripts.lib.data_collector import (
    TestRunEvent as _TestRunEvent,
)
from scripts.lib.rtm_generator import generate as rtm_generate
from scripts.lib.test_evidence import generate as te_generate

from .test_compliance_artifact_usability import (  # noqa: E402
    _ev,
    _data,
    _timeline,
    _git_init_with_remote,
)


# --- AC-6 commit link ----------------------------------------------------

class TestCommitLink:
    def test_commit_cell_links_when_repo_url(self):
        assert commit_cell("abc1234def", "https://github.com/o/r") == \
            "[abc1234](https://github.com/o/r/commit/abc1234def)"

    def test_commit_cell_plain_without_url(self):
        assert commit_cell("abc1234def", "") == "abc1234"

    def test_commit_cell_dash_without_commit(self):
        assert commit_cell("", "https://github.com/o/r") == "—"

    def test_resolve_repo_url_https_strips_dotgit(self, tmp_path):
        _git_init_with_remote(tmp_path, "https://github.com/o/r.git")
        assert resolve_repo_url(tmp_path) == "https://github.com/o/r"

    def test_resolve_repo_url_ssh_normalized(self, tmp_path):
        _git_init_with_remote(tmp_path, "git@github.com:o/r.git")
        assert resolve_repo_url(tmp_path) == "https://github.com/o/r"

    def test_resolve_repo_url_empty_when_no_repo(self, tmp_path):
        assert resolve_repo_url(tmp_path) == ""

    def test_timeline_commit_links_when_resolvable(self, tmp_path):
        _git_init_with_remote(tmp_path, "https://github.com/o/r.git")
        out = rtm_generate(_data(tmp_path, [
            _ev("evt-00000001", "2026-06-01T00:00:00Z", commit="deadbeefcafe"),
        ]))
        assert "(https://github.com/o/r/commit/deadbeefcafe)" in _timeline(out)


# --- AC-9 synthesized Full Suite Runs honest note ------------------------

class TestFullSuiteNote:
    def test_synthesis_carries_note(self, tmp_path):
        out = te_generate(_data(tmp_path, [
            _ev("evt-00000001", "2026-06-01T00:00:00Z", passed=10, total=10),
        ]))
        assert "## Full Suite Runs" in out
        assert "no `test_run` events" in out

    def test_real_test_run_path_has_no_note(self, tmp_path):
        data = _data(tmp_path, [_ev("evt-00000001", "2026-06-01T00:00:00Z", passed=1, total=1)])
        data.test_runs = [_TestRunEvent(
            id="tr-1", timestamp="2026-06-01T00:00:00Z", trigger="ci",
            unit_passed=5, unit_total=5, unit_evaluated=True,
        )]
        out = te_generate(data)
        assert "## Full Suite Runs" in out
        assert "no `test_run` events" not in out


# --- meta: EVENT_ID_RE drift pin -----------------------------------------

def test_event_id_re_matches_rtm_render_pattern():
    from scripts.lib._rtm_reconciliation_render import _EVENT_ID_RE
    assert event_display.EVENT_ID_RE.pattern == _EVENT_ID_RE.pattern


def test_fr_anchor_id_shape():
    assert fr_anchor_id("FR-01.01") == "rtm-fr-0101"


def test_f5b_reference_documents_summary_field():
    """AC-8: the iterate F5b reference instructs authoring a plain `summary`."""
    f5b = (Path(__file__).resolve().parents[2]
           / "shipwright-iterate" / "skills" / "iterate" / "references" / "F5b.md")
    text = f5b.read_text(encoding="utf-8")
    assert '"summary"' in text
    assert "event-extras-json" in text


# --- Timeline Date column UTC-normalized (cross-timezone monotonicity) --------

class TestTimelineUtcDate:
    def test_utc_date_normalizes_offset(self):
        # 00:27 at +02:00 is 22:27 the PREVIOUS day in UTC.
        assert utc_date("2026-05-13T00:27:38+02:00") == "2026-05-12"
        assert utc_date("2026-05-12T22:51:57.835014+00:00") == "2026-05-12"
        assert utc_date("2026-05-12T10:00:00Z") == "2026-05-12"

    def test_utc_date_fallback_on_unparseable(self):
        assert utc_date("garbage") == "garbage"
        assert utc_date("") == ""

    def test_timeline_date_column_monotonic_across_timezones(self, tmp_path):
        # Real-data repro: a +02:00 near-midnight event sorts by UTC instant but
        # previously printed its local date (one day ahead) → visual inversion.
        out = rtm_generate(_data(tmp_path, [
            _ev("evt-0c3127ae", "2026-05-12T22:51:57+00:00", desc="utc event"),
            _ev("evt-a0277cdf", "2026-05-13T00:27:38+02:00", desc="plus2 event"),
        ]))
        tl = _timeline(out)
        # The +02:00 event renders its UTC date (05-12), not its local 05-13.
        plus2_row = next(l for l in tl.splitlines() if "plus2 event" in l)
        assert plus2_row.split("|")[-2].strip() == "2026-05-12"
        assert "2026-05-13" not in plus2_row
        # Date column is non-increasing (no inversion).
        rows = [l for l in tl.splitlines()
                if l.startswith("| ") and "|---" not in l and not l.startswith("| Event ")]
        dates = [r.split("|")[-2].strip() for r in rows]
        dates = [d for d in dates if len(d) == 10 and d[4] == "-"]
        assert all(dates[i] >= dates[i + 1] for i in range(len(dates) - 1))
