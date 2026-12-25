"""Weighted cross-process leases with private queues and OS-proven owner liveness."""

from __future__ import annotations

import getpass
import hashlib
import os
import re
import subprocess  # nosec B404 - fixed git argv, shell=False
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO
from uuid import uuid4

from scripts.lib._host_resource_locking import (
    HostLeaseError, _forget_owner_ticket, _mutex, _new_owner_lock, _probe_dead,
    _posix_shared_temp_root, _safe_dir, _safe_runtime_root,
)
from scripts.lib.host_resource_policy import choose_waiter
from scripts.lib.host_resource_session import cgroup_view, empty_after_stop, user_runtime, valid_path
from scripts.lib.host_resource_state import adopt_capacity as _adopt_capacity
from scripts.lib.host_resource_state import load as _load
from scripts.lib.host_resource_state import reap as _reap
from scripts.lib.host_resource_state import write as _write

_RESOURCE = re.compile(r"^[a-z][a-z0-9-]{0,47}$")
_FAIR_AGE_NS = 30_000_000_000


class LeaseCancelled(RuntimeError):
    """The caller stopped waiting for capacity."""


@dataclass(frozen=True)
class LeaseGrant:
    weight: int
    capacity: int
    ticket: str
    waited_seconds: float
    track_scope: Callable[[str], None] | None = None


def repository_identity(project_root: Path) -> str:
    """Hash the resolved Git common directory; sibling worktrees converge."""
    root = Path(project_root).resolve()
    env = os.environ.copy()
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        env.pop(key, None)
    try:
        proc = subprocess.run(  # nosec B603 - fixed argv, shell=False
            ["git", "-C", str(root), "rev-parse", "--path-format=absolute",
             "--git-common-dir"], capture_output=True, text=True, errors="replace",
            shell=False, timeout=10, check=False, env=env)
    except (OSError, subprocess.SubprocessError) as exc:
        raise HostLeaseError(f"could not resolve repository identity for {root}") from exc
    if proc.returncode != 0 or not proc.stdout.strip():
        raise HostLeaseError(f"could not resolve repository identity for {root}")
    subject = Path(proc.stdout.strip()).resolve()
    value = os.path.normcase(str(subject)) if os.name == "nt" else str(subject)
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]


def _private_shipwright_base(*, host_wide: bool = False) -> tuple[Path, Path, bool]:
    if os.name == "nt":
        if not os.environ.get("LOCALAPPDATA"):
            raise HostLeaseError("LOCALAPPDATA is required for the private Shipwright root")
        anchor = Path(os.environ["LOCALAPPDATA"])
        return anchor / "Shipwright", anchor, False
    if host_wide and sys.platform == "linux":
        anchor = user_runtime()
        return anchor / "shipwright", anchor, False
    if not host_wide:
        runtime = os.environ.get("XDG_RUNTIME_DIR")
        if not runtime and sys.platform == "linux" and user_runtime().is_dir():
            runtime = str(user_runtime())
        if runtime:
            anchor = Path(runtime)
            return anchor / "shipwright", anchor, False
    uid = str(os.getuid()) if hasattr(os, "getuid") else getpass.getuser()
    anchor = _posix_shared_temp_root()
    if not host_wide:
        for name in ("TMPDIR", "TEMP", "TMP"):
            override = os.environ.get(name)
            if override and Path(override).resolve() != anchor:
                raise HostLeaseError(f"untrusted {name} cannot select the private Shipwright root; unset {name} for this command")
    return anchor / f"shipwright-{uid}", anchor, True


def _private_location(*, host_wide: bool = False) -> tuple[Path, Path, bool]:
    base, anchor, sticky = _private_shipwright_base(host_wide=host_wide)
    return base / ("host-leases-v2" if host_wide else "host-leases-v1"), anchor, sticky


def _private_root() -> Path:
    return _private_location()[0]


