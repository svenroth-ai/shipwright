"""Pure helpers of the campaign Stop guard (FR-01.11 AC100): unit classification, the next-step text, the block
message and the progress fingerprint. No I/O; the decision itself lives in ``campaign_stop_guard``."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

from lib import campaign_stop_state as st
from lib.iterate_stop_guard import HARD_BLOCKER_CODES, _blocker_tool, _safe
from lib.loop_state import is_unit_ready

AUTONOMOUS_LOOP = "shared/scripts/lib/autonomous_loop.py"
_PERSISTENT = frozenset({"monitor", "watch", "persistent"})
_SHELL = frozenset({"shell", "bash", "local_bash", "local_shell"})
_ENDED = frozenset({"completed", "complete", "failed", "error", "killed", "stopped", "cancelled", "canceled",
                    "done", "exited", "finished", "success", "succeeded", "terminated"})
MAX_IDS_LISTED = 5


def utc(text: object) -> datetime | None:
    try:
        when = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def as_int(value: object, default: int = 0) -> int:
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _kind(entry: dict) -> str:
    return str(entry.get("type") or entry.get("kind") or "").lower()


def is_shell(key: str) -> bool:
    return key.startswith("shell:")


def live_task_keys(tasks: object) -> list[str]:
    """One stable key per background task the client still lists as running. An entry the client marks as
    ended is not waiting, nor is a persistent monitor or watcher (it never ends by itself); a shell is prefixed
    ``shell:`` so it gets the short bound of the transcript tracker; an id-less entry is keyed by its position."""
    out: list[str] = []
    for index, entry in enumerate(tasks if isinstance(tasks, list) else []):
        if not isinstance(entry, dict):
            out.append(f"anon:{index}")
            continue
        if str(entry.get("status") or entry.get("state") or "").lower() in _ENDED:
            continue
        kind = _kind(entry)
        if kind in _PERSISTENT or entry.get("persistent") is True:
            continue
        key = str(entry.get("id") or entry.get("task_id") or entry.get("taskId") or "") or f"anon:{index}:{kind}"
        out.append(f"shell:{key}" if kind in _SHELL else key)
    return out


def unit_split(units: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """``(active, ready_pending, blocked)``: units owing work, units ready to claim, and units that cannot
    move (pending behind an unmerged dependency, or ``escalated`` for a person)."""
    open_units = [u for u in units if u.get("status") not in st.TERMINAL_UNIT_STATES]
    for_person = [u for u in open_units if u.get("status") in st.OPERATOR_UNIT_STATES]
    pending = [u for u in open_units if u.get("status") == "pending"]
    active = [u for u in open_units if u.get("status") != "pending" and u not in for_person]
    ready = [u for u in pending if is_unit_ready(u, units)]
    return active, ready, [u for u in pending if u not in ready] + for_person


def fingerprint(units: list[dict]) -> str:
    """A cheap fingerprint of the unit statuses: when it changes, the campaign made progress."""
    rows = sorted(f"{u.get('id')}={u.get('status')}" for u in units)
    return hashlib.sha1("|".join(rows).encode("utf-8")).hexdigest()[:12]  # noqa: S324 - not a security use


def done_count(units: list[dict]) -> int:
    return sum(1 for u in units if u.get("status") in st.TERMINAL_UNIT_STATES)


def _ids(units: list[dict]) -> str:
    names = sorted(_safe(str(u.get("id")), 40) for u in units)
    return ", ".join(names[:MAX_IDS_LISTED]) + (f" (+{len(names) - MAX_IDS_LISTED} more)" if len(names) > MAX_IDS_LISTED else "")


OPERATOR_STOPS = ("abandoned-by-operator", "action-denied", "admin-merge-required", "credential-missing",
                  "non-converging-delivery", "operator-only-decision")


def _touch_command(campaign: st.Campaign) -> str:
    try:
        tool = Path(__file__).resolve().parents[1].joinpath("checks", "check_campaign_session_lock.py")
        if any(ch in f"{tool}{campaign.worktree}" for ch in ('"', "$", "`", "\n")):  # never embed a path the shell expands
            raise ValueError("unsafe path")
        return f'`uv run "{tool}" touch --campaign-worktree "{campaign.worktree}" --session-id "$SHIPWRIGHT_SESSION_ID"`'
    except (OSError, IndexError, RuntimeError, ValueError):
        return "`check_campaign_session_lock.py touch` (see campaign-worktree.md)"


def next_step(campaign: st.Campaign, *, silent_wait: bool = False, finalize_owed: bool = False,
              reconcile: bool = False, stale: bool = False) -> str:
    """The next step, named from state only (never raises)."""
    if stale:
        return ("This campaign has been quiet for over two hours. If the operator has since moved you to other work or "
                "asked you to stop, record `abandoned-by-operator` (command below) and answer them. If the campaign "
                f"is still yours to run, renew the lock with {_touch_command(campaign)} and continue with its next step.")
    if reconcile:
        return ("A unit is held only because its merge was not confirmed in time: reconcile the held merges (step 4, "
                "held-merge reconciliation). A merged unit may release the units that wait on it.")
    try:
        active, ready, _ = unit_split(campaign.units)
        if finalize_owed:
            return ("Every unit is done, but the campaign is not finalized: run step 4 (drain, held-merge "
                    "reconciliation, status update, `autonomous_loop.py finalize`) and release the campaign lock.")
        if silent_wait:
            return ("A background task has been running unusually long. Check its state now (do not just wait): if it "
                    "is stuck or dead, stop it and retry, use the documented fallback route, and only then record a "
                    "blocker; if it is healthy, say so in one line and keep waiting without polling.")
        done = [u for u in active if u.get("status") == "complete"]
        if done and len(done) == len(active):
            return (f"Unit(s) {_ids(done)} are recorded complete but not yet merged and finalized: finish the merge "
                    "and the status/finalize steps (campaign-mode 3g/3h), then release the campaign lock (step 4).")
        if active:
            return (f"Unit(s) {_ids(active)} are open and nothing is listed as running for them. First check whether "
                    "a runner for the unit is still alive (its task or worktree activity) and take the unit over only "
                    "if it is not. If a runner returned a result, reconcile it (record, then merge per campaign-mode). "
                    "Otherwise the unit is yours: continue its iterate phases until its PR is MERGED with green "
                    "checks. If a reviewer or provider route failed, retry it, use the documented fallback, then "
                    "record the failure for that unit only (`record_hard_blocker.py --run-id <the unit's run id>`), mark "
                    "the unit held or failed and carry on with the others.")
        if ready:
            return (f"Unit {_safe(str(ready[0].get('id')), 40)} is ready: claim it with "
                    f"`uv run {AUTONOMOUS_LOOP} next` (or next-batch) and spawn its runner.")
    except Exception:  # noqa: BLE001 - a hint must never break the guard
        pass
    return "Continue with the next open unit of the campaign."


def block_message(campaign: st.Campaign, hint: str) -> str:
    return (
        f"Autonomous campaign {_safe(campaign.slug)} is still open: units remain that are not merged, "
        f"failed or held, so this is not the end of the run. Next: {hint} Keep going without asking. "
        "If a unit's own iterate guard also blocks, finish that unit first, then continue the campaign. "
        "If a background task you started is still running, waiting is allowed: end the turn WITHOUT further "
        "tool calls and resume on its notification. If the operator's latest message told you to stop or gave you other work, or you "
        "are truly blocked (a denied required action, a resource limit or outage, an operator-only decision), "
        f'first run `uv run "{_blocker_tool()}" --campaign {_safe(campaign.slug, 120)} '
        f'--reason-code <{"|".join(HARD_BLOCKER_CODES)}> --detail "<exact action and missing prerequisite>"`, '
        "then stop (a stop the campaign protocol itself orders, such as the 3i no-progress rule, is a blocker too). "
        f"That campaign-wide blocker ends when work resumes (a tool call or a unit-status change); one the operator ordered or that needs the operator ({'/'.join(OPERATOR_STOPS)}) ends only on a unit-status change plus work since the last Stop, or when you run the same command with `--clear` after the operator tells you to continue. A problem of one unit is not one: record it for that unit. "
        "Never work around a denied action."
    )
