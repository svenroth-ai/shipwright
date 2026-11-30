"""F0-specific adapters around the reusable repository host-resource lease."""

from __future__ import annotations

import argparse
import os
import socket
import sys
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.lib.host_resource_lease import (
    HostLeaseError,
    LeaseGrant,
    host_resource_lease,
)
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
                    weight: int = 1, env: dict | None = None) -> Iterator[LeaseGrant]:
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
    with ExitStack() as stack:
        try:
            grant = stack.enter_context(host_resource_lease(
                root, resource="f0-cpu", capacity=capacity, weight=weight,
                owner=f"{_owner(root)}:{purpose}", run_id=run_id or f"{purpose}-{os.getpid()}"))
        except HostLeaseError as exc:  # e.g. not a git checkout: run, but say so
            print(f"WARNING: {purpose} runs WITHOUT a host slot - {exc}", file=sys.stderr)
            grant = LeaseGrant(weight, capacity, "unleased", 0.0)
        if grant.ticket == "unleased":  # nothing is held: nested runners try the pool
            yield grant
            return
        os.environ[F0_LEASE_HELD] = f"{purpose}:{grant.weight}"  # nested: never re-queue
        try:
            yield grant
        finally:
            os.environ.pop(F0_LEASE_HELD, None)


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
        with f0_cpu_lease(root, SuiteConfig(max_workers=1), run_id=args.run_id):
            pass
    except HostLeaseError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(f"F0 host-resource probe: PASS run_id={args.run_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
