# Review refresh after a squash or merge (dfp-generator G2)

Run: iterate-2026-12-03-g2-review-refresh. Spec: sub-iterate G2 of campaign dfp-generator; brief rev 6, section G2.

## Decision
`lib/review_attestation.py` keeps its rule and now exposes `review_states` (current, stale or missing for each of spec, code and doubt) from the same evaluator `attest` uses. `tools/review_refresh.py refresh` reports them with the files that made a review stale, an evidence line when a rewritten history carries the reviewed code, and the record line only where the reviewed code is unchanged (or only `docs/` moved). `commit` previews the record on a temporary commit object; `--write` commits only `reviews.json`.

## External-Plan-Review-Findings
| Finding | Disposition |
|---|---|
| Evidence predicate unclear for a squash (openai, high) | accepted-and-fixed: exact tree equality, or "no code file differs; N non-code paths differ" listing them; a descendant head gets no squash line |
| Share the per-review evaluator, test simultaneous failures (glm, openai) | accepted-and-fixed: one evaluator; fixture with spec stale, code and doubt missing |
| Temporary index failure modes, dirty real index, hooks (glm, openai) | accepted-and-fixed: unconditional cleanup, test with an unrelated staged file, hook-refusal test |
| Command quoting (glm, openai) | accepted-and-fixed: per-argument POSIX quoting, test with spaces and a semicolon |
| `--write` contract (glm, openai) | accepted-and-fixed: preview vs real commit stated in the docstring and plan |

## Architecture Review
External: glm approve, openai revise (a mode of the attested tool instead of a new tool: rejected-with-reason, the brief names `refresh` and `commit` and `review_attested.py` keeps its one-line contract that 3f-bis parses). Internal (architecture-internal-reviewer): approve; medium findings folded in: re-bind lines only for stale rows with unchanged reviewed code, no line for a missing review, the attestation derived from the per-review states.

## Internal Plan Review (opus-plan-reviewer)
High: a printed pass line could approve changed code. accepted-and-fixed: no record line where code changed or no pass exists; `next_step` instead. Medium/low folded in: a line names a missing `--model-tier` instead of printing an invalid placeholder as complete; the record path comes from the layout module; unsafe run id is exit 2; `files_error` when the diff fails; `hash-object --path`; doubt branch tests; hook-refusal test; docs note.
