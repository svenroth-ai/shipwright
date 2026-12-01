# Fair F0 admission and shared test partitions

- Run: `iterate-2026-12-01-f0-pool-throughput`
- Status: implemented
- Intent: change
- Complexity: medium — cross-process scheduling, process lifetime, and run evidence composition
- Spec impact: MODIFY, folding additions into FR-01.11 without weakening AC08 or AC59

## Problem and decision

The local pre-finish gate still reserves processor capacity for a whole run. It can keep slots during its tail and while assembling evidence, and the strict order makes a small compatible request wait behind a large one. One session reported waiting four hours. Move the admission boundary to the test block; use one local pool across repositories in the same OS/user runtime and retain the independent warm-up and coverage locks. WSL2 with Linux-native storage is the recommended environment for heavy local runs on this machine, not a dependency for framework users or a new CI job.

## Acceptance criteria (draft before freeze)

- Given heavy local tests from different repositories running under the same account and operating system, when they ask to run, then they share one processor budget and a test's time limit does not include time spent waiting for a share.
- Given a short local test run arrives while longer runs are active, when there is room for its next test block, then it can start without waiting for a whole run to finish; an older block that needs more room cannot be overtaken indefinitely.
- Given a local test block finishes or is cancelled, when its test processes stop, then its processor share is returned before the rest of the run or its reports finish, and abandoned work cannot permanently tie up capacity.
- Given the local gate selects the shared test group and the shared build service runs that group in parts, when the local gate runs it, then it uses the configuration and file assignment rule of the shared build service, runs each selected file exactly once in a normal successful attempt, and reports success for the group only after every part has succeeded.

## Constraints

Preserve diff selection, markers, test-root isolation, report/coverage equivalence, retry classification, and downstream evidence identity. Do not copy live Windows working trees, change CI, start a second host pool on Windows during the pilot, change test timeouts, infer completed paths from truncated reports, or tune using an invalid baseline. Consumers outside the monorepo retain their native environment. Keep full evidence for real serial/parallel verdicts.

## Affected Boundaries

| Producer | Consumer | Format | Probe |
|---|---|---|---|
| Host admission | Sibling runners | Private queue state and OS owner locks | Cross-repository weighted capacity, backfill and aging, release and cancellation |
| Runner attempt | Host admission | Test process lifetime | Normal return, interruption, dead owner and no orphaned active work |
| Partition planner | Canonical F0 | One deterministic partition of the selected test files | Compare independent runs using the same collection and CI configuration |
| F0 shard attempts | Stage evidence and coverage gate | Per-attempt JUnit and coverage, one logical root result | Missing/failed part rejected; verdicts and coverage agree with unsplit run |

## Verdict and timing boundaries

- A successful split certifies only its own complete set of current reports and coverage. One infrastructure retry repeats the same split. A genuine test failure in either split attempt requires one fresh whole-root serial pytest process: sequential parts reset session fixtures and cannot establish the same verdict. If that serial attempt succeeds, only its own report and coverage certify the root; the failed part is not reclassified as green.
- Linux scope selection uses the OS's systemd and cgroup state, not a shell's inherited runtime or bus variables. A missing user manager on a scope-capable host must not switch that caller to an independent legacy CPU pool.
- Replay preserves its process timeout after admission and compares its hard budget against the union of running-command intervals on scoped Linux. It reports end-to-end elapsed separately. Each F0 suite execution, including a fresh execution after diff-coverage refuses resume, records one timing span with admitted and queue-only wall clock as extra measurements. It does not emit one retry-counting span per block.

## Verification

Use one native Linux worktree and the canonical runner for the baseline and comparison. Match revision/inputs and the configured processor budget. Record queue-to-first-test, eligible-slot-to-grant and block-end-to-release latency, plus active duration, whole-fleet makespan and reports. Use a deterministic contention probe followed by two broad and one short real runs (separate worktrees and run IDs); keep the test suite itself unchanged. Surface: CLI. Final evidence: run-owned F0 and F0.5 outputs, staged in F5c. Windows-only coverage remains separate.

## Architecture Internal Review

- **Ran:** yes; independently reviewed the brief and spec, severity high.
- **Finding accepted:** an owner lock alone does not show that its child process tree is gone. Require native process probes during launch and active execution before accepting this design; existing in-process cancellation alone does not prove sudden owner death is safe.
- **Finding accepted:** measure first-test latency and time from block end to reusable capacity separately. Show a waiting large block gets a turn even with more short arrivals; compare fleet makespan at the same budget.
- **Finding accepted:** prove cross-repository admission with auxiliary callers and document that cached old runners and the new pool must not run side by side during migration.
- **Finding accepted in part:** measure the scheduling change before sharding, prove report and coverage parity, and reject duplicate or stale parts. Reusing the CI partition is still explicitly in scope, not conditional on the benchmark.

## Internal Plan Review (opus-plan-reviewer)

- **Ran:** yes; **Severity:** high.
- **Summary:** the approach is sound once attempt lifetime and evidence selection are explicit.
- **Findings:** accepted five. The mini-plan now defines admission-to-cleanup ownership, forced-controller-death probes, current-attempt-only evidence, precedence for aged requests, pooled collection, and the scheduling-only comparison checkpoint.
- **Known limitations:** the controller-death probe does not prove behavior if the attempt supervisor itself is forcibly terminated; verify that case separately before shipping.
- **Status:** five integrated into the plan; implementation and verification pending.

## External Architecture Review

