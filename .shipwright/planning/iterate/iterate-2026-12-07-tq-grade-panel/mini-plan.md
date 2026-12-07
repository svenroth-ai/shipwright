# Mini-plan: Tq panel for the tests of shipwright-grade

1. Run `conversion_panel.py` in order: prepare, dossiers, internal, external, finish, check. Each command re-reads the source; nothing is taken from `binding.json`.
2. Commit the sealed `panel.json` under `.shipwright/planning/campaigns/dfp-grade-t0/`.
3. Record all nine acceptance criteria of FR-01.18 as `unchanged`.
4. Change no plugin file, no test file, no shared code, no requirement text and no panel authorization.

Result of step 1: `prepare` found 0 candidates, matching the 0 candidates in the class counts of the earlier inventory unit (370 tests: 48 bound, 308 module-anchored, 14 uncertain). No dossier was built, no voice was asked, no external call was made, and the record is sealed empty.

Risk: an empty record could hide a classification that shields too much. The class counts are committed in `binding.json`, 12 of the 14 uncertain tests are shielded only by dynamic reach, and tightening the class rules is outside this unit.
