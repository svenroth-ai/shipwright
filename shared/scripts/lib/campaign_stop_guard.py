"""Stop guard for an autonomous campaign (FR-01.11 AC100).

An autonomous campaign is not over because the model wrote a status line. The
guard decides from durable state (see ``campaign_stop_state``): the session lock of a
``campaign-*`` worktree names this session, and ``loop_state.json`` says which units
still need work. The decision does not depend on the model or the client, only on that
state and the Stop payload.

Every ALLOWED stop carries one reason from :data:`STOP_REASONS` and is appended to
the decision log; a stop without a catalogued reason is a defect, so no allow path
exists outside the catalog. Failures of the guard itself fail open (never trap a
session) and are recorded as ``fail-open``. Standalone iterate behavior is the
business of ``iterate_stop_guard`` and is not touched here.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from lib import campaign_stop_state as st
from lib.campaign_stop_hints import (
    OPERATOR_STOPS,
    as_int,
    block_message,
    done_count,
    fingerprint,
    is_shell,
    live_task_keys,
    next_step,
    unit_split,
    utc,
)
from lib.gate_hold import hold_report
from lib.iterate_stop_guard import (
    MAX_FUTILE_BLOCKS,
    MAX_TOTAL_BLOCKS,
    _safe,
    clear_hard_blocker,
    scan_transcript,
)
from lib.iterate_stop_guard import read_state as read_blocker_state
from lib.iterate_stop_guard_background import waiting as background_waiting
from lib.repo_root import main_repo_root_or
from lib.worktree_isolation import read_run_pointer

STOP_REASONS = frozenset({
    "campaign-terminal", "campaign-stalled", "recorded-blocker", "operator-gate",
    "waiting-background", "continuation-bound", "ownership-stale", "state-unreadable", "ownership-lost", "fail-open",
})
#: A task the client still lists as running is asked about (not declared failed) after this long: a campaign
#: runner is a whole iterate and legitimately runs for hours. The payload carries no launch time, so the guard
#: keeps one first-seen clock per task key and re-arms it after asking.
WAIT_DEADLINE = timedelta(hours=8)
SHELL_DEADLINE = timedelta(minutes=30)  # the transcript tracker's bound for a background shell
FAILOPEN_REPORT_AT = 3
LOCK_STALE_SECONDS = 7200.0  # campaign_session_lock.DEFAULT_STALE_AFTER_SECONDS: the orchestrator touches it every step


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _fresh_scope(state: dict) -> dict:
    for key in ("blocks", "futile", "tool_count", "wait_tasks", "fp", "done", "blockers_honoured"):
        state.pop(key, None)
    return state


def _allow(main_root: Path, campaign: st.Campaign, state: dict, code: str, **extra: object) -> None:
    if code not in STOP_REASONS:  # an uncatalogued allow is a defect, never silent
        raise ValueError(f"uncatalogued stop reason: {code}")
    st.write_state(main_root, campaign.slug, state)
    st.append_log(main_root, campaign.slug, {"decision": "allow", "reason_code": code, "blocks": as_int(state.get("blocks")),
                                             "futile": as_int(state.get("futile")), **extra})
    print(f"[campaign_stop_guard] stop allowed for {_safe(campaign.slug)}: {code}", file=sys.stderr)


def _recorded_blocker(main_root: Path, campaign: st.Campaign) -> dict | None:
    """A campaign-wide blocker. Keyed by the campaign only: a blocker under one unit's run id is that unit's
    business (mark it held or failed and carry on), not the end of the campaign."""
    found = read_blocker_state(main_root, campaign.slug).get("blocker")
    return found if isinstance(found, dict) else None


def _enter_scope(main_root: Path, campaign: st.Campaign, state: dict) -> None:
    """A new loop or a new session on the same campaign starts with a fresh budget. A blocker left by the
    previous scope is cleared; one recorded after that scope's last Stop belongs to this scope and stays."""
    scope = f"{campaign.loop_id}|{campaign.slug}|{campaign.owner_session}"
    if state.get("scope") != scope:
        old = state.get("scope") is not None
        last_stop = utc(state.get("last_stop_at"))
        _fresh_scope(state)
        found = _recorded_blocker(main_root, campaign)
        if old and found and not _recorded_after(found, last_stop):
            clear_hard_blocker(main_root, campaign.slug)
        state["scope"] = scope


