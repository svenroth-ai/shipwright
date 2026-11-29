"""A phase that WAITS for an outside event (U5, campaign dfp-changelog-followups).

A phase-runner result may carry ``waiting`` (``result_contract.WAITING_REASONS``; today only
``waiting_for_merge`` with the release PR's link): the phase is not done and not failed.
This module is the loop's whole handling of it, in three beats:

* **apply** (``apply_waiting``) — ``single-session-apply`` completes NOTHING: the task stays
  ``in_progress`` in run_config, no successor is planned (so deploy is not scheduled), the
  run status is unchanged. A ``waiting`` marker goes into the LOOP STATE, keyed to run id +
  phase task id + the task's CAS version (the ``gateTerminal`` pattern). A late result from
  an older dispatch is refused like a completion would be (``stale_version`` /
  ``stale_session``) and writes nothing.
* **next** (``waiting_action``) — while the marker is current, ``single-session-next``
  answers ``waiting`` (the link and what to do) instead of dispatching.
* **resume** (``release_waiting``) — a confirmed ``single-session-resume`` releases the
  marker (kept, flagged ``released``, so a replayed result of that same dispatch is refused
  ``stale_version`` instead of re-holding); ``single-session-next`` then re-dispatches the
  SAME task (rotating its version, which makes the marker stale).

No run_config schema value is involved. Losing the loop state only loses the hold: the task
is re-dispatched, and a phase that reports waiting checks the outside state itself on a
re-run (the result contract's rule), reporting ``waiting`` again or ``ok``.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Optional

_LOCAL_LIB = str(Path(__file__).resolve().parents[1])
if _LOCAL_LIB not in sys.path:
    sys.path.insert(0, _LOCAL_LIB)

from single_session import observability as obs  # noqa: E402
from single_session.loop_state import (  # noqa: E402
    clear_waiting,
    init_loop_state,
    load_loop_state,
    record_waiting,
    save_loop_state,
    waiting_for,
    waiting_released_for,
)
from single_session.result_contract import WAITING_PHASES  # noqa: E402

# The one detail of a ``loop_state_unreadable`` refusal, from apply_waiting and waiting_gate alike (U7).
LOOP_STATE_UNREADABLE_DETAIL = (
    "The loop state .shipwright/run_loop_state.json cannot be read, so whether this phase is held "
    "for an outside event is unknown and the result is not applied. Delete the file, or run "
    "single-session-resume, then apply the result of the next dispatch.")


def _lifecycle():
    import phase_task_lifecycle  # noqa: WPS433

    return phase_task_lifecycle


def apply_waiting(
    project_root: Path, config: dict[str, Any], task: dict[str, Any], *,
    session_uuid: str, expected_version: int, result: dict[str, Any],
) -> dict[str, Any]:
    """Hold ``task`` for the outside event in ``result["waiting"]`` (already contract-valid).

    Same refusals as a completion, checked first, so nothing is written for them:
    ``stale_version`` / ``stale_session`` (exit 2 at the CLI) and
    ``invalid_status_for_completion`` for a task that is no longer ``in_progress``; plus
    ``waiting_phase_mismatch`` when the task's own phase may not wait for this reason (or
    the result names another phase). The result's ``summary`` and ``artifacts`` are not
    stored: a waiting pass leaves only the hold (reason + link) and the event."""
    version = _lifecycle().task_version(task)
    if version != int(expected_version):
        return {"ok": False, "reason": "stale_version",
                "current_version": version, "expected_version": int(expected_version)}
    if task.get("sessionUuid") != session_uuid:
        return {"ok": False, "reason": "stale_session"}
    if task.get("status") != "in_progress":
        return {"ok": False, "reason": "invalid_status_for_completion",
                "status": task.get("status")}
    reason = result["waiting"]["reason"]
    if result.get("phase") != task.get("phase") or task.get("phase") not in WAITING_PHASES[reason]:
        # The contract checks the phase the RESULT names; the task's own phase decides.
        return {"ok": False, "reason": "waiting_phase_mismatch",
                "task_phase": task.get("phase"), "result_phase": result.get("phase")}
    try:
        state = load_loop_state(project_root)
    except (OSError, ValueError) as exc:
        # Fail closed: an unrecorded hold would let single-session-next re-dispatch at once.
        return {"ok": False, "reason": "loop_state_unreadable", "error": str(exc),
                "detail": LOOP_STATE_UNREADABLE_DETAIL}
    run_id = config.get("runId")
    phase_task_id = task["phaseTaskId"]
    if waiting_released_for(state, run_id=run_id, phase_task_id=phase_task_id, version=version):
        return {"ok": False, "reason": "stale_version",
                "detail": "Resume released this dispatch's hold: apply only the result of "
                          "the next single-session-next dispatch."}
    if not isinstance(state, dict) or state.get("runId") != run_id:
        state = init_loop_state(run_id, current_phase_task_id=phase_task_id)
    waiting = result["waiting"]
    state = record_waiting({**state, "currentPhaseTaskId": phase_task_id},
                           phase_task_id=phase_task_id, version=version,
                           reason=waiting["reason"], pr_url=waiting["pr_url"])
    save_loop_state(project_root, state)
    obs.emit(project_root, event_type="phase_waiting", run_id=run_id,
             phaseTaskId=phase_task_id, phase=task.get("phase"), reason=waiting["reason"])

    from .single_session_loop import resolve_next_dispatch  # lazy: the loop imports us

    return {"ok": True, "waiting": {"reason": waiting["reason"], "pr_url": waiting["pr_url"]},
            "run_status": config.get("status"), "next": resolve_next_dispatch(project_root)}


def waiting_gate(
    project_root: Path, config: dict[str, Any], task: dict[str, Any], *,
    session_uuid: str, expected_version: int, result: dict[str, Any],
) -> Optional[dict[str, Any]]:
    """Apply's one entry into this module. A ``waiting`` result goes to ``apply_waiting``.
    Any other result for the dispatch that reported waiting (its version, hold current or
    released) is refused ``held_for_outside_event`` and writes nothing: that phase finishes
    only by being dispatched again after Resume, which re-checks the outside event itself.
    An unreadable loop state cannot say whether a dispatch is held: a current result for a
    task whose phase may wait is refused ``loop_state_unreadable`` like ``apply_waiting``,
    before anything is written (U6: an ok result of a held dispatch would otherwise finish
    the phase without the re-check). A task of any other phase can never be held, so the
    normal path keeps its own answer for it (a gate terminal still reaches ``ask_human``).
    None = not this module's case (the normal apply path runs)."""
    if "waiting" in result:
        return apply_waiting(project_root, config, task, session_uuid=session_uuid,
                             expected_version=expected_version, result=result)
    version = _lifecycle().task_version(task)
    if version != int(expected_version):
        return None  # stale: the lifecycle's own CAS answer wins
    try:
        state = load_loop_state(project_root)
    except (OSError, ValueError) as exc:
        if any(task.get("phase") in phases for phases in WAITING_PHASES.values()):
            return {"ok": False, "reason": "loop_state_unreadable", "error": str(exc),
                    "detail": LOOP_STATE_UNREADABLE_DETAIL}
        return None  # this phase can never be held: the normal path decides
    held = waiting_for(state, run_id=config.get("runId"), phase_task_id=task.get("phaseTaskId"),
                       version=version)
    if held is None and not waiting_released_for(
            state, run_id=config.get("runId"), phase_task_id=task.get("phaseTaskId"),
            version=version):
        return None
    return {"ok": False, "reason": "held_for_outside_event",
            "detail": "This dispatch reported that the phase waits for an outside event. "
                      "Resume the run, then apply only the result of the next "
                      "single-session-next dispatch."}


