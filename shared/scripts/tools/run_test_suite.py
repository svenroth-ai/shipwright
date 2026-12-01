#!/usr/bin/env python3
"""F0 suite runner - run the project's test units concurrently, safely.

Rationale, the allowlist rule and the honest "accelerated pre-gate" framing live in
`plugins/shipwright-iterate/skills/iterate/references/F0.md` + `docs/hooks-and-pipeline.md`.
Units are DISCOVERED (same rule as ci.yml) and run as parallel processes; pytest-xdist is
a per-unit OPT-IN. Discovery + the `suite` config boundary live in `suite_units.py`.

The safety net (why concurrency does not weaken the gate):
- **"Did pytest run?" is PROVEN, not guessed** - every unit writes a JUnit report, present
  iff pytest executed. `uv run` also exits 1 on its own env-build failures, and sniffing
  prose is unsound (pytest pluralises "error" -> "errors", so a fixture-level race reads
  nothing like a normal failure).
- **A test failure is re-run SERIALLY, without xdist** - the way F0 used to run it; that
  verdict is authoritative, so a race can never cause a false STOP. It also never
  EVAPORATES: `suite_race_triage` writes the unit into the tracked Triage Inbox, and a
  race that could not be recorded stops an otherwise-green run with rc 3 - a warning
  that dies with the session is how a race comes back when it is expensive.
- **An infra fault is re-run once with the identical shape**, including xdist and shards.

**Honest scope:** F0 is an *accelerated pre-gate*. The retries remove false STOPs; they do
NOT prove serial equivalence for units that PASSED, so `ci.yml` stays SERIAL as the
authoritative gate (guarded by test_f0_ci_parity.py); retries get a clean TEMP dir but the
repo tree is shared. The runner's own prose is ASCII-only (#244); a unit's captured pytest output is arbitrary third-party text that discipline never reaches, so `suite_console.py` guards the report instead of losing it to UnicodeEncodeError after the verdict is decided.
"""

from __future__ import annotations

import argparse
import os
import subprocess  # nosec B404 - fixed argv, shell=False; no user-supplied strings
import sys
import tempfile
import threading
import time
from contextlib import contextmanager, nullcontext
from functools import partial
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import TextIO
from uuid import uuid4

# Keep one scripts.tools module identity for CLI and tests (ADR-045).
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.tools.suite_budget import (  # noqa: E402
    Budget as _Budget, emit_unit_event as _emit_unit_event,
    heartbeat_while as _heartbeat_while,
    run_parallel as _run_parallel,
)
from scripts.tools.suite_diagnostics import write_attempt_evidence  # noqa: E402
from scripts.tools import suite_gating as _gating, suite_selection as _selection  # noqa: E402
from scripts.tools.suite_host_health import check as _host_health  # noqa: E402
from scripts.tools.suite_process import (  # noqa: E402
    RC_CANCELLED as _RC_CANCELLED, read_output_tail as _read_output_tail,
    run_process as _run_process,
)
from scripts.tools.suite_attempts import AttemptActivity  # noqa: E402
from scripts.tools.suite_console import print_console  # noqa: E402
from scripts.tools.suite_command import build_command  # noqa: E402
from scripts.tools.suite_coverage import (  # noqa: E402
    GATE_FAILED, GATE_PASSED, GateResult, coverage_run_lock, final_exit_code,
    prepare_coverage, run_gate,
)
from scripts.tools.suite_gate_runtime import gate_green_suite  # noqa: E402
from scripts.tools.suite_selection_ac import skip_hint  # noqa: E402
from scripts.tools.suite_worktree_diff import source_fingerprint  # noqa: E402
from scripts.tools.suite_race_triage import (  # noqa: E402
    emit_race_followups, resolve_commit,
)
from scripts.tools.suite_report import (  # noqa: E402
    render_retry_block, render_run_report, reproduce_command, suite_command,
)
from scripts.tools.suite_resume import (  # noqa: E402
    ResumeOps, persist as _persist_resume, prepare_resume, try_resume as _try_resume)
from scripts.tools.suite_resume_report import (  # noqa: E402
    gate_refused_resume, manifest_extra as _resume_extra, render_block as _render_resume)
