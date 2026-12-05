"""Edge and boundary tests for the campaign Stop guard (FR-01.11 AC100): legacy rows, pointer rewrites, scope, tool."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _campaign_stop_guard_helpers import TOOL_ENV, SESSION, _codes, _seed, _stop, _transcript, _unit  # noqa: E402
from lib import campaign_stop_guard as csg  # noqa: E402
from lib import campaign_stop_state as st  # noqa: E402
from lib import iterate_stop_guard as isg  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC100")


def test_legacy_complete_unit_still_owes_merge_and_finalize(tmp_path):
    """Serial campaigns write `complete` at record time, before the merge: that is not the end."""
    main = _seed(tmp_path, [_unit("U1", "complete")])
    out = _stop(main, tmp_path)
    assert out and "merged and finalized" in out["reason"] and "release the campaign lock" in out["reason"]
    main2 = _seed(tmp_path / "b", [_unit("U1", "complete"), _unit("U2", "pending")])
    out = _stop(main2, tmp_path / "b")
    assert out and "U1" in out["reason"]  # the merge comes before claiming U2


def test_escalated_unit_waits_for_a_person_and_is_not_called_terminal(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "merged", merged_commit="a" * 40), _unit("U2", "escalated")])
    assert _stop(main, tmp_path) is None
    assert _codes(main) == ["campaign-stalled"]


def test_new_transcript_or_session_resets_the_futile_counter(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    for _ in range(csg.MAX_FUTILE_BLOCKS - 1):
        assert _stop(main, tmp_path, tools=500) is not None
    other = tmp_path / "second"
    other.mkdir()
    out = csg.run({"session_id": SESSION, "transcript_path": str(_transcript(other, 12)),
                   "background_tasks": []}, cwd=main)
    assert out is not None  # 12 < 500 but a different transcript: real work, not futile


def test_missing_transcript_falls_back_to_the_unit_status_fingerprint(tmp_path):
    """No transcript_path: progress is judged from the unit statuses, so a stuck session is still bounded."""
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    results = [csg.run({"session_id": SESSION, "background_tasks": []}, cwd=main)
               for _ in range(csg.MAX_FUTILE_BLOCKS + 1)]
    assert results[0] is not None and results[-1] is None and _codes(main)[-1] == "continuation-bound"


def test_corrupt_counters_and_pointer_shape_do_not_break_the_guard(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    path = main / ".shipwright/runtime/campaign-stop-guard/campaign-demo.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"blocks": None, "futile": "x", "tool_count": None}), "utf-8")
    assert _stop(main, tmp_path) is not None
    (main / ".shipwright/iterate_active" / f"{SESSION}.json").write_text("[1, 2]", "utf-8")
    assert _stop(main, tmp_path) is not None  # a malformed pointer is ignored; the lock still proves ownership


def test_per_unit_worktree_resolves_to_its_campaign_root(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    unit_wt = main / ".worktrees" / "campaign-demo--U1"
    unit_wt.mkdir(parents=True)
    ptr = main / ".shipwright/iterate_active" / f"{SESSION}.json"
    data = json.loads(ptr.read_text("utf-8"))
    data["worktree_path"] = str(unit_wt)
    ptr.write_text(json.dumps(data), "utf-8")
    assert _stop(main, tmp_path) is not None


def test_block_message_carries_the_full_run_id(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    assert "--campaign campaign-demo" in _stop(main, tmp_path)["reason"]


def test_blocker_is_keyed_to_the_campaign_not_to_the_rewritten_pointer(tmp_path):
    """Every unit setup rewrites the session's run pointer (run_id of the last unit): the blocker must survive."""
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    ptr = main / ".shipwright/iterate_active" / f"{SESSION}.json"
    data = json.loads(ptr.read_text("utf-8"))
    data.update(run_id="iterate-2026-12-05-unit-u1", worktree_path=str(main / ".worktrees" / "campaign-demo--U1"))
    ptr.write_text(json.dumps(data), "utf-8")
    (main / ".worktrees" / "campaign-demo--U1").mkdir()
    isg.record_hard_blocker(main, "campaign-demo", "action-denied", "the exact action and the missing rule")
    assert _stop(main, tmp_path) is None
    assert _codes(main) == ["recorded-blocker"]


