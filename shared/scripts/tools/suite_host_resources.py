"""F0-specific adapters around the reusable repository host-resource lease."""

from __future__ import annotations

import argparse
import os
import socket
import subprocess  # nosec B404 - test commands use argv, not a shell
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager, nullcontext
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.lib.host_resource_lease import (
    HostLeaseError,
    LeaseCancelled,
    LeaseGrant,
    host_resource_lease,
)
from scripts.lib.host_resource_session import capable, manager_ready
from scripts.tools.suite_units import SuiteConfig

__all__ = [
    "HostLeaseError", "cpu_budget", "f0_cpu_lease", "hardware_cpu_budget", "heavy_test_slot",
    "lease_cpu_weight", "normalize_cpu_weight", "selection_cpu_weight", "uv_warmup_lease",
]


def hardware_cpu_budget() -> int:
    """Host-wide F0 capacity, retaining the existing two-CPU reserve."""
    return max(1, (os.cpu_count() or 2) - 2)


def normalize_cpu_weight(requested: int | None) -> int:
    """Normalize any F0 CPU request to one satisfiable host-wide weight."""
    if requested is not None and (
            isinstance(requested, bool) or not isinstance(requested, int) or requested < 1):
        raise ValueError(f"F0 CPU weight must be a positive integer, got {requested!r}")
    capacity = hardware_cpu_budget()
    return min(requested or capacity, capacity)


def lease_cpu_weight(config: SuiteConfig) -> int:
    """Normalize every F0 request so it can fit within the host capacity."""
    return normalize_cpu_weight(config.max_workers)


def selection_cpu_weight(config: SuiteConfig, unit_ids) -> int:
    """The CPUs the SELECTED units can keep busy at once - one per unit, an xdist unit its
    workers - never more than the configured width (trg-399c2478: a run that selects two
    units must not hold half the host pool while sibling F0 runs queue behind it)."""
    demand = sum(config.xdist.get(unit_id) or 1 for unit_id in unit_ids)
    return min(max(1, demand), lease_cpu_weight(config))


def cpu_budget(config: SuiteConfig | None) -> int:
    """Same normalization, tolerant of a missing config (relocated from
    run_test_suite.py — ADR-123's extraction pattern, this file's own)."""
    return normalize_cpu_weight(config.max_workers if config is not None else None)


def _owner(root: Path) -> str:
    return f"{socket.gethostname()}:{os.getpid()}:{root.name}"


@contextmanager
def uv_warmup_lease(root: Path, *, run_id: str | None) -> Iterator[LeaseGrant]:
    with host_resource_lease(
            root, resource="uv-warmup", capacity=1, weight=1,
            owner=_owner(root), run_id=run_id) as grant:
        yield grant


@contextmanager
def f0_cpu_lease(root: Path, config: SuiteConfig, *, run_id: str | None,
                 weight: int | None = None) -> Iterator[LeaseGrant]:
    """``weight`` = what this run needs (``selection_cpu_weight``); None = the configured
    width. Never more than the configured width either way."""
    capacity = hardware_cpu_budget()
    want = lease_cpu_weight(config) if weight is None else min(
        normalize_cpu_weight(weight), lease_cpu_weight(config))
    if os.environ.get(F0_LEASE_HELD):  # F0 started under a held slot: never wait on itself
        held = held_weight()
        print(f"F0 host lease: running on the slot held by {os.environ[F0_LEASE_HELD]!r} "
              f"({F0_LEASE_HELD}), at most {held} CPU(s) - not queueing on the pool it "
              "holds", file=sys.stderr)
        yield LeaseGrant(min(want, held), capacity, "inside-held-slot", 0.0)
        return
    with host_resource_lease(
            root, resource="f0-cpu", capacity=capacity,
            weight=want, owner=_owner(root),
            run_id=run_id) as grant:
        yield grant


def uses_block_pool() -> bool:
    """Linux can bind admission to the real process session (including WSL2)."""
    return sys.platform == "linux" and not _on_ci() and capable()


def _require_manager() -> None:
    if not manager_ready():
        raise HostLeaseError("F0 requires the Linux systemd user manager on this host; "
                             "start a login session with a user manager before retrying")


def f0_block_slot(root: Path, *, weight: int, run_id: str | None, group: str,
                  cancelled=None):
    _require_manager()
    return host_resource_lease(
        root, resource="f0-cpu", capacity=hardware_cpu_budget(),
        weight=normalize_cpu_weight(weight), owner=_owner(root), run_id=run_id,
        host_wide=True, group=group, cancelled=cancelled)


def _on_ci(env: dict | None = None) -> bool:
    return (env if env is not None else os.environ).get("CI", "").lower() in ("true", "1")


#: Set while a slot is held (``<holder>:<granted CPUs>``; F0 sets it for its unit
#: processes): a nested heavy runner or F0 runs on that grant, capped at its size.
F0_LEASE_HELD = "SHIPWRIGHT_F0_LEASE_HELD"


def held_weight(env: dict | None = None) -> int:
    """CPUs of the slot held by the parent (1 when the marker carries no number)."""
    tail = (env if env is not None else os.environ).get(F0_LEASE_HELD, "").rpartition(":")[2]
    return max(1, int(tail)) if tail.isdigit() else 1