from scripts.tools.suite_retention import Retention  # noqa: E402
from scripts.tools.suite_shards import SHARED_ROOT, sharded_execution  # noqa: E402
from scripts.tools.suite_retry import (  # noqa: E402,F401  (re-export: one import site)
    RETRY_FAILED_ONLY, RETRY_INFRA, RETRY_SERIAL, RetryOps,
    retry_red_units as _retry_red_units,
)
from scripts.lib.host_resource_lease import LeaseCancelled  # noqa: E402
from scripts.tools.suite_host_resources import (  # noqa: E402
    F0_LEASE_HELD, HostLeaseError, f0_block_slot, f0_cpu_lease, hardware_cpu_budget,
    normalize_cpu_weight, selection_cpu_weight, uses_block_pool, uv_warmup_lease,
)
from scripts.tools.suite_timing import (  # noqa: E402
    record_canonical_f0_active_span, record_canonical_f0_active_span_failed,
    record_f0_queue_span,
)
from scripts.tools.suite_units import (  # noqa: E402  (re-export: one import site)
    INFRA, PASS, TEST_FAILURE, UV_RUN, SuiteConfig, SuiteConfigError, Unit, discover_units,
    ensure_xdist_available, instrument_for_coverage, load_suite_config,
)

_RC_SPAWN_FAILED = 126


@dataclass
class UnitResult:
    unit_id: str
    outcome: str
    rc: int
    seconds: float
    output: str = ""
    started_utc: str = ""  # real per-unit dispatch time, not the suite's
    race: bool = False           # passed only on a retry
    retry_kind: str | None = None
    serial_rc: int | None = None
    retry_cmd: str | None = None  # the argv the retry ACTUALLY ran (reproduce-me)
    evidence_path: str | None = None
    retry_evidence_path: str | None = None
    evidence_error: str | None = None
    truncated: bool = False
    cancelled: bool = False
    cache_dir: str | None = None  # verdict attempt's pytest cache (`suite_resume`)
    resume: str | None = None     # how a resume served this unit


@dataclass
class SuiteResult:
    results: list[UnitResult]
    exit_code: int
    seconds: float
    xdist_ids: tuple[str, ...] = field(default_factory=tuple)
    #: coverage data files the instrumented units were told to write. Empty means
    #: "nothing to gate"; a NAMED file that never appeared means the measurement
    #: evaporated - the gate must not confuse the two.
    cov_files: tuple[str, ...] = ()
    resume: object | None = None  # this invocation's `suite_resume.ResumeContext`
    gates: tuple = ()  # suite_gating.GateDecision per diff-gated marker
    selection: object | None = None  # suite_selection.Selection (units skipped locally)


def classify(rc: int, pytest_ran: bool = False) -> str:
    """pytest: 0 ok / 1 tests failed / 2,3,4 infra / 5 nothing collected.

    ``rc`` is ``uv run``'s. rc 1 is a TEST failure only when pytest provably ran;
    otherwise `uv` failed before pytest ever started -> infrastructure fault.
    """
    if rc == 0:
        return PASS
    if rc == 1:
        return TEST_FAILURE if pytest_ran else INFRA
    return INFRA


def warm_up(project_root: Path) -> None:
    """Create/sync the environment ONCE, serially, before 18 processes race for it.

    One serial call avoids Windows hardlink races from concurrent cold `uv run` calls.
    Best-effort: failure remains a normal unit fault. `pytest-cov` is included because
    coverage instrumentation adds it to nearly every unit environment key.
    """
    try:
        subprocess.run(  # nosec B603 - fixed argv, shell=False
            [*UV_RUN, "--with", "pytest", "--with", "pytest-cov",
             "python", "-c", "pass"],
            cwd=project_root, capture_output=True, text=True, shell=False, timeout=600)
    except (OSError, subprocess.SubprocessError):
        pass


