# Mini-plan: U6a2 test-evidence merge

Goal: test-evidence.md keeps its path and provenance header and carries a per-requirement drill-down plus the real full-suite runs; the per-event "Test Progression" table (a copy of the RTM timeline) is dropped.

Work:
1. `_test_evidence_drilldown.py`: one row per requirement from the RTM's own `build_rows` (status, tests passing, skip-aware Result, unit/integration/e2e layer state, event count linking into the RTM history, Last verified link). `layer_cells` added to `_rtm_layer_columns`.
2. `test_evidence.py`: `_test_progression` becomes `_summary`; the synthesised Full Suite Runs table lists only events from `_latest_suite.full_suite_events` (>= half of the largest run).
3. Readers inventoried: nothing reads the body; path and header are kept, so all stay green. Pinned by a shared inventory test plus a generator round-trip test.
4. Docs: `hooks-and-pipeline.md` section with the reader inventory and the conditions for dropping the file later; guide, compliance_report description.
5. spec.md: FR-01.10 AC19.

Tests: test_test_evidence (drill-down), synthesis (real full suites only), usability (link now from Last verified), readers tests.
Alternative approach considered: drop the file now and tolerate absence in the WebUI first - rejected because the WebUI is out of scope and its e2e seeds the file.