def _recorded_after(blocker: dict, moment: datetime | None) -> bool:
    at = utc(blocker.get("recorded_at"))
    return bool(at and moment and at > moment)


#: Reasons that end only when the unit statuses change or the operator clears them: a tool call to answer
#: a question is not a resume after an explicit stop from the operator.
_OPERATOR_STOPS = frozenset(OPERATOR_STOPS)


def _resumed_since(state: dict, scan, campaign: st.Campaign, blocker: dict) -> bool:
    """A blocker is honoured once and ends when the campaign moves again (a tool call or a unit status change after
    the Stop that honoured it), e.g. the operator typed continue after a limit reset in the same session. A blocker
    that is not the one seen is a new one and is honoured. Operator-stop reasons end on a status change only."""
    seen = state.get("blocker_seen")
    if not isinstance(seen, dict) or seen.get("at") != blocker.get("recorded_at"):
        return False
    moved = seen.get("fp") != fingerprint(campaign.units)
    worked = scan.reset or scan.tools > as_int(seen.get("tools"))
    if str(blocker.get("reason_code")) in _OPERATOR_STOPS:
        return moved and worked  # a status change alone may come from a runner still in flight
    return moved or worked


def _stale_lock(campaign: st.Campaign, state: dict) -> str:
    """``""`` for a live lock or a campaign that is moving. A lock untouched for 2 h means the campaign went quiet
    (an interrupted run, then other work in the same session): ask once, then allow the stop if the unit statuses
    still have not changed since the question (guaranteed: it stays guarded if it renews the lock when asked or a unit status changes; an inline unit that works for hours without either is released as ``ownership-stale``, logged with the lock age)."""
    if not campaign.lock_touched or _now().timestamp() - campaign.lock_touched < LOCK_STALE_SECONDS:
        state.pop("stale_asked", None)
        return ""
    fp, asked = fingerprint(campaign.units), state.get("stale_asked")
    if isinstance(asked, dict) and asked.get("touch") == campaign.lock_touched:
        if asked.get("fp") == fp:
            return "allow"
        state["stale_asked"] = {"touch": campaign.lock_touched, "fp": fp}
        return ""
    state["stale_asked"] = {"touch": campaign.lock_touched, "fp": fp}
    return "ask"


def _progress(state: dict, scan, payload: dict, campaign: st.Campaign) -> bool:
    """True when the campaign moved since the last block: tool calls, or a change in the unit statuses."""
    fp = fingerprint(campaign.units)
    moved = state.get("fp") != fp
    if moved and done_count(campaign.units) > as_int(state.get("done")):
        state["blocks"] = 0  # a unit reached a terminal state: the 40-block total is per stretch of work
    state.update(fp=fp, done=done_count(campaign.units))
    last_tools = -1 if scan.reset else as_int(state.get("tool_count"), -1)
    return moved or scan.reset or (bool(payload.get("transcript_path")) and scan.tools > last_tools)