def _exec(unit: Unit, project_root: Path, xdist_workers: int | None, tmp_dir: Path,
          timeout: int | None = None,
          cancel_event: threading.Event | None = None,
          cache_dir: Path | None = None, extra_args: tuple[str, ...] = (), *,
          admission=None,
          ) -> tuple[int, str, float, bool, bool, bool]:
    """Run one unit. Returns rc, output, seconds, pytest_ran, truncated, cancelled.

    A spawn failure or a hang becomes a FAULT rc, never an exception: one unlaunchable
    unit must not discard the other units' results.
    """
    env = os.environ.copy()
    for switch in [k for k in env if k.upper().startswith("SHIPWRIGHT_F0_")]:  # trg-0f36bed0:
        env.pop(switch)  # none reaches a unit; its own lease marker + marks env are set below
    env[F0_LEASE_HELD] = f"f0-unit:{xdist_workers or 1}"  # nested runners use this grant
    tmp_dir.mkdir(parents=True, exist_ok=True)
    for key in ("TMPDIR", "TEMP", "TMP"):  # units must not collide via shared temp state
        env[key] = str(tmp_dir)
    # Per-unit data file (the pool runs CONCURRENTLY). Popped first so an UNinstrumented
    # unit cannot inherit an ambient COVERAGE_FILE and scribble into someone else's tier.
    env.pop("COVERAGE_FILE", None)
    if unit.cov_file:
        env["COVERAGE_FILE"] = unit.cov_file
    _gating.apply_env(env, unit, project_root)
    if "--f0-inventory" in extra_args:
        env["PYTHONPATH"] = os.pathsep.join(filter(None, (str(_gating.PLUGIN_DIR), env.get("PYTHONPATH"))))
    report = tmp_dir / "r.xml"
    log_path = tmp_dir / "attempt.log"
    started = time.monotonic()
    try:
        slot = admission(unit, xdist_workers or 1, cancel_event) if admission else nullcontext()
        with slot as grant:
            result = _run_process(
                build_command(unit, xdist_workers, report, tmp_dir / "t",
                              cache_dir or tmp_dir / "c", extra_args),
                cwd=project_root / unit.cwd, env=env, log_path=log_path, timeout=timeout,
                cancel_event=cancel_event,
                **({"scope_slot": (grant.ticket, grant.track_scope)} if grant is not None else {}),
            )
    except LeaseCancelled:
        return _RC_CANCELLED, "FAULT: unit cancelled while waiting for capacity", 0.0, False, False, True
    except KeyboardInterrupt as exc:
        if cancel_event is not None:
            cancel_event.set()
        tail, truncated = _read_output_tail(log_path)
        return (_RC_CANCELLED, "\n".join(["FAULT: unit cancelled by operator", *getattr(exc, "__notes__", ()), tail]),
                time.monotonic() - started, report.exists(), truncated, True)
    except OSError as exc:  # uv not on PATH, ENOMEM/EAGAIN on spawn, ...
        out = "\n".join([f"FAULT: could not launch unit: {exc}", *getattr(exc, "__notes__", ())])
        return _RC_SPAWN_FAILED, out, 0.0, False, False, False
    out = result.tail
    if result.timed_out:
        out = f"FAULT: unit timed out after {timeout}s\n" + out
    elif result.cancelled:
        out = "FAULT: unit cancelled by parent\n" + out
    return (result.returncode, out, result.seconds, report.exists(),
            result.truncated, result.cancelled)


def _clear_failed_attempt_coverage(unit: Unit) -> None:
    """Discard coverage from an attempt whose verdict was not accepted.

    pytest-cov/xdist may suffix ``COVERAGE_FILE``. Combining a failed parallel
    attempt with its authoritative retry can cover lines the successful retry never
    executed and false-green the gate, so both the base and exact suffix family go.
    """
    if not unit.cov_file:
        return
    base = Path(unit.cov_file)
    candidates = [base, *base.parent.glob(f"{base.name}.*")]
    for path in candidates:
        try:
            path.unlink(missing_ok=True)
        except OSError as exc:
            raise SuiteConfigError(
                f"could not discard failed-attempt coverage {path}: {exc}") from exc


def resolve_suite_config(project_root: Path) -> SuiteConfig:
    units = discover_units(project_root)
    if not units:
        raise SuiteConfigError(
            f"no test units discovered under {project_root} - check --project-root.")
    return load_suite_config(project_root, [u.id for u in units])


def _retain_attempt_evidence(project_root: Path, *, run_id: str | None,
                             unit_id: str, phase: str, rc: int, seconds: float,
                             output: str, pytest_ran: bool,
                             truncated: bool) -> tuple[str | None, str | None]:
    """Persist a failed attempt without allowing diagnostics to hide its verdict."""
    try:
        path = write_attempt_evidence(
            project_root, run_id=run_id or "unknown-run", unit_id=unit_id,
            phase=phase, rc=rc, seconds=seconds, tail=output,
            truncated=truncated, pytest_ran=pytest_ran,
        )
    except Exception as exc:  # noqa: BLE001 - the red verdict must still be returned
        return None, f"{type(exc).__name__}: {exc}"
    return path.as_posix(), None


