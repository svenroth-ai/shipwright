# Mini-plan: U5 adopt writes intent (assumption only)

Goal: `/shipwright-adopt` also derives the product intent (purpose, non-goals, capabilities, key scenarios) and writes it to `.shipwright/planning/intent.md`, every element `assumption`; the FR table gets the stored `Capability` column and `spec.md` a `## Scenario paths` table; each element comes with a plain question "is it meant to be like this?". Done when: adopt on a fixture repo yields intent.md all assumption; a mixed confirmed/assumption file passes gate P.

Files:
- `adopt/scripts/lib/intent_enrichment.py` (new): validation of the optional `intent` block of enrichment.json + loader for the shared `intent_parser` that leaves adopt's own `lib` untouched.
- `adopt/scripts/lib/intent_artifacts.py` (new): `plan_intent` (before spec: builds the doc, stamps `capability` on features, builds scenario paths), `finish_intent` (after spec: writes intent.md via shared `format_intent`, questions file, counts into derived-catalogue.json). Existing intent.md is never rewritten; ids reused by name/text.
- `enrichment_schema.py`: calls the validator when the key is present (block stays optional).
- `spec_table.py`: Capability column when features carry `capability`; `render_scenario_paths`. `spec_document.py`: passes scenario_paths.
- `generate_adoption_artifacts.py`: 7 lines wiring (file is grandfathered at 716).
- docs: step-b8 reference (prompt/schema), SKILL.md, step-h handoff, hooks-and-pipeline, guide; spec FR-01.13 AC09; changelog drop.
Tests: adopt unit tests (19) and integration test running the real adopt CLI + `run_audit --only P` on a fixture, plus mixed confirmed/assumption.
Risks: (1) `lib` package collision (ADR-045) when loading the shared parser; handled by swapping `lib` entries during import and a test that adopt's lib survives. (2) writing over confirmed intent: never; existing file untouched. (3) invented prose: no block, no file.
Alternative approach considered: reuse the shared parser by plain import (rejected: binds the wrong `lib`).
