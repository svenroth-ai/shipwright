"""The span marker reads a PowerShell self-review call like a Bash one."""

import pytest

from shared.tests.test_mark_implementation_span import (
    _SESSION,
    _run_hook,
    _setup_worktree,
    read_raw_events,
)


@pytest.mark.covers("FR-01.11")
def test_backtick_continued_powershell_self_review_starts_review(git_origin_repo, monkeypatch):
    work, _ = git_origin_repo
    wt = _setup_worktree(work, "implps", "iterate-implps")
    command = ('uv run "shared\\scripts\\tools\\record_review_pass.py" record `\n'
               "  --run-id iterate-implps --review-type `\n  self --status `\n  completed")
    _run_hook(monkeypatch, wt, {"session_id": _SESSION, "tool_name": "PowerShell",
                                "tool_input": {"command": command}})
    events = read_raw_events(wt, "iterate-implps")
    assert any(e.get("event") == "start" and e.get("name") == "self_review" for e in events)
