# Mini-plan: Tq panel for the tests of shipwright-grade

1. Run `conversion_panel.py` in order: prepare, dossiers, internal, external, finish, check. Each command re-reads the source; nothing is taken from `binding.json`.
2. Commit the sealed `panel.json` under `.shipwright/planning/campaigns/dfp-grade-t0/`.
3. Record all nine acceptance criteria of FR-01.18 as `unchanged`.
4. Change no plugin file, no test file, no shared code, no requirement text and no panel authorization.

Result of step 1: `prepare` found 0 candidates, matching the 0 candidates in the class counts of the earlier inventory unit (370 tests: 48 bound, 308 module-anchored, 14 uncertain). No dossier was built, no voice was asked, no external call was made, and the record is sealed empty.

## Verification (added after the external reviews)

- `prepare`, `dossiers`, `internal`, `external`, `finish` and `check` each exited 0 in the unit worktree; `check` was run again on the committed record and exited 0 ("panel record sound, authorization untouched").
- `prepare --json` printed `{"created": true, "candidates": 0, "eligible": 0, "screened": 0, "ids": {}}` at tree `f864dff43`. `check` does not derive the candidates again, so this line is the run-time evidence; no file under `plugins/`, `shared/` or `integration-tests/` differs between that tree and the unit commit.
- The class order in `shared/scripts/lib/conversion_binding.py` places `uncertain` before `candidate`, so a test that starts the plugin's code indirectly is by rule never a candidate. `binding.json` gives 12 uncertain tests the reason "dynamic reach" and 2 "parameter cases not readable"; all 308 module-anchored tests are anchored statically, none through dynamic reach.
- The authorization block in `panel.json` is provenance: the tool read the authorization at main commit `e4566f50f`. No call was made against it.

Risk: an empty record could hide a classification that shields too much. The class counts are committed in `binding.json`, 12 of the 14 uncertain tests are shielded only by dynamic reach, and tightening the class rules is outside this unit.
