"""Diagnostic records of the campaign stop guard: the allows decided outside the main decision.

Split from ``campaign_stop_guard``: ownership lost, state unreadable and fail-open are written here;
every catalogued reason code is declared in ``campaign_stop_guard.STOP_REASONS``.
"""

from __future__ import annotations

import sys
from pathlib import Path

from lib import campaign_stop_state as st
from lib.campaign_stop_hints import as_int
from lib.gate_hold import hold_report
from lib.iterate_stop_guard import _safe

FAILOPEN_REPORT_AT = 3


def slug_of(pointer: dict | None) -> str:
    """The campaign slug a run pointer names (a per-unit worktree resolves to its campaign), else ``""``."""
    name = Path(str((pointer or {}).get("worktree_path") or "")).name.split("--", 1)[0]
    return name if name.startswith("campaign-") else ""


def note_ownership_lost(main_root: Path, session_id: str, pointer: dict | None) -> None:
    """This session held the lock of the pointer's campaign, but the lock is gone or taken over. A clean ending
    (finalized, or the operator's gate) is logged as such; anything else is a release before the end, the cheapest
    way out of the guard, so it is recorded once per stretch. Never raises."""
    try:
        slug = slug_of(pointer) or st.slug_owned_by(main_root, session_id)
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


def record_unreadable(main_root: Path, slug: str, detail: str) -> None:
    state = st.read_state(main_root, slug)
    st.append_log(main_root, slug, {"decision": "allow", "reason_code": "state-unreadable", "detail": detail[:120],
                                    "blocks": as_int(state.get("blocks")), "futile": as_int(state.get("futile"))})
    print(f"[campaign_stop_guard] stop allowed for {_safe(slug)}: state-unreadable ({detail[:120]})", file=sys.stderr)


def record_failopen(main_root: Path, slug: str, exc: Exception) -> None:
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