@contextmanager
def heavy_test_slot(root: Path, *, purpose: str, run_id: str | None = None,
                    weight: int = 1, env: dict | None = None, cancelled=None) -> Iterator[LeaseGrant]:
    """Every heavy local test run takes a slot from the SAME host pool as F0
    (``f0-cpu``, capacity ``cpu_count - 2``), so a full-suite evidence run, the events
    replay gate or a behaviour snapshot cannot pile on top of sibling F0 runs.

    Enter this BEFORE starting any subprocess whose timeout matters: the caller's clock
    then starts after the grant, so time spent waiting for a slot never counts against a
    test timeout. ``weight`` is the number of CPUs the run keeps busy (1 for a serial
    pytest). On CI (one job per runner, no siblings) it is a no-op grant.
    """
    if _on_ci(env):
        yield LeaseGrant(weight, weight, "ci", 0.0)
        return
    if (env if env is not None else os.environ).get(F0_LEASE_HELD):
        weight = min(weight, held_weight(env))  # ride on the parent's grant, never exceed it
        yield LeaseGrant(weight, weight, "inside-f0", 0.0)
        return  # the parent already holds this pool: queueing on it again could never end
    capacity = hardware_cpu_budget()
    weight = normalize_cpu_weight(weight)
    block_pool = uses_block_pool()
    if block_pool:
        _require_manager()
    with ExitStack() as stack:
        try:
            grant = stack.enter_context(host_resource_lease(
                root, resource="f0-cpu", capacity=capacity, weight=weight,
                owner=f"{_owner(root)}:{purpose}", run_id=run_id or f"{purpose}-{os.getpid()}",
                **({"host_wide": True, "group": f"aux:{os.getpid()}:{purpose}"}
                   if block_pool else {}), cancelled=cancelled))
        except LeaseCancelled:
            raise
        except HostLeaseError as exc:
            if block_pool:
                raise  # a broken shared budget must not mint uncoordinated capacity
            print(f"WARNING: {purpose} runs WITHOUT a host slot - {exc}", file=sys.stderr)
            grant = LeaseGrant(weight, capacity, "unleased", 0.0)
        if grant.ticket == "unleased" or grant.track_scope is not None:
            yield grant  # scoped callers pass the parent marker only to their contained child
            return
        os.environ[F0_LEASE_HELD] = f"{purpose}:{grant.weight}"  # legacy nested callers
        try:
            yield grant
        finally:
            os.environ.pop(F0_LEASE_HELD, None)


def scoped_tests() -> bool:
    return uses_block_pool() and not os.environ.get(F0_LEASE_HELD)


@contextmanager
def heavy_test_batch(root: Path, *, purpose: str, run_id: str | None = None, weight: int = 1):
    """Keep legacy batch admission; scoped platforms admit each subprocess instead."""
    if scoped_tests():
        yield normalize_cpu_weight(weight)
    else:
        with heavy_test_slot(root, purpose=purpose, run_id=run_id, weight=weight) as grant:
            yield grant.weight


def run_scoped_test(argv, *, cwd, purpose, run_id=None, env=None, timeout=None,
                    capture=False, encoding="utf-8", errors="replace", scoped=True,
                    cancel=None, on_active=None):
    """Supervise one command; without a scope the caller already owns batch admission."""
    from scripts.tools.suite_process import run_process

    child_env = dict(os.environ if env is None else env)
    cancelled = cancel.is_set if cancel is not None else None
    slot = (heavy_test_slot(Path(cwd), purpose=purpose, run_id=run_id, cancelled=cancelled)
            if scoped else nullcontext())
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        with slot as grant:
            if cancelled is not None and cancelled():
                raise LeaseCancelled("test command cancelled before launch")
            scope_slot = None
            if grant is not None:
                if grant.track_scope is None:
                    raise HostLeaseError("scoped test admission is no longer available")
                child_env[F0_LEASE_HELD] = f"aux-test:{grant.weight}"
                scope_slot = grant.ticket, grant.track_scope
            started = time.monotonic()
            result = run_process(argv, cwd=Path(cwd), env=child_env, log_path=None,
                                 timeout=timeout, scope_slot=scope_slot, cancel_event=cancel,
                                 streams=(stdout, stderr) if capture else None)
            ended = time.monotonic()
        if on_active is not None:
            on_active((started, ended))
        if result.cancelled:
            raise LeaseCancelled("test command cancelled while running")
        if result.timed_out:
            raise subprocess.TimeoutExpired(argv, timeout)
        if not capture:
            return subprocess.CompletedProcess(argv, result.returncode)
        stdout.seek(0)
        stderr.seek(0)
        return subprocess.CompletedProcess(argv, result.returncode,
                                           stdout.read().decode(encoding, errors),
                                           stderr.read().decode(encoding, errors))


def main() -> int:
    parser = argparse.ArgumentParser(description="Probe F0 host-resource leases.")
    parser.add_argument("--probe", action="store_true", required=True)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--run-id", default="f0-host-resource-probe")
    args = parser.parse_args()
    root = args.project_root.resolve()
    try:
        with uv_warmup_lease(root, run_id=args.run_id):
            pass
        if scoped_tests():
            from scripts.tools.suite_process import run_process

            _require_manager()
            # No inspection or recovery of unrelated live work during a surface probe.
            with tempfile.TemporaryDirectory(prefix="swf0-probe-") as tmp:
                with host_resource_lease(root, resource="f0-cpu", capacity=1, weight=1,
                                         owner=_owner(root), run_id=args.run_id, host_wide=True,
                                         lease_root=Path(tmp) / "leases") as grant:
                    result = run_process([sys.executable, "-c", "pass"], cwd=root,
                                         env=os.environ.copy(), log_path=None, timeout=10,
                                         scope_slot=(grant.ticket, grant.track_scope))
                    if result.returncode != 0:
                        raise HostLeaseError(f"test scope probe exited {result.returncode}")
        else:
            with f0_cpu_lease(root, SuiteConfig(max_workers=1), run_id=args.run_id):
                pass
    except HostLeaseError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"F0 host-resource probe: PASS run_id={args.run_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
