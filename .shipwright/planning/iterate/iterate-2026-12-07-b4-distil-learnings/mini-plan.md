# Mini-plan: B4

## Approach
1. Distillation: 601 learnings judged by the runner in 15 batches of 40 with `distil_agent_doc.py` (no fan-out, nothing sent outside). Final counts, after all reviews: 425 deleted, 151 folded into 77 rule lines under `## Rules`, 1 into a rule line waiting for a tool, 24 into 3 constitution proposals marked pending. Ledger check passed against the base. Of 40 held runs the list still named, 37 got a carrier (their own iterate spec or ADR, opened and compared); the other 3 sit in rows kept as rules.
2. Gates: `check_agent_doc_budget` and `check_agent_doc_shape` read `pending()` inbox notes (new against the merge base by text), not the document sections. The closed-list refusal (`new_dated`) stays. Dead functions (`over_budget`, `new_over_budget`, `non_canonical`, `new_non_canonical`, `fold_named`) and the `--since` flags are removed.
3. `render_architecture_rules.py`: first placement before `## Rules` or an old list heading.
4. Ceiling: `agent_doc_ceiling.blocking: true` in this repository's iterate config; `shared/tests/test_agent_docs_this_repo.py` runs the tool, so CI enforces it. No F11 verifier: the loader plus the CI test cover it.
5. C2 follow-ups in the loader text (third exit-2 cause, the mode flags are the operator's, what the check can and cannot guard) and the error hint "pass a mode flag" removed.
6. Profile rule `bloat-baseline-discipline` aligned with the constitution (raise only with an exception ADR) and re-rendered. Two B3 ledger rows get the right carrier.
7. `merge=union` for managed projects: unchanged. Their lists stay until they remove them, the self-heal only adds lines and cannot take the driver back from an existing repository, and the brief does not put it in this unit. A triage card records it.

## Tests
`shared/tests/test_agent_doc_gates_old_lists.py` (customer project with long and odd old entries, forward and full mode, F11 wrappers, byte-identical documents, rules block placement), updated gate tests, the repository-state test.

## Alternatives considered
- Delete both checks: rejected. A note written by hand or by an old plugin would no longer be held to the limit, and the closed lists would grow again through a union merge.
- Keep judging list content forward-only: rejected. It fails a customer for rewording an old line, and the lists are closed.
