# Iterate Spec: u8c-pipeline-harness

- **Run ID:** iterate-2026-12-06-u8c-pipeline-harness
- **Type:** feature
- **Complexity:** medium
- **Status:** draft

## Goal
Make two more key scenarios of `intent.md` executable without a long run, and make the whole set a gate of Shipwright's own release (brief section 7 and unit U8c): SCN-02 (a described product goes through every phase to a running app) as a simple-pipeline harness under 10 minutes; SCN-09 (fresh machine, one install command, the setup check says ready) as an install harness in a throw-away HOME that never touches the real plugin cache or the network; and the release suite (one test per scenario, under 30 minutes, deterministic over 3 runs) wired into `release.py prepare`.

## Acceptance Criteria
- [ ] FR-01.01/AC40: the simple-pipeline scenario (one screen, two requirements, no model) goes through project, design, plan, build, test, release notes and hosting in order through the real orchestrator and phase gates; the built app is served locally and shows both requirements; the trace equals the committed golden trace on every run; under 10 minutes; no network; a built app that fails its smoke test stops the run at the test phase.
- [ ] FR-01.23/AC10: the installer and the setup check run for real on a simulated fresh machine (empty HOME, clone path with a space, a PATH of stand-ins): ready at the end, the shortcut starts Claude Code with every plugin, a missing tool is named and nothing is installed, a missing uv is installed for the rest of the run, nothing touches the real cache, profile or network.
- [ ] FR-01.10/AC25: in Shipwright's own repository `release.py prepare` runs one test per key scenario first, offline and without secrets, and stops before anything is written when a scenario is red, ran past the 30-minute deadline, the bindings disagree, or the suite cannot run, naming each scenario that is not green; the operator can release anyway only with a recorded reason; a project without the suite is prepared as before.
- [ ] Unit spec Done-when: SCN-02 < 10 min; whole suite < 30 min, deterministic over 3 runs. Pinned by the measurement in `measurement.md` of this run (`run_release_suite.py --json`, three consecutive runs), and by `test_the_run_stays_inside_the_ten_minute_budget...` for the 10 minutes.

**Pre-build AC record (Step 2a):** see `ac-record.jsonl` of this run.

## Spec Impact
- **Classification:** modify
- **MODIFY:** FR-01.01 gets AC40 (simple-pipeline scenario), FR-01.10 gets AC25 (release suite gate), FR-01.23 gets AC10 (install scenario).
- **ADD:** none. **REMOVE:** none.

## Out of Scope
- SCN-10: U8a bound it to the audit cross-check tests (group I) and `scenario_selection.json` measures them; the task's "SCN-10 test if U8a found none" does not apply, no test is added.
- SCN-01 (the iterate golden-trace harness) is U8b, in parallel. SCN-14 (unattended overnight run) stays unbound on purpose; SCN-11 (Codex) is not extended; SCN-17 (marketplace update) stays unbound, its reason is refreshed.
- A model-written phase output: the 10 h run stays on demand. The simple pipeline proves the phase chain, the gates and a running canned app, not the model.
- Wiring the per-change selection into F0.
- `intent.md` (read only) and the changelog skill's prose (frozen by the golden lock): the new flag and stop reason are documented in `docs/hooks-and-pipeline.md` and `docs/guide.md`.

## Design Notes
No UI. Test support lives in `shared/testkit/` (`pipeline_scenario.py`, `install_scratch.py`, standard library plus the testkit). The suite runner `shared/scripts/tools/run_release_suite.py` is code (tested, `--json`, exit codes 0/1/2); `plugins/shipwright-changelog/scripts/lib/release_suite_gate.py` runs it as a process like the drift sweep and decides stop or go. The gate is applicable only to a project that has `shared/config/scenario_selection.json`.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `run_release_suite.py --json` | `release_suite_gate.run` (changelog plugin), the maintainer | JSON, `suite_version` 1 |
| `release_suite_gate` (`release_suite` in the run state and the prepare JSON) | the later release steps (run state), the operator (notices) | JSON |
| `scenario_selection.json` (`release_suite.budget_minutes`, `minutes`, `unbound`) | `run_release_suite.py`, `select_scenarios.py`, `release_suite_gate._budget` | JSON |
| `integration-tests/golden/scn02_simple_pipeline.trace.json` | `test_scenario_simple_pipeline.py` | JSON |
| orchestrator CLI (`single-session-next/apply`) | `pipeline_scenario.py` | JSON on stdout |
| `scripts/install.sh`, `verify-setup.sh` stdout, `.bashrc` block | `install_scratch.py` tests | text |

Round-trip probes: the real suite run end to end three times (`measurement.md`), the real orchestrator CLI per phase (the harness), the real installer scripts on a scratch machine, the gate against the real tool through the real runner (`test_release_suite_gate.py`, real-tool case).

## Confidence Calibration
- **Boundaries touched:** the six above.
- **Empirical probes run:** see the F5 block and `measurement.md`: three full suite runs (statuses and minutes), the broken-app negative run of SCN-02, the installer on a machine without claude and git, with and without uv, under a Windows-bare bash (the first harness version reached the real network through Git's `bin/bash.exe` launcher; found and fixed by the probe).
- **Test Completeness Ledger:** see the F5 block of this run.

## Verification (medium+)
- **Surface:** cli
- **Runner command:** `uv run shared/scripts/tools/run_release_suite.py --json`
- **Evidence path:** `.shipwright/planning/iterate/iterate-2026-12-06-u8c-pipeline-harness/measurement.md`
