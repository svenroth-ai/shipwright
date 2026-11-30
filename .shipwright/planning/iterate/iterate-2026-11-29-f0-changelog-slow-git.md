---
run_id: iterate-2026-11-29-f0-changelog-slow-git
type: change
complexity: medium
status: implemented
---

# F0 runs slow tests only when the change could break them (diff-gated markers)

## Problem

`plugins/shipwright-changelog/tests` grew in two weeks from 12 files / 76 tests to
60 files / 531 test functions (903 collected items with parametrisation). About 30
files build real git repositories and drive git as a subprocess; one golden scenario
takes ~18 s. F0 (`shared/scripts/tools/run_test_suite.py`) runs every unit in every
iterate, so the changelog unit hits the 1800 s unit timeout under fleet load even
for iterates that touch no changelog file (iterate-2026-11-28-r1d2-gitignore-templates,
three times in iterate-2026-11-27-r1b-path-joins). Unrelated iterates wait 30-60 min
or hang in F0.

## Operator principle (binding, 2026-11-29)

Tests run when they make sense for the change, not blindly: a healthy balance between
"what did we change and could it have caused a regression" and brute force. The rule
is a **general, config-driven mechanism** (marker -> trigger paths) that another
plugin's slow tests can reuse; the changelog `slow_git` entry is its first and only
entry in this iterate. Fail safe (unknown diff -> run everything). CI stays full and
**unchanged** (no workflow edit) - CI is not the bottleneck (~20 min/run, changelog
7.7 min of it serially); local F0 contention is.

## Acceptance criteria

- **AC1** `suite.diff_gated_markers` in `shipwright_test_config.json` declares, per
  marker: `units` (discovered unit ids), `trigger_paths` (repo-relative globs) and an
  optional `mark_files` (repo-relative globs of test files the runner marks centrally).
  It is validated before any subprocess starts: unknown unit, unknown key, empty
  trigger list, a non-identifier marker or a non-string glob -> exit 2 (`SuiteConfigError`).
- **AC2** When the merge-base diff (`origin/main`...working tree, incl. staged,
  unstaged and untracked files) touches **no** trigger path, F0 runs the gated units
  with `-m "not <marker>"` (composed with an existing `-m`, never replacing it) and,
  when `mark_files` is set, loads the shared pytest plugin that registers the marker
  and applies it to those files.
- **AC3** When the diff touches a trigger path, the unit runs exactly as before (no
  `-m`, no plugin). When the changed-file set cannot be computed (no `origin/main`,
  no merge base, git failure), F0 runs everything (fail safe) and says so.
- **AC4** F0 prints one line per gated marker stating `skipped` or `ran`, and why
  (the triggering path, or "no changed file matches N trigger paths", or the
  fail-safe reason), and records the same decision in the retained run manifest.
- **AC5** CI (`.github/workflows/ci.yml`) is untouched and keeps running every
  changelog test: the marker only exists when F0 loads the plugin.
- **AC6** A guard test fails when a changelog test file that builds a real git repo
  (or drives the golden end-to-end harness) is not covered by `mark_files`, when a
  `mark_files`/`trigger_paths` entry matches no file, and when the changelog code
  names a shared file that no trigger path covers.
- **AC7** Frozen golden files are untouched: `shared/testkit/golden_lock.py --check`
  stays `ok`.

Pre-build AC record (Step 2a): one `add` under FR-01.11, frozen in
`ac-record.jsonl` (auto mode, unattended).

## Spec Impact
- **Classification:** add
- **ADD:** FR-01.11 gains one AC (diff-gated slow test groups in the local gate).
- **MODIFY / REMOVE:** none

## Out of Scope
- Any CI / workflow change (operator, 2026-11-29).
- Raising the global timeout, deleting tests, editing frozen golden files.
- Sharing a git repo across golden scenarios (investigated only - see Proposal).
- Gating any other plugin (the mechanism allows it; no second entry now).

## Design

