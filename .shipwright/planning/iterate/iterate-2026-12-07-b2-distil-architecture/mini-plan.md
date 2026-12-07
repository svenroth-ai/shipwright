# Mini plan B2

1. `scripts/distil_bullets.py` (maintainer tool, not shipped): find every history bullet (the update list, a
   stray list at the top, bullets between current-state sections); pre-pass in code: delete when the body is a
   duplicate, when a numbered bullet repeats a run's own bullet, when every checkable file and symbol it names is
   gone, or when all covering decisions are superseded or deprecated. Generated artifacts, templates and git
   refs are not checkable.
2. `scripts/distil_agent_doc.py`: prepass, open (batches of 40), verdicts (all or nothing), check (exactly one
   disposition per bullet; with --base also: every kept rule is in today's document and no history bullet is
   left), strip (only with a complete ledger).
3. Judge the rest one batch at a time. A still-true structural fact is `delete` with `absorbed_in: <section>`.
4. For each unaggregated architecture-impact drop that only a removed bullet documented, write an applied inbox
   record (`decision-drops/routing/`), the mechanism the release routing already uses; the release sweep removes
   it once the drop is aggregated.
5. Rewrite the structure sections by hand once; add `## Rules` from the ledger; re-point ADR-088 to ADR-077.
6. Tests in `shared/tests/test_distil_agent_doc.py`.

Risks: a real rule is deleted (ledger with reasons, reviewer sample); a gate reads the removed section
(readers take an absent section as empty; tests for the drift check).
