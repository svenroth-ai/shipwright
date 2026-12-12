"""Durable campaign state for the campaign Stop guard (FR-01.28/AC100).

Ownership and openness come from files on disk, never from the transcript
wording of a skill start: the session's run pointer names a ``campaign-*``
worktree, that worktree's ``campaign_session.lock.json`` names the owning
session, and its ``loop_state.json`` holds the units. The guard's own counters
and its decision log live under ``.shipwright/runtime/campaign-stop-guard/``.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from lib.gate_hold import hold_report
from lib.held_merge_reconciliation import RECONCILABLE_REASON_CODES
from lib.loop_state import TERMINAL

LOCK_RELPATH = (".shipwright", "campaign_session.lock.json")
LOOP_STATE_RELPATH = (".shipwright", "loop_state.json")
RUNTIME_SUBDIR = (".shipwright", "runtime", "campaign-stop-guard")
LOG_MAX_BYTES = 256 * 1024
LOG_KEEP_ROWS = 200
#: A unit in one of these states needs no more work from the orchestrator (the 9-state TERMINAL set).
#: Legacy ``complete`` is NOT here: the serial path writes it at record time, BEFORE the merge, so it
#: still owes the merge and the finalize step until the orchestrator releases the campaign lock.
TERMINAL_UNIT_STATES = TERMINAL  # loop_state.TERMINAL: merged, failed, held
#: Needs a person, not the orchestrator: neither "open work" nor "finished".
OPERATOR_UNIT_STATES = frozenset({"escalated"})


class StateUnreadable(RuntimeError):
    """The campaign's lock or ``loop_state.json`` cannot be read or has the wrong shape."""

    def __init__(self, message: str, slug: str = "") -> None:
        super().__init__(message)
        self.slug = slug


@dataclass
class Campaign:
    slug: str
    worktree: Path
    run_id: str
    units: list[dict] = field(default_factory=list)
    finalized: bool = False  # autonomous_loop finalize ran (step 4); only then is "all units done" the end
    loop_id: str = ""
    gate_hold: bool = False  # the operator's gate is open on purpose: all merged, NOT finalized (extend adds units)
    owner_session: str = ""
    lock_touched: float = 0.0  # the lock's last_touch (epoch seconds); 0 when unknown
    reconcilable: bool = False  # a unit is held with a merge-timeout code: step 4 may still turn it into merged


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise
    except (OSError, ValueError) as exc:
        raise StateUnreadable(f"{path.name}: {type(exc).__name__}") from exc
    if not isinstance(data, dict):
        raise StateUnreadable(f"{path.name}: not a JSON object")
    return data


def _campaign_worktree(main_root: Path, pointer: dict | None) -> Path | None:
    """The campaign root worktree the pointer names (a per-unit worktree resolves to its root)."""
    if not isinstance(pointer, dict) or not pointer.get("worktree_path"):
        return None
    worktree = Path(str(pointer["worktree_path"]))
    if worktree.name.startswith("campaign-") and "--" in worktree.name:
        worktree = main_root / ".worktrees" / worktree.name.split("--", 1)[0]  # campaign-<slug>--<unit>
    return worktree if worktree.name.startswith("campaign-") and worktree.is_dir() else None


def _scan_for_lock(main_root: Path, session_id: str) -> Path | None:
    """The campaign worktree whose lock names this session. The run pointer is rewritten by every unit setup and
    can be pruned, so the lock (written once per campaign by the orchestrator) is the stable proof of ownership."""
    try:
        candidates = sorted((main_root / ".worktrees").glob("campaign-*"))
    except OSError:
        return None
    for wt in candidates:
        if "--" in wt.name or not wt.is_dir():
            continue
        try:
            if str(_read_json(wt.joinpath(*LOCK_RELPATH)).get("session_id") or "") == session_id:
                return wt
        except (FileNotFoundError, StateUnreadable):
            continue
    return None


def _touched(worktree: Path) -> float:
    try:
        value = _read_json(worktree.joinpath(*LOCK_RELPATH)).get("last_touch")
    except (FileNotFoundError, StateUnreadable):
        return 0.0
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0.0


def _has_reconcilable(units: list[dict]) -> bool:
    return any(u.get("status") == "held" and u.get("reason_code") in RECONCILABLE_REASON_CODES for u in units)


def read_loop_state(main_root: Path, slug: str) -> dict:
    """The raw ``loop_state.json`` of a campaign worktree, ``{}`` when absent or unreadable (a diagnostic read)."""
    try:
        return _read_json(main_root.joinpath(".worktrees", slug, *LOOP_STATE_RELPATH))
    except (FileNotFoundError, StateUnreadable, OSError):
        return {}


