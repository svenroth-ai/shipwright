# Iterate: known-broken CI tests fixed; the list, its job and its list gate retired

- **Run ID:** iterate-2026-11-30-known-broken-tests-fix
- **Intent:** CHANGE (test + CI repair) - autonomous
- **Complexity:** small (classifier: no scope keyword; diff flags `touches_ci_supplychain` (ci.yml) and `touches_io_boundary` (`*_config.json`) - both have a `small` floor)
- **Cards:** trg-c6eec31c (Part 1), trg-3a4aaf03 (Part 2), trg-105f596a (Part 3)
- **Pre-build AC record (Step 2a):** `restore` FR-01.17.AC08 ("every test the project has runs there, including the slow ones"). The ten listed tests were deselected from the slow lane, so AC08 was not true; recorded after the build (F11 warns on order, warning-only).

## Problem

`suite.ci_groups.known_broken` deselected ten failing tests from CI's slow lane, and a report-only
job ran them. The brief: fix all ten, then remove the empty list, the job and its shrink gate.

## Changes

1. **Part 1 (trg-c6eec31c).** Five `cross_plugin` tests in `shared/tests/test_setup_writes_canonical.py`
   imported adopt/compliance modules from a shared/tests session, which ADR-044 makes impossible.
   Moved: three to `plugins/shipwright-adopt/tests/test_adopt_writes_canonical.py`, two to
   `plugins/shipwright-compliance/tests/test_compliance_canonical_layout.py`. Fixed on the way:
   `write_spec` returns `[spec, summary]` (the outdated path assertion); `write_agent_docs` also
   returns the adoption ADR under `.shipwright/planning/adr/` (the second outdated assertion); the
   compliance fixture lacked the FR-table header the collector reads, so it found no FR at all
   (hidden while the test could not run); the compliance "generators" test now checks
   `COMPLIANCE_DIR` in all six generator modules instead of re-asserting one constant.
2. **Part 2 (trg-3a4aaf03).** `append_iterate_entry.py` installs the tree's one
   `shipwright_test_results.json` as the run's evidence and refuses one naming another run, so
   different runs can never append to one tree concurrently (parallel iterates finalize in their
   own worktrees). Redesigned the race to what CAN contend on one tree: concurrent re-runs of ONE
   run's append (F5c is re-runnable), mixed with phase-history writers. Each test seeds a matching
   results file and also pins that the evidence is created by exactly one racer with the exact bytes.
3. **Part 3 (trg-105f596a).** The vitest test ran `subprocess.run([...], shell=True)`; on Linux
   that runs bare `npm`. Now `shutil.which("npm"/"npx")` resolves once, no shell, utf-8 decoding.
4. **Retirement.** `known_broken` removed from the map and made a retired key: `parse` refuses it
   (even empty), `ci_groups_at` reads past it in a base revision, so this PR passes its own gate
   against a base that still carries it. Removed: the `known-broken-tests` job, the `known-broken`
   subcommand, the deselect path, the allowlist entry, the advisory check name in run_config.
   **Deviation from the brief, deliberate:** the shrink gate step ALSO refused a dropped/changed
   `slow_lane` root or a new `lane_exempt` root. Removing it whole would have dropped that lane
   ratchet, which the brief did not ask for. Only its known-broken half went; the step is renamed
   `CI test lanes only shrink (gate)` (`ci_test_groups.py check-lanes`).

## Spec Impact
- **Classification:** none
- **NONE justification:** the change restores FR-01.17.AC08 as written (every test runs on the host); no FR or AC text changes.

## Affected Boundaries

| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `shipwright_test_config.json` `suite.ci_groups` (hand-written) | `shared/scripts/lib/ci_groups.py:parse` / `ci_groups_at` | JSON |
| `shipwright_test_results.json` (test seeds it) | `shared/scripts/lib/iterate_test_results.py:read_current_evidence` | JSON |

## Confidence Calibration
- **Boundaries touched:** the ci_groups map (current and base revision); the results-file evidence read.
- **Empirical probes run:**
  - `ci_test_groups.py check-lanes --base-sha origin/main` against the REAL base map that still has `known_broken` -> exit 0 ("no lane dropped, changed or exempted"): the retired key is read past.
  - `ci_test_groups.py matrix` on the edited map -> plans; `check_ci_gate_coverage.py` -> green (allowlist entry removal leaves no stale entry).
  - All ten former known-broken tests run green locally in their own roots (shared/tests, integration-tests, adopt, compliance); the vitest test ran a real `npm install` + vitest via resolved executables.
  - `write_agent_docs` real return probed: 6 paths, 2 under `.shipwright/planning/adr/` - the moved assertion reflects that.
  - `verify_local.py` -> all 4 mirrored gates green.
