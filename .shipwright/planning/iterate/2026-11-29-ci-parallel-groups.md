# Iterate Spec: ci-parallel-groups

- **Run ID:** iterate-2026-11-29-ci-parallel-groups
- **Type:** change
- **Complexity:** medium (CI trust boundary + required-check topology + ~12 files across workflow, tools, tests, docs; operator mandated the full review cascade)
- **Status:** implemented

## Goal
Every pull request runs ALL tests on the code host, spread over grouped parallel jobs, finishing in about 10 minutes
of wall time instead of about 20. The grouping is defined once, in `shipwright_test_config.json`, as a clean
root-to-group map the next iterate can reuse for "F0 runs only what the change touches".

## Measured baseline (origin/main 8684c4341, ci.yml, push runs)
| Run | Wall | `Tests (shared)` | `Tests (plugins + integration + replay)` |
|---|---|---|---|
| 46264842245 (bebe10d3) | 21.6 min | 11.8 min | 20.4 min |
| 46232332630 (70f1c328) | 19.8 min | 15.2 min | 18.7 min |
| 46214824399 (0f533d30) | 21.8 min | ~17.7 min | ~17 min |

Per root (serial pytest seconds, three runs): shared/tests 603 / 794 / 961; changelog 509 / 470 / 516;
integration 211 / 191 / 212; events replay gate 203 / 187 / ~210; shared/scripts/tools/tests 43 / 51 / 62;
test 54 / 48 / 54; compliance 43 / 37 / 42; run 29 / 26 / 29; security 22 / 21 / 24; adopt 20 / 18 / 22;
deploy 21 / 20 / 21; design 14 / 13 / 14; shared/scripts/tests 6 / 8 / 11; build 10 / 9 / 10; iterate 10 / 8 / 10;
plan 7 / 6 / 7; grade 5 / 5 / 5; project 2 / 2 / 3; preview 0. Gather job `Python (lint + test)` ~65 s.

## Constraints found in the repo (not negotiable in this run)
- **CI stays SERIAL inside a pytest process** (`test_f0_ci_parity.py::test_ci_stays_SERIAL`, F0.md): CI is the
  independent cross-check for F0's xdist runs, so no `-n`/pytest-xdist in CI. Speed comes from more jobs, and the two
  long roots (shared/tests, changelog) are split into FILE shards, each shard one serial pytest process over one root.
- **One test root per pytest process** (repo-root conftest guard) - every shard and every root keeps its own process.
- **The only ruleset-required check from ci.yml is `Python (lint + test)`** (ruleset 17548444, read 2026-11-29);
  `Tests (shared)` and `Tests (plugins + integration + replay)` are listed `required_checks_advisory`. Both names are
  kept anyway, as aggregator jobs, so nothing that waits on them by name breaks.

## Acceptance Criteria
- [x] AC1: `shipwright_test_config.json` `suite.ci_groups` maps every discovered test root to exactly one group; the
  CI matrix is printed from it by `shared/scripts/tools/ci_test_groups.py matrix` (stdlib only), never hand-written in YAML.
- [x] AC2: A guard test fails when a discovered test root is in no group, in two groups, or when the map names a root
  that does not exist; `ci_test_groups.py matrix` refuses the same states, so CI fails at planning time too.
- [x] AC3: ci.yml runs one matrix job (`Test group (...)`, 6 to 8 legs; 8 at merge) from that map; the shared `slow`/`cross_plugin`
  tests and integration `slow` tests run in a gating slow lane (in the `integration` leg; the events replay gate runs
  only in the `replay-and-scanners` leg); tests known to be broken are listed by node id with a reason naming a triage
  card, deselected from the slow lane only, and run in a separate non-required, report-only job; the list may only
  shrink against the base revision.
- [x] AC4: `Tests (shared)` and `Tests (plugins + integration + replay)` exist as aggregator jobs that `need` the plan
  and matrix jobs, run `always()`, and fail unless every needed result is exactly `success` (skipped/cancelled/failure
  fail; an empty set fails). `Python (lint + test)` keeps every step it had and stays fail-closed on its needs.