def run_suite(project_root: Path, config: SuiteConfig | None = None, *,
              budget_total: int | None = None, preflight: bool = True,
              heartbeat_seconds: float = 30.0, run_id: str | None = None,
              stream: TextIO | None = None, resume: bool = True,
              resume_fallback: str | None = None, selected: tuple | None = None,
              admission=None) -> SuiteResult:
    if config is None:  # raises when nothing is discovered: an empty suite is never GREEN
        config = resolve_suite_config(project_root)
    # every_unit: the skipped ones are still recorded, as skipped (never passed).
    every_unit, units, gates, selection = selected or _selection.select_units(
        project_root, config, run_id=run_id, say=print_console)
    if preflight:
        ensure_xdist_available(config, project_root)
        warm_up(project_root)
    units = instrument_for_coverage(units, project_root, prepare_coverage(project_root))
    scoped = admission is not None or (os.environ.get(F0_LEASE_HELD) and uses_block_pool())
    shards = config.shared_shards if scoped and config.xdist.get(SHARED_ROOT) else 1
    resumable_units = [unit for unit in units if shards == 1 or unit.id != SHARED_ROOT]
    resume_ctx = prepare_resume(project_root, resumable_units, run_id, enabled=resume, fallback=resume_fallback)
    budget = _Budget(normalize_cpu_weight(budget_total if budget_total is not None else config.max_workers))
    cancel_event = threading.Event()
    execute = sharded_execution(partial(_exec, admission=admission) if admission else _exec, shards)
    resume_ops = ResumeOps(execute, _clear_failed_attempt_coverage, classify)
    started = time.time()
    # Every unit's OWN JUnit report on ANY outcome, so stage_f0_evidence.py (AC3) stages
    # the SAME run F0 performed, not a second pass. None (no run_id) = no retention.
    retention = Retention(project_root, run_id) if run_id else None
    for unit in (u for u in every_unit if retention and u.id in selection.skipped):
        retention.record_skipped(unit, selection.skipped[unit.id])

    def _xdist_workers(unit_id: str) -> int | None:
        requested = config.xdist.get(unit_id)
        if requested and shards > 1 and unit_id == SHARED_ROOT:
            requested = min(requested, shards)
        return min(requested, budget.total) if requested else None

    # ignore_cleanup_errors: a leaked temp handle (Windows) must never turn a GREEN suite
    # into a traceback (a false STOP). Short path segments keep MAX_PATH headroom.
    with tempfile.TemporaryDirectory(prefix="swf0-", ignore_cleanup_errors=True) as tmp:
        tmp_root = Path(tmp)

        for unit in units:
            requested = _xdist_workers(unit.id) or 1
            _emit_unit_event(stream, run_id=run_id, event="queued", unit_id=unit.id,
                             weight=requested)

        def _one(indexed: tuple[int, Unit]) -> UnitResult:
            idx, unit = indexed
            workers = _xdist_workers(unit.id)
            resumable = unit.id in resume_ctx.plans  # starts narrow: holds one slot
            weight = budget.acquire(1 if resumable else workers or 1, cancel_event=cancel_event)
            started_utc = datetime.now(timezone.utc).isoformat()
            _emit_unit_event(stream, run_id=run_id, event="start", unit_id=unit.id,
                             weight=weight)
            try:  # a unit may never fan out wider than the budget it holds
                got = _try_resume(
                    resume_ctx, unit, project_root, tmp_root / "p" / f"u{idx}", resume_ops,
                    timeout=config.timeout_seconds, cancel_event=cancel_event)
                if got is None and resumable:  # untrusted: the full attempt needs full width
                    budget.release(weight)
                    weight = 0  # nothing held while waiting (finally releases only a held slot)
                    weight = budget.acquire(workers or 1, cancel_event=cancel_event)
                rc, out, secs, ran, truncated, cancelled = got or execute(
                    unit, project_root, weight if workers else None,
                    tmp_root / "p" / f"u{idx}", config.timeout_seconds, cancel_event)
            finally:
                if weight:
                    budget.release(weight)
            outcome = classify(rc, ran)
            if retention is not None:
                retention.record(unit, tmp_root / "p" / f"u{idx}" / "r.xml", outcome)
            result = UnitResult(
                unit.id, outcome, rc, secs, out, started_utc=started_utc,
                truncated=truncated, cancelled=cancelled,
                cache_dir=str(tmp_root / "p" / f"u{idx}" / "c"),
                resume=resume_ctx.label(unit.id))
            if outcome != PASS:
                result.evidence_path, result.evidence_error = _retain_attempt_evidence(
                    project_root, run_id=run_id, unit_id=unit.id, phase="initial",
                    rc=rc, seconds=secs, output=out, pytest_ran=ran,
                    truncated=truncated)
            _emit_unit_event(stream, run_id=run_id, event="complete", unit_id=unit.id,
                             weight=weight, outcome=outcome, seconds=secs)
            return result

        results = _run_parallel(
            units, _one, heartbeat_seconds=heartbeat_seconds,
            run_id=run_id, stream=stream, cancel_event=cancel_event,
        )

        # Retry after the suite pool drains: preserve infra shape; verify genuine test failures alone.
        _retry_red_units(results, {u.id: u for u in units}, RetryOps(
            exec_fn=execute, retain_fn=_retain_attempt_evidence,
            clear_cov_fn=_clear_failed_attempt_coverage, build_fn=build_command,
            repro_fn=reproduce_command, emit_fn=_emit_unit_event,
            heartbeat_fn=_heartbeat_while, classify_fn=classify, workers_fn=_xdist_workers,
            sharded_unit=SHARED_ROOT if shards > 1 else None),
            project_root=project_root, tmp_root=tmp_root, timeout=config.timeout_seconds,
            cancel_event=cancel_event, stream=stream,
            heartbeat_seconds=heartbeat_seconds, run_id=run_id, retention=retention)
        _persist_resume(resume_ctx, project_root, run_id, resumable_units, results, retention)

    if retention is not None:
        retention.extra.update(_resume_extra(resume_ctx, run_id), **_gating.manifest_extra(gates),
                               **_selection.manifest_extra(selection))
        retention.publish()
    failed = [r for r in results if r.outcome != PASS or r.evidence_error]
    return SuiteResult(results, 1 if failed else 0, time.time() - started,
                       tuple(config.xdist),
                       tuple(u.cov_file for u in units if u.cov_file), resume_ctx, tuple(gates),
                       selection)