def _decide(main_root: Path, campaign: st.Campaign, payload: dict, scan, state: dict) -> str | None:
    """The block reason, or ``None`` to let the Stop through (every allow is logged)."""
    _enter_scope(main_root, campaign, state)
    if campaign.finalized:
        if st.all_terminal(campaign.units):
            _allow(main_root, campaign, _fresh_scope(state), "campaign-terminal")
        else:  # a finalized loop cannot be extended, so blocking would trap: let it go, but say it is odd
            _allow(main_root, campaign, state, "state-unreadable", detail="finalized with units that are not terminal")
        return None
    if campaign.gate_hold:  # the operator's gate is open on purpose: never nudge toward finalizing
        _allow(main_root, campaign, state, "operator-gate")
        return None
    active, ready, blocked = unit_split(campaign.units)
    owed_finalize = not active and not ready and not blocked  # all units done, step 4 still owed
    blocker = _recorded_blocker(main_root, campaign)
    if blocker and _resumed_since(state, scan, campaign, blocker):  # work went on after the blocker: it is resolved
        clear_hard_blocker(main_root, campaign.slug)
        state.pop("blocker_seen", None)
        blocker = None
    if blocker:  # the agent recorded this claim about itself: every release by one stays visible
        # Re-baseline at every honoured Stop: "resumed" means work since the LAST Stop, not since the first.
        state["blocker_seen"] = {"at": blocker.get("recorded_at"), "fp": fingerprint(campaign.units), "tools": scan.tools}
        state["blockers_honoured"] = as_int(state.get("blockers_honoured")) + 1
        _allow(main_root, campaign, state, "recorded-blocker", blocker_code=str(blocker.get("reason_code"))[:40],
               blocker_detail=str(blocker.get("detail"))[:200], honoured=state["blockers_honoured"])
        return None
    state.pop("blocker_seen", None)
    keys = live_task_keys(payload.get("background_tasks"))
    tracker_wait = bool(scan.background and background_waiting(scan.background))
    if keys or tracker_wait:
        seen = state.get("wait_tasks") if isinstance(state.get("wait_tasks"), dict) else {}
        now = _now()
        state["wait_tasks"] = {k: seen.get(k) or now.isoformat() for k in keys}  # each task has its own clock
        expired = [k for k in keys if now - (utc(state["wait_tasks"][k]) or now) >= (SHELL_DEADLINE if is_shell(k) else WAIT_DEADLINE)]
        if tracker_wait or (keys and not expired):  # the tracker has its own bounds: it vouches for its own tasks
            _allow(main_root, campaign, state, "waiting-background")
            return None
        hint = next_step(campaign, silent_wait=True)  # a task crossed its deadline: ask once, whatever else is live
        for k in expired:
            state["wait_tasks"][k] = now.isoformat()  # re-arm only the expired task, ask again after another deadline
    else:
        state.pop("wait_tasks", None)
        stale = _stale_lock(campaign, state)  # nothing is running and the lock has been quiet for hours
        if stale == "allow":
            _allow(main_root, campaign, state, "ownership-stale", lock_age_s=int(_now().timestamp() - campaign.lock_touched))
            return None
        reconcile = campaign.reconcilable and not active and not ready and not owed_finalize and state.get("reconcile_asked") != fingerprint(campaign.units)  # ask once per state: an unmerged PR stays held
        if reconcile:
            state["reconcile_asked"] = fingerprint(campaign.units)
        if not owed_finalize and not active and not ready and not reconcile:
            _allow(main_root, campaign, state, "campaign-stalled")
            return None
        hint = next_step(campaign, finalize_owed=owed_finalize, reconcile=reconcile, stale=stale == "ask")
    futile = 0 if _progress(state, scan, payload, campaign) else as_int(state.get("futile")) + 1
    state.update(futile=futile, tool_count=scan.tools)
    total = as_int(state.get("blocks"))
    if total >= MAX_TOTAL_BLOCKS or futile >= MAX_FUTILE_BLOCKS:
        _allow(main_root, campaign, state, "continuation-bound", futile=futile, total=total)
        return None
    state["blocks"] = total + 1
    st.write_state(main_root, campaign.slug, state)
    st.append_log(main_root, campaign.slug, {"decision": "block", "reason_code": "next-step",
                                             "blocks": state["blocks"], "futile": futile})
    return block_message(campaign, hint)


def run(payload: dict, *, cwd: Path) -> dict | None:
    """Hook entry: the ``{"decision": "block", ...}`` object, or ``None`` to allow. Fail-open."""
    session_id = str(payload.get("session_id") or os.environ.get("SHIPWRIGHT_SESSION_ID") or "")
    transcript = str(payload.get("transcript_path") or "")
    if not session_id or os.environ.get("SHIPWRIGHT_CAMPAIGN_STOP_GUARD") == "0":
        return None  # a sessionless call or the operator's kill switch (the one unlogged allow): no I/O at all
    # A runner needs no exemption: it has its own session id, which no campaign lock names.
    main_root = main_repo_root_or(cwd)
    pointer: dict | None = None
    try:
        pointer = read_run_pointer(main_root, session_id)
        pointer = pointer if isinstance(pointer, dict) else None
        campaign = st.find_owned_campaign(main_root, session_id, pointer)
    except st.StateUnreadable as exc:
        _record_unreadable(main_root, exc.slug or _slug_of(pointer) or "unknown", str(exc))
        return None
    except Exception as exc:  # noqa: BLE001 - never trap a session, but never be silent either
        slug = _slug_of(pointer)
        if slug:  # a session that is not in a campaign leaves no files behind
            _record_failopen(main_root, slug, exc)
        return None
    if campaign is None:
        _note_ownership_lost(main_root, session_id, pointer)
        return None
    try:
        state = st.read_state(main_root, campaign.slug)
        state.update(owner=session_id, failopen=0)
        state.pop("lost_logged", None)
        scan = scan_transcript(transcript, state.get("scan"))
        state["scan"] = {"autonomous": scan.autonomous, "tools": scan.tools, "offset": scan.offset,
                         "path": transcript, "reset": scan.reset, "bg": scan.background or {}}
        reason = _decide(main_root, campaign, payload, scan, state)
        state["last_stop_at"] = _now().isoformat()
        st.write_state(main_root, campaign.slug, state)
    except Exception as exc:  # noqa: BLE001
        _record_failopen(main_root, campaign.slug, exc)
        return None
    return {"decision": "block", "reason": reason} if reason else None