def test_pruned_pointer_does_not_unguard_the_campaign(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    (main / ".shipwright/iterate_active" / f"{SESSION}.json").unlink()
    assert _stop(main, tmp_path) is not None  # the lock still proves ownership


def test_budget_starts_fresh_for_a_new_loop(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    for _ in range(csg.MAX_FUTILE_BLOCKS + 1):
        _stop(main, tmp_path, tools=1)
    assert _codes(main)[-1] == "continuation-bound"
    state = main / ".worktrees/campaign-demo/.shipwright/loop_state.json"
    data = json.loads(state.read_text("utf-8"))
    data["loop_id"] = "L2"
    state.write_text(json.dumps(data), "utf-8")
    assert _stop(main, tmp_path, tools=1) is not None  # a new loop is guarded again


def test_idless_background_entries_have_a_stable_clock(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "running")])
    assert _stop(main, tmp_path, bg=[{"type": "shell", "elapsed": 1}]) is None
    assert _stop(main, tmp_path, bg=[{"type": "shell", "elapsed": 99}]) is None
    path = main / ".shipwright/runtime/campaign-stop-guard/campaign-demo.json"
    assert list(json.loads(path.read_text("utf-8"))["wait_tasks"]) == ["shell:anon:0:shell"]


def test_record_hard_blocker_tool_accepts_a_campaign(tmp_path):
    import subprocess
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    tool = Path(__file__).resolve().parents[1] / "scripts" / "tools" / "record_hard_blocker.py"
    proc = subprocess.run([sys.executable, str(tool), "--project-root", str(main), "--campaign", "campaign-demo",
                           "--reason-code", "resource-limit", "--detail", "usage limit reached"],
                          capture_output=True, text=True, check=False, env=TOOL_ENV)
    assert proc.returncode == 0, proc.stderr
    assert _stop(main, tmp_path) is None and _codes(main) == ["recorded-blocker"]
    bad = subprocess.run([sys.executable, str(tool), "--project-root", str(main), "--campaign", "campaign-nope",
                          "--reason-code", "resource-limit", "--detail", "x"], capture_output=True, text=True, check=False, env=TOOL_ENV)
    assert bad.returncode == 2


def test_cleared_blocker_stops_authorizing_the_stop(tmp_path):
    import subprocess
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    tool = Path(__file__).resolve().parents[1] / "scripts" / "tools" / "record_hard_blocker.py"

    def call(*extra):
        return subprocess.run([sys.executable, str(tool), "--project-root", str(main), "--campaign",
                               "campaign-demo", *extra], capture_output=True, text=True, check=False, env=TOOL_ENV)

    assert call("--reason-code", "action-denied", "--detail", "the exact action").returncode == 0
    assert _stop(main, tmp_path) is None
    assert call("--clear").returncode == 0
    assert _stop(main, tmp_path) is not None  # re-armed: the old blocker no longer releases the campaign


def test_unwritable_runtime_dir_still_allows_the_stop_and_reports(tmp_path, capsys):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    (main / ".shipwright" / "runtime").write_text("a file where the directory should be", "utf-8")
    assert _stop(main, tmp_path) is None  # never traps, even when its own storage is broken
    assert "fail-open" in capsys.readouterr().err