### Config shape
```json
"diff_gated_markers": {
  "slow_git": {
    "units": ["shipwright-changelog"],
    "mark_files": ["plugins/shipwright-changelog/tests/..."],
    "trigger_paths": ["plugins/shipwright-changelog/**", "shared/testkit/**", "..."],
    "_comment": "measured numbers + why"
  }
}
```

### Why a runner-loaded pytest plugin instead of a conftest/pyproject marker
The golden lock freezes `plugins/shipwright-changelog/pyproject.toml`,
`plugins/shipwright-changelog/tests/conftest.py` and the repo-root `conftest.py` -
every place pytest would normally register or apply a marker for this unit. The
runner therefore loads `shared/scripts/pytest_plugins/shipwright_f0_marks.py` via
`-p` (its directory prepended to `PYTHONPATH`, a directory holding only that module)
and hands it the marker->files map through one env var. The plugin registers the
marker (`pytest_configure`) and adds it to every collected item whose file matches
(`pytest_collection_modifyitems`). A unit that marks its tests in source simply
omits `mark_files`.

### Trigger set for `slow_git` (determined from imports, not guessed)
The full transitive import closure of the changelog plugin into `shared/` is 490 of
860 shared `.py` files (package `__init__` files and the release pipeline's
subprocess calls into get_phase_context/refresh_compliance_docs pull in most of
`shared/scripts`). Using it would make the skip almost never apply to any shared
change. The chosen set is the **direct** dependency surface - every shared file the
changelog code names as a script it runs, a module it loads by file, or an import -
plus the golden harness and the test environment inputs:
(list finalized in the config; guard test recomputes the direct set).
Transitive dependencies are still exercised by their own unit tests, which always run,
and by CI, which runs everything on every PR.

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** sound in outline (CI untouched, fail safe); gaps in resume signature, repro command, plugin path base/hook order, evidence provenance, cross-plugin triggers.
- **Findings:**
  - architecture/medium — resume signature misses the env-carried file map: **fixed** (`unit_signature` hashes `gate_payload`; test).
  - correctness/medium — repro command lacks the env: **fixed** (`reproduce_command(..., env)` prints an `env` prefix; test).
  - correctness/medium — hook order + rootdir path base: **fixed** (`tryfirst`; runner expands globs to repo-relative files, plugin compares resolved paths; real-subprocess test with a rootdir below the repo root).
  - architecture/medium — `--ignore` per file instead of a plugin: **declined** — the operator brief explicitly asks for a marker applied centrally (`pytest_collection_modifyitems` from a file list); a marker is also reusable by a unit that marks in source.
  - completeness/medium — trigger set: **fixed in part** — cross-plugin subprocess targets added (`plugins/shipwright-run/scripts/lib/orchestrator.py` + `orchestrator_pkg/**`) and the guard scans `plugins/<other>/…py` references; residual transitive risk stated explicitly (falls to CI).
  - completeness/medium — evidence/provenance: **disclosed** — the decision is in the retained run manifest (`diff_gated_markers`); staged-evidence provenance and test-traceability regeneration from a gated run are not changed here (see Known limitations).
  - low — detector by fixture/helper names: **fixed** (signals + transitive `from .test_x import`, fixpoint); `extra_args` never carries the gate: **fixed** (test); `changed_paths` uses `controlled_git_env`, `--no-renames -z`: **fixed**; addopts `-m`: **fixed** (refused, test); PYTHONPATH prepend + one-module dir: **fixed** (tests); run_test_suite.py bloat headroom: **respected** (+4 lines, 527/529).
