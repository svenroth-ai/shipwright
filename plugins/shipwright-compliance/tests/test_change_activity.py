"""U6d: the change history is a dashboard block, and the file keeps only a pointer (FR-01.10/AC21)."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.lib._change_activity import change_activity_lines
from scripts.lib.change_history import generate as generate_history
from scripts.lib.collectors._types import CommitEntry, RequirementInfo, WorkEvent
from scripts.lib.compliance_report import render
from scripts.lib.data_collector import ComplianceData

pytestmark = pytest.mark.covers("FR-01.10/AC21")

REPORT = {"capabilities": [{"id": "CAP-01", "name": "Billing"}, {"id": "CAP-02", "name": "Reports"},
                           {"id": "CAP-03", "name": "Quiet"}]}


def _req(fr: str, cap: str = "") -> RequirementInfo:
    return RequirementInfo(id=fr, text="x", priority="Must", split="s", capability=cap)


def _event(n: int, stamp: str, frs: list[str]) -> WorkEvent:
    return WorkEvent(id=f"e{n}", timestamp=stamp, source="iterate", affected_frs=frs)


def _commit(n: int, *, co: tuple[str, ...] = (), author: str = "Sven") -> CommitEntry:
    return CommitEntry(hash=f"h{n}", type="feat", scope=None, description=f"change {n}", date="2026-12-01",
                       author=author, co_authors=co)


def _data(events=(), commits=(), reqs=None, stamp="2026-12-05T10:00:00Z") -> ComplianceData:
    data = ComplianceData(project_root=Path("."))
    data.work_events = list(events)
    data.commits = list(commits)
    data.requirements = reqs if reqs is not None else [
        _req("FR-01", "CAP-01"), _req("FR-02", "CAP-02"), _req("FR-03", "CAP-99"), _req("FR-04", "")]
    data.timestamp = stamp
    return data


def _table(lines: list[str]) -> dict[str, tuple[str, str]]:
    rows = {}
    for line in lines:
        if line.startswith("| ") and not line.startswith("| Capability") and not line.startswith("|---"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            rows[cells[0]] = (cells[1], cells[2])
    return rows


class TestPerCapability:
    def test_counts_last_30_days_and_all_time_against_the_pinned_timestamp(self):
        data = _data(events=[_event(1, "2026-12-01T00:00:00Z", ["FR-01"]),
                             _event(2, "2026-10-01T00:00:00Z", ["FR-01"]),     # older than 30 days
                             _event(3, "2026-11-20T00:00:00Z", ["FR-02"])])
        rows = _table(change_activity_lines(data, REPORT))
        assert rows["CAP-01 Billing"] == ("1", "2")
        assert rows["CAP-02 Reports"] == ("1", "1")

    def test_a_capability_without_events_still_has_its_row(self):
        rows = _table(change_activity_lines(_data(events=[_event(1, "2026-12-01T00:00:00Z", ["FR-01"])]), REPORT))
        assert rows["CAP-03 Quiet"] == ("0", "0")

    def test_an_event_counts_under_every_capability_it_touched(self):
        rows = _table(change_activity_lines(_data(events=[_event(1, "2026-12-01T00:00:00Z", ["FR-01", "FR-02"])]), REPORT))
        assert rows["CAP-01 Billing"] == ("1", "1") and rows["CAP-02 Reports"] == ("1", "1")

    def test_an_event_without_a_requirement_is_unassigned(self):
        rows = _table(change_activity_lines(_data(events=[_event(1, "2026-12-01T00:00:00Z", [])]), REPORT))
        assert rows["Unassigned (no declared capability)"] == ("1", "1")

    def test_a_requirement_with_an_undeclared_capability_is_unassigned_like_in_the_intent_report(self):
        # FR-03 names CAP-99 (not declared in intent.md), FR-04 names none.
        rows = _table(change_activity_lines(_data(events=[_event(1, "2026-12-01T00:00:00Z", ["FR-03", "FR-04"])]), REPORT))
        assert rows["Unassigned (no declared capability)"] == ("1", "1")
        assert rows["CAP-01 Billing"] == ("0", "0")

    def test_an_event_naming_a_declared_and_an_unassigned_requirement_counts_only_under_the_capability(self):
        rows = _table(change_activity_lines(_data(events=[_event(1, "2026-12-01T00:00:00Z", ["FR-01", "FR-04"])]), REPORT))
        assert rows["CAP-01 Billing"] == ("1", "1")
        assert "Unassigned (no declared capability)" not in rows

    def test_without_a_pinned_timestamp_the_window_is_not_available(self):
        rows = _table(change_activity_lines(_data(events=[_event(1, "2026-12-01T00:00:00Z", ["FR-01"])], stamp=""), REPORT))
        assert rows["CAP-01 Billing"] == ("n/a", "1")

    def test_without_declared_capabilities_one_row_counts_everything(self):
        rows = _table(change_activity_lines(_data(events=[_event(1, "2026-12-01T00:00:00Z", ["FR-01"])]), {"capabilities": []}))
        assert rows == {"All changes (no capabilities declared)": ("1", "1")}

    def test_unreadable_git_history_with_recorded_work_is_not_reported_as_no_commits(self):
        text = generate_history(_data(events=[_event(1, "2026-12-01T00:00:00Z", ["FR-01"])]))
        assert "Commit history unavailable" in text and "No commits found" not in text
        assert "Total commits: unavailable" in text and "Total commits: 0" not in text

    def test_the_pointer_does_not_claim_the_changelog_lists_every_commit(self):
        assert "commit by commit" not in generate_history(_data(commits=[_commit(1)]))
        assert "commit by commit" not in "\n".join(change_activity_lines(_data(commits=[_commit(1)]), REPORT))

    def test_two_renders_are_identical(self):
        data = _data(events=[_event(1, "2026-12-01T00:00:00Z", ["FR-01"])], commits=[_commit(1)])
        assert change_activity_lines(data, REPORT) == change_activity_lines(data, REPORT)

    def test_nothing_recorded_is_an_empty_block(self):
        assert change_activity_lines(_data(), REPORT) == []


class TestAiShare:
    TRAILER = "Claude Sonnet 5.5 <noreply@anthropic.com>"

    def test_counts_commits_with_a_claude_co_author_trailer(self):
        commits = [_commit(1, co=(self.TRAILER,)), _commit(2), _commit(3, co=("Jane <jane@example.com>",))]
        text = "\n".join(change_activity_lines(_data(commits=commits), REPORT))
        assert "AI share: 1 of 3 commits (33%)" in text

    def test_a_claude_author_counts_too(self):
        text = "\n".join(change_activity_lines(_data(commits=[_commit(1, author="Claude")]), REPORT))
        assert "AI share: 1 of 1 commits (100%)" in text

    def test_an_unreadable_history_is_not_reported_as_zero_percent(self):
        text = "\n".join(change_activity_lines(_data(events=[_event(1, "2026-12-01T00:00:00Z", ["FR-01"])], commits=[]), REPORT))
        assert "commit history unavailable" in text and "0%" not in text

    def test_links_the_changelog(self):
        assert "[CHANGELOG.md](../../CHANGELOG.md)" in "\n".join(change_activity_lines(_data(commits=[_commit(1)]), REPORT))


class TestDashboardAndPointer:
    def test_the_dashboard_carries_the_block_folded(self):
        data = _data(events=[_event(1, "2026-12-01T00:00:00Z", ["FR-01"])], commits=[_commit(1)])
        text = render(data)[0]
        assert "<summary>Change activity: changes per capability and AI share</summary>" in text
        assert "| Capability | Last 30 days | All time |" in text and "AI share:" in text

    def test_the_file_is_a_short_pointer_that_keeps_the_ai_attribution_rows(self):
        commits = [_commit(1, co=(TestAiShare.TRAILER,)), _commit(2)]
        text = generate_history(_data(commits=commits))
        assert len(text.splitlines()) <= 20
        assert "| Total commits | 2 |" in text and "| AI-assisted commits | 1 |" in text
        assert "| Human-authored commits | 1 |" in text
        assert "dashboard.md" in text and "CHANGELOG.md" in text
        assert "## Changes by Type" not in text and "mermaid" not in text

    def test_the_pointer_without_commits_says_so(self):
        assert "No commits found" in generate_history(_data())
