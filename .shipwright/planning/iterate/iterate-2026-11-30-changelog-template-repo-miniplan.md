# Mini-Plan: changelog-template-repo

- **Run ID:** iterate-2026-11-30-changelog-template-repo
- **Spec:** `.shipwright/planning/iterate/iterate-2026-11-30-changelog-template-repo.md`

## 1. Files to create/modify
- `shared/testkit/release_scratch.py` (edit, frozen): add `copy_scratch(template, root)`; factor the two
  root-bound git settings into one helper used by `build_scratch` and `copy_scratch`.
- `plugins/shipwright-changelog/tests/golden/conftest.py` (edit, frozen): a per-process template cache
  keyed by `(basetemp, scaffolded, kwargs)`; `make_scratch` copies a template; `make_project` copies a
  scaffolded template; `warm_uv` probes run in the scenario env and cover the audit / compliance envs.
- `plugins/shipwright-changelog/tests/golden/approved_deltas.json` (edit): one entry per changed frozen file.
- `plugins/shipwright-changelog/tests/golden/promise.lock.json` (edit, frozen, via `golden_lock.py
  --promise-only`): promise tests that request the changed fixtures get a new closure hash.
- `shared/tests/test_release_scratch.py` (edit, not frozen): tests for `copy_scratch`.
- `shipwright_test_config.json` (edit): the `slow_git` `_comment` gets the before/after numbers.

## 2. Work breakdown
1. Baseline: changelog root at `-n 8` on origin/main, JUnit XML (wall + test-seconds); keep it.
2. Tests first (`shared/tests/test_release_scratch.py`): copy isolation (push from copy, template origin
   unchanged), config/env bound to the copy, equivalence with a fresh build, drift guard raises. Red.
3. `copy_scratch` in `release_scratch.py`. Green.
4. Golden conftest: template cache + copies; `warm_uv` in scenario env with the full probe list.
5. Empirical: cold-cache probe (empty `UV_CACHE_DIR`) on one release scenario before/after the warm_uv fix.
6. Full changelog root at `-n 8` after: every trace byte-equal, all green; measure.
7. Frozen-file deltas (sha256 before/after), `--promise-only` for the promise lock, `golden_lock.py --check`.
8. Numbers into the config comment; CI numbers from the PR's changelog legs into the PR body.

## 5. Test strategy
- New unit tests for `copy_scratch` (`shared/tests`, tag `covers_none("tooling")` as the other testkit tests).
- The golden traces themselves are the end-to-end equivalence proof (unchanged bytes, no re-record).
- Cold-cache probe for `warm_uv` (empirical, recorded in Confidence Calibration).

## 6. Alternative approach
Cache the template in a file-lock-guarded directory shared by all xdist workers under the session
basetemp's parent — rejected because it needs a lock primitive (no `filelock` dependency in the
stdlib-only testkit), cross-process cleanup ordering and stale-lock handling, while per-worker
templates cost at most (shapes x workers) builds (about 4 shapes x 8 workers locally, 4 in serial CI)
instead of one per test.
