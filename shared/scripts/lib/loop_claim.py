"""Ready-set computation + atomic claim/release for ``kind == "sub_iterate"``
campaigns — the "claim" half of R4's claim mechanics (identity-checked
mutation lives in the sibling ``lib.loop_mark``; see that module's docstring
for why the split). Campaign ``campaign-dag-scheduler`` R4. Batch-parallel
sibling of ``autonomous_loop.py``'s single-unit ``cmd_next``/``cmd_record``;
NEVER touches `kind == "section"` state.

Single CLI entry point for all seven commands (``next-batch``, ``readiness``, ``release``,
``mark``, ``mark-running``, ``mark-merged``, ``add-units``) — ``main()`` dispatches the
mark ones into ``lib.loop_mark`` and ``add-units`` into ``lib.add_units``, so a caller never needs to know about the
internal module split.

- ``next-batch`` — computes the bounded ready set (reusing
  ``lib.loop_state.is_unit_ready``/``describe_blocker``) and claims
  ``min(--max-parallel, |ready_set|)`` atomically under ``loop.lock``.
- ``readiness`` — read-only twin of ``next-batch``: same ready-set function
  (``lib.loop_ready_set``), no lock/claim; emits the versioned per-unit JSON
  the WebUI DAG view renders (``blocked_by`` reasons included).
- ``release`` — launch-failure path: a unit still ``claimed`` at wave-return
  goes back to ``pending`` (or ``failed`` once ``--max-attempts`` exhausted).

Import convention: ``lib.``-qualified for ``loop_state``; ``branch_base``/
``file_lock`` stay bare-sibling-imported (one module identity, never two).

Exit codes: 0 success · 1 invalid args/structural failure · 2 ``next-batch``
done (all `TERMINAL`) · 4 ``next-batch`` stalled (not done, nothing ready)
· 5 fencing-token mismatch (mirrors ``cmd_record``'s own) · 6 ``LockTimeout``
· 7 ``next-batch`` gate hold (every unit merged, an operator gate is open: ``lib.gate_hold``).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from file_lock import LockTimeout, file_lock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lib.add_units import cmd_add_units, register_parser  # noqa: E402
from lib.campaign_session_lock import DEFAULT_STALE_AFTER_SECONDS  # noqa: E402
from lib.gate_hold import GATE_HOLD_EXIT, hold_report  # noqa: E402
from lib.campaign_unit_worktree import (  # noqa: E402
    CampaignUnitWorktreeError,
    resolved_worktree_path,
)
from lib.git_base import GitError, main_repo_root  # noqa: E402
from lib.loop_mark import cmd_mark, cmd_mark_merged, cmd_mark_running  # noqa: E402
from lib.loop_ready_set import build_readiness, ready_unit_ids, resolve_batch_base  # noqa: E402
from lib.loop_state import (  # noqa: E402
    TERMINAL,
    describe_blocker,
    find_unit_row,
    is_unit_ready,
    now_iso,
    validate_attempt_token,
)

#: Framework hard cap — not configurable higher (bounds concurrent Task calls).
MAX_PARALLEL_HARD_CAP = 8


#: Retry budget for `_retry_on_transient_permission_error` below — still
#: short enough to never mask a REAL permission problem (missing ACL, wrong
#: user) as a hang (worst case ~2.5s total, see backoff below), long enough
#: to ride out a concurrent process's in-flight read or atomic replace on a
#: loaded Windows CI runner under real contention.
_TRANSIENT_PERMISSION_RETRY_ATTEMPTS = 30

#: Per-attempt backoff cap (seconds) — linear ramp up to this ceiling rather
#: than unbounded linear growth, so a large attempt budget still totals a
#: few seconds, not tens of seconds.
_TRANSIENT_PERMISSION_RETRY_BACKOFF_CAP = 0.1


def _retry_on_transient_permission_error(fn):
    """Runs the zero-arg callable `fn`, retrying only `PermissionError`
    with a linear-then-capped backoff, up to
    `_TRANSIENT_PERMISSION_RETRY_ATTEMPTS` times. On Windows, `state_path`'s
    unlocked reader (`_load_state`) and its locked writer's atomic
    tmp+replace (`_save_state`) can transiently deny EACH OTHER with
    `PermissionError` while one has the destination file momentarily open
    and the other tries to read or replace it — `os.replace` needs to
    briefly hold the destination exclusively, and Python's default `open()`
    does not request `FILE_SHARE_DELETE`; POSIX rename has no equivalent
    window. Real CI failure (round 12/13, PR #790): `Shared tests
    (Windows)`, `test_n_concurrent_claimers_never_double_claim` — 20 real
    subprocesses racing the unlocked peek (`cmd_next_batch`'s outside-
    `loop.lock` read) against each other's locked writes surfaced BOTH
    directions (a denied reader, and — round 13's local stress-test rerun —
    a denied `tmp.replace` when a concurrent reader held the destination
    open), reproduced independently of any specific diff: an architectural
    gap in the "atomic tmp+replace means no lock is needed just to read"
    assumption, true on POSIX, false on Windows.

    Round 13 shipped this same retry shape with a 5-attempt, ≤50ms-total
    budget. That budget proved too short: round 13's own commit
    (043d2d3aa) still failed `Shared tests (Windows)` in real CI with the
    identical `PermissionError` signature, even though 8 consecutive LOCAL
    stress-test reruns had passed cleanly beforehand — the loaded, shared
    CI runner produces longer contention windows under 20-process load than
    an idle local machine does, so the local clean streak did not transfer.
    Round 14 widens the budget to 30 attempts with a 0.1s-capped linear
    backoff (worst case ~2.5s total) rather than raising it a little and
    hoping — a persistent, non-transient permission problem still surfaces
    within a few seconds, never silently hung or masked.
    """
    for attempt in range(_TRANSIENT_PERMISSION_RETRY_ATTEMPTS):
        try:
            return fn()
        except PermissionError:
            if attempt == _TRANSIENT_PERMISSION_RETRY_ATTEMPTS - 1:
                raise
            time.sleep(min(0.01 * (attempt + 1), _TRANSIENT_PERMISSION_RETRY_BACKOFF_CAP))
    # Unreachable: the loop above always either returns or re-raises once
    # `_TRANSIENT_PERMISSION_RETRY_ATTEMPTS` (a positive literal) attempts
    # are exhausted. Explicit, not an implicit fall-through `None` return
    # (CodeQL: "Explicit returns mixed with implicit returns").
    raise AssertionError("unreachable: _TRANSIENT_PERMISSION_RETRY_ATTEMPTS must be > 0")


def _load_state(state_path: Path) -> dict:
    return _retry_on_transient_permission_error(
        lambda: json.loads(state_path.read_text(encoding="utf-8")))


def _save_state(state_path: Path, state: dict) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = state_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    _retry_on_transient_permission_error(lambda: tmp.replace(state_path))


def _claim_unit(unit: dict, loop_id: str) -> tuple[int, str]:
    """First-ever claim: no bump. A unit already carrying an `attempt_id`
    (reclaimed to `pending` before) increments — a reclaim never bumps
    `attempt`; only the unit's next claim does."""
    if unit.get("attempt_id") is None:
        attempt = unit.get("attempt", 0)
    else:
        attempt = unit.get("attempt", 0) + 1
    attempt_id = f"{loop_id}-{unit['id']}-a{attempt}"
    unit["attempt"] = attempt
    unit["attempt_id"] = attempt_id
    unit["status"] = "claimed"
    unit["claimed_at"] = now_iso()
    # Claim-time lease start — else the unit reads "never leased" and gets
    # reclaimed (burning an attempt) before its runner's first heartbeat.
    unit["lease_expires_at"] = time.time() + DEFAULT_STALE_AFTER_SECONDS
    return attempt, attempt_id


def _snapshot_merged_commits(units: list[dict]) -> dict[str, str]:
    """``{case-folded unit_id: merged_commit}`` for every `merged` unit —
    detects, without I/O, whether a dependency changed between the
    outside-lock ancestry pass and the in-lock claim. Keyed case-folded,
    matching every other dependency lookup in this module
    (`_ancestry_ok`'s `by_id`) — `campaign_graph.validate_dependency_graph`
    accepts a case-mismatched `depends_on` edge at write time, so a bare
    exact-case key would return `None` for both snapshots on such an edge
    and let the staleness comparison pass vacuously."""
    return {str(u["id"]).lower(): u.get("merged_commit") for u in units if u.get("status") == "merged"}


def cmd_next_batch(args: argparse.Namespace) -> int:
    state_path = Path(args.state)
    max_parallel = args.max_parallel
    if isinstance(max_parallel, bool) or not isinstance(max_parallel, int) \
            or max_parallel <= 0 or max_parallel > MAX_PARALLEL_HARD_CAP:
        print(f"ERROR: --max-parallel must be a positive integer <= {MAX_PARALLEL_HARD_CAP}, "
              f"got {max_parallel!r}", file=sys.stderr)
        return 1

    # Read-only peek — atomic tmp+replace means no lock is needed just to read.
    state_peek = _load_state(state_path)
    if state_peek.get("kind") != "sub_iterate":
        print("ERROR: next-batch is only valid for kind == 'sub_iterate'", file=sys.stderr)
        return 1

    # Base ref + ancestry pre-check both run OUTSIDE loop.lock — each can
    # fetch (60s timeout), a starvation hazard inside a 30s-timeout lock.
    strategy = state_peek.get("branch_strategy", "single-branch")
    base_branch = resolve_batch_base(strategy, cwd=args.campaign_worktree)
    if base_branch is None:
        # External Tier-3 PR review (GPT, round 6): a `None` base must never
        # reach the ready-set computation below — `_ancestry_ok` returns True
        # unconditionally for a dependency-free unit regardless of
        # `base_branch`, so this would silently claim those units with
        # `"base_branch": null` while dependency-bearing units stall forever
        # with no error at all (`_ancestry_ok` fails closed for THEM, but
        # nothing ever reports why). `next-batch` only supports the
        # strategies that resolve a real base ('serial'/'independent');
        # reject everything else — including 'stacked' (deprecated at
        # write time, campaign_init.py) and any unrecognized value — up
        # front, before any ancestry/claim processing.
        print(f"ERROR: branch_strategy {strategy!r} has no batch base for next-batch "
              "(only 'serial'/'independent' are supported)", file=sys.stderr)
        return 1

    pre_units = state_peek["units"]
    pre_snapshot = _snapshot_merged_commits(pre_units)
    # External Tier-3 PR review (GPT, round 11): `ancestry_confirmed` proves a
    # unit's dependency SHAs (as of the peek) actually verify as ancestors —
    # but that proof is only as good as the `depends_on` edge set it was
    # computed against. A concurrent writer that ADDS a new edge to an
    # already-`pending` unit between the peek and the lock is invisible to
    # the SHA-staleness check below whenever the new dependency's own
    # `merged_commit` happens not to change in that same window (it was
    # already merged before the peek and stays that way) — the snapshot
    # comparison passes vacuously for an edge it never even looked at, so a
    # unit could be claimed with a brand-new dependency whose ancestry
    # `_ancestry_ok` never actually checked. Snapshotting the exact edge SET
    # each pending unit carried at peek time, and requiring the locked
    # reload's set to match exactly, closes that gap the same way the SHA
    # snapshot closes the "did an already-known dependency's commit move"
    # case.
    pre_depends_on = {
        u["id"]: frozenset(str(d).lower() for d in (u.get("depends_on") or []))
        for u in pre_units
    }
    ancestry_confirmed = ready_unit_ids(pre_units, base_branch, cwd=args.campaign_worktree)

    try:
        with file_lock(state_path.parent / "loop.lock", timeout_seconds=30):
            state = _load_state(state_path)
            # External Tier-3 PR review (GPT, round 10): the unlocked peek
            # above checked `kind` before this lock was acquired — a
            # concurrent `cmd_init` can replace the state file with a
            # `kind == "section"` one in that window. Re-check on the
            # locked reload, before any unit is inspected or mutated, so
            # this command's documented guarantee (module docstring: NEVER
            # touches `kind == "section"` state) holds under the race too,
            # not just on the initial read.
            if state.get("kind") != "sub_iterate":
                print("ERROR: next-batch is only valid for kind == 'sub_iterate' "
                      "(state changed kind while lock was being acquired)", file=sys.stderr)
                return 1
            # External Tier-3 PR review (GPT, round 20): `base_branch` (and
            # `ancestry_confirmed`/`pre_snapshot`/`pre_depends_on`, both
            # derived from it) were resolved from the UNLOCKED peek's
            # `strategy` above — but unlike the per-unit dependency data
            # (re-verified against the locked reload below, round 11), this
            # value itself was never re-checked. A same-kind state
            # replacement between the peek and this lock (a concurrent
            # `cmd_init` re-running the same `loop_id` with a different
            # `branch_strategy`, for instance) would still tag every unit
            # claimed this call with the STALE `base_branch` — the same
            # "re-check what the lock was acquired for" gap round 10 already
            # closed for `kind`, just left open for `branch_strategy`.
            if state.get("branch_strategy", "single-branch") != strategy:
                print("ERROR: branch_strategy changed while lock was being acquired "
                      "(state changed under next-batch's outside-lock preflight)", file=sys.stderr)
                return 1
            # Tier-3 review, R5b round 16, blocking: `cmd_finalize` persists
            # `finalized: true` under this SAME lock once every unit is
            # confirmed TERMINAL (autonomous_loop.py). A campaign already
            # finalized must never claim a new unit — an operator override
            # or a future reopen path that puts a unit back to `pending`
            # must not silently reactivate a campaign that has already been
            # reported closed, the same "re-check what the lock was
            # acquired for" discipline as the kind/branch_strategy checks
            # above.
            if state.get("finalized"):
                print("ERROR: campaign already finalized (state changed under "
                      "next-batch's outside-lock preflight)", file=sys.stderr)
                return 1
            units = state["units"]
            loop_id = state["loop_id"]
            fresh_snapshot = _snapshot_merged_commits(units)

            ready = [
                u for u in units
                if u["status"] == "pending"
                and is_unit_ready(u, units)
                and u["id"] in ancestry_confirmed
                # The dependency EDGE SET itself is unchanged since the
                # outside-lock ancestry pass ran against it (round 11) —
                # a unit whose `depends_on` gained or lost an edge in that
                # window is excluded this round rather than trusted on a
                # verification that covered a different edge set; it is
                # reconsidered on the next `next-batch` call, whose own
                # outside-lock pass will check its current edges for real.
                and frozenset(str(d).lower() for d in (u.get("depends_on") or [])) == pre_depends_on.get(u["id"])
                # Deps' SHAs unchanged since the outside-lock pass verified
                # them — case-folded lookup, see `_snapshot_merged_commits`.
                and all(fresh_snapshot.get(str(dep_id).lower()) == pre_snapshot.get(str(dep_id).lower())
                        for dep_id in (u.get("depends_on") or []))
            ]
            claim_n = min(max_parallel, len(ready))
            claimed = []
            for unit in ready[:claim_n]:
                attempt, attempt_id = _claim_unit(unit, loop_id)
                claimed.append({
                    "id": unit["id"], "spec_path": unit.get("spec_path", ""),
                    "attempt": attempt, "attempt_id": attempt_id,
                    "base_branch": base_branch, "depends_on": unit.get("depends_on", []),
                })

            if claimed:
                _save_state(state_path, state)
                print(json.dumps({"claimed": claimed, "ready_count": len(ready), "loop_id": loop_id}))
                return 0

            if all(u["status"] in TERMINAL for u in units):
                if (hold := hold_report(state)) is not None:  # an open gate: stop, never drain or finalize
                    print(json.dumps({"claimed": [], "done": False, **hold}))
                    return GATE_HOLD_EXIT
                print(json.dumps({"claimed": [], "done": True, "reason": "All units processed"}))
                return 2

            pending = [u for u in units if u["status"] == "pending"]
            print(json.dumps({
                "claimed": [], "done": False,
                "reason": "Batch stalled: no ready units this round",
                "blocked_pending_ids": [u["id"] for u in pending],
                "blockers": [describe_blocker(u, units) for u in pending],
            }))
            return 4
    except LockTimeout as exc:
        print(json.dumps({"error": "lock_timeout", "detail": str(exc)}), file=sys.stderr)
        return 6


def cmd_readiness(args: argparse.Namespace) -> int:
    """Read-only: the SAME ready-set code path as `next-batch`
    (`loop_ready_set.ready_unit_ids`), but no lock, no claim, no state write.
    Emits the versioned `loop_ready_set.build_readiness` JSON — the contract
    the WebUI DAG view renders instead of re-deriving readiness."""
    try:
        state = _load_state(Path(args.state))
    except (OSError, ValueError) as exc:
        print(json.dumps({"error": "unreadable_state", "detail": str(exc)}), file=sys.stderr)
        return 1
    if state.get("kind") != "sub_iterate":
        print("ERROR: readiness is only valid for kind == 'sub_iterate'", file=sys.stderr)
        return 1
    try:
        report = build_readiness(state, cwd=args.campaign_worktree)
    except (KeyError, TypeError, AttributeError) as exc:
        print(json.dumps({"error": "malformed_state", "detail": f"{type(exc).__name__}: {exc}"}), file=sys.stderr)
        return 1
    print(json.dumps(report))
    return 0


def _cleanup_unit_worktree(campaign_worktree: str, campaign_slug: str, unit_id: str, attempt: int) -> None:
    """Best-effort ``git worktree remove`` + ``git branch -D`` (never blocks
    the logical release — swallow every failure, e.g. a Windows file-lock;
    the spec names ``git worktree prune`` at the next claim as the intended
    fallback for that case, but no such call exists in this codebase yet —
    see the review-findings ADR's finding #5 correction). Path always
    RECOMPUTED from validated ``(slug, unit_id, attempt)`` via
    ``lib.campaign_unit_worktree`` — never a stored path. Branch name is not
    owned here (its ``{desc}`` suffix is R5a's job); read back from git's
    own checked-out ref instead — authoritative, not trusted metadata.

    Stage-3 doubt review (HIGH #4): ``resolved_worktree_path``'s first
    parameter is ``main_root`` — the repo root ABOVE ``.worktrees/`` — but
    ``campaign_worktree`` (this function's own parameter) is ALREADY
    ``<main_root>/.worktrees/campaign-{slug}`` (``campaign_unit_worktree.py``'s
    own docs; ``setup_unit_worktree.py``'s correct usage). Passing
    ``campaign_worktree`` straight through computed a doubled, nonexistent
    path, hit the ``wt_path.exists()`` guard below, and silently no-op'd this
    entire cleanup on every call. Resolve the real ``main_root`` first, the
    same way ``setup_unit_worktree.py`` does."""
    try:
        main_root = main_repo_root(Path(campaign_worktree))
    except (GitError, OSError, subprocess.TimeoutExpired):
        return  # best-effort — never blocks the logical release above
    try:
        wt_path = resolved_worktree_path(main_root, campaign_slug, unit_id, attempt=attempt)
    except CampaignUnitWorktreeError:
        return
    if not wt_path.exists():
        return
    try:
        branch = subprocess.run(["git", "-C", str(wt_path), "rev-parse", "--abbrev-ref", "HEAD"],
                                 capture_output=True, text=True, timeout=15).stdout.strip()
        subprocess.run(["git", "-C", campaign_worktree, "worktree", "remove", "--force", str(wt_path)],
                        capture_output=True, text=True, timeout=30)
        if branch and branch != "HEAD":
            subprocess.run(["git", "-C", campaign_worktree, "branch", "-D", branch],
                            capture_output=True, text=True, timeout=15)
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        pass  # best-effort — never blocks the logical release above


def cmd_release(args: argparse.Namespace) -> int:
    """`claimed -> pending` (no attempt re-bump), or `-> failed` once
    `--max-attempts` (default 3) is exhausted. `attempt` is 0-indexed, so
    `--max-attempts K` permits exactly `K` total claims. Physical worktree/
    branch cleanup (best-effort, never blocking) runs AFTER the logical
    release is durably saved — see `_cleanup_unit_worktree`."""
    state_path = Path(args.state)
    # External Tier-3 PR review (GPT, round 12): argparse's `type=int` alone
    # accepts zero and negative values, and `unit.get("attempt", 0) + 1 >=
    # args.max_attempts` is then trivially true for any such value (attempt
    # is always >= 0) — every release would silently mark the unit `failed`
    # on its very first retry, with no valid attempt budget ever having
    # existed. Mirrors `cmd_next_batch`'s own `--max-parallel` validation.
    if isinstance(args.max_attempts, bool) or not isinstance(args.max_attempts, int) \
            or args.max_attempts <= 0:
        print(f"ERROR: --max-attempts must be a positive integer, got {args.max_attempts!r}",
              file=sys.stderr)
        return 1
    try:
        with file_lock(state_path.parent / "loop.lock", timeout_seconds=30):
            state = _load_state(state_path)
            # External review (GPT, high): this module's own docstring
            # promises it NEVER touches `kind == "section"` state — `cmd_
            # next_batch` already enforces that, but `cmd_release` had no
            # equivalent gate, letting a wrong `--state` path (or a caller
            # unaware of the new CLI) write the 9-state vocabulary into a
            # legacy section row's `status` field.
            if state.get("kind") != "sub_iterate":
                print("ERROR: release is only valid for kind == 'sub_iterate'", file=sys.stderr)
                return 1
            unit = find_unit_row(state, args.unit)
            if unit is None:
                print(f"ERROR: unit {args.unit!r} not found", file=sys.stderr)
                return 1
            if not validate_attempt_token(unit, args.attempt_id):
                print(json.dumps({"released": False, "status": "stale_attempt", "unit": args.unit}))
                return 5
            if unit["status"] != "claimed":
                print(f"ERROR: cannot release unit {args.unit!r} from status {unit['status']!r} "
                      "(only 'claimed' is releasable)", file=sys.stderr)
                return 1

            exhausted = unit.get("attempt", 0) + 1 >= args.max_attempts
            unit["status"] = "failed" if exhausted else "pending"
            unit["released_at"] = now_iso()
            attempt = unit.get("attempt", 0)
            canonical_unit_id = unit["id"]
            _save_state(state_path, state)
            print(json.dumps({"released": True, "unit": args.unit, "status": unit["status"]}))
    except LockTimeout as exc:
        print(json.dumps({"error": "lock_timeout", "detail": str(exc)}), file=sys.stderr)
        return 6

    campaign_slug = getattr(args, "campaign_slug", None)
    campaign_worktree = getattr(args, "campaign_worktree", None)
    if campaign_slug and campaign_worktree:
        try:  # belt-and-suspenders — the release above already landed.
            # External Tier-3 PR review (GPT, round 17): the worktree/branch
            # were created under the CANONICAL `unit["id"]` (find_unit_row's
            # case-folded resolution above), but `args.unit` may be a
            # different-case spelling of the same id. Passing `args.unit`
            # straight through recomputes the wrong path, `wt_path.exists()`
            # is False, and cleanup silently no-ops (best-effort, never
            # blocking) — leaving the real worktree/branch behind with no
            # error at all. Must use `canonical_unit_id`, not `args.unit`.
            _cleanup_unit_worktree(campaign_worktree, campaign_slug, canonical_unit_id, attempt)
        except Exception:
            pass
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Atomic claim + fencing mutators for campaign sub-iterates")
    sub = parser.add_subparsers(dest="command", required=True)

    p_batch = sub.add_parser("next-batch", help="Compute + claim the bounded ready set")
    p_batch.add_argument("--state", required=True)
    p_batch.add_argument("--campaign-worktree", required=True,
                          help="cwd for every git call this command makes (base-ref resolution, ancestry asserts)")
    p_batch.add_argument("--max-parallel", type=int, required=True)

    p_ready = sub.add_parser("readiness", help="Read-only per-unit readiness (same ready-set as next-batch)")
    p_ready.add_argument("--state", required=True)
    p_ready.add_argument("--campaign-worktree", required=True,
                          help="cwd for every git call (base-ref resolution, ancestry asserts)")
    p_ready.add_argument("--json", action="store_true", help="accepted for clarity; output is always JSON")

    p_release = sub.add_parser("release", help="claimed -> pending|failed (launch failure)")
    p_release.add_argument("--state", required=True)
    p_release.add_argument("--unit", required=True)
    p_release.add_argument("--attempt-id", required=True)
    p_release.add_argument("--max-attempts", type=int, default=3)
    p_release.add_argument("--campaign-slug", required=True,
                            help="recomputes the released unit's worktree path for best-effort cleanup")
    p_release.add_argument("--campaign-worktree", required=True,
                            help="cwd for the cleanup's git calls (worktree remove / branch -D)")

    p_running = sub.add_parser("mark-running", help="claimed -> running")
    p_running.add_argument("--state", required=True)
    p_running.add_argument("--unit", required=True)
    p_running.add_argument("--attempt-id", required=True)

    p_merged = sub.add_parser("mark-merged", help="merging -> merged")
    p_merged.add_argument("--state", required=True)
    p_merged.add_argument("--unit", required=True)
    p_merged.add_argument("--attempt-id", required=True)
    p_merged.add_argument("--merged-commit", required=True)

    p_mark = sub.add_parser("mark", help="Audited operator override — may cross any edge")
    p_mark.add_argument("--state", required=True)
    p_mark.add_argument("--unit", required=True)
    p_mark.add_argument("--status", required=True)
    p_mark.add_argument("--reason", required=True)
    p_mark.add_argument("--operator", required=True)
    p_mark.add_argument("--reason-code", default=None)
    p_mark.add_argument("--merged-commit", default=None)
    p_mark.add_argument("--force", action="store_true")
    p_mark.add_argument("--confirm-no-task-running", action="store_true")
    p_mark.add_argument("--campaign-worktree", default=None, help="required for --status merged")

    register_parser(sub)   # add-units (G8)
    args = parser.parse_args()
    cmd_map = {
        "add-units": cmd_add_units,
        "next-batch": cmd_next_batch,
        "readiness": cmd_readiness,
        "release": cmd_release,
        "mark-running": cmd_mark_running,
        "mark-merged": cmd_mark_merged,
        "mark": cmd_mark,
    }
    return cmd_map[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
