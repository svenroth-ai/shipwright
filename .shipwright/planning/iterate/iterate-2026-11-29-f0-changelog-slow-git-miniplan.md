# Mini-plan — iterate-2026-11-29-f0-changelog-slow-git

run_id: iterate-2026-11-29-f0-changelog-slow-git · type: change · complexity: medium

## 1. Files

| File | Change |
|---|---|
| `shared/scripts/tools/suite_gating.py` | **new** — config parse/validate of `diff_gated_markers`, changed-file computation (merge-base `origin/main` -> working tree + untracked), glob matching, `apply_gates(units, gates, root) -> (units, decisions)` |
| `shared/scripts/pytest_plugins/shipwright_f0_marks.py` | **new** — pytest plugin: registers gated markers, applies them to items in `mark_files` (map handed over in env `SHIPWRIGHT_F0_MARKS`) |
| `shared/scripts/tools/suite_units.py` | edit — `Unit.env` field; `diff_gated_markers` accepted in `_ALLOWED_SUITE_KEYS`, parsed into `SuiteConfig.gates` via `suite_gating.parse_gates` |
| `shared/scripts/tools/run_test_suite.py` | edit — `run_suite` applies gates right after discovery (before coverage + resume so the resume signature sees the gated markers), prints decisions, stores them in `retention.extra`; `_exec` merges `unit.env` |
| `shipwright_test_config.json` | edit — `slow_git` entry + measured numbers in the comment |
| `shared/scripts/tools/tests/test_suite_gating.py` | **new** — unit tests of parse/validate, matching, decisions, fail-safe, `-m` composition, env/PYTHONPATH, plugin end-to-end (real pytest subprocess) |
| `shared/scripts/tools/tests/test_slow_git_marker_coverage.py` | **new** — guard: every real-git/e2e changelog test file is in `mark_files`; every entry matches a file; every shared file the changelog code names is covered by `trigger_paths` |
| `docs/hooks-and-pipeline.md` | edit — F0 table row "Diff-gated slow tests" + the operator principle |
| `plugins/shipwright-iterate/skills/iterate/references/F0.md` | edit — one bullet (the runner may deselect; it says so) |

## 2. Work breakdown

1. `suite_gating.py` + tests (red first): parse/validate; `changed_paths()` with fail-safe `None`; `match()` for `**`/`*` globs; `apply_gates` composes `-m` (wrap existing expression in parentheses), adds `-p shipwright_f0_marks` + env when `mark_files`.
2. pytest plugin + an end-to-end test that runs a real pytest subprocess on a tmp test tree with `-p` + `-m "not slow_git"` and asserts the deselection count.
3. Wire into `suite_units` (config key, `Unit.env`) and `run_test_suite` (apply, print, record). Test: `build_command`/`_exec` carry the gating; decisions reach `retention.extra`.
4. Measure the changelog unit per file (JUnit), choose `mark_files` = files that build real git repos or drive the golden e2e harness; compute the direct shared dependency set; write the config entry.
5. Guard test (AC6) in both directions.
6. Docs; measurements before/after (alone and under F0 load; F0 wall time for a non-changelog diff).
7. Golden-scenario sharing investigation -> spec + PR body (proposal only).

## 3. Test strategy
Unit tests in `shared/scripts/tools/tests` (always run in F0, never gated). A real
pytest subprocess proves the plugin + `-m` deselect. The guard test pins the lists.
F0 on this very diff is a *trigger* run (it touches `shipwright_test_config.json` and
the plugin), so it runs everything — the skip path is demonstrated by a dry probe and
by the measured non-changelog F0 run.

## 4. Alternative approach
**Alternative:** mark the slow tests in source (`pytestmark = pytest.mark.slow_git`)
and register the marker in the changelog `pyproject.toml`; F0 passes `-m` only.
**Rejected because:** the golden lock freezes the plugin `pyproject.toml`,
`tests/conftest.py` and most slow files under `tests/golden/`; editing them needs an
operator-approved delta, and the brief forbids it. A second alternative — skipping the
whole changelog unit when the diff does not touch it — was rejected because the fast
half (~half the tests, seconds) is cheap and catches regressions from shared changes
outside the trigger set.