def find_owned_campaign(main_root: Path, session_id: str, pointer: dict | None) -> Campaign | None:
    """The campaign this session owns, or ``None`` when it owns none (never an error).

    ``StateUnreadable`` only when ownership is established (a lock exists in this session's own campaign
    worktree) and the lock or unit state cannot be read.
    """
    pointer = pointer if isinstance(pointer, dict) else None
    worktree = _campaign_worktree(main_root, pointer)
    if worktree is not None:
        try:
            lock = _read_json(worktree.joinpath(*LOCK_RELPATH))
        except FileNotFoundError:
            return None  # no lock = campaign released or never started here = not ours to hold
        except StateUnreadable as exc:
            raise StateUnreadable(str(exc), worktree.name) from exc
        if str(lock.get("session_id") or "") != session_id:
            return None  # an explicit foreign owner: not ours, whatever other campaigns this session once held
    if worktree is None:
        # Pointer pruned or overwritten by a unit setup: the lock still proves it. A pointer that names a plain
        # (non-campaign) worktree is a different run in this session: leave it to its own guard.
        names_plain_run = bool(pointer and pointer.get("worktree_path")
                               and not Path(str(pointer["worktree_path"])).name.startswith("campaign-"))
        worktree = None if names_plain_run else _scan_for_lock(main_root, session_id)
        if worktree is None:
            return None
    try:
        state = _read_json(worktree.joinpath(*LOOP_STATE_RELPATH))
    except FileNotFoundError as exc:
        raise StateUnreadable("loop_state.json missing", worktree.name) from exc
    except StateUnreadable as exc:
        raise StateUnreadable(str(exc), worktree.name) from exc
    units = state.get("units")
    if not isinstance(units, list) or not units or not all(isinstance(u, dict) and u.get("id") for u in units):
        raise StateUnreadable("loop_state.json: units missing or malformed", worktree.name)
    return Campaign(slug=worktree.name, worktree=worktree, run_id=str((pointer or {}).get("run_id") or worktree.name),
                    units=units, finalized=state.get("finalized") is True, loop_id=str(state.get("loop_id") or ""),
                    gate_hold=hold_report(state) is not None, owner_session=session_id,
                    lock_touched=_touched(worktree), reconcilable=_has_reconcilable(units))


def _dir(main_root: Path) -> Path:
    return main_root.joinpath(*RUNTIME_SUBDIR)


def _safe(text: str) -> str:
    return "".join(c if c.isalnum() or c in "._-" else "_" for c in text)[:100] or "unknown"


def read_state(main_root: Path, slug: str) -> dict:
    try:
        data = json.loads((_dir(main_root) / f"{_safe(slug)}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_state(main_root: Path, slug: str, state: dict) -> None:
    path = _dir(main_root) / f"{_safe(slug)}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}-{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp.write_text(json.dumps(state), encoding="utf-8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def slug_owned_by(main_root: Path, session_id: str) -> str:
    """The campaign whose guard state names this session as its last owner (pointer gone, lock released):
    the most recently stopped one that has not been reported as lost yet."""
    best, best_at = "", ""
    try:
        for path in sorted(_dir(main_root).glob("campaign-*.json")):
            data = read_state(main_root, path.stem)
            if data.get("owner") == session_id and not data.get("lost_logged") \
                    and str(data.get("last_stop_at") or "") >= best_at:
                best, best_at = path.stem, str(data.get("last_stop_at") or "")
    except OSError:
        pass
    return best


def all_terminal(units: list[dict]) -> bool:
    return bool(units) and all(u.get("status") in TERMINAL_UNIT_STATES for u in units)


def lock_owner(main_root: Path, slug: str) -> str:
    """The session id the campaign's lock names, ``""`` when there is no readable lock."""
    try:
        return str(_read_json(main_root.joinpath(".worktrees", slug, *LOCK_RELPATH)).get("session_id") or "")
    except (FileNotFoundError, StateUnreadable, OSError):
        return ""


def append_log(main_root: Path, slug: str, entry: dict) -> bool:
    """Append one decision to the durable log. Never raises; returns False (and says so on stderr) on failure."""
    try:
        path = _dir(main_root) / f"{_safe(slug)}.log.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        row = {"ts": datetime.now(timezone.utc).isoformat(), **entry}
        if path.exists() and path.stat().st_size > LOG_MAX_BYTES:  # bounded: keep the newest rows only
            keep = path.read_text(encoding="utf-8").splitlines()[-LOG_KEEP_ROWS:]
            path.write_text("\n".join(keep) + "\n", encoding="utf-8")
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        return True
    except (OSError, ValueError) as exc:  # ValueError: a log that is not valid UTF-8 cannot be trimmed
        print(f"[campaign_stop_guard] decision log unwritable for {_safe(slug)}: {type(exc).__name__}", file=sys.stderr)
        return False