def next_step_text(phase: Any, reason: str, pr_url: str) -> str:
    """What the operator does next — plain words, the link as data."""
    if reason == "waiting_for_merge":
        return (f"Merge the pull request {pr_url} on the code host. Then re-invoke "
                f"/shipwright-run and choose Resume: the {phase} phase runs again and finishes.")
    return f"Then re-invoke /shipwright-run and choose Resume: the {phase} phase runs again."


def card_block(action: dict[str, Any]) -> dict[str, Any]:
    """The stable ``waiting`` block of a resume card (confirmed or not)."""
    return {k: action.get(k) for k in ("reason", "pr_url", "task", "next_step")}


def waiting_action(
    project_root: Path, config: dict[str, Any], frontier: dict[str, Any],
) -> Optional[dict[str, Any]]:
    """The ``waiting`` answer while the frontier task's current version is held; else None.
    Read-only. An unreadable loop state is None (``begin_dispatch`` then reports it)."""
    try:
        state = load_loop_state(project_root)
    except (OSError, ValueError):
        return None
    marker = waiting_for(state, run_id=config.get("runId"),
                         phase_task_id=frontier.get("phaseTaskId"),
                         version=_lifecycle().task_version(frontier))
    if marker is None:
        return None
    phase = frontier.get("phase")
    return {"action": "waiting", "reason": marker.get("reason"), "pr_url": marker.get("prUrl"),
            "task": {"phaseTaskId": frontier.get("phaseTaskId"), "phase": phase,
                     "splitId": frontier.get("splitId"), "status": frontier.get("status")},
            "version": marker["version"],
            "next_step": next_step_text(phase, str(marker.get("reason")),
                                        str(marker.get("prUrl")))}


def release_waiting(project_root: Path, loop_state: dict[str, Any]) -> dict[str, Any]:
    """The operator confirmed Resume on a waiting run: release the hold so the next
    ``single-session-next`` dispatches the same task again. Returns the saved state."""
    state = clear_waiting(loop_state)
    save_loop_state(project_root, state)
    return state
