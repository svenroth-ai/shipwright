# Mini-plan U6a1: RTM rework (rows by capability, one honest status)
Goal: the requirements traceability matrix (RTM) becomes a one-page, plain-words view; `test-traceability.json` carries each FR's capability and scenarios; the contract gate sees a minor bump (fixture 4.0 -> 4.1); the WebUI reader keeps working.
1. Manifest: `Requirement.capability`; collector reads the FR table's Capability cell and the `## Scenario paths` tables; two OPTIONAL node keys `capability` + `scenarios` (omitted when empty); schema + new frozen fixture `test-traceability-4.1.json`; `schema_version` stays the integer 4 (the reader checks the major), the fixture's minor moves.
2. RTM: new leaf modules `_rtm_capability_view` (rows, status, verdict, attention list, table grouped by CAP then FR, title only <= 80), `_rtm_status` (event + triage lookups moved out), `_rtm_timeline` (per-FR folded `<details>`, newest 10, event anchors once). `rtm_generator` keeps only the legacy fallback + wiring (764 -> 355 lines).
3. One status instead of COVERED next to MISSING: layer coverage folded into the status (a required layer with NO tagged test is named; tagged-but-unrun is not a gap).
4. Test Evidence links only to events the RTM still carries (`shown_event_ids`).
5. Tests: rewrite the RTM column tests (status words instead of glyph columns), new view test (24 FR x 9 CAP summary < 60 lines, no paragraph in any cell), collector test, contract-gate additive test over 4.0, schema test.
6. Docs: guide, hooks-and-pipeline, glossary; new AC FR-01.10.AC18.
Tests: compliance plugin root + shared requirement-model tests; WebUI `readTraceabilityIndex` probed on the real regenerated manifest (read only).