- **Known limitations:** a gated F0 run's retained JUnit lacks the deselected tests; local regeneration of traceability from that run shows them as not executed (CI's full run is the evidence of record).
- **Status:** 9 fixed, 1 disclosed, 1 declined

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** worth building; option C (skip the whole unit) is smaller; A acceptable if the fast-test early warning is worth the plugin.
- **Findings:** necessity/low — build something: agreed. smallest-option/medium — C smaller: **declined**, see Architecture Review reconciliation. in-source marking hybrid/low: **declined** (central list avoids CI marker warnings; operator asked for central marking). resume/medium: **fixed**. diff-coverage/medium: **answered** — the changelog unit measures only `plugins/shipwright-changelog/scripts` (`--cov=scripts`), so deselected changelog tests never contributed coverage to `shared/`; a changelog-script change is a trigger, so the gate never sees a gated run for those lines. stale origin/main + once-per-invocation/low: **fixed** (documented, decision baked into units). parity doc/low: **fixed** (docs row says local F0 may skip what CI runs). PYTHONPATH/malformed env/low: **fixed** (usage error, never silent).
- **Known limitations:** none beyond the above.
- **Status:** 4 fixed, 2 declined, 1 answered

## External plan review (GPT + GLM via OpenRouter)
- openai: **revise** — (1) direct trigger set omits transitive release-pipeline deps: **disclosed** as the accepted residual risk (operator principle; CI full), cross-plugin direct targets added; (2) staged-then-reversed edits / renames: working tree is what F0 tests, so a reversed staged change is correctly "unchanged"; `--no-renames -z` adopted, rename test added; (3) hook order: **fixed** (`tryfirst`, test combines an existing expression); (4) resume signature: **fixed**.
- glm: **approve** — stale origin/main: merge base can only move earlier (superset), merge-base SHA recorded in the decision; silent no-mark: plugin reports marked count and refuses a missing map; manifest schema: `Retention.extra` is free-form (resume already uses it); residual risk stated in config `_comment` and docs.

