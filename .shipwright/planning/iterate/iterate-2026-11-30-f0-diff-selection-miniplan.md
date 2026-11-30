# Mini-Plan: f0-diff-selection

- **Run ID:** iterate-2026-11-30-f0-diff-selection
- **Spec:** `.shipwright/planning/iterate/iterate-2026-11-30-f0-diff-selection.md`

## 1. Files to create/modify
- `shared/scripts/tools/suite_selection.py` (new): the selection rules (`suite.selection`), `resolve_selection`
  (fails open to the full run), `resolve` (ONE merge-base diff feeds selection AND the diff-gated markers),
  `affected_units` for the resume, `ENV_FULL`.
- `shared/scripts/tools/suite_selection_refs.py` (new): which unit's files NAME a changed file (ast for Python:
  imports + whitespace-free literals; file names / path segments elsewhere), transitive through shared code.
- `shared/scripts/tools/suite_host_health.py` (new): median of 5 `git --version` / `python -c pass` starts; loud
  warning above 0.25 s, never fails.
- `shared/scripts/tools/suite_units.py`: `suite.selection` key, `SuiteConfig.selection`.
- `shared/scripts/tools/run_test_suite.py`: selection wiring, skipped units recorded, `--full`, host-health call.
- `shared/scripts/tools/suite_retention.py` / `suite_report.py` / `stage_f0_evidence.py` /
  `verifiers/resumed_evidence.py`: a skipped unit is recorded `skipped` (never pass), staged as `selection_local`,
  named by the F11 warning check.
