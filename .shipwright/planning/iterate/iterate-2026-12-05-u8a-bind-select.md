# Iterate Spec: u8a-bind-select

- **Run ID:** iterate-2026-12-05-u8a-bind-select
- **Type:** feature
- **Complexity:** medium
- **Status:** draft

## Goal
Bind the existing end-to-end tests to the key scenarios of `intent.md` with a `scenario("SCN-xx")` pytest marker, and give a change a selection of the scenarios it can reach: at most 2 scenarios and 5 minutes of test time (brief section 7, "Selection"). The selection is code (tested, `--json`, documented exit codes). The unit measures it on the last 20 merged iterates and reports the result as it is.

## Acceptance Criteria
- [ ] FR-01.11/AC103: the selection lists the scenarios a change can reach, ranked by closeness, takes at most 2 and at most 5 minutes, names what it left out and why, and takes none (saying why) when the changed files cannot be worked out.
- [ ] FR-01.11/AC104: the binding check fails on a scenario with neither a bound test nor a stated reason, a bound test of a scenario that is not in the intent, a malformed mark, a bound scenario without a measured run time, and a scenario that is bound and listed as unbound.
- [ ] FR-01.11/AC105: the history measurement prints, per recent squash-merged change, the scenarios reached, taken, left out, the minutes and whether the target holds; a timing run refuses the minutes of a red run.
- [ ] Unit spec Done-when: selection picks <=2 scenarios and <=5 min on each of the last 20 iterates. Pinned by the measurement table in the unit report (`measure_scenario_selection.py history`), not by a unit test: the table is the evidence, the cap makes the first half true by construction, so the report also states how many iterates reach MORE than 2 scenarios.

**Pre-build AC record (Step 2a):** see `ac-record.jsonl` of this run.

## Spec Impact
- **Classification:** modify
- **MODIFY:** FR-01.11 gets AC103 to AC105 (scenario selection, binding check, measurement).
- **ADD:** none. **REMOVE:** none.

## Out of Scope
- Wiring the selection into F0 or into the release suite: U8b and U8c bring the harnesses the release suite needs; running 2 scenarios inside F0 is a decision for after the measurement.
- New scenario tests: SCN-01, SCN-02, SCN-09 (U8b, U8c), SCN-12, SCN-13, SCN-15, SCN-17 and SCN-14 (unattended overnight run, hard to test) stay unbound with a stated reason in the config. SCN-11 stays unbound: Codex is being removed, the Codex bundle is not extended.
- The `intent.md` file itself (confirmed elements): read, never changed.

## Design Notes
No UI. One mark (read from source by AST, nothing is imported), one reach computation (names followed hop by hop through the code that names a file, the same reading as F0's unit selection), one pure decision (cap, budget, ranking) and a thin CLI. The measured minutes live in `shared/config/scenario_selection.json`; `--check` fails when a bound scenario has none.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `pytest.mark.scenario("SCN-nn")` in a test file | `scenario_index.marks_in` (AST), pytest (marker registered in every pytest config that registers `covers`, except shipwright-changelog's, which the golden lock freezes and which carries no marked test), F11 test-tag gate (`_tag_binding_py`) | Python source |
| `shared/config/scenario_selection.json` | `select_scenarios.py`, `measure_scenario_selection.py` | JSON |
| `select_scenarios.py --json` | later: F0 / the release suite (U8b, U8c) | JSON, schema 1 |
| `intent.md` scenarios | `select_scenarios.py --check` via `lib.intent_parser` | markdown (read only) |

Round-trip probes: marks -> `bind` -> `--check` on the real repository (`test_scenario_bindings_real.py`); a throw-away git repo drives the CLI, the check and the history replay (`test_scenario_select_cli.py`); the test-tag gate digest equals with and without the mark (`test_tag_binding_scenario_mark.py`).

## Confidence Calibration
- **Boundaries touched:** the four above.
- **Empirical probes run:** the real repo `--check`; the CLI on a throw-away repo for exit 0, 2, 3, 5; the history replay on the last 20 real merges of origin/main; every bound scenario run green natively on Windows with its wall time recorded (the golden tests are not bound, so no WSL-only test is timed).
- **Test Completeness Ledger:** see the F5 block of this run.

## Verification (medium+)
- **Surface:** cli
- **Runner command:** `uv run shared/scripts/tools/select_scenarios.py --json`
- **Evidence path:** `.shipwright/planning/iterate/iterate-2026-12-05-u8a-bind-select/measurement.md`