## Doubt review (Stage 3, opus) - REJECT, resolved
- medium: `shared/config/gate_catalog.json` (named by the changelog code) and `shared/scripts/lib/gate_policy.py` were not triggers, and the guard saw `.py` names only, a false green outside the declared residual: **fixed**. Both are triggers now. The guard also collects json/toml/yaml data files the changelog code names; that surfaced `shared/config/infra_test_paths.json`, now a trigger too. The residual is restated as "transitive modules and data files only they read".
- medium: staged evidence did not label a gated run: **fixed**. `stage_f0_evidence.py` forwards the skipped decisions as `diff_gated_local` in the provenance, like `resumed_local`; tested both ways. A warning-only F11 check and a ledger-vs-JUnit cross-check are **not built**: the provenance label plus the docs rule (a ledger row must not cite a deselected test) close the overstatement for this scope.
- low: F0 timing spans do not label gated runs: **documented** in the docs row; no code change.
- Round 2 (REJECT):
  - medium: `.shipwright/planning/01-adopted/spec.md` (`scenario_index.py` via `REPO_ROOT`) and `shared/templates/shipwright-gitignore.template` (`scenario_support.py`) were not triggers: **fixed**.
  - The guard now also resolves every `REPO`-anchored `/` chain (an UPPERCASE module constant, so a scratch `repo`/`root` local never counts) and every full `shared/...` path string, any extension.
  - That widening also surfaced `docs/guide.md` (`test_release_p8b.py`) and the three `shared/tests/*` files `test_trace_freeze.py` lists; all are triggers now.
  - low: the staging summary now prints `diff_gated` next to `resumed`: **fixed** and tested.

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-11-29-f0-changelog-slow-git/architecture_brief.md`
- **Verdicts:** glm=revise · openai=approve
- **Smallest thing that would do (per reviewers):** glm: unit-level gate (skip the whole changelog unit when no trigger is touched); openai: as proposed.
- **Findings:** glm simpler-alternative/medium, proportionality/low, ownership/low.
- **Reconciliation:** the mini-plan had considered skipping the whole unit and kept the marker because the ~450 fast changelog tests are a cheap early warning for shared changes outside the trigger set; the operator brief and the coordinator's design rule (2026-11-29) explicitly ask for a marker applied centrally and a reusable marker -> trigger-paths mechanism. Decision: keep A. The upkeep GLM names (the file list) is carried by the guard test, which fails in every F0 and CI run. No reject, so no operator stop.

## Affected Boundaries

| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `shipwright_test_config.json` `suite.diff_gated_markers` (human) | `suite_units.load_suite_config` | JSON |
| `suite_gating.apply_gates` (env `SHIPWRIGHT_F0_MARKS`) | `shipwright_f0_marks.py` pytest plugin | JSON in env |
| `suite_gating` decisions | `Retention.extra` -> published run manifest | JSON |

## Confidence Calibration

- **Boundaries touched:** config JSON -> `load_suite_config`; env JSON `SHIPWRIGHT_F0_MARKS` -> pytest plugin; decisions -> run manifest (`Retention.extra`).
- **Empirical probes run:**
  - real pytest subprocess with a rootdir below the repo root and an existing `-m` expression: 1 passed / 2 deselected, "marked 1 test(s) slow_git";
  - real xdist probe (`-n 2`): the controller prints "marked 2 test(s) slow_git", and with a stale list "WARNING marked 0 tests" (the code-review finding was proven, then fixed);
  - the actual changelog unit with the runner's own `build_command` + `apply_env`: 770 marked, 133 passed in 6.7 s (11 s wall);
  - `changed_paths` on a real tmp repo (committed/staged/unstaged/deleted/untracked/rename/non-ASCII path, below top level -> fail safe);
  - golden lock `--check` ok.
- **Test Completeness Ledger:**

  | # | Testable behavior | Disposition | Evidence / reason_code |
  |---|---|---|---|
  | 1 | config block validated before any subprocess (unknown unit/key, empty triggers, bad marker incl. keyword/newline, absolute/`..` glob) | tested | test_suite_gating.py::test_parse_refuses_a_malformed_entry PASSED |
  | 2 | changed set = merge base -> working tree + untracked, renames both sides, UTF-8 paths | tested | test_suite_gating.py::test_changed_paths_* PASSED |
  | 3 | unknown diff (no origin/main, git failure, undecodable path, not top level) -> run everything | tested | test_suite_gating.py::test_changed_paths_is_none_*, ..._fails_safe_* , test_decide_* PASSED |
  | 4 | skip composes with the unit's own `-m` (last one), refuses `-m` from addopts/ini/PYTEST_ADDOPTS | tested | test_suite_gating.py::test_compose_never_replaces_an_existing_expression, test_apply_refuses_* PASSED |
  | 5 | plugin marks listed files (rootdir-independent), refuses a missing map, warns on 0 marked, xdist counts reach the controller | tested | test_suite_gating_wiring.py::test_plugin_*, test_xdist_counts_travel_* PASSED |
  | 6 | command, env, resume signature, repro command and retry carry the gate | tested | test_suite_gating_wiring.py::test_build_command_*, test_resume_signature_*, test_repro_* PASSED |
  | 7 | decision printed at start + in the final report + recorded in the manifest | tested | test_suite_gating.py::test_resolve_announces_each_decision, test_manifest_extra_*; test_suite_gating_wiring.py::test_run_report_* PASSED |
  | 8 | every real-git changelog test file is marked; every entry names a file; every named dependency is a trigger; config carries measured numbers | tested | test_slow_git_marker_coverage.py (all) PASSED |
  | 9 | CI runs every test (no workflow change, plugin never loaded there) | covered-by-existing-test | the CI per-plugin loop is unchanged; the diff contains no `.github/` file |

- **Confidence-pattern check:** the review rounds found real defects twice: spec review round 1 (the dropped space) and the code review (the xdist summary never printed). After each, one more empirical probe ran (the summary-line tests, the real xdist probe). Every ledger row is tested or covered-by-existing-test, and none is untested-testable.

## Proposal for the operator: sharing built git repos across golden scenarios
Investigation only; nothing is implemented. Both ideas edit frozen golden files (`tests/golden/conftest.py` and the scenario drivers), so each needs an approved golden delta.

- **Where the time goes:** 226 golden tests carry 22,791 of the unit's 28,481 test-seconds (measured under fleet load). One test builds at least one scratch project (`build_scratch` + `scaffold`): median 19.0 s (15.9-22.9 s under load, 5 samples). Copying an already-built scratch (`copytree`) takes 0.10 s.
- **A. Session-scoped scratch template per layout plus a per-test copy.** Each test keeps its own fresh repo; only the build is shared. Saving: about 19 s x 226 = about 4,300 test-seconds, about 19 % of golden time. That is about 9 min wall at `-n 8` under load, and an estimated 1-1.5 min of CI's serial 7.7 min changelog job. Risk: the copied repo must be byte-identical in what the traces record (`.git` paths, mtimes are masked, absolute paths are not). This is checked by re-recording zero diffs in the frozen traces.
- **B. Run each (scenario, layout) once, and have `test_driver_cli` compare against the same run.** The 77 CLI-driver tests (9,531 test-seconds, 42 % of golden time) replay scenarios that `test_scenarios_*` already execute. Sharing one execution per (scenario, layout) through a session cache, with both assertions on its trace, removes most of that. Saving: up to about 40 % of golden time. Risk: the two tests then fail together, so the CLI driver loses its independent second execution. That independence is the point of the frozen-trace equality, so B weakens the evidence and is the weaker recommendation.
- **Merging scenarios** (folding near-duplicate scenarios such as S2g/S2a/S2u into one parametrized run) saves less than A and changes what each trace proves. Not recommended.
- **Recommendation:** A first, as a separate approved golden delta. Skip B unless CI time becomes the bottleneck again.

## Measurements
Host under fleet load (24 cores, about 87 python processes, about 60 % CPU), changelog unit run exactly as F0 runs it (`-n 8`, coverage):

| Run | Tests | Wall |
|---|---|---|
| Before: changelog unit alone, full | 903 (805 passed, 96 failed, 2 skipped) | 74.8 min (4,486 s) |
| After: changelog unit alone, `slow_git` deselected (non-changelog diff) | 133 passed, 770 marked | 11 s |

- The 96 failures are golden trace diffs (two scratch files missing) caused by contention. The same test passes alone (S1d, 101 s), and CI on the base commit `e8d5320` is green. They are not caused by this diff, which touches no golden or testkit file.
- **F0 for a non-changelog diff:** not measured end to end. Two full F0 runs under this load would have taken hours. Under contention the changelog unit was F0's long pole: its own config comment records three 1,800 s timeouts and "still over 1800 s under fleet load". With the gate, that unit's slot drops to about 11 s, so F0 wall becomes bounded by the next-slowest unit. CI is unchanged.

- **F0 of this run, after the host reboot (process start back to normal, `git --version` 0.02 s):** full run 18 units in 14.5 min, changelog unit 343.8 s with every test (this diff touches `spec.md`, a `slow_git` trigger, so nothing was skipped - the gate working as designed). One real failure: `test_shipwright_paths_guard.py::test_carriers_do_not_grow`. The resume round after the fix took 3.7 min (GREEN; 1 red test re-run, `shared/scripts/tools/tests` in full). Diff coverage 90 %.
- **Before the reboot** the host was saturated by other worktrees' suites (about 2 s per git init, 0.9 s per `uv --version`). Five F0 rounds hit the 1,800 s unit timeout on 4 to 7 units, in both the parallel run and the serial retry, with no test failures. The timeout was not raised.

## Post-review change (F0)
The guard `test_carriers_do_not_grow` refuses a root `shipwright_*` file name spelled in a JSON carrier, because R1d may move such files. The `slow_git` trigger list named `shipwright_test_config.json`. Fix: the gate's own config is now an implicit trigger of every gate, resolved in code (`suite_gating._config_triggers()`, which returns both the root place and the post-move place from `shipwright_paths`). The literal left the JSON. It is a function, not a module constant, because `test_no_new_rel_constants` forbids resolver-bound constants. The new test is `test_the_gate_config_is_an_implicit_trigger_in_both_places`. The behaviour is unchanged: a changed gate config still runs everything.