def refuse_live_legacy_cpu() -> None:
    """Check all detectable v1 repositories; old runners still need a drained cutover."""
    roots = []
    if os.name == "nt" or os.environ.get("XDG_RUNTIME_DIR"):
        roots.append(_private_location())
    if sys.platform == "linux":
        runtime = user_runtime()
        roots.append((runtime / "shipwright" / "host-leases-v1", runtime, False))
    if os.name != "nt":
        parent = _posix_shared_temp_root()
        uid = str(os.getuid()) if hasattr(os, "getuid") else getpass.getuser()
        roots.append((parent / f"shipwright-{uid}" / "host-leases-v1", parent, True))
    for base, parent, sticky in dict.fromkeys(roots):
        if not base.is_dir():
            continue
        _safe_runtime_root(parent, allow_sticky_shared=sticky)
        _safe_dir(base, trusted_parent=parent)
        for namespace in base.iterdir():
            if not re.fullmatch(r"[0-9a-f]{24}", namespace.name):
                continue
            state_path = namespace / "f0-cpu.state.json"
            if not state_path.exists():
                continue
            tickets = namespace / "tickets"
            _safe_dir(tickets, trusted_parent=parent)
            with _mutex(namespace / "f0-cpu.mutex.lock"):
                if any(not _probe_dead(tickets / f"{entry['ticket']}.owner.lock")
                       for entry in _load(state_path, 1)["entries"]):
                    raise HostLeaseError("an older F0 CPU request is live; "
                                         "wait for older runners to exit before starting the block pool")


def _clean(value: object) -> str:
    text = " ".join(str(value or "-").split())[:200]
    return text.encode("ascii", "backslashreplace").decode("ascii")


def _diagnostic(kind: str, *, resource: str, run_id: str | None, owner: str,
                blocker: dict | None, used: int, capacity: int, waited: float) -> str:
    return (f"F0 host lease {kind}: resource={resource} run_id={_clean(run_id)} "
            f"owner={_clean(owner)} queue_owner={_clean((blocker or {}).get('owner'))} "
            f"queue_run_id={_clean((blocker or {}).get('run_id'))} "
            f"used={used}/{capacity} waited={waited:.1f}s")


def _emit_diagnostic(stream: TextIO, line: str) -> None:
    try:
        print(line, file=stream, flush=True)
    except (OSError, ValueError):
        pass