- `shared/scripts/tools/suite_resume.py` (+ `suite_resume_state.py` docstring): a unit the changed-since-saved files
  can reach runs in full (supersedes the 2026-10-02 decision; PR #1143).
- `shared/scripts/tools/suite_host_resources.py`: `heavy_test_slot` (F0's `f0-cpu` pool; CI no-op; fail-open warn).
- `shared/scripts/tools/events_replay_gate.py`, `scripts/run_full_suite_evidence.py`,
  `shared/scripts/tools/behavior_snapshot.py`: enter `heavy_test_slot` before the first test process.
- `shipwright_test_config.json`: `suite.selection` block; the slow_git `_comment` patch from the brief.
- Docs: `docs/hooks-and-pipeline.md` (F0 table), `CLAUDE.md` Testing, `F0.md` (iterate reference).
- `.shipwright/planning/01-adopted/spec.md`: FR-01.11 AC58-AC61.

## 2. Work breakdown
1. Prototype the reference index against the real repo; measure what a plugin / shared / doc change selects.
2. Tests first for the rules and fallbacks (`test_suite_selection.py`), host health, wiring.
3. Selection + refs modules; runner, retention, report, staging, verifier wiring.
4. Resume: `_reached_units` with the same rules.
5. `heavy_test_slot` + the three heavy runners; timeout-after-grant regression test for F0.
6. Docs; measure F0 wall time before/after (plugin-only, shared change).

## 5. Test strategy
- Unit: rules, fail-open branches, env switch, real-map guards (every real unit reachable; run-all paths reach all;
  a real plugin module selects its plugin + integration-tests).
- Wiring: a real git temp repo through `run_suite` (skipped recorded, staged, refused when inconsistent), the
  force switch, heavy slot (CI no-op, lease error warns), F0 unit timeout after the budget grant.
- Resume: a source edit the unit can reach runs it in full (red and green); an unreachable change keeps the resume;
  the real-pytest resume probe updated.

## 5a. Review integration (round 1: internal plan + architecture, external plan)
- **Unknown / empty / unresolvable merge base:** every unit runs (`changed_paths` -> None, an empty diff, a git or
  read failure); the diff-gated markers fail safe the same way (`suite_gating.decide` runs them on an unknown diff);
  `--full` also opens every marker gate. Tests: `test_unknown_changed_files_run_everything`,
  `test_no_changed_file_runs_everything...`, `test_a_selection_failure_runs_everything`, `test_the_force_switch...`.
- **The selector selects itself:** a change to `suite_selection*.py`, `suite_gating_paths.py`, `suite_units.py`,
  `run_test_suite.py` or the test config runs every unit (`SELF_PATHS`, resolved in code so a config edit cannot drop it).
- **Implicit dependencies:** the operator's fan-outs are the static floor (`plugin_dependents`, `shared_units`,
  `unclaimed_units`, `run_all_paths` incl. `shared/testkit/**` and `shared/scripts/pytest_plugins/**` - fixtures and
  pytest plugins load without a nameable import); the reference layer only ADDS units. Python string literals without
  whitespace count, so a path-built subject (`REPO_ROOT / "scripts" / "run_full_suite_evidence.py"`) is seen;
  real-map guards for that case and for a deleted module. Residual (disclosed): a glob walker that never names its file.
- **Resume baseline:** the comparison point is the saved TREE SNAPSHOT (content of the working tree that was tested,
  dirty edits and untracked files included, both sides of renames), not a commit SHA; a torn or missing snapshot runs
  everything (existing behaviour). The incident shape (a fix edits a GREEN unit's inputs) is tested red and green.
- **Lease errors (heavy runners outside F0):** fail OPEN with a loud stderr warning - by decision. A lease error means
  coordination is impossible here (not a git checkout, an unreadable lock dir), not that the host is busy; failing
  closed would block `behavior_snapshot` / evidence runs in target projects. F0 itself keeps failing closed (exit 2).
- **Timeouts after the grant:** F0 regression test (`test_a_unit_timeout_starts_after_its_budget_slot_is_granted`); the
  three heavy runners enter the slot before their first test process (source-order guard), and their per-process
  timeouts start at process start.
- **Evidence accounting:** staging requires the published unit set to equal the discovered units, a report for every
  unit that ran, and allows `skipped` only for a unit the recorded `unit_selection.skipped` names (a forced full run
  names none, so a `skipped` outcome there is refused).
- **Contract boundary (opus):** the plugin companion now guards only the changed file's OWN name; names reached
  through shared code (`shared/contracts/compliance.py` importing a compliance module) match without it. Real guard:
  `data_collector.py` selects `shipwright-adopt`.
- **Companion beside the reader (opus):** a test's companion may live in a file beside it (the `conftest.py` that
  builds `ITERATE_DIR`): every unit file inherits the plugin names its directory's files mention.
- **Command lines and messages (opus):** a string with whitespace keeps its paths and file names (`uv run
  shared/.../x.py`, `` `verify_local.py` ``), never its prose words.
- **Top-level `scripts/` (opus):** treated as code like `shared/` (followed through its importers).
- **Unreadable reader (opus):** any read error except a file deleted since `git ls-files` raises -> every unit;
  `resolve_selection` now catches every exception (a selector bug widens, never crashes F0).
- **Per-run artifacts (opus):** `inert_paths` (`.shipwright/planning/iterate/**`, `CHANGELOG-unreleased.d/**`,
  `.shipwright/agent_docs/iterates/**`) skip the "claimed by nobody" fan-out; units that name them still run.
  Without it every real iterate selected the four heaviest units through its own spec file.
- **Nested lease (opus):** F0 sets `SHIPWRIGHT_F0_LEASE_HELD` for its unit processes; `heavy_test_slot` is then a no-op
  (a heavy runner inside an F0 unit never queues on the pool its parent holds). `--full`'s env switch is stripped
  from unit processes. `events_replay_gate` caps its pool at the granted weight; lease run ids are unique per process.
- **`SELF_PATHS`** gains `suite_gating.py` and `suite_worktree_diff.py`.
- **Deferred (opus, medium, triage):** sizing F0's own CPU lease from the selection (today taken before selection,
  at the configured width); diff-coverage / layer-evidence messages naming locally skipped units.
- **Option A vs C (architecture reviewers split):** the internal reviewer chose A, both external reviewers C. Kept A
  because the operator brief asks for "shared/ -> the shared roots plus every CONSUMING plugin", which needs to know who
  consumes a shared file; C turns every `shared/` change (most iterates) into a full run. Every failure of the reference
  layer degrades to C-or-wider, never narrower. Reported as an open decision.

## 6. Alternative approach
Coverage-based test impact analysis (per-test coverage contexts mapped to changed lines) - rejected because it needs
a fresh per-test coverage map for every unit (stale maps silently skip tests, and maintaining them costs a full run),
while a unit-level name/import closure is cheap (about 8 s), conservative, and CI still runs everything.
A static path map only (plugin -> its unit, shared -> all) - rejected because nearly every iterate touches `shared/`
or a doc and would still run all 18 units.
