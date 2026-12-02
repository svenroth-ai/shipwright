"""Behavior-snapshot gate - the pure half: the suite-state record and the verdict.

Split from ``behavior_snapshot.py`` (size cap). Pure and dependency-free so the
reject conditions are unit-tested on synthetic ``SuiteResult`` inputs;
``behavior_snapshot`` re-exports every name here, so callers keep importing
from it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

SCHEMA_VERSION = 1


@dataclass
class SuiteResult:
    """The observable state of one test-suite run."""

    node_ids: list[str]
    passed: int
    failed: int
    total: int
    exit_code: int
    loc: int


@dataclass
class Verdict:
    ok: bool
    reasons: list[str] = field(default_factory=list)


# --- pure: snapshot record + gate -------------------------------------------


def build_snapshot(run_id: str, result: SuiteResult, test_cmd: list[str]) -> dict:
    """Assemble the serializable green-state record (pure)."""
    return {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id,
        "test_cmd": list(test_cmd),
        "green": result.exit_code == 0 and result.failed == 0,
        "exit_code": result.exit_code,
        "passed": result.passed,
        "failed": result.failed,
        "total": result.total,
        "loc": result.loc,
        "node_ids": sorted(result.node_ids),
        # False when the runner yielded no pytest node-ids: the coverage/count
        # reject conditions are then inert and only green->red is checked.
        "node_ids_collected": bool(result.node_ids),
    }


def compute_verdict(snapshot: dict, current: SuiteResult) -> Verdict:
    """Decide whether ``current`` preserves the snapshot's behavior (pure).

    Reject when (a) the suite flipped green->red, (b) a previously-collected
    test disappeared (removed coverage), (c) the collected test count dropped,
    or (d) source LOC dropped *together with* reduced coverage. A LOC drop with
    intact, green coverage is the desirable simplify outcome and is allowed.
    """
    reasons: list[str] = []

    if current.exit_code != 0 or current.failed > 0:
        reasons.append(
            f"test status flipped: baseline was green, now exit={current.exit_code}, "
            f"failed={current.failed}"
        )

    snap_ids = set(snapshot.get("node_ids", []))
    missing = snap_ids - set(current.node_ids)
    if missing:
        sample = ", ".join(sorted(missing)[:5])
        reasons.append(
            f"removed test coverage: {len(missing)} previously-collected test(s) gone ({sample})"
        )

    snap_total = int(snapshot.get("total", 0))
    if snap_ids and current.total < snap_total:
        reasons.append(f"test count dropped: {snap_total} -> {current.total}")

    snap_loc = int(snapshot.get("loc", 0))
    if current.loc < snap_loc and current.total < snap_total:
        reasons.append(
            f"source LOC dropped ({snap_loc} -> {current.loc}) with reduced coverage"
        )

    return Verdict(ok=not reasons, reasons=reasons)
