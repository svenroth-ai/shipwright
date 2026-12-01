"""Atomic, validated host lease queue persistence (callers serialize mutation)."""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from uuid import uuid4

from scripts.lib._host_resource_locking import HostLeaseError, _probe_dead, _safe_file
from scripts.lib.host_resource_session import empty_after_stop, valid_path
from scripts.lib.shipwright_paths import lock_beside

_VERSION = 1


def _integer(value: object, minimum: int) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= minimum


def _valid_entry(entry: object, capacity: int, *, fair: bool) -> bool:
    return (
        isinstance(entry, dict)
        and isinstance(entry.get("ticket"), str)
        and re.fullmatch(r"[0-9a-f]{32}", entry["ticket"]) is not None
        and _integer(entry.get("seq"), 1)
        and _integer(entry.get("weight"), 1)
        and entry["weight"] <= capacity
        and entry.get("status") in ("waiting", "granted")
        and isinstance(entry.get("owner"), str)
        and isinstance(entry.get("run_id"), str)
        and _integer(entry.get("pid"), 1)
        and (not fair or (isinstance(entry.get("group"), str) and bool(entry["group"])
                          and _integer(entry.get("queued_ns"), 0)))
        and (("scope" not in entry and "cgroup_view" not in entry) or (
            fair and entry["status"] == "granted" and valid_path(entry.get("scope"), entry["ticket"])
            and isinstance(entry.get("cgroup_view"), str)
            and re.fullmatch(r"[0-9a-f-]{36}(?::[0-9]+){4}", entry["cgroup_view"]) is not None))
    )


def load(path: Path, capacity: int, *, fair: bool = False) -> dict:
    if not path.exists():
        return {"version": _VERSION, "capacity": capacity, "next_seq": 1, "entries": []}
    _safe_file(path)
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HostLeaseError(f"malformed host lease state {path}: {exc}") from exc
    if (not isinstance(state, dict) or state.get("version") != _VERSION
            or not _integer(state.get("next_seq"), 1)
            or not isinstance(state.get("entries"), list)
            or not _integer(state.get("capacity"), 1)):
        raise HostLeaseError(f"malformed host lease state {path}: invalid shape")
    stored_capacity = state["capacity"]
    seen_tickets, seen_sequences = set(), set()
    for entry in state["entries"]:
        if not _valid_entry(entry, stored_capacity, fair=fair):
            raise HostLeaseError(f"malformed host lease state {path}: invalid entry")
        if entry["ticket"] in seen_tickets or entry["seq"] in seen_sequences:
            raise HostLeaseError(f"malformed host lease state {path}: duplicate entry")
        seen_tickets.add(entry["ticket"])
        seen_sequences.add(entry["seq"])
    if seen_sequences and state["next_seq"] <= max(seen_sequences):
        raise HostLeaseError(f"malformed host lease state {path}: invalid sequence")
    granted = sum(entry["weight"] for entry in state["entries"] if entry["status"] == "granted")
    if granted > stored_capacity:
        raise HostLeaseError(f"malformed host lease state {path}: capacity exceeded")
    return state


def reap(state, tickets, own_ticket, probes, diagnose):
    """Retain unproven scopes and report their weight after a short drain grace."""
    kept, abandoned = [], set()
    unavailable = 0
    for entry in state["entries"]:
        ticket = entry["ticket"]
        if ticket == own_ticket or not _probe_dead(lock_beside(tickets / f"{ticket}.owner")):
            kept.append(entry)
        elif "scope" in entry:
            now = time.monotonic()
            first, again = probes.get(ticket, (now, 0))
            if now >= again:
                try:
                    if empty_after_stop(entry["scope"], ticket, view=entry["cgroup_view"]):
                        continue
                    detail = "scope still populated"
                except HostLeaseError as exc:
                    detail = str(exc)
                if ticket not in probes:
                    diagnose(f"F0 scope {ticket}: {detail}; capacity reserved")
                probes[ticket] = (first, time.monotonic() + 1)
            kept.append(entry)
            abandoned.add(ticket)
            if now - first >= 10:
                unavailable += entry["weight"]
    changed = len(kept) != len(state["entries"])
    state["entries"] = kept
    for ticket in probes.keys() - abandoned:
        del probes[ticket]
    return changed, unavailable


def adopt_capacity(state: dict, capacity: int) -> bool:
    if state["capacity"] == capacity:
        return False
    if state["entries"]:
        raise HostLeaseError(
            f"host lease capacity changed while leases are live: "
            f"{state['capacity']} -> {capacity}")
    state["capacity"] = capacity
    return True


def write(path: Path, state: dict) -> None:
    tmp = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with tmp.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(state, sort_keys=True, ensure_ascii=False) + "\n")
        if os.name != "nt":
            tmp.chmod(0o600)
        _safe_file(tmp)
        os.replace(tmp, path)
        _safe_file(path)
    except OSError as exc:
        raise HostLeaseError(f"could not update host lease state {path}: {exc}") from exc
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