def unrecorded_races(result: SuiteResult) -> list[UnitResult]:
    """Units red in parallel and GREEN on the authoritative ALONE re-run.

    The ONE owner of this rule (the producer holds no copy): `RETRY_SERIAL` is set
    only when the parallel outcome was a genuine pytest TEST failure - every other
    class (rc 2/3/4/5, timeout, spawn failure, rc 1 with no report) is INFRA.
    """
    return [r for r in result.results
            if r.race and r.retry_kind in (RETRY_SERIAL, RETRY_FAILED_ONLY)]


def _gate_green_suite(root: Path, result: SuiteResult,
                      source_before: str | None) -> GateResult:
    return gate_green_suite(root, result, source_before, fingerprint=source_fingerprint)


def _block_admission(root: Path, run_id: str | None, activity: AttemptActivity):
    group = uuid4().hex

    @contextmanager
    def acquire(unit, weight, cancel_event):
        slot = f0_block_slot(root, weight=weight, run_id=run_id, group=group,
                             cancelled=cancel_event.is_set if cancel_event else None)
        with activity.track(slot) as grant:
            _emit_unit_event(None, run_id=run_id, event="admitted", unit_id=unit.id,
                             weight=grant.weight, seconds=grant.waited_seconds, phase="pooled-attempt")
            yield grant

    return acquire


@contextmanager
def _run_host_leased_suite(root: Path, run_id: str | None, resume_fallback: str | None = None):
    """Serialize uv setup; Linux admits each attempt separately."""
    source_before, fingerprint_error = source_fingerprint(root)
    config = resolve_suite_config(root)
    # Select BEFORE the CPU lease: the grant is sized to the selected units (trg-399c2478).
    selected = _selection.select_units(root, config, run_id=run_id, say=print_console)
    with uv_warmup_lease(root, run_id=run_id) as warmup_grant:
        # Recorded on grant, BEFORE the warm-up runs: later shifts the queue window (doubt review).
        record_f0_queue_span(root, run_id, waited_seconds=warmup_grant.waited_seconds,
                             weight=1, capacity=1, stage="warmup")
        ensure_xdist_available(config, root)
        warm_up(root)
    width = selection_cpu_weight(config, [u.id for u in selected[1]])
    block_pool = uses_block_pool() and not os.environ.get(F0_LEASE_HELD)
    with (nullcontext() if block_pool else f0_cpu_lease(root, config, run_id=run_id, weight=width)) as grant:
        weight, capacity = ((width, hardware_cpu_budget()) if grant is None
                            else (grant.weight, grant.capacity))
        if grant is not None:
            record_f0_queue_span(root, run_id, waited_seconds=grant.waited_seconds,
                                 weight=weight, capacity=capacity, stage="cpu")
        activity = AttemptActivity() if block_pool else None
        active_start = datetime.now(timezone.utc)
        try:
            result = run_suite(root, config, budget_total=weight, preflight=False,
                               run_id=run_id, resume=resume_fallback is None,
                               resume_fallback=resume_fallback, selected=selected,
                               **({"admission": _block_admission(root, run_id, activity)} if activity else {}))
        except BaseException:
            record_canonical_f0_active_span_failed(root, run_id, active_start=active_start,
                                                   weight=weight, capacity=capacity, activity=activity)
            raise
        record_canonical_f0_active_span(root, run_id, active_start=active_start, result=result,
                                        weight=weight, capacity=capacity, activity=activity)
        yield result, source_before, fingerprint_error


