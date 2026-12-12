"""Blocker lifetime and quiet-lock tests for the campaign Stop guard (FR-01.11 AC100)."""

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

pytestmark = pytest.mark.covers("FR-01.28/AC100")


def _new_session(main, sid="sess-b"):
    lock = main / ".worktrees/campaign-demo/.shipwright/campaign_session.lock.json"
    lock.write_text(json.dumps({"session_id": sid, "last_touch": __import__("time").time()}), "utf-8")
    ptr = main / ".shipwright/iterate_active" / f"{sid}.json"
    ptr.write_text((main / ".shipwright/iterate_active" / f"{SESSION}.json").read_text("utf-8"), "utf-8")


def test_a_blocker_the_resumed_session_records_before_its_first_stop_is_honoured(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    assert _stop(main, tmp_path, tools=1) is not None  # session A
    _new_session(main)
    isg.record_hard_blocker(main, "campaign-demo", "resource-limit", "the resumed session hit the limit at once")
    out = csg.run({"session_id": "sess-b", "transcript_path": str(_transcript(tmp_path, 1)), "background_tasks": []}, cwd=main)
    assert out is None and _codes(main)[-1] == "recorded-blocker"


def test_a_second_blocker_in_the_turn_that_resumed_is_honoured_not_cleared(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    isg.record_hard_blocker(main, "campaign-demo", "resource-limit", "first limit")
    assert _stop(main, tmp_path, tools=1) is None
    import time
    time.sleep(0.01)
    isg.record_hard_blocker(main, "campaign-demo", "resource-limit", "limit again after the resume")
    assert _stop(main, tmp_path, tools=5) is None  # a different blocker: honoured, re-baselined
    assert _stop(main, tmp_path, tools=9) is not None  # and work after it resumes the guard


def test_an_operator_stop_survives_a_question_but_not_a_status_change(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    isg.record_hard_blocker(main, "campaign-demo", "abandoned-by-operator", "operator said stop")
    assert _stop(main, tmp_path, tools=1) is None
    assert _stop(main, tmp_path, tools=4) is None  # the operator asked a question, a tool ran: still stopped
    loop = main / ".worktrees/campaign-demo/.shipwright/loop_state.json"
    data = json.loads(loop.read_text("utf-8"))
    data["units"][0] = _unit("U1", "merged", merged_commit="a" * 40)
    loop.write_text(json.dumps(data), "utf-8")
    assert _stop(main, tmp_path, tools=5) is not None  # the campaign moved: guarded again


def test_dependency_blocker_survives_a_card_lookup_without_campaign_progress(tmp_path):
    import subprocess
    from triage import append_triage_item

    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    card = append_triage_item(main, source="test", severity="medium", kind="bug",
                              title="Repair the base", detail="A separate check failed.")
    tool = Path(__file__).resolve().parents[1] / "scripts" / "tools" / "record_hard_blocker.py"
    cmd = [sys.executable, str(tool), "--project-root", str(main), "--campaign", "campaign-demo",
           "--reason-code", "blocked-by-dependency", "--detail", "Waiting for a base repair."]
    bad = subprocess.run(cmd, capture_output=True, text=True, check=False, env=TOOL_ENV)
    assert bad.returncode == 2 and "--card" in bad.stderr
    assert "blocker" not in isg.read_state(main, "campaign-demo")
    done = subprocess.run([*cmd, "--card", card], capture_output=True, text=True, check=False, env=TOOL_ENV)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["blocker"]["card"] == card
    assert _stop(main, tmp_path, tools=1) is None
    assert _stop(main, tmp_path, tools=4) is None
    assert _codes(main)[-1] == "recorded-blocker"


def test_dependency_state_keeps_its_card_when_an_invalid_replacement_is_refused(tmp_path):
    from triage import append_triage_item

    card = append_triage_item(tmp_path, source="test", severity="medium", kind="bug",
                              title="Repair a separate check", detail="The base check failed.")
    written = isg.record_hard_blocker(tmp_path, "campaign-demo", "blocked-by-dependency",
                                    "Waiting for repair.", card=card)
    assert written["blocker"]["card"] == card
    with pytest.raises(ValueError, match="requires --card"):
        isg.record_hard_blocker(tmp_path, "campaign-demo", "blocked-by-dependency",
                                "Malformed replacement.", card="wrong")
    assert isg.read_state(tmp_path, "campaign-demo") == written


def test_a_lost_lock_is_logged_even_when_the_pointer_is_gone(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    assert _stop(main, tmp_path) is not None
    (main / ".worktrees/campaign-demo/.shipwright/campaign_session.lock.json").unlink()
    (main / ".shipwright/iterate_active" / f"{SESSION}.json").unlink()
    assert _stop(main, tmp_path) is None
    assert _codes(main)[-1] == "ownership-lost"


def test_clear_after_an_operator_stop_rearms_the_guard(tmp_path):
    import subprocess
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    isg.record_hard_blocker(main, "campaign-demo", "abandoned-by-operator", "operator said stop")
    assert _stop(main, tmp_path, tools=1) is None and _stop(main, tmp_path, tools=9) is None
    tool = Path(__file__).resolve().parents[1] / "scripts" / "tools" / "record_hard_blocker.py"
    done = subprocess.run([sys.executable, str(tool), "--project-root", str(main), "--campaign", "campaign-demo", "--clear"],
                          capture_output=True, text=True, check=False, env=TOOL_ENV)
    assert done.returncode == 0
    assert _stop(main, tmp_path, tools=10) is not None


def test_the_newest_unreported_campaign_is_the_one_reported_lost(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    runtime = main / ".shipwright/runtime/campaign-stop-guard"
    runtime.mkdir(parents=True)
    (runtime / "campaign-aaa.json").write_text(json.dumps({"owner": SESSION, "lost_logged": True,
                                                          "last_stop_at": "2026-12-01T00:00:00+00:00"}), "utf-8")
    (runtime / "campaign-zzz.json").write_text(json.dumps({"owner": SESSION,
                                                          "last_stop_at": "2026-12-02T00:00:00+00:00"}), "utf-8")
    assert st.slug_owned_by(main, SESSION) == "campaign-zzz"
    assert st.slug_owned_by(main, "someone-else") == ""


def test_a_blocker_recorded_after_the_old_owners_last_stop_survives_one_scope_change(tmp_path):
    """Accepted trade-off: the old session crashed after recording, before its Stop hook ran. One allow, logged."""
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    assert _stop(main, tmp_path, tools=1) is not None
    isg.record_hard_blocker(main, "campaign-demo", "resource-limit", "recorded, then the session died")
    _new_session(main)
    out = csg.run({"session_id": "sess-b", "transcript_path": str(_transcript(tmp_path, 1)), "background_tasks": []}, cwd=main)
    assert out is None and _codes(main)[-1] == "recorded-blocker"


def _age_lock(main, seconds):
    import time
    lock = main / ".worktrees/campaign-demo/.shipwright/campaign_session.lock.json"
    data = json.loads(lock.read_text("utf-8"))
    data["last_touch"] = time.time() - seconds
    lock.write_text(json.dumps(data), "utf-8")


def test_a_quiet_lock_asks_once_then_lets_the_stop_through(tmp_path):
    """An interrupted campaign followed by other work in the same session must not be dragged on for 40 turns."""
    main = _seed(tmp_path, [_unit("U1", "in_progress")])
    _age_lock(main, 3 * 3600)
    out = _stop(main, tmp_path, tools=1)
    assert out and "abandoned-by-operator" in out["reason"] and "quiet" in out["reason"]
    assert _stop(main, tmp_path, tools=2) is None and _codes(main)[-1] == "ownership-stale"
    _age_lock(main, 0)  # the orchestrator touched the lock again: guarded as before
    assert _stop(main, tmp_path, tools=3) is not None


def test_a_quiet_lock_does_not_interrupt_a_live_wait(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "running")])
    _age_lock(main, 5 * 3600)
    assert _stop(main, tmp_path, bg=[{"id": "runner"}]) is None
    assert _codes(main)[-1] == "waiting-background"


def test_held_merge_timeout_is_reconciled_before_a_stalled_stop(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "held", reason_code="merge_confirmation_timeout"),
                            _unit("U2", "pending", depends_on=["U1"])])
    out = _stop(main, tmp_path)
    assert out and "reconcile" in out["reason"]


def test_an_action_denied_blocker_survives_a_question_and_a_runner_status_change(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "running"), _unit("U2", "running")])
    isg.record_hard_blocker(main, "campaign-demo", "action-denied", "git push denied; allow rule missing")
    assert _stop(main, tmp_path, tools=1) is None
    assert _stop(main, tmp_path, tools=6) is None  # only a tool ran (an answer to a question)
    loop = main / ".worktrees/campaign-demo/.shipwright/loop_state.json"
    data = json.loads(loop.read_text("utf-8"))
    data["units"][0] = _unit("U1", "built")  # a runner in flight advanced, the session did not work
    loop.write_text(json.dumps(data), "utf-8")
    assert _stop(main, tmp_path, tools=6) is None


