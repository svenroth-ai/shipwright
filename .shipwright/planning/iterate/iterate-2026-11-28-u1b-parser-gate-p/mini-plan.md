# Mini-plan: U1b intent.md parser, Scenario paths parser, advisory audit group P

Goal: read intent.md and the AI-owned links and report disagreements, advisory only.

Files:
1. `shared/scripts/lib/intent_parser.py` (new): `parse_intent`, `read_intent`; structural rules raise ValueError (front matter, sections, unparseable lines, id kind, duplicates); semantic rules stay with the schema. The test-local reference parser moves here; `test_intent_schema.py` imports it.
2. `shared/scripts/lib/scenario_paths.py` (new): `parse_scenario_paths`, `collect`.
3. `_fr_table_columns.py`, `_fr_table_row.py`, `fr_table_reader.py`: additive `capability_cell` / `capability_from_named_col` by header name.
4. `plugins/shipwright-compliance/scripts/audit/group_p.py` (new) + `_registry.py` + `audit_detector.py` (letter P in the default set): P0 parses, P1 one CAP per FR, P2 CAP has an FR, P3 CAP has an SCN via paths, P4 real FRs in paths, P5 real SCN ids, P6 information (counts, longest sentence). No P finding fails. No intent.md: every check skips "not applicable".
5. Tests: `shared/tests/test_intent_parser.py`, `plugins/shipwright-compliance/tests/test_audit_group_p.py`, the four default-set pins updated to include P.
6. Docs: `docs/hooks-and-pipeline.md` (new section), `docs/guide.md`, compliance SKILL.md, ADR, changelog drop.

Capability-move decision (campaign follow-up on U1a): a move is AI-owned bookkeeping; no change-history or drift entry. The move is observed through P2/P3 coverage. Revisit digesting filled values in U2b.

Alternative considered: fold the P rules into group I or an F11 verifier. Rejected: group I is FR hygiene over spec text only and F11 is a per-run gate; this is a repo-wide coherence report.

Risks: P in the default run changes pinned group sets in 4 tests (updated); `compliance_lifecycle.ALL_GROUPS` unchanged on purpose.