def test_a_recorded_blocker_is_visible_and_counted_in_the_log(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    isg.record_hard_blocker(main, "campaign-demo", "action-denied", "git push was denied; allow rule missing")
    assert _stop(main, tmp_path) is None and _stop(main, tmp_path) is None
    log = main / ".shipwright/runtime/campaign-stop-guard/campaign-demo.log.jsonl"
    rows = [json.loads(ln) for ln in log.read_text("utf-8").splitlines()]
    assert rows[-1]["blocker_code"] == "action-denied" and "git push" in rows[-1]["blocker_detail"]
    assert [r["honoured"] for r in rows] == [1, 2]


def test_decision_log_is_bounded(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    log = main / ".shipwright/runtime/campaign-stop-guard/campaign-demo.log.jsonl"
    log.parent.mkdir(parents=True)
    log.write_text("\n".join(json.dumps({"i": i, "pad": "x" * 200}) for i in range(3000)) + "\n", "utf-8")
    st.append_log(main, "campaign-demo", {"decision": "allow", "reason_code": "waiting-background"})
    assert len(log.read_text("utf-8").splitlines()) <= st.LOG_KEEP_ROWS + 1


def test_a_foreign_session_cannot_record_or_clear_a_campaign_blocker(tmp_path):
    import subprocess
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    tool = Path(__file__).resolve().parents[1] / "scripts" / "tools" / "record_hard_blocker.py"
    foreign = {**TOOL_ENV, "SHIPWRIGHT_SESSION_ID": "a-runner"}
    for extra in (["--reason-code", "action-denied", "--detail", "x"], ["--clear"]):
        proc = subprocess.run([sys.executable, str(tool), "--project-root", str(main), "--campaign", "campaign-demo", *extra],
                              capture_output=True, text=True, check=False, env=foreign)
        assert proc.returncode == 2 and "another session" in proc.stderr
    assert _stop(main, tmp_path) is not None  # nothing was recorded


def test_finalized_with_open_units_is_odd_not_terminal(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")], finalized=True)
    assert _stop(main, tmp_path) is None
    assert _codes(main) == ["state-unreadable"]


def test_a_unwritable_decision_log_is_reported_on_stderr(tmp_path, capsys):
    main = _seed(tmp_path, [_unit("U1", "running")])
    runtime = main / ".shipwright/runtime/campaign-stop-guard"
    runtime.mkdir(parents=True)
    (runtime / "campaign-demo.log.jsonl").mkdir()  # a directory where the log file should be
    assert _stop(main, tmp_path, bg=[{"id": "t"}]) is None
    assert "decision log unwritable" in capsys.readouterr().err


def test_a_second_campaign_of_the_same_session_is_not_dragged_in_by_a_foreign_pointer(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")], owner="someone-else")
    other = main / ".worktrees" / "campaign-older"
    (other / ".shipwright").mkdir(parents=True)
    (other / ".shipwright/campaign_session.lock.json").write_text(json.dumps({"session_id": SESSION, "last_touch": __import__("time").time()}), "utf-8")
    (other / ".shipwright/loop_state.json").write_text(json.dumps({"loop_id": "L", "units": [_unit("X", "in_progress")]}), "utf-8")
    assert _stop(main, tmp_path) is None  # the pointer names someone else's campaign: not ours, whatever else we held


def test_switching_to_a_plain_run_does_not_report_a_lost_lock(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    assert _stop(main, tmp_path) is not None  # guard state now names this session as owner
    ptr = main / ".shipwright/iterate_active" / f"{SESSION}.json"
    data = json.loads(ptr.read_text("utf-8"))
    data["worktree_path"] = str(main / ".worktrees" / "plain-iterate")
    ptr.write_text(json.dumps(data), "utf-8")
    assert _stop(main, tmp_path) is None
    assert "ownership-lost" not in _codes(main)


def test_touch_command_never_embeds_a_path_the_shell_would_expand(tmp_path):
    from lib import campaign_stop_hints as hints

    safe = st.Campaign(slug="campaign-x", worktree=tmp_path / "campaign-x", run_id="r")
    assert hints._touch_command(safe).startswith("`uv run ")
    unsafe = st.Campaign(slug="campaign-x", worktree=tmp_path / 'a"$(x)', run_id="r")
    assert "$(x)" not in hints._touch_command(unsafe)
