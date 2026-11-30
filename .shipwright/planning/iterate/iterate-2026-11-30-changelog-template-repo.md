---
run_id: iterate-2026-11-30-changelog-template-repo
type: change
complexity: medium
status: draft
---

# Changelog golden tests copy one template scratch repo instead of building one per test

## Problem

The changelog golden tests (`plugins/shipwright-changelog/tests/golden/`, `test_driver_cli`, and the
release end-to-end tests that re-export the golden `make_project`/`make_scratch` fixtures) build a
fresh scratch project for every test: `shared/testkit/release_scratch.build_scratch` (minimal valid
project, ~15 git calls, a bare `origin`, a push) plus `scenario_support.scaffold` (one more commit and
push). Measured 2026-11-29 on a fleet-loaded host: median 19.0 s per build, 0.1 s to copy a built one;
226 golden tests took 22,791 test-seconds.

Second problem (card trg-15f0cc94): the golden `warm_uv` session fixture warms uv's cache from the
PARENT environment and only for `--with pyyaml` and `publish_release_notes.py`. The scenario steps run
`UV_OFFLINE=1` in the filtered scratch environment and also need the `--with pyyaml` environment of
`audit_compliance_lifecycle.py` and the `shipwright-compliance` project environment
(`finalize_iterate._update_compliance`). A test session that starts on a cold cache fails at the
evidence step; one serial process only passes because earlier roots warmed the cache by accident.
PR #1144 added a CI pre-task stopgap (`shared/testkit/warm_release_scenarios.py`).

## Operator decision (binding)

