# CI runs every test root in parallel groups from one map

Run: `iterate-2026-11-29-ci-parallel-groups` · FR-01.17 (new AC08) · spec `.shipwright/planning/iterate/2026-11-29-ci-parallel-groups.md`

## Context

`ci.yml` ran every test root one after another in two jobs, so a pull request waited about 20 minutes
(21.6 / 19.8 / 21.8 min on three measured push runs). The shared `slow` and `cross_plugin` tests ran in no CI job.

## Decision

- `shipwright_test_config.json` `suite.ci_groups` maps every test root to exactly one group; long roots split
  into file shards. `shared/scripts/tools/ci_test_groups.py matrix` prints the CI matrix from it; a root in no
  group or in two refuses at plan time and in a guard test.
- Each matrix leg runs one serial pytest process per root or shard (no xdist: CI stays the serial cross-check
  for F0). The gather job merges shard JUnit reports back into one report per root and refuses a missing
  shard, a different collection, a gap or an overlap.
- `slow_lane` runs the shared `slow or cross_plugin` and integration `slow` tests in a gating lane. A marker
  expression must be the exact complement of the root's own addopts filter, unless the root is listed in
  `lane_exempt` with the workflow that runs the rest.
- Tests known to be broken are listed by node id with a triage card, deselected from the lane only, and run in
  a non-required report-only job. The list may only shrink against the base revision (a CI gate).
- `Tests (shared)` and `Tests (plugins + integration + replay)` stay as aggregator jobs that fail unless every
  needed job ended `success`.

## Rejected

- pytest-xdist in CI: forbidden by `test_ci_stays_SERIAL`; CI is the independent serial check.
- A merge queue: not wanted by the operator; main keeps a full run per merge, never cancelled.
- Hand-written matrix in YAML: a second list that drifts from the config.
- Silently skipping the broken slow tests: they are reported in their own job instead.