- **Test Completeness Ledger:**

  | # | Testable behavior | Disposition | Evidence / reason_code |
  |---|---|---|---|
  | B1 | adopt writers land under `.shipwright/` only | tested | `plugins/shipwright-adopt/tests/test_adopt_writes_canonical.py` (3) - pass |
  | B2 | compliance reads canonical planning, generators target `.shipwright/compliance` | tested | `plugins/shipwright-compliance/tests/test_compliance_canonical_layout.py` (7) - pass |
  | B3 | run_config writers serialize on the lock (proven by the lock-holder test and the phase-bucket lost-update check; the evidence-once assertion proves create-no-replace, not the lock) | tested | `integration-tests/test_lock_serialization_subprocess.py::test_an_appender_waits_for_the_run_config_lock`, `shared/tests/test_run_config_concurrent_writers.py::test_many_iterate_writers_dont_corrupt_config` - pass |
  | B3b | concurrent appends leave valid config, one entry, evidence installed once with exact bytes | tested | `shared/tests/test_run_config_concurrent_writers.py` (2), `integration-tests/test_lock_serialization_subprocess.py` (2 race tests) - pass |
  | B4 | vitest path-helper test runs npm/npx without a shell | tested | `shared/tests/test_path_helpers_template_vitest.py::test_path_helpers_vitest_passes` - pass (Windows); Linux in CI's slow lane |
  | B5 | map refuses `known_broken`; base map with it is read past | tested | `test_ci_test_groups.py::test_the_map_is_parsed_strictly`, `test_ci_test_groups_gather.py::test_the_retired_known_broken_list_is_refused_now_but_read_past_in_a_base` - pass |
  | B6 | slow lane deselects nothing | tested | `test_ci_test_groups.py::test_sharded_normal_runs_cover_the_root_and_the_slow_lane_deselects_nothing`, `test_ci_test_groups_guards.py::test_a_gate_spanning_markers_runs_whole_in_the_one_lane_session` - pass |
  | B7 | lane ratchet kept (renamed) | tested | `test_ci_test_groups_gather.py::test_a_lane_may_not_be_dropped_or_exempted_past_the_base` (3) - pass |
  | B8 | no ci.yml test step is report-only | tested | `shared/tests/test_ci_test_group_jobs.py::test_no_test_in_ci_runs_report_only` - pass |

- **Confidence-pattern check:** depth - the base-map read-past was probed against the real origin/main map, not only a fixture; breadth - every reference to the retired key (code, ci.yml, docs, allowlist, run_config, six test files) was found by grep and removed or rewritten; the one remaining open point is the Linux leg of B4, which only CI can run.

## Review dispositions

- **Spec review (opus):** PASS; the deviation (lane half of the gate kept) was accepted.
- **External code review:** GLM approve; GPT revise. Both GPT findings were accepted and fixed: the first race test now checks the installed evidence bytes, and a new deterministic lock-holder test was added. GLM's note that `listed` is dead code was rejected, because it still feeds the lane_whole_files targets.
- **Code review (opus), 6 findings, all fixed:** the dead `root_of_node` was removed; the two `if whole:` blocks were folded into one; the lock test now asserts the "could not acquire" message and that no evidence was written while the lock was held; the holder is killed on a communicate timeout; a job-level `continue-on-error` is now checked too; a formatting slip was fixed.
- **Doubt review (opus):**
  - **Medium (vitest gates via an unpinned network npm install, no setup-node): rebutted, with one condition.** The operator's brief says "No Node setup step is needed; Node itself is present on the runner." The install uses caret ranges on purpose: the template must work with current vitest and typescript, and a pinned version would go stale without anyone noticing. A registry outage already fails CI the same way through `uv sync`. **Condition:** the claim is not called proven until this PR's integration (slow-lane) leg shows the test PASSED on ubuntu. F11 quotes that run.
  - **Low (race tests don't prove the lock): accepted.** Ledger row B3 is rephrased. The lock is proven by the holder test and the phase-bucket assertion.
  - **Low (stale docstring): fixed.**