Option A (operator, 2026-11-29): build ONE template repo per shape per test session and give each test
its own fresh COPY. Tests stay independent and xdist-safe (each xdist worker builds its own templates
under its own basetemp). Do NOT share one mutable repo between tests, do NOT merge scenarios, do NOT
share a scenario run between the golden harness and `test_driver_cli` (the operator's option B; option C in the architecture brief).
The operator approved changing the changelog golden test files for this work on 2026-11-29 ("tests
gebe ich frei"); every changed frozen file gets an `approved_deltas.json` entry.

## Acceptance Criteria

- [ ] **AC1** `make_scratch` / `make_project` (and therefore every golden scenario, `test_driver_cli`
  and the four release end-to-end tests that re-export them) hand each test a COPY of a template that
  is built at most once per shape (`tagged`, `default_branch`, `events_layout`, scaffolded or not) per
  pytest process. The copy lives at the same path a fresh build used (`<tmp_path>/scratch<N>`).
- [ ] **AC2** A copy shares nothing mutable with its template: its git config (`core.hooksPath`,
  `remote.origin.pushurl`) and its environment (`HOME`, gh stub state, shims, git config file) name
  only the copy's own directory; a push from a copy lands in the copy's `origin.git`, and the
  template's `origin.git` is unchanged. `copy_scratch` raises if the template's root still appears in
  the copy's git config (guard against a future root-bound setting being added to `build_scratch` only).
- [ ] **AC3** A copy is equivalent to a fresh build of the same shape: same commit subjects in the same
  order, same refs and tags (local and on `origin`), same tracked file set, clean working tree, same
  environment keys with root-relative values.
- [ ] **AC4** Every committed golden trace is byte-unchanged and every golden test passes with the
  copies (no trace re-recorded). `golden_lock.py --check` exits 0 with the new approved deltas.
- [ ] **AC5** `warm_uv` warms, in the scenario environment itself (`release_scratch.build_env`, with
  `UV_OFFLINE` dropped), every environment the release steps resolve offline: `--with pyyaml`
  (`audit_compliance_lifecycle.py`), `publish_release_notes.py`, the `shipwright-compliance` project
  environment, and the existing bare `--with pyyaml`. Empirical: a release scenario run with an empty
  `UV_CACHE_DIR` passes after the fix (and fails before it at the evidence step).
- [ ] **AC6** Wall time and test-seconds of the changelog test root, before and after, locally (`-n 8`)
  and from CI (the changelog legs), are in the PR body and in the `slow_git` comment of
  `shipwright_test_config.json`.

**Pre-build AC record (Step 2a):** one `exempt` item (test infrastructure only; no user- or
operator-observable behaviour changes), frozen in `ac-record.jsonl` (auto mode, unattended).

## Spec Impact
- **Classification:** none
- **ADD:** none
- **MODIFY:** none
- **REMOVE:** none
- **NONE justification:** test-infrastructure speed-up and a test-fixture cache fix; no product
  behaviour, FR or AC changes (reason code `behavior-preserving`).

## Out of Scope
- Option B (sharing one scenario run between the golden harness and `test_driver_cli`); merging scenarios.
- `.github/workflows/ci.yml`, the CI group config, and removing PR #1144's `warm_release_scenarios.py`
  pre-task (a follow-up once both PRs are merged).
- Changelog tests that build their own small repos without the golden harness (`git_repo` fixture,
  `test_release_p4_real_git.py`, ...).
- Any change to a committed `*.trace.json`.

## Design Notes
n/a (no UI).

## Affected Boundaries

| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `release_scratch.build_scratch` (template dir) | `release_scratch.copy_scratch` (copy dir) | a git repo + bare remote + stub dir on disk; git config keys bound to the root |
| `release_scratch.build_env` | every scenario subprocess | process environment |
| golden `warm_uv` (online `uv run` in the scenario env) | scenario steps (`UV_OFFLINE=1` `uv run`) | uv's cache directory |

## Confidence Calibration
- **Boundaries touched:** template dir -> copy dir (git repo, bare remote, stub state; root-bound git config);
  `build_env` -> scenario subprocesses; `warm_uv` -> uv cache -> offline scenario steps.
- **Empirical probes run:**
  - Built a scratch, copied the root, grepped every copied file for the template path: only `repo/.git/config`
    (`core.hookspath` escaped, `remote.origin.pushurl` posix) names it -> both are re-pointed; the guard checks every
    spelling (native, posix, escaped) in every file outside the object stores and in the environment.
  - Cold cache, BEFORE (origin/main tree, empty `UV_CACHE_DIR`): `test_s1_first_release...[legacy]` FAILED at the
    `evidence` step (exit 1) — the card's failure reproduced. AFTER (this tree, another empty `UV_CACHE_DIR`): PASSED.
  - Full changelog root at `-n 8`, idle host, before vs after: 936 passed / 2 skipped both; no `*.trace.json` changed
    (git status shows none); 28 template builds in total across 8 workers.
  - `golden_lock.py --check`: ok with the three new deltas.
- **Test Completeness Ledger:**

  | # | Testable behavior | Disposition | Evidence / reason_code |
  |---|---|---|---|
  | 1 | A push from a copy lands in the copy's origin; the template stays unchanged | tested | `test_a_copy_pushes_into_its_own_origin_and_leaves_the_template_alone` PASSED |
  | 2 | Two copies of one template are independent | tested | `test_two_copies_of_one_template_do_not_see_each_other` PASSED |
  | 3 | Copy's git config and environment name only the copy | tested | `test_a_copy_names_only_its_own_directory_in_git_config_and_environment` PASSED |
  | 4 | A copy equals a fresh build of the same shape (3 shapes) | tested | `test_a_copy_matches_a_fresh_build_of_the_same_shape[default,drops,untagged-master]` PASSED |
  | 5 | A copy's index is fresh and its tree clean | tested | `test_a_copy_has_a_fresh_index_and_a_clean_tree` PASSED |
  | 6 | The copy refuses a template path left anywhere in it | tested | `test_a_copy_refuses_a_template_path_left_anywhere_in_it` PASSED |
  | 7 | The copy refuses an existing target | tested | `test_a_copy_refuses_a_target_that_already_exists` PASSED |
  | 8 | Golden scenarios / e2e tests behave identically on copies (traces byte-equal) | tested | changelog root `-n 8`: 936 passed, 0 trace files changed |
  | 9 | warm_uv fills the cache the offline steps read (cold cache) | tested | cold-cache probe: before FAILED at evidence, after PASSED |
  | 10 | The freeze holds with the approved deltas | tested | `golden_lock.py --check` ok; `test_trace_freeze.py` PASSED in the run |
  | 11 | The copy refuses a link that points back into the template | tested | `test_a_copy_refuses_a_link_that_points_back_into_the_template` PASSED (skips only where the OS refuses symlinks) |
  | 12 | A dirty template is refused instead of copied | tested | `test_a_copy_of_a_dirty_template_is_refused` PASSED |
- **Confidence-pattern check:** depth — the internal reviewers' "are copies equivalent" question produced real
  findings (escaped path, stale index); both were probed (guard spellings, `diff-index`) before F0. Breadth — every
  ledger row tested, 0 untested-testable. No cross_component machinery touched.

## Verification (medium+)
- **Surface:** none
- **Runner command:** `uv run --with pytest --with pytest-mock --with pytest-xdist pytest tests/ -n 8` in `plugins/shipwright-changelog` (+ `shared/tests/test_release_scratch.py`)
- **Evidence path:** JUnit XML of the before/after runs (scratch dir), the golden lock check
- **Justification (surface=none):** test-harness change only; there is no startable product surface — the golden traces are the end-to-end proof.

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Option A is sensible and the freeze bookkeeping is planned; main risks: cold Linux cache dir, escaped Windows paths in the drift guard, a new fixture name breaking the re-exporting e2e modules, stale index stat data.
- **Findings:**
  - completeness/medium — a new cache fixture would break the four e2e modules that re-export fixtures by name: **fix** (module-level cache reached through the builtin `tmp_path_factory`; no new fixture name).
  - architecture/high — on a cold Linux/macOS runner `_uv_dirs` forwards the cache dir only when it exists, so warming could fill a throwaway per-home cache: **fix** (`warm_uv` creates the parent's `uv cache dir` before building the scenario env).
  - architecture/medium — drift guard blind to git's escaped Windows paths: **fix** (the guard matches native, posix and escaped spellings and scans the environment and every file outside the object stores).
  - architecture/medium — copied index has stale stat data: **fix** (`git update-index --refresh` in the copy, which fails on a dirty template; a test asserts `git diff-index --quiet HEAD`).
  - completeness/medium — probe list must match the steps' argv: **fix** (probes mirror `refresh_compliance_docs.py`'s `--with pyyaml <audit>` and `finalize_iterate`'s `--project <compliance>`, the same list as the PR #1144 stopgap).
  - architecture/low — template built earlier than the test (date, shared phase run ids): **fix** for the date (the cache key includes today's UTC date); shared run ids **disclosed**.
  - architecture/low — partial builds: **fix** (fresh `mktemp` dir per template, cached only after a full build incl. scaffold).
  - performance/low — more shapes than estimated; key without events_layout: keying change **declined** (layout stays in the key: simpler, exactly the old per-shape build); real build count reported (**fix**).
  - architecture/low — Windows AV PermissionError on copytree, MAX_PATH: **fix** short template dir name `tplN`; retry **declined** (not observed; pytest's rm_rf already handles read-only cleanup).
  - completeness/low — copy env must be rebuilt, then extras re-applied: **fix** (the design; a test compares the env key for key with a fresh build).
- **Known limitations:** every copy of a template shares the minimal project's phase run ids and commit SHAs (unique per build before); traces normalise SHAs and dates, and the run ids live only inside each copy.
- **Status:** 9 fixed, 1 disclosed, 2 declined (low)

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Take option A with the cache-warming fix; widen the copy guard beyond git config, pin the shared uv cache dir, add an index refresh.
- **Findings:**
  - necessity/low — build it; land the warm_uv fix regardless: **fix** (same change).
  - smallest-option/low — report shapes used and builds per worker: **fix** (PR body).
  - completeness/medium — guard covers only git config: **fix** (scans the environment and every file outside the object stores).
  - completeness/medium — which uv cache dir warm_uv and copies share: **fix** (same `build_env`; parent cache dir created first; cold probe with an empty `UV_CACHE_DIR`).
  - completeness/low — timestamps, index freshness, read-only objects: **fix** (index refresh, date in the cache key; traces normalise dates and SHAs).
  - completeness/low — option labels differ between brief and spec: **fix** (the spec names both labels).
  - security/low — none.
  - complexity-cost/low — note on build_scratch: **fix** (module docstring of `release_scratch`).
- **Known limitations:** none
- **Status:** 7 fixed

## External Plan Review
- **Verdicts:** glm=approve · openai=revise
- **Findings:** openai — run the re-exporting e2e suites from their normal root (**fix**: they live in the changelog root, which runs in full); warm-up and scenarios resolve the same cache (**fix**, as above); key on resolved defaults (**fix**: `inspect.signature(...).bind` + `apply_defaults`); name the CI baseline (**fix**: the latest green main CI run's changelog leg). glm — index/porcelain equivalence (**fix**); traces vs commit timestamps (**verified**: `golden_trace` normalises dates, stamps and SHAs); `symlinks=` pinned (**fix**); env guard (**fix**); more online work at session start (**disclosed**).

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-11-30-changelog-template-repo/architecture_brief.md`
- **Verdicts:** glm=approve · openai=approve
- **Smallest thing that would do (per reviewers):** as proposed (option A plus the warm_uv fix).
- **Findings:** glm — the guard caught git config only (**fixed**: widened); report the real numbers (**fix**). openai — none.
- **Reconciliation:** the mini-plan rejected the lock-shared template (B); both reviewers independently preferred A. No conflict.
