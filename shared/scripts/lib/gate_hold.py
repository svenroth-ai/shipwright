"""The gate hold: a durable flag that keeps a campaign loop open while the operator answers a gate.

Campaign dfp-generator, unit G6. A generated conversion campaign starts with T0 and the panel unit Tq (G12); the units after them
exist only once the operator has answered gate 1. The normal runner drains and finalizes a loop as soon as every
unit is terminal, and a finalized loop can never be extended, so ``init`` sets this flag and ``next-batch`` (at its
all-terminal branch) answers with ``GATE_HOLD_EXIT`` instead of the "all done" exit.

The flag is the ``gate_hold`` object in ``loop_state.json``. It is written and cleared under ``loop.lock``, the way
``finalized`` is, so a concurrent writer cannot lose it. It is a field of the file, not of a session: the campaign
session lock is a lease tied to one session id and is released at the gate stop; ``extend`` (G8), possibly in a new
session, takes the lock fresh and clears the flag. A hold that has been open for days is reported with its age
(``stale``), never released silently: only :func:`clear_hold` removes it, and it names who asked.

CLI (diagnostics and the G8 hand-off)::

    gate_hold.py status --state loop_state.json
    gate_hold.py set    --state loop_state.json --campaign SLUG [--gate gate-1]
    gate_hold.py clear  --state loop_state.json --reason TEXT

Exit codes: 0 ok · 1 refused (finalized loop, wrong kind, no such hold) · 6 ``loop.lock`` timeout.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from file_lock import LockTimeout, file_lock  # noqa: E402
from held_merge_reconciliation import RECONCILABLE_REASON_CODES  # noqa: E402

__all__ = ["panel_ended_unmerged", "GATE_HOLD_EXIT", "KEY", "STALE_AFTER_SECONDS", "clear_hold", "clear_in_state", "finalize_gate", "hold_report", "read_hold",
           "retry_on_permission_error", "set_hold"]

#: ``next-batch`` exit code: every unit is merged and a gate is waiting for the operator. 0, 1, 2, 4, 5 and 6 are taken.
GATE_HOLD_EXIT = 7
KEY = "gate_hold"
#: The panel unit of a generated conversion campaign (G12); ``conversion_campaign_units.PANEL_UNIT`` is the same id (a test pins them).
PANEL_UNIT = "Tq"
#: A hold older than this is flagged ``stale`` in every report. Nothing ever releases it on age.
STALE_AFTER_SECONDS = 24 * 3600


def _now() -> datetime:
    return datetime.now(timezone.utc)


def retry_on_permission_error(fn):
    """Retry only ``PermissionError`` (Windows: an unlocked reader can briefly deny a replace), as ``loop_claim`` does."""
    for attempt in range(30):
        try:
            return fn()
        except PermissionError:
            if attempt == 29:
                raise
            time.sleep(min(0.1, 0.005 * (attempt + 1)))
    raise AssertionError("unreachable: the last attempt returns or raises")


def _load(state_path: Path) -> dict:
    return retry_on_permission_error(lambda: json.loads(state_path.read_text(encoding="utf-8")))


def _save(state_path: Path, state: dict) -> None:
    tmp = state_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    retry_on_permission_error(lambda: tmp.replace(state_path))


def read_hold(state: dict) -> dict | None:
    """The hold object of a loaded state, or ``None`` (no flag, or a malformed one: never a guess)."""
    hold = state.get(KEY)
    return hold if isinstance(hold, dict) and hold.get("set_at") else None


def _age_seconds(hold: dict, now: datetime) -> int | None:
    try:
        set_at = datetime.fromisoformat(str(hold["set_at"]))
    except (KeyError, ValueError):
        return None
    if set_at.tzinfo is None:
        set_at = set_at.replace(tzinfo=timezone.utc)
    return max(0, int((now - set_at).total_seconds()))


def _humanize(seconds: int | None) -> str:
    if seconds is None:
        return "unknown"
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    return f"{days}d {hours}h" if days else f"{hours}h {rest // 60}m"


def _is_merged(unit: dict) -> bool:
    if unit.get("status") == "merged":
        return True
    return unit.get("status") == "held" and unit.get("reason_code") in RECONCILABLE_REASON_CODES


def panel_ended_unmerged(state: dict) -> bool:
    """True when the loop's panel unit ``Tq`` ended without a merge (failed, escalated, held): whatever ``panel.json`` lies around is then not the panel's result."""
    row = next((u for u in (state.get("units") or []) if str(u.get("id")).lower() == PANEL_UNIT.lower()), None)
    return row is not None and not _is_merged(row) and row.get("status") in ("failed", "escalated", "held")


def _panel_not_run(units: list) -> bool:
    """True when the panel unit ``Tq`` ended without merging (failed, escalated, held) and every other unit is merged: the gate waits all the same (G12)."""
    panel = [u for u in units if str(u.get("id")).lower() == PANEL_UNIT.lower()]
    rest = [u for u in units if u not in panel]
    return bool(panel and rest and not _is_merged(panel[0]) and panel[0].get("status") in ("failed", "escalated", "held") and all(_is_merged(u) for u in rest))


def hold_report(state: dict, now: datetime | None = None) -> dict | None:
    """What ``next-batch`` prints when the hold applies, else ``None``.

    It applies only when the flag is set and the loop holds units that are ALL merged: a unit that failed or was held
    is the ordinary all-terminal case (drain and finalize), and no gate follows it. A unit held with a reason code
    that only means "the merge was not confirmed in time" (its PR may be merged; step 4 reconciles it to merged) counts
    as merged, so the loop is not finalized under the gate.
    """
    hold = read_hold(state)
    units = state.get("units") or []
    panel_not_run = _panel_not_run(units)
    if hold is None or not units or (any(not _is_merged(u) for u in units) and not panel_not_run):
        return None
    age = _age_seconds(hold, now or _now())
    unconfirmed = [u.get("id") for u in units if u.get("status") != "merged"]
    return {
        "gate_hold": True, "gate": hold.get("gate", "gate-1"), "campaign": hold.get("campaign"),
        "merge_unconfirmed": [i for i in unconfirmed if str(i).lower() != PANEL_UNIT.lower() or not panel_not_run],   # held with a timeout code: report "merge unconfirmed", reconcile first
        "panel_not_run": panel_not_run,   # the panel unit failed or was escalated after the rest merged: gate 1 renders "panel not run"
        "set_at": hold["set_at"], "age_seconds": age, "age": _humanize(age),
        "stale": age is not None and age >= STALE_AFTER_SECONDS,
        "reason": "Gate hold: every unit is merged and the operator's gate is open. Stop; do not drain or finalize.",
    }


def finalize_gate(state: dict, summarize):
    """``(error, summary)`` for ``finalize``'s locked decision: refuse (exit ``GATE_HOLD_EXIT``) while the hold applies.

    A finalized loop can never be extended, so no STRICT-STOP path may close the loop under an open gate.
    """
    hold = hold_report(state)
    if hold is not None:
        return {"error": "gate_hold", "detail": "finalize refused: the loop is held open at an operator gate (gate_hold.py clear --reason ... releases it)", **hold}, None
    return summarize(state)


def set_hold(state_path: Path, *, campaign: str, gate: str = "gate-1") -> dict:
    """Set the flag under ``loop.lock``. Idempotent: an existing hold keeps its original ``set_at`` (its age is real).

    Raises ``ValueError`` for a finalized loop or a state that is not ``kind == "sub_iterate"``; ``LockTimeout``.
    """
    with file_lock(state_path.parent / "loop.lock", timeout_seconds=30):
        state = _load(state_path)
        if state.get("kind") != "sub_iterate":
            raise ValueError("a gate hold is only valid for kind == 'sub_iterate'")
        if state.get("finalized"):
            raise ValueError("the loop is already finalized; a finalized loop cannot be held or extended")
        if read_hold(state) is None:
            state[KEY] = {"gate": gate, "campaign": campaign, "set_at": _now().isoformat()}
            _save(state_path, state)
        return state[KEY]


def clear_in_state(state: dict, reason: str) -> dict:
    """Clear the flag in a LOADED state (the caller holds ``loop.lock`` and saves) and return what was cleared.

    The one clearing rule, shared by :func:`clear_hold` and ``add_units`` (which clears the hold in the same write that appends the units,
    so no moment exists with the units missing and the hold gone). Raises ``ValueError`` without a reason or without a hold.
    """
    if not reason.strip():
        raise ValueError("clearing a gate hold needs a reason")
    hold = read_hold(state)
    if hold is None:
        raise ValueError("no gate hold is set")
    cleared = {**hold, "cleared_at": _now().isoformat(), "cleared_because": reason.strip()}
    del state[KEY]
    state.setdefault("gate_hold_history", []).append(cleared)   # the audit trail of "never released silently"
    return cleared


def clear_hold(state_path: Path, *, reason: str) -> dict:
    """Clear the flag under ``loop.lock`` and return what was cleared. Raises ``ValueError`` when no hold is set."""
    if not reason.strip():
        raise ValueError("clearing a gate hold needs a reason")
    with file_lock(state_path.parent / "loop.lock", timeout_seconds=30):
        state = _load(state_path)
        cleared = clear_in_state(state, reason)
        _save(state_path, state)
        return cleared


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("status", "set", "clear"):
        sp = sub.add_parser(name)
        sp.add_argument("--state", required=True)
        if name == "set":
            sp.add_argument("--campaign", required=True)
            sp.add_argument("--gate", default="gate-1")
        if name == "clear":
            sp.add_argument("--reason", required=True)
    a = p.parse_args(argv)
    path = Path(a.state)
    try:
        if a.cmd == "status":
            state = _load(path)
            hold = read_hold(state)
            age = _age_seconds(hold, _now()) if hold else None
            print(json.dumps({"hold": hold, "finalized": bool(state.get("finalized")),   # a hold on a finalized loop is inert
                              "age": _humanize(age) if hold else None,
                              "stale": bool(age is not None and age >= STALE_AFTER_SECONDS)}))
        elif a.cmd == "set":
            print(json.dumps(set_hold(path, campaign=a.campaign, gate=a.gate)))
        else:
            print(json.dumps(clear_hold(path, reason=a.reason)))
    except LockTimeout as exc:
        print(json.dumps({"error": "lock_timeout", "detail": str(exc)}), file=sys.stderr)
        return 6
    except (ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