def _slug_of(pointer: dict | None) -> str:
    """The campaign slug a run pointer names (a per-unit worktree resolves to its campaign), else ``""``."""
    name = Path(str((pointer or {}).get("worktree_path") or "")).name.split("--", 1)[0]
    return name if name.startswith("campaign-") else ""


def _note_ownership_lost(main_root: Path, session_id: str, pointer: dict | None) -> None:
    """This session held the lock of the pointer's campaign, but the lock is gone or taken over. A clean ending
    (finalized, or the operator's gate) is logged as such; anything else is a release before the end, the cheapest
    way out of the guard, so it is recorded once per stretch. Never raises."""
    try:
        slug = _slug_of(pointer) or st.slug_owned_by(main_root, session_id)
        state = st.read_state(main_root, slug) if slug else {}
        if not slug or state.get("owner") != session_id or state.get("lost_logged") or st.lock_owner(main_root, slug) == session_id:
            return  # nothing lost: never held, already reported, or the lock still names this session
        loop = st.read_loop_state(main_root, slug)
        if loop.get("finalized") is True and st.all_terminal(loop.get("units") or []):
            code = "campaign-terminal"
        elif hold_report(loop) is not None:
            code = "operator-gate"
        else:
            code = "ownership-lost"
        state["lost_logged"] = True
        st.write_state(main_root, slug, state)
        st.append_log(main_root, slug, {"decision": "allow", "reason_code": code, "after_release": True,
                                            "blocks": as_int(state.get("blocks")), "futile": as_int(state.get("futile"))})
        print(f"[campaign_stop_guard] stop allowed for {_safe(slug)}: {code} (the campaign lock is released)",
              file=sys.stderr)
    except Exception:  # noqa: BLE001 - a diagnostic must never break the guard
        pass


def _record_unreadable(main_root: Path, slug: str, detail: str) -> None:
    state = st.read_state(main_root, slug)
    st.append_log(main_root, slug, {"decision": "allow", "reason_code": "state-unreadable", "detail": detail[:120],
                                    "blocks": as_int(state.get("blocks")), "futile": as_int(state.get("futile"))})
    print(f"[campaign_stop_guard] stop allowed for {_safe(slug)}: state-unreadable ({detail[:120]})", file=sys.stderr)


def _record_failopen(main_root: Path, slug: str, exc: Exception) -> None:
    state = st.read_state(main_root, slug)
    state["failopen"] = as_int(state.get("failopen")) + 1
    try:
        st.write_state(main_root, slug, state)
    except OSError:
        pass
    st.append_log(main_root, slug, {"decision": "allow", "reason_code": "fail-open",
                                    "detail": f"{type(exc).__name__}: {str(exc)[:120]}", "count": state["failopen"],
                                    "repeated": state["failopen"] >= FAILOPEN_REPORT_AT,
                                    "blocks": as_int(state.get("blocks")), "futile": as_int(state.get("futile"))})
    note = " (repeated: the guard is not protecting this campaign)" if state["failopen"] >= FAILOPEN_REPORT_AT else ""
    print(f"[campaign_stop_guard] fail-open for {_safe(slug)}: {type(exc).__name__}{note}", file=sys.stderr)
