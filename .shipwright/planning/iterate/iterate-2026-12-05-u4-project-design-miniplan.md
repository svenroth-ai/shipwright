# Mini-plan: u4-project-design (intent pyramid U4)

## Approach
1. Code first (TDD): `lib/intent_draft.py` + `tools/intent_write.py` (draft, confirm), `lib/intent_summary.py` + `intent_render.py --summary`, `verifiers/intent_first_check.py` wired into `project_checks`, design flow scenario tag (`screen_registry`, `design_gate_extras`, `check-design-gates`).
2. Prompts: project skill Step 1b (new reference), Step 4 (page, two dialogs, code-set statuses, split approval by path), Step 6/8, FR-table template with `Capability` + `## Scenario paths`, elicitation order in `shared/requirement-elicitation.md`, design Step 5 tag.
3. Tests: shared (`test_intent_project_phase`), compliance (two briefs through real group P), project (prompt mechanics), design (flow tag).
4. Docs: `hooks-and-pipeline.md`, guide chapter 4.2. Then ADR drop, changelog drop, reflection, F-phases.

## Alternative considered
Agent writes `intent.md` and flips statuses by hand: rejected (the recorded-confirmation rule is the point; hand-set `confirmed` is exactly what F11 and the constitution forbid). Draft/confirm go through code instead.
Group P as the project-phase check: it lives in the compliance plugin and the project skill must not reach into another plugin's scripts; the shared check holds P1-P3 in short form (WARNING), group P stays the full advisory set; the compliance test runs both over the same briefs.

## Risks
- Template header change (8 columns) vs the converged-shape tests: both headers are canonical (`columns_of_canonical_header`); adopt is U5.
- SKILL.md is capped at 300 lines (test): Step 1b and 4 text lives in references.