@contextmanager
def host_resource_lease(project_root: Path, *, resource: str, capacity: int,
                        weight: int, owner: str, run_id: str | None = None,
                        heartbeat_seconds: float = 30.0, poll_seconds: float = 0.1,
                        stream: TextIO | None = None, lease_root: Path | None = None,
                        host_wide: bool = False, group: str | None = None,
                        cancelled: Callable[[], bool] | None = None) -> Iterator[LeaseGrant]:
    """Acquire a weighted lease; host-wide requests use fair bounded backfill."""
    if not _RESOURCE.fullmatch(resource):
        raise HostLeaseError(f"invalid host resource name: {resource!r}")
    if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
        raise HostLeaseError(f"capacity must be a positive integer, got {capacity!r}")
    if isinstance(weight, bool) or not isinstance(weight, int) or not 1 <= weight <= capacity:
        raise HostLeaseError(f"weight must be within 1..{capacity}, got {weight!r}")
    output = stream if stream is not None else sys.stderr
    if lease_root is None:
        if host_wide and resource == "f0-cpu":
            refuse_live_legacy_cpu()
        base, trusted_parent, sticky = _private_location(host_wide=host_wide)
    else:
        base = Path(lease_root)
        trusted_parent, sticky = base.parent, False
    _safe_runtime_root(trusted_parent, allow_sticky_shared=sticky)
    namespace = base / ("host" if host_wide else repository_identity(project_root))
    tickets = namespace / "tickets"
    _safe_dir(tickets, trusted_parent=trusted_parent)
    state_path, mutex_path = namespace / f"{resource}.state.json", namespace / f"{resource}.mutex.lock"
    ticket, started = uuid4().hex, time.monotonic()
    ticket_path = owner_handle = primary = None
    state_removed = False
    probes: dict[str, tuple[float, float]] = {}

    def diagnose(line: str) -> None:
        _emit_diagnostic(output, line)

    try:
        with _mutex(mutex_path):
            state = _load(state_path, capacity, fair=host_wide)
            _reap(state, tickets, ticket, probes, diagnose)
            _adopt_capacity(state, capacity)
            ticket_path, owner_handle = _new_owner_lock(tickets, ticket)
            entry = {"ticket": ticket, "seq": state["next_seq"], "weight": weight,
                     "owner": _clean(owner), "run_id": _clean(run_id),
                     "pid": os.getpid(), "status": "waiting"}
            if host_wide:
                entry.update(group=group or ticket, queued_ns=time.monotonic_ns())
            state["next_seq"] += 1
            state["entries"].append(entry)
            _write(state_path, state)

        announced = False
        next_heartbeat = started + max(0.01, heartbeat_seconds)
        while True:
            with _mutex(mutex_path):
                if cancelled is not None and cancelled():
                    raise LeaseCancelled("host lease admission cancelled")
                state = _load(state_path, capacity, fair=host_wide)
                changed, unavailable = _reap(state, tickets, ticket, probes, diagnose)
                changed = _adopt_capacity(state, capacity) or changed
                usable = capacity - unavailable
                if weight > usable:
                    if changed:
                        _write(state_path, state)
                    raise HostLeaseError(f"F0 request needs {weight} CPUs but only {usable}/{capacity} "
                                         "are usable while abandoned scopes remain reserved")
                own = next((e for e in state["entries"] if e["ticket"] == ticket), None)
                if own is None:
                    raise HostLeaseError(f"live ticket disappeared from state: {ticket}")
                granted = [e for e in state["entries"] if e["status"] == "granted"]
                waiting = sorted((e for e in state["entries"] if e["status"] == "waiting"),
                                 key=lambda e: e["seq"])
                used = sum(e["weight"] for e in granted)
                if host_wide:
                    eligible = [e for e in waiting if e["weight"] <= usable]
                    selected = choose_waiter(granted, eligible, capacity=capacity,
                                             now_ns=time.monotonic_ns(), age_ns=_FAIR_AGE_NS)
                else:
                    selected = waiting[0] if waiting and used + waiting[0]["weight"] <= capacity else None
                if selected is own:
                    own["status"] = "granted"
                    _write(state_path, state)
                    break
                ahead = [e for e in waiting if e["seq"] < own["seq"]]
                blocker = ahead[0] if ahead else (granted[0] if granted else waiting[0])
                if changed:
                    _write(state_path, state)
            now = time.monotonic()
            if not announced or now >= next_heartbeat:
                kind = "waiting" if not announced else "heartbeat"
                _emit_diagnostic(output, _diagnostic(
                    kind, resource=resource, run_id=run_id, owner=owner, blocker=blocker,
                    used=used, capacity=capacity, waited=now - started))
                announced = True
                next_heartbeat = now + max(0.01, heartbeat_seconds)
            time.sleep(max(0.01, poll_seconds))

        def track(scope: str) -> None:
            if not valid_path(scope, ticket):
                raise HostLeaseError("launcher did not enter its owned test scope")
            with _mutex(mutex_path):
                state = _load(state_path, capacity, fair=host_wide)
                row = next(e for e in state["entries"] if e["ticket"] == ticket)
                if "scope" in row:
                    raise HostLeaseError("one test scope per lease")
                row.update(scope=scope, cgroup_view=cgroup_view())
                _write(state_path, state)

        yield LeaseGrant(weight, capacity, ticket, time.monotonic() - started,
                         track if host_wide and sys.platform == "linux" else None)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        if owner_handle is not None:
            try:
                with _mutex(mutex_path):
                    state = _load(state_path, capacity, fair=host_wide)
                    rows = state["entries"]
                    own = next((e for e in rows if e["ticket"] == ticket), None)
                    if own is not None and "scope" in own and not empty_after_stop(own["scope"], ticket):
                        raise HostLeaseError(f"scope {ticket} is still populated; capacity reserved")
                    state["entries"] = [e for e in rows if e["ticket"] != ticket]
                    _write(state_path, state)
                    state_removed = True
            except (HostLeaseError, OSError) as exc:
                if primary is None:
                    primary = exc
                    raise
                primary.add_note(f"F0 lease cleanup: {exc}")
            finally:
                if ticket_path is not None:
                    _forget_owner_ticket(ticket_path)
                try:
                    owner_handle.close()  # Closing the handle also releases its OS lock.
                except OSError as exc:
                    if primary is None:
                        raise
                    primary.add_note(f"F0 owner lock close: {exc}")
        if ticket_path is not None and state_removed:
            try:
                ticket_path.unlink(missing_ok=True)
            except OSError:
                pass
