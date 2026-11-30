# Mini-Plan: ci-parallel-groups

- **Run ID:** iterate-2026-11-29-ci-parallel-groups
- **Spec:** `.shipwright/planning/iterate/2026-11-29-ci-parallel-groups.md`

## 1. Files to create / modify
| File | Change |
|---|---|
| `shipwright_test_config.json` | edit: add `suite.ci_groups` (groups, shards, lanes, known_broken, measured comment) |
| `shared/scripts/tools/ci_test_groups.py` | new: stdlib CLI `matrix` / `run` / `merge-junit` / `known-broken` + pure helpers (load+validate map, shard partition, per-root command, expected coverage files) |
| `shared/scripts/tools/suite_units.py` | edit: allow the `ci_groups` key in `suite` |
| `shared/scripts/tools/check_ci_coverage_data_set.py` | edit: expected set from the group map (per-root labels, per-shard files) |
| `shared/scripts/tools/check_ci_gate_coverage.py` | edit: a dir is covered when ci.yml runs the group runner and the map covers it |
| `shared/scripts/lib/ci_gate_allowlist.py` | edit: one by-design entry for the report-only known-broken step |
| `.github/workflows/ci.yml` | edit: `test-plan` job, `test-groups` matrix job, two aggregator jobs, `known-broken-tests` job; gather job gains a merge step; lint/verify/gates unchanged |
| `shipwright_run_config.json` | edit: `required_checks_advisory` += the new check names |
| tests: `shared/scripts/tools/tests/test_ci_test_groups.py` (new), `test_ci_parallel_jobs.py`, `test_ci_coverage_wiring.py`, `test_f0_ci_parity.py`, `test_check_ci_coverage_data_set.py`, `test_check_ci_gate_coverage.py`, `test_ci_reruns_the_full_verification_on_pr.py`, others found red by the shape change | edit to the new topology |
| `docs/hooks-and-pipeline.md`, `CLAUDE.md` | edit: CI groups section; Testing note |

## 2. Work breakdown
1. `ci_test_groups.py` pure core + guard tests (map validation both directions, partition determinism/completeness/disjointness, command parity with `suite_root_plan.plan_root` and the old ci.yml flags, matrix shape, JUnit merge incl. missing shard, expected coverage files). Red first.
2. Config `suite.ci_groups` with the measured grouping; real-repo guard test green; `suite_units` accepts the key.
3. ci.yml rewrite (plan job -> matrix -> aggregators + gather + known-broken); update shape tests.
4. Coverage-set + CI-gate-guard derivation from the map; allowlist entry; advisory names.
5. Docs + CLAUDE.md.
6. Local run of every touched test root; verify_local; lint. Push, measure the PR run, put numbers in PR body + config comment.

## 3. Grouping (measured serial seconds -> legs)
| Leg | Roots / tasks | Est. pytest s |
|---|---|---|
| shared-tests 1-3/3 | shared/tests, 3 file shards | ~265 each |
| changelog 1-2/2 | plugins/shipwright-changelog/tests, 2 file shards | ~250 each |
| integration | integration-tests + slow lane (shared slow/cross_plugin, tools slow, integration slow) | ~205 + lane |
| replay-and-scanners | events replay gate + security (scanners installed only here) + compliance, build, iterate, plan, grade, project, preview | ~295 + 20 install |
| plugins-misc | test, run, adopt, deploy, design, shared/scripts/tests, shared/scripts/tools/tests | ~195 |

Shards: files from `pytest --collect-only -qqq` (exact collection, never a glob; any non-zero exit fails), greedy by
test count, largest first, ties by path. Each shard records a digest of the full collection; the gather job's merge
refuses differing digests, a gap, an overlap, a missing shard, or a missing leg sentinel. `known_broken` applies only
to the slow lane. Slow-lane JUnit goes to `.ci-junit/lanes/` and is never staged into the manifest evidence.

## 4. Data model
`suite.ci_groups = {"groups": {id: {"roots": [rel_root...], "shards": n?, "scanners": bool?, "tasks": [...]?}},
"slow_lane": {rel_root: marker_expr}, "known_broken": {node_id: reason}, "_comment": ...}`.

## 5. Test strategy
Unit tests on pure helpers with synthetic repos; real-repo guard (every root exactly once); YAML shape tests of the new
topology; bash+jq execution of the aggregator check (as the existing needs-step test does). End-to-end: the PR's own
CI run is the proof (8 legs green, merged JUnit verified, coverage set complete, diff-coverage gate ran).

## 6. Alternative approach
pytest-xdist inside each CI job (`-n 4`), keeping two jobs and per-root steps.
