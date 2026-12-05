"""Decision tests for the campaign Stop guard (FR-01.11 AC100): continue, wait, stop honestly."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _campaign_stop_guard_helpers import SESSION, _codes, _seed, _stop, _unit  # noqa: E402
from lib import campaign_stop_guard as csg  # noqa: E402
from lib import campaign_stop_state as st  # noqa: E402
from lib import iterate_stop_guard as isg  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC100")


def test_open_ready_unit_blocks_and_names_next_step(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "merged", merged_commit="a" * 40), _unit("U2", "pending", depends_on=["U1"])])
    out = _stop(main, tmp_path)
    assert out and out["decision"] == "block"
    assert "U2" in out["reason"] and "autonomous_loop.py" in out["reason"]


def test_inline_unit_without_runner_is_held_to_merged(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    out = _stop(main, tmp_path)
    assert out and "U1" in out["reason"] and "MERGED" in out["reason"]


def test_returned_runner_and_inflight_runner_are_different(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "running")])
    assert _stop(main, tmp_path) is not None  # nothing in flight: block
    out = _stop(main, tmp_path, bg=[{"id": "task-1", "type": "agent"}])
    assert out is None  # a live runner: waiting is the job
    assert _codes(main)[-1] == "waiting-background"


def test_waiting_does_not_consume_budget(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "running")])
    for _ in range(5):
        assert _stop(main, tmp_path, bg=[{"id": "t"}]) is None
    state = json.loads((main / ".shipwright/runtime/campaign-stop-guard/campaign-demo.json").read_text("utf-8"))
    assert state.get("blocks", 0) == 0 and state.get("futile", 0) == 0


def _age_task(main: Path, task_id: str, hours: float) -> None:
    path = main / ".shipwright/runtime/campaign-stop-guard/campaign-demo.json"
    state = json.loads(path.read_text("utf-8"))
    state["wait_tasks"][task_id] = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
    path.write_text(json.dumps(state), "utf-8")


def test_wait_past_deadline_is_a_failure_to_handle(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "running")])
    assert _stop(main, tmp_path, bg=[{"id": "t"}]) is None
    _age_task(main, "t", 9)
    out = _stop(main, tmp_path, bg=[{"id": "t"}])
    assert out and "unusually long" in out["reason"] and "fallback" in out["reason"]


def test_each_task_has_its_own_clock(tmp_path):
    """An expired task is asked about even while a fresh one is live; a fresh task does not inherit its clock."""
    main = _seed(tmp_path, [_unit("U1", "running"), _unit("U2", "running")])
    assert _stop(main, tmp_path, bg=[{"id": "old"}, {"id": "young"}]) is None
    _age_task(main, "old", 9)  # one task is past its bound, the other is not
    out = _stop(main, tmp_path, bg=[{"id": "old"}, {"id": "young"}])
    assert out and "unusually long" in out["reason"]  # a fresh task does not mask the expired one
    assert _stop(main, tmp_path, bg=[{"id": "old"}, {"id": "young"}]) is None  # asked once; only 'old' was re-armed
    assert _stop(main, tmp_path, bg=[{"id": "old"}, {"id": "retry"}]) is None  # the new task starts a fresh clock


def test_terminal_campaign_allows_stop_only_once_finalized(tmp_path):
    units = [_unit("U1", "merged", merged_commit="a" * 40), _unit("U2", "failed"), _unit("U3", "held")]
    main = _seed(tmp_path, units)
    out = _stop(main, tmp_path)  # every unit done, step 4 still owed
    assert out and "not finalized" in out["reason"] and "release the campaign lock" in out["reason"]
    main2 = _seed(tmp_path / "f", units, finalized=True)
    assert _stop(main2, tmp_path / "f") is None
    assert _codes(main2) == ["campaign-terminal"]


def test_blocked_pending_only_is_stalled_not_trapped(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "failed"), _unit("U2", "pending", depends_on=["U1"])])
    assert _stop(main, tmp_path) is None
    assert _codes(main) == ["campaign-stalled"]


def test_recorded_blocker_allows_stop_including_new_codes(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    for code in ("action-denied", "resource-limit"):
        isg.record_hard_blocker(main, "campaign-demo", code, "the exact action and the missing rule")
        assert _stop(main, tmp_path) is None
        assert _codes(main)[-1] == "recorded-blocker"
        isg.clear_hard_blocker(main, "campaign-demo")


def test_other_session_and_foreign_campaign_are_not_intercepted(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")], owner="someone-else")
    assert _stop(main, tmp_path) is None
    assert not (main / ".shipwright/runtime/campaign-stop-guard").exists()
    assert _stop(main, tmp_path, session="unrelated") is None


def test_unreadable_state_fails_open_and_is_recorded(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    (main / ".worktrees/campaign-demo/.shipwright/loop_state.json").write_text("{not json", "utf-8")
    assert _stop(main, tmp_path) is None
    assert _codes(main) == ["state-unreadable"]


def test_futile_blocks_are_bounded_and_reported(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    results = [_stop(main, tmp_path, tools=1) for _ in range(csg.MAX_FUTILE_BLOCKS + 1)]
    assert results[0] is not None and results[-1] is None
    assert _codes(main)[-1] == "continuation-bound"


def test_progress_resets_futile_counter(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    for tools in range(1, 2 * csg.MAX_FUTILE_BLOCKS + 1):
        assert _stop(main, tmp_path, tools=tools) is not None  # a tool call between every Stop


def test_kill_switch_short_circuits_without_any_io(tmp_path, monkeypatch):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    monkeypatch.setenv("SHIPWRIGHT_CAMPAIGN_STOP_GUARD", "0")
    assert _stop(main, tmp_path) is None
    assert not (main / ".shipwright/runtime/campaign-stop-guard").exists()


def test_every_allow_reason_is_catalogued(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "merged", merged_commit="a" * 40)], finalized=True)
    _stop(main, tmp_path)
    assert set(_codes(main)) <= csg.STOP_REASONS


def test_long_running_orchestrator_is_still_guarded(tmp_path):
    """Lock ownership proves liveness; a run pointer older than 48 h must not silently unguard the campaign."""
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    ptr = main / ".shipwright/iterate_active" / f"{SESSION}.json"
    data = json.loads(ptr.read_text("utf-8"))
    data["created_at"] = (datetime.now(timezone.utc) - timedelta(hours=100)).isoformat()
    ptr.write_text(json.dumps(data), "utf-8")
    assert _stop(main, tmp_path) is not None


def test_corrupt_lock_of_own_campaign_is_recorded_not_silent(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    (main / ".worktrees/campaign-demo/.shipwright/campaign_session.lock.json").write_text("{broken", "utf-8")
    assert _stop(main, tmp_path) is None
    assert _codes(main) == ["state-unreadable"]


def test_internal_error_fails_open_and_repeats_are_named(tmp_path, monkeypatch):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])

    def boom(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(csg, "_decide", boom)
    for _ in range(csg.FAILOPEN_REPORT_AT):
        assert _stop(main, tmp_path) is None
    log = (main / ".shipwright/runtime/campaign-stop-guard/campaign-demo.log.jsonl").read_text("utf-8")
    rows = [json.loads(ln) for ln in log.splitlines()]
    assert [r["reason_code"] for r in rows] == ["fail-open"] * csg.FAILOPEN_REPORT_AT
    assert rows[-1]["repeated"] is True and rows[0]["repeated"] is False
    assert "blocks" in rows[0] and "futile" in rows[0]


def test_error_before_the_campaign_is_known_is_logged(tmp_path, monkeypatch):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])

    def boom(*a, **k):
        raise OSError("disk")

    monkeypatch.setattr(st, "find_owned_campaign", boom)
    assert _stop(main, tmp_path) is None
    log = main / ".shipwright/runtime/campaign-stop-guard/campaign-demo.log.jsonl"
    assert json.loads(log.read_text("utf-8").splitlines()[-1])["reason_code"] == "fail-open"


def test_transcript_tracker_wait_is_honoured(tmp_path):
    """No payload field (an older client): a launched, unfinished runner in the transcript still counts as waiting."""
    main = _seed(tmp_path, [_unit("U1", "running")])
    now = datetime.now(timezone.utc).isoformat()
    launch = {"type": "user", "timestamp": now, "toolUseResult": {"isAsync": True},
              "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "ok"}]}}
    path = tmp_path / "t.jsonl"
    path.write_text(json.dumps(launch) + chr(10), "utf-8")
    assert csg.run({"session_id": SESSION, "transcript_path": str(path)}, cwd=main) is None
    assert _codes(main) == ["waiting-background"]


def test_lock_proves_ownership_when_the_pointer_is_gone_not_when_it_names_a_plain_run(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    ptr = main / ".shipwright/iterate_active" / f"{SESSION}.json"
    data = json.loads(ptr.read_text("utf-8"))
    data["worktree_path"] = str(main / ".worktrees" / "plain-iterate")
    assert st.find_owned_campaign(main, SESSION, data) is None  # a plain run is left to its own guard
    assert st.find_owned_campaign(main, SESSION, None).slug == "campaign-demo"  # pointer pruned: the lock proves it
    assert st.find_owned_campaign(main, "someone-else", None) is None
