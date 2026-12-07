# Mini-plan: T0 inventory of shipwright-grade

1. Run the five conversion tools against `plugins/shipwright-grade/conversion_definition.json` and keep their output as data under `.shipwright/planning/campaigns/dfp-grade-t0/` (inventory, coverage, pins, weight, binding).
2. Classify the instruction-text sections, record the truth table (two questions over target and enrichment) and the list of program calls in the inventory data file; re-run the inventory command so it re-pins and verifies the file.
3. Write the findings file with one disposition line per finding (all `later` until the operator answers the gate document), the promise list in plain words and the measurement before the conversion.
4. Record all nine acceptance criteria of FR-01.18 as `unchanged`.
5. Change no plugin file, no shared code, no requirement text and no panel authorization.

Risks: a finding claimed without evidence misleads the gate decision, so each cites a file and line or an offline probe. The pin search runs only the plugin's test folder; what it misses is recorded as a finding instead of editing the tool output.
