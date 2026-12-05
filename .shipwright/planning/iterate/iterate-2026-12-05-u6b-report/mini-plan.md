# Mini-plan: U6b intent report (dashboard page one + intent-report.json)

Goal: the compliance dashboard opens with a page of at most 40 lines (grade line that states its own contradiction, one row per capability with scenarios proven / FRs covered / open gaps); the other blocks are folded and build notes are the footer; the same numbers are written as `intent-report.json` in a published shape that a contract reader returns.

Work:
1. `lib/intent_report.py` (model, no markdown): computes grade block (contradiction by code), capability and scenario rows from the RTM's own `build_rows`, counts, validation against `shared/schemas/intent_report.schema.json`, writer.
2. `lib/_intent_report_render.py`: page-one lines under a line budget (attention list shrinks first, then the table keeps only gap rows), folds, footer. `lib/_dashboard_top.py`, `lib/_dashboard_legacy.py` keep `compliance_report.py` from growing (bloat baseline).
3. `compliance_report.render` returns text and report; `generate_file` writes dashboard and report (removes a stale report when no intent).
4. `shared/contracts/compliance.py`: `read_intent_report`, `validate_intent_report`, `intent_report_schema_path`, constants.
5. Snapshot lists: `INTENT_REPORT` added by hand to `DERIVED_SNAPSHOTS`, not to `RESTORABLE_SNAPSHOTS`; best-effort carry across merge; gitignored (canon template + framework block); `compliance_refresh.EXCLUDED` with reason (the seven-file refresh set is the operator's pin and is not widened).
6. Docs: `hooks-and-pipeline.md` section and snapshot lists, guide report table. spec: FR-01.10 AC20.

Tests: unit tests for grade line / thresholds / budget (1 to 100 capabilities) / schema / determinism; real-repo test (page one <= 40, json validates); contract round trip; drift test that both lists name the report as decided.
Alternative approach considered: widen the seven-file refresh set so the report is committed on the default branch - rejected because the set is pinned by the operator and widening ripples into release traces (U6c).
