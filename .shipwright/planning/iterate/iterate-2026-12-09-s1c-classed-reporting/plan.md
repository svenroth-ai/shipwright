Goal: The traceability report lists declared-class tests under their class and under no requirement, and an F11 ratchet keeps the set of classed test ids stable (rename = move, swap refused).
Reason: S1b let tests declare a class but the report still showed them as untagged gaps and a count ratchet cannot see a swap.
Reference: campaign test-binding-classes unit S1c; .shipwright/planning/campaigns/2026-12-09-test-binding-classes-UNITS.md
Affected ACs: FR-01.11.AC150, FR-01.11.AC151