def _finish_locked(root: Path, run_id: str | None, result: SuiteResult,
                   source_before: str | None, fingerprint_error: str | None) -> int:
    # Record BEFORE reporting and before ANY return: a red sibling must never skip it.
    races = unrecorded_races(result)
    report = emit_race_followups(root, races, result.xdist_ids, run_id=run_id,
                                 commit=resolve_commit(root),
                                 suite_command=suite_command(root, run_id))
    # Print the suite's own evidence FIRST: the gate below can take a minute, and a
    # finished suite's results must not be withheld for it - nor lost if it is
    # interrupted part-way through.
    for line in (render_run_report(result) + _render_resume(result)
                 + render_retry_block(result, races, report)):
        print_console(line)
    # The gate CI runs, run here: an under-tested diff STOPs the run instead of
    # reddening a PR after the iterate has already reported done. A red suite (or
    # higher-priority evidence-recording failure) must not fetch, prompt, or hang.
    if result.exit_code != 0:
        gate = run_gate(root, expected=result.cov_files, branch=None, diff_file=None,
                        suite_green=False)
    elif report.failed:
        gate = GateResult(GATE_PASSED, [
            "diff-coverage: skipped - race evidence could not be recorded."])
    else:
        if fingerprint_error:
            gate = GateResult(GATE_FAILED, [
                f"diff-coverage: FAILED - {fingerprint_error}."])
        else:
            gate = _gate_green_suite(root, result, source_before)
    hint = gate.exit_code == GATE_FAILED and not fingerprint_error  # not a coverage miss
    for line in [*gate.lines, *skip_hint(hint, result.selection)]:
        print_console(line)
    return final_exit_code(result.exit_code, report.failed, gate)


_RESUME_GATE_REFUSED = "the diff-coverage gate failed on a resumed run"


def _run_locked(root: Path, run_id: str | None) -> int:
    """Reset -> suite -> combine -> gate. A RESUMED run the diff-coverage gate refuses is
    re-run in full, once, and says why (restored coverage of an edited file is dropped)."""
    fallback = None
    while True:
        with _run_host_leased_suite(root, run_id, *((fallback,) if fallback else ())) as leased:
            result, source_before, fingerprint_error = leased
            rc = _finish_locked(root, run_id, result, source_before, fingerprint_error)
        if fallback is not None or not gate_refused_resume(result, rc):
            return rc
        fallback = _RESUME_GATE_REFUSED
        print_console(f"F0 resume fallback: {fallback}; re-running the whole suite.")


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the F0 test suite (parallel units).")
    ap.add_argument("--project-root", default=".", type=Path)
    ap.add_argument("--run-id", default=None,
                    help="stable diagnostic id; generated when omitted")
    ap.add_argument("--full", action="store_true", help="run every unit and every "
                    "diff-gated marker (same as SHIPWRIGHT_F0_FULL=1)")
    args = ap.parse_args()
    if args.full:
        os.environ[_selection.ENV_FULL] = "1"
    root = args.project_root.resolve()
    run_id = args.run_id or f"f0-{uuid4().hex}"
    if args.run_id is None:
        print(f"F0 invocation: run_id={run_id}")
    try:
        _host_health(print_console)  # warns loudly on a sick host, never fails
        with coverage_run_lock(root):
            return _run_locked(root, run_id)
    except KeyboardInterrupt as exc:
        lines = [str(exc) or "F0 suite cancelled.", *getattr(exc, "__notes__", ())]
        print(*(ascii(line)[1:-1] for line in lines), sep="\n", file=sys.stderr)
        return _RC_CANCELLED
    except (SuiteConfigError, HostLeaseError) as exc:
        print(f"ERROR: {exc}", *getattr(exc, "__notes__", ()), sep="\n", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