- **Verdicts:** GLM `revise`; Opus `revise`. Both recommended keeping the existing repository-local pool and measuring early release plus bounded backfill before widening scope.
- **Accepted:** reuse the existing lease registry and queue locks, build and measure admission with the test root unsplit first, and keep sharding as a second verified stage. The quiet 217 s baseline does not establish the source of the prior four-hour queue delay or the size of a cross-repository benefit.
- **Kept as approved:** test-block release rather than only releasing at run end; broad runs must return idle capacity throughout the run. Reuse the CI partition rather than introducing a second mapping, with current-attempt artifact parity required before enablement. A single budget across upgraded local callers is part of the agreed host policy, not a claim about the cause of the historical incident. No new daemon or Windows–WSL lock sharing.
- **Safety condition:** do not advance to sharding or enable a new native launch path before real process probes show that abrupt termination cannot regrant resources while earlier work survives.

## Confidence Calibration

- **Boundaries touched:** private lease namespace and liveness; test execution and cleanup; root-to-shard assignment; JUnit and coverage retention.
- **Empirical probes run:** first WSL invocation invalidated: inherited Git config rewrote fixture remotes. The clean rerun at `ac601975` on WSL2/ext4 with Linux Python 3.11.18 and an isolated same-revision upstream completed in 217.31 s; all 18 test groups passed without retries. Individual initial durations include integration 168.6 s, shared tests 118.4 s and changelog 77.4 s. No changed lines were present, so this does not measure changed-line coverage on a real diff.
- **Contention baseline:** after moving disk-backed pytest temp directories outside the fixture checkout, both broad runs and the 11-root short run passed on the original scheduler. Short invocation to first test-block dispatch: 348.54 s. Broad exits: 350.39 s and 357.95 s; fleet exit: 550.74 s. The earlier 69-minute wait was a red fixture-based diagnostic only; its temp directories were inside the checkout, invalidating repository-wide test scans.
- **Concurrent WSL comparison:** at the same configured host limit, two full runs plus the same diff-selected run all returned zero in each measured arm. The first admission proxy for the shorter run was 348.54 s (old), 21.61 s (block pool, unsplit), and 17.24 s (block pool with three xdist-enabled parts); all-runs wall time was 550.74 s, 481.98 s, and 604.09 s respectively. First admission is not an instrumented first pytest testcase. The xdist-within-parts arm is diagnostic only. The CI-style arm (one serial pytest per part) also finished green on all three runs: 16.33 s to the shorter run's first admission and 497.34 s for the fleet. This is 53.40 s faster than the old pool for the fleet but 15.36 s slower than the unsplit block pool. The shorter run finished in 489.56 s in this arm versus 388.40 s with the unsplit block pool and 547.80 s with the old pool. This is one trial per arm, not a throughput guarantee.
- **Isolated scheduler probe:** at the same four-slot budget with two broad and one short synthetic invocation, short invocation to first process fell from 4.406 s to 0.907 s; fleet duration from 6.315 s to 4.618 s. The new pool returned broad slots 35–46 ms after their blocks ended. This isolates admission/cleanup, not real suite speed.
- **Isolated coverage probe:** three real pytest parts in private WSL scopes produced the same covered lines as a whole-root xdist run for a synthetic non-empty Git diff (`shared/demo.py`, lines 1–3, including both changed lines).
- **Final local WSL check:** Python 3.11.18 in the isolated Linux-native checkout `f0-verify-1796141390`, with a private CPU pool: 18 of 18 test groups green in 5.6 min; 87% changed-line coverage against the unchanged 80% threshold; AC coverage ratchet clean, no newly unbound criteria; F0.5 CLI probe exited 0. The retained reports and surface record are in that WSL checkout and its Git main worktree; staging for delivery is still pending.
- **Post-review verification:** WSL2, Python 3.11.18: all 18 groups green in 6.5 minutes, 28,833 tests passed, 109 skipped, 88% changed-line coverage against the unchanged 80% threshold. Acceptance coverage ratchet clean; CLI surface check passed. The test completeness ledger records eight tested behaviors.

## External Code Review Findings

The review started in Codextender Auto mode after updating the scoped destination policy. Opus via Claude CLI returned `revise`; the GLM route via OpenRouter returned an empty reply, not an approval.

| Finding | Resolution |
|---|---|
| macOS `kqueue` does not implement the context-manager protocol | Confirmed against CPython 3.11. Close it explicitly through `contextlib.closing`; a mock without context-manager methods reproduced the old error. Native macOS was not available. |
| Sparse selection cannot fill the configured CI parts | No empty part ever launches: the CI partitioner refuses it. A valid nonempty sparse selection now executes once serially and reports it was not split. An empty inventory still fails. |
| An abandoned scope that cannot be proved drained can block fitting requests | Keep only its own weight reserved. Retry kernel proof and diagnose the held share. After the grace period, only requests that cannot fit within remaining capacity fail; they cannot block fitting requests. |
| Cleanup can replace the original exception | Keep the lease reserved when drain proof fails; attach the cleanup failure to the original exception rather than replacing it. A standalone cleanup failure still fails the attempt. |
| Migration test sees unrelated legacy leases | Isolate the fixed temporary root as well as the configured runtime root. |
| Parent directory trust and auxiliary runner signature | Not defects: the existing directory helper validates all components from the trusted anchor, and the existing evidence runner accepts a `runner` argument and consumes only its return code and the JUnit file. |
| Scoped wrappers are not all directly asserted by the source-order check | The source check alone cannot establish per-command behavior; existing admission-order tests and the native cross-root cancellation probe are the behavioral evidence. |

- **Confidence-pattern check:** require direct multi-process coverage, not only mocked queue decisions; compare identical selected tests and require a failure for missing evidence.