- [x] AC5: Sharded roots still yield ONE JUnit report per planned root (merged in the gather job before
  `Verify test-root JUnit coverage (gate)`, failing when a shard's report is missing) and coverage data per shard,
  and `Coverage data set (gate)` derives its expected file set from the same group map.
- [x] AC6: The CI-gate guard counts a test dir as covered only when ci.yml invokes the group runner AND the map covers it.
- [x] AC7: `concurrency` keeps `cancel-in-progress: ${{ github.ref != 'refs/heads/main' }}` and the per-commit group on main.
- [x] AC8: The PR's own CI run is measured; old vs new wall time is in the PR body and in the config comment (21.6 / 19.8 / 21.8 min before, 7.5 min on run 46330671314).
- [x] AC9: `docs/hooks-and-pipeline.md` (CI section) and `CLAUDE.md` (Testing) describe the groups and how to add a root.

**Pre-build AC record (Step 2a):** one `add` on FR-01.17 (frozen in
`.shipwright/planning/iterate/iterate-2026-11-29-ci-parallel-groups/ac-record.jsonl`):
"Given a change proposed for merge, when the code host re-checks it, then every test the project has runs there,
including the slow ones a quick local run may leave out, spread over several jobs that run side by side; a test folder
that belongs to no job, or to two, fails the check instead of being silently left out or run twice."

## Spec Impact
- **Classification:** modify
- **ADD:** none
- **MODIFY:** FR-01.17 - new AC08 (every test runs on the host, grouped and parallel; an unassigned or double-assigned
  test folder fails the check)
- **REMOVE:** none

## Out of Scope
- F0 running only the groups a diff touches (the next iterate; this one only makes the map readable for it).
- Fixing the known-broken tests (reported + filed instead): the 5 `cross_plugin` tests in
  `shared/tests/test_setup_writes_canonical.py` cannot import their plugin from a shared/tests session by design
  (ADR-044) and one of them also asserts a stale path; the 4 concurrent-writer tests
  (`shared/tests/test_run_config_concurrent_writers.py`, `integration-tests/test_lock_serialization_subprocess.py`)
  run several run ids against one `shipwright_test_results.json`, which the F5c evidence contract now refuses.
- The Windows workflow (it runs its own shared selection with xdist and needs no change), grade's `empirical` tests
  (own workflow), repo settings, rulesets and required checks.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `shipwright_test_config.json` `suite.ci_groups` (hand-written) | `ci_test_groups.py` (matrix/run/merge-junit/coverage set), `suite_units.load_suite_config` (key allow-list), `check_ci_gate_coverage.py`, guard test | JSON |
| `ci_test_groups.py matrix` | ci.yml `strategy.matrix: fromJSON(...)` via `$GITHUB_OUTPUT` | JSON |
| `ci_test_groups.py run` (shard JUnit `*.shard-K-of-N.xml`, `.cov-data/.coverage.<label>[.shard-K-of-N]`) | `ci_test_groups.py merge-junit`, `ci_junit_plan.py verify`, `ci_manifest_drift_check.py`, `check_ci_coverage_data_set.py`, `combine_coverage.py` | JUnit XML, coverage data |

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** high
- **Summary:** Sound design (serial shards, one root per process, fail-closed aggregators, map-derived gates) with two silent fail-open paths and an unratcheted deselect list to close before the build.
- **Findings:**
  - completeness/high - a file that fails to collect would vanish from every shard - fixed: any non-zero collect exit fails the shard; test plants a syntax-error file.
  - architecture/high - a coverage label that misses combine_coverage's plugin resolution silently skips diff coverage - fixed: one label grammar (`<plugin>[.shard-K-of-N]`, non-plugin `shared-tests` style), and `check_ci_coverage_data_set` asserts every plugin label resolves through `combine_coverage.resolve_plugin_label`.
  - security/high - `known_broken` could deselect any gating test - fixed: known_broken is applied ONLY to the new slow lane (tests no CI run gated before), never to a root's gating run; the guard test fails on an id whose file or test function does not exist; every entry must cite a triage card. Disclosed: no base-revision shrink-only ratchet (see Known limitations).
  - completeness/medium - slow-lane JUnit vs the traceability manifest - fixed: lane reports go to `.ci-junit/lanes/`, never into plan.json, never staged; pinned in a test.
  - architecture/medium - nothing proves the non-root work ran - fixed: every leg writes a sentinel; the gather job's merge step fails when any matrix leg's sentinel is missing.
  - architecture/medium - per-leg collection determinism - fixed: each shard records a digest of the full collection; merge refuses differing digests and any gap/overlap.
  - performance/medium - count is a weak duration proxy - disclosed: measured partitions are 5291/5291/5290 tests (shared) and 469/469 (changelog); per-shard durations from the PR run are reported, shard count is a config knob.
  - completeness/medium - per-root flag parity; replay gate used to run where scanners exist - fixed: table-driven argv parity test; the replay gate moves into the scanner group together with security.
  - architecture/low - fail-fast - fixed: `fail-fast: false`, pinned.
  - architecture/low - unrendered matrix check names - fixed: advisory list carries the derived literal names; a test asserts required-checks drift is in sync; aggregators keep job ids `tests-shared`/`tests-main`.
  - completeness/low - merge semantics - fixed: shard reports live in `.ci-junit/shards/`, merge writes exactly the planned path, zero-testcase shard fails.
  - security/low - tasks as free text - already closed: tasks are a closed enum mapped to fixed argv.
- **Known limitations:** known_broken has no base-revision shrink-only ratchet (it only affects the slow lane, which gated nothing before this run); balance is by test count, not measured time.
- **Status:** 10 fixed, 2 disclosed, 0 declined

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Worth building: option A is the least that reaches ~10 min while keeping CI serial and one root per process; close the serial-guard gap and prove shards cover their root.
- **Findings:**
  - necessity/low - build it, A is the right shape - accepted.
  - smallest-option/low - measure changelog unsharded first - declined: 470-516 s serial plus ~60 s setup is a ~9.5 min leg, the whole budget; two shards keep it at ~5 min.
  - security/medium - xdist could slip in via the runner or the map - fixed: the runner refuses worker flags in every argv it builds, the map rejects any key beyond roots/shards/scanners/tasks, and the parity test checks the built argv.
  - security/low - labels into job names/shell - fixed: ids must match `[a-z0-9][a-z0-9-]*`; matrix values reach steps through `env:` only.
  - completeness/medium - shards must provably cover the root - fixed (digest + exact-cover check, empty shard fails).
  - completeness/medium - concurrency cap and per-leg setup - fixed: scanners only in one leg; 8 legs is a config knob; disclosed: measured on a single PR run.
  - complexity-cost/low - known_broken graveyard - fixed: existence check + required triage card.
  - complexity-cost/low - durations advisory only - accepted (comment only).
  - completeness/low - what the gather job needs - fixed: `Python (lint + test)` needs the plan job and the matrix job directly and fails closed on both.
- **Known limitations:** wall time measured with one PR in flight.
- **Status:** 6 fixed, 1 disclosed, 1 declined

## External Plan Review
- **Verdicts:** openai=revise, glm=approve
- **Findings:**
  - high - gating and slow lanes must partition each root's tests - fixed: the guard evaluates each lane marker against the root's gating marker over every slow/cross_plugin combination (exact complement); the slow lane refuses to run when a known_broken id is not in its own collection.
  - high - slow-lane evidence unverified - fixed: each leg sentinel lists its lane reports and the gather step fails when one is missing; disclosed: the lane is not coverage-measured.
  - medium - known_broken could grow to dodge the now-gating slow lane - fixed: `Known-broken list only shrinks (gate)` on pull requests compares against the base revision (a base without the map is the bootstrap).
  - medium (preview) - preview collects 12 tests and has no scripts/, so no coverage file, as before - confirmed, pinned by the coverage-set test.
  - glm medium - collection drift message - fixed: distinct "partitioned DIFFERENT collections" error.
  - glm medium - superseded PR runs leave aggregators red - accepted: same fail-closed semantics as `Python (lint + test)`; only PR runs cancel.
  - glm medium - artifact names - fixed: `ci-tests-<group>-<shard>`, pinned in a test; the known-broken job uploads nothing.
  - glm low - replay gate home - fixed: AC3 wording; it runs only in `replay-and-scanners`.
  - glm low - queue time - disclosed in the PR body measurement.

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-11-29-ci-parallel-groups/architecture_brief.md`
- **Verdicts:** glm=approve · openai=revise
- **Smallest thing that would do (per reviewers):** option A as proposed; glm would make the map override-only, openai would run the known-broken tests inside the existing lanes with only their failures exempted.
- **Findings:**
  - glm medium - override map so new roots need no config edit - rejected: the operator asked for the opposite on purpose (a new root that is in no group must fail, so it is placed and balanced deliberately); the guard + matrix refusal make it loud and cheap.
  - glm low - duration comment rots - accepted: the comment is advisory, never checked (stated in docs).
  - glm low - known-broken job is permanent furniture - accepted: the docs say the job and the list go away with the last fix of trg-c6eec31c / trg-3a4aaf03.
  - openai medium - fold known-broken into the lanes - rejected: a per-test "failure does not count" inside a gating pytest process needs a result-rewriting layer; a separate report-only step with an allow-listed continue-on-error is visible to the CI-gate guard and cannot touch the gating lanes.
  - openai (forecloses) - reusing CI groups as F0 units couples them - disclosed: the operator decided the next iterate reads this map; F0 can still pick its own granularity per root.
- **Reconciliation:** the mini-plan had rejected in-job xdist (B); both reviewers agree on A. No reject, so the run continues.

## External Code Review
- **Verdicts:** openai=revise, glm=revise
- **Findings:**
  - high (both) - slow-lane `--collect-only -qq` would print counts, not node ids - disproved empirically (the
    root addopts `-v` nets `-qq` to node ids: real run listed both integration known-broken ids), but the format
    depended on addopts, so fixed anyway: collection now passes `-o addopts=` with explicit `-q` (node ids) /
    `-qq` (counts) and the root's effective marker; pinned by a real-pytest test on integration-tests.
  - high (openai) - a dropped slow_lane entry would lose tests silently - fixed: lane need is derived from each
    root's normal selection (explicit -m or its own addopts); a root that deselects anything needs a slow_lane
    entry or a `lane_exempt` reason, else planning fails (grade's `empirical` -> grade-empirical.yml); tested.
  - medium (openai) - CI-gate guard accepted the runner name anywhere - fixed: only an executable, uncommented
    line in ci.yml counts; 4-case test.
  - medium (glm) - combine with new labels unproven - fixed: test pins plugin shard labels remap and non-plugin
    labels stay repo-relative; combine globs every `.coverage.*`.
  - medium/low (both) - AC8 numbers - after the PR run (disclosed).
  - low (glm) - guard import path - disproved: the guard ran and covered 18 dirs.
  - spec-reviewer lows also fixed: real syntax-error collection test, exactly 8 legs, the "Install " skip
    narrowed to ci.yml, AC6 guard test. Two unrelated triage.jsonl entries (trg-5a5b204a, trg-7b450321) were
    written by Shipwright's own triage tooling in this tree and are left as they are.

## Internal Code Review Cascade
- **spec-reviewer (opus):** pass - AC1-AC7, AC9 met; AC8 after the PR run; lows fixed (real syntax-error test,
  exactly 8 legs, narrowed install skip, AC6 guard test).
- **code-reviewer (opus):** round 1 reject (three files over 300 lines unbaselined) -> split tests into
  `test_ci_test_groups_guards.py` / `test_ci_test_group_jobs.py`, runner detection moved to the lib; deselect
  prefix sweep refused; lane ratchet added. Round 2 pass; its medium (check_ci_gate_coverage.py 309 -> 310,
  inherited unlisted crossing) recorded as a grandfathered baseline entry at its current size; lows fixed
  (lane-expression ratchet, dead import, `[param]` test).
- **doubt-reviewer (opus):** 2 refuted, both fixed - D1: the plan now checks each slow lane is the exact
  complement of its root's normal run (truth table) and each `lane_exempt` names exactly the deselected `-m`
  (new `lib/ci_markers.py`); D2: the addopts marker is read as pytest reads it (list form, last `-m` wins) and a
  shape the planner cannot read (pytest.ini, setup.cfg/tox.ini sections, `-k`/`--ignore`/`--deselect`) fails the
  plan. Survived lows: an empty lane is legitimate only now that the lane is a verified complement (D3);
  workflow_dispatch has no base and is the bootstrap, a force-pushed main fails closed (D4, not a merge path).
- **F0 fixes after the cascade (no logic change):** the AC tag is now a string literal on every new test (the
  manifest refuses a `covers(AC)` name); the ci.yml comment and CLAUDE.md no longer name the root test config
  file (carrier ratchet); `test_shipwright_monorepo_profile` now asserts the group runner in ci.yml and
  `shared/tests` in the map instead of the old literal loop.
- **CI PR Review (Tier-3) on #1144:** BLOCK on (1) maintainer sign-off for the workflow (expected, operator) and (2)
  `eval()` in `ci_markers.complements` and one test. Fixed at the root: `ci_markers.parse` is a recursive-descent
  parser of pytest's `-m` grammar returning a predicate, no `eval` remains; it also turns valid tokens in an invalid
  order (`"slow cross_plugin"`, flagged by the local preflight) into a `MarkerError` instead of a `SyntaxError`
  (`test_ci_markers.py::test_valid_tokens_in_an_invalid_order_are_a_marker_error_not_a_crash`,
  `::test_the_parser_keeps_pytests_precedence`).
- **The PR's first CI run (#1144) found two things no local run could:** (1) both changelog shards failed in their
  release scenarios. The golden `warm_uv` fixture warmed uv's cache from the PARENT environment, while the
  scenarios run offline in a filtered one (no `VIRTUAL_ENV`), so uv picked another interpreter and found no wheel.
  The serial run hid it because an earlier online test filled the cache. Reproduced locally with an empty
  `UV_CACHE_DIR`; fixed at the root: the warm-up now runs in `release_scratch.build_env` with the release audit's
  real command shape. (2) The new slow lane surfaced a tenth host-broken test (`test_path_helpers_vitest_passes`:
  npm install fails, the test jobs set up no Node) - listed in `known_broken` with `trg-105f596a`.
- **The second and third CI runs revised (1) and found a third thing.** (1, revised) The warm-up fix alone still failed
  in CI: the evidence step also runs in the shipwright-compliance project env (`finalize_iterate._update_compliance`),
  which a fresh checkout does not have offline. A third warm-up probe fixed it locally (cold cache: 2 passed; control
  with the old conftest: the same `('evidence', 1)` failure). But F0 then failed `test_trace_freeze.py`: the golden
  `conftest.py` is a FROZEN file, and changing it needs an approved delta that names an operator decision. An agent
  does not write that approver line. One leg is no way out either: the golden tests sort first, so a cold single
  leg failed the same way (local cold run); on main the OTHER roots of the one serial job had filled the cache. So
  the conftest stays as on main and the warm-up moved out of the frozen tree: `shared/testkit/warm_release_scenarios.py`
  runs the three probes in `release_scratch.build_env`, and the new group pre-task `warm-release-scenarios`
  (`ci_groups.PRE_TASKS`, run BEFORE the roots, its failure fails the leg; the only task a sharded group may carry)
  runs it in both changelog legs (`test_warm_release_scenarios.py`, `test_ci_test_groups_guards.py::
  test_a_pre_task_runs_before_the_roots_and_its_failure_fails_the_leg`, `::test_a_sharded_group_may_carry_only_a_pre_task`).
  The fixture fix itself is `trg-15f0cc94` (operator-approved delta; then the pre-task can go). (3) The `integration` leg failed with every test
  green: the D2V gate (`shared/tests/conftest.py` `pytest_sessionfinish`) fails a session that ran its slow METHOD 1
  without METHODs 2-4, which are fast tests in another file. A `-m slow` lane always splits them. New
  `suite.ci_groups.lane_whole_files` lets a slow lane run named files WHOLE in its one session (parsed strictly:
  slow-lane root, files under it); the shared lane runs both D2V files that way (local real run: 28 passed, rc 0;
  `test_ci_test_groups_guards.py::test_lane_whole_files_is_parsed_strictly`,
  `::test_a_gate_spanning_markers_runs_whole_in_the_one_lane_session`).

## Confidence Calibration
- **Boundaries touched:** the four rows above.
- **Empirical probes run:** local smoke on Windows: plan of all 18 roots, `changelog` leg as two real shards
  (rc 0 / 994 s and rc 0 / 602 s), gather merged them into one 938-case report for the planned root; `-qq` output
  measured under addopts `-v` (prints node ids, not counts), which is why collection now runs with `-o addopts=`.
- **Test Completeness Ledger:**
  | # | Behavior | Status | Evidence |
  |---|---|---|---|
  | B1 (AC1/AC2) | every discovered root in exactly one group; no/two/unknown roots reported | tested | `test_ci_test_groups.py::test_every_discovered_test_root_is_in_exactly_one_group`, `::test_check_roots_reports_both_directions`, `::test_the_matrix_command_refuses_an_unmapped_root` - pass |
  | B2 (AC1) | map parsed strictly (no pytest args, sharded = one root, no empty group, trg- reason, lane/task coupling) | tested | `::test_the_map_is_parsed_strictly` (6 cases) - pass |
  | B3 (AC3) | matrix fans out shards, one scanner leg, replay gate has one home | tested | `::test_the_matrix_fans_out_shards_and_marks_the_scanner_leg`, `test_ci_parallel_jobs.py::test_scanners_install_once...` - pass |
  | B4 (AC3) | runner argv equals the old per-root loops (cwd, -m, --cov, extra deps) | tested | `::test_the_runner_builds_the_old_loops_argv` (4 roots), `test_f0_ci_parity.py::test_ci_keeps_the_shared_marker_expression` - pass |
  | B5 (AC3) | CI stays serial whatever reaches the argv | tested | `::test_ci_stays_serial_whatever_reaches_the_argv` (5 flags), `test_f0_ci_parity.py::test_ci_stays_SERIAL` - pass |
  | B6 (AC3) | slow lane is the exact complement of each root's normal run | tested | `::test_each_slow_lane_is_the_exact_complement_of_its_roots_normal_run` - pass |
  | B7 (AC3) | known_broken deselected only in the slow lane, refused when not collected there, real tests with a card | tested | `::test_known_broken_deselects_only_in_the_slow_lane_never_in_a_normal_run`, `::test_the_slow_lane_refuses_a_known_broken_id_it_did_not_collect`, `::test_known_broken_names_real_tests_in_a_slow_lane_with_a_triage_card` - pass |
  | B8 (AC3) | known_broken list may only shrink; new ref is the bootstrap | tested | `::test_the_known_broken_list_may_only_shrink` (real git repo) - pass |
  | B9 (AC3) | report-only job can neither block nor feed evidence | tested | `test_ci_parallel_jobs.py::test_the_known_broken_job_can_neither_block_nor_feed_evidence`, CI-gate guard allowlist - pass |
  | B10 (AC4) | aggregators keep names, need plan+matrix, fail on failure/cancelled/skipped | tested | `test_ci_parallel_jobs.py::test_the_old_check_names_survive_as_fail_closed_aggregators`, `::test_an_aggregator_fails_on_any_non_success_leg` (bash+jq) - pass |
  | B11 (AC5) | shards merged into one report only after exact-cover + same-digest proof; duplicates/zero-case refused | tested | `::test_gather_merges_shards_into_the_one_planned_report`, `::test_gather_refuses_a_shard_set_that_is_not_one_clean_run` (4 cases) - pass |
  | B12 (AC5) | gather fails on a missing leg sentinel or a lost lane report | tested | `::test_gather_fails_when_a_leg_left_no_sentinel_or_lost_a_lane_report` - pass |
  | B13 (AC5) | a collection error fails instead of dropping files | tested | `::test_a_collection_error_fails_instead_of_dropping_files` - pass |
  | B14 (AC5) | coverage expected set derived from the map; plugin labels resolve in combine | tested | `test_check_ci_coverage_data_set.py` (12 tests) - pass |
  | B15 (AC6) | CI-gate guard counts a dir covered only via the runner + map | tested | `check_ci_gate_coverage.py` run on the tree (18 dirs covered), `test_check_ci_gate_coverage.py` - pass |
  | B16 (AC7) | concurrency unchanged | covered-by-existing-test | concurrency block untouched in the diff; `test_ci_reruns_the_full_verification_on_pr.py` - pass |
  | B17 (AC8) | measured wall time in PR body + config comment | untestable | requires-external-nondeterministic-service (GitHub Actions run timing) |
  | B18 (AC9) | docs describe groups and how to add a root | covered-by-existing-test | prose; docs lint in F-phases |
  | B20 (AC3) | each slow lane is the exact complement of its root's normal run, checked at every plan; lane_exempt names exactly the deselected -m | tested | `test_ci_markers.py::test_complements_is_an_exact_truth_table_check` (6), `::test_the_plan_refuses_a_lane_that_stopped_complementing_its_root` - pass |
  | B21 (AC3) | addopts marker read as pytest reads it; unreadable config shapes fail the plan | tested | `test_ci_markers.py::test_addopts_marker_reads_what_pytest_would` (4), `::test_a_config_shape_the_parser_cannot_read_fails_closed` (4), `::test_a_marker_expression_outside_the_grammar_is_refused` - pass |
  | B22 (AC3) | ratchet refuses new/changed lane_exempt, dropped or changed slow_lane; deselect may not sweep a longer test id | tested | `test_ci_test_groups_gather.py::test_a_lane_may_not_be_dropped_or_exempted_past_the_base` (3), `test_ci_test_groups.py::test_a_known_broken_entry_may_not_sweep_a_longer_test_name` - pass |
  | B23 (AC3) | a slow lane runs named gate files WHOLE in its one session (D2V); lane_whole_files parsed strictly | tested | `test_ci_test_groups_guards.py::test_lane_whole_files_is_parsed_strictly` (4), `::test_a_gate_spanning_markers_runs_whole_in_the_one_lane_session`; real shared lane locally: 28 passed, rc 0 |
  | B24 (AC3) | a pre-task runs before the roots, fails the leg on failure; a sharded group carries pre-tasks only | tested | `::test_a_pre_task_runs_before_the_roots_and_its_failure_fails_the_leg` (2), `::test_a_sharded_group_may_carry_only_a_pre_task` |
  | B25 (AC3) | the release-scenario warm-up runs online in the scenario env, every resolving step shape, first failure named | tested | `shared/tests/test_warm_release_scenarios.py` (3); cold-cache run of both changelog legs |
  | B19 (integration) | runner + gather compose end to end on real pytest (plan, 2 real shards, merge) | tested | local smoke `.shipwright/runs/iterate-2026-11-29-ci-parallel-groups/` + the PR's Actions run |
- **Confidence-pattern check:** asymptote depth - every refusal path has its own test; coverage breadth - four test roots
  re-run; integration composition - B19 (real shards merged) plus the PR's own 8-leg run, which is the only proof of
  the artifact hand-off and the Linux slow lane.

## Verification (medium+)
- **Surface:** cli
- **Runner command:** `uv run --with pytest shared/scripts/tools/ci_test_groups.py matrix` against the real repo, plus
  the PR's own GitHub Actions run (8 legs, aggregators, gather job) as the end-to-end proof.
- **Evidence path:** `.shipwright/runs/iterate-2026-11-29-ci-parallel-groups/` (F0.5) and the PR's Actions run.