def test_held_merge_reconcile_is_asked_once_per_state(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "held", reason_code="merge_confirmation_timeout"),
                            _unit("U2", "pending", depends_on=["U1"])])
    assert _stop(main, tmp_path) is not None  # first: reconcile the held merge
    assert _stop(main, tmp_path, tools=3) is None  # nothing changed (the PR is really unmerged): stalled, not a loop
    assert _codes(main)[-1] == "campaign-stalled"


def test_a_working_orchestrator_with_a_stale_lock_stays_guarded(tmp_path):
    main = _seed(tmp_path, [_unit("U1", "in_progress"), _unit("U2", "pending")])
    _age_lock(main, 3 * 3600)
    assert _stop(main, tmp_path, tools=1) is not None  # asked once
    loop = main / ".worktrees/campaign-demo/.shipwright/loop_state.json"
    data = json.loads(loop.read_text("utf-8"))
    data["units"][0] = _unit("U1", "merged", merged_commit="a" * 40)
    loop.write_text(json.dumps(data), "utf-8")
    assert _stop(main, tmp_path, tools=5) is not None  # units moved: still the orchestrator's campaign, no stand-down
    assert _stop(main, tmp_path, tools=9) is None  # now nothing changed since: ownership-stale
    assert _codes(main)[-1] == "ownership-stale"
