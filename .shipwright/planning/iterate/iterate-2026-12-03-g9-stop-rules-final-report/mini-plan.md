# Mini-plan: G9 stop rules, fix-wave checker, closure and final report

Run: iterate-2026-12-03-g9-stop-rules-final-report. Campaign dfp-generator unit G9. FR-01.11; new ACs AC94 to AC96.

## Goal
One command (`conversion_wave.py stop|check|closure|final`) and five small modules: the stop function, the wave checker (with the enforcement baseline and probe records), the closure check, the final report renderer, and a git collector that feeds the checker with facts read from the repository.

## Approach
1. `lib/conversion_stops.py`: `evaluate(observation)` over plain facts, one condition per source rule (P7 stop 2, P9, red twice released with dependents, T1/Tp red, P17a unclear, record kind / unlisted exempt, AC outside scope, lock trip with exactly the authorized changes). Unknown observation keys are refused.
2. `lib/conversion_baseline.py`: enforcement baseline membership of a weight entry (required checks, verify_local guards, hooks, constitution gates, CODEOWNERS, the freeze test's REQUIRED set parsed with ast), execution points (only a CI job and a local guard can be replaced by a promise test), probe records.
3. `lib/conversion_wave.py`: `check(change, ctx)`; ties every moved frozen file / lock entry / delta to the unit's own gate-approved id, requires the unit's ac-at-start change/remove item, refuses removals per the rules, bloat baseline (drop stale, no new, never raise), 300-line cap, docs updated. Conditional rows fall back to `later`.
4. `lib/conversion_wave_collect.py`: facts from git (moves via the freeze lock and the promise lock, deltas, removals, bloat before/after, file lines, docs, AC items).
5. `lib/conversion_closure.py` + `lib/conversion_final.py`: closure over G3's findings reader and the decisions file; savings records (two measurements, removals); the plain-language report asking only for the orphan list.
6. `tools/conversion_wave.py` CLI; docs section in `docs/plugin-conversion-rules.md`; short pointer in the gate-hold reference.
7. Tests: one per stop condition, wave checker (with and without cited id, baseline removal without probe), closure, final report, collector, CLI end to end.

## Decisions taken (brief is normative; gaps resolved here)
- The stop function reads facts, it does not gather them; the orchestrator or runner assembles the observation. A fact the caller leaves out cannot stop anything: stated limit, the CLI fills scope, required files and approved ids from the definition and the record.
- A lock or REQUIRED change is authorized only inside a wave unit and only when it cites a gate-approved id; in every other unit a lock trip stops. Every fact of the stop observation must be present (fail closed).
- Which checks are required is host configuration: unnamed, every ci.yml job counts as required (fail closed).
- A probe record is checked for shape and for naming the row's test; that the named run really was red cannot be checked by code (stated limit).
- Weight rows found after gate 1 are not in the decisions file: `later` by default, listed in the report, never removed.

## Risks
- The collector reads moves at file granularity (the freeze lock's own granularity). Field-level trace moves are the stop function's input, not the checker's.

## Done when
The tests above pass; ruff, verify_local, F0 and F11 green.
