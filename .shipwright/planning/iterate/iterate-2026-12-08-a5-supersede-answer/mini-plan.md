# Mini-plan: A5, a decision drop answers two questions

## Change
The decision-drop writer refuses a drop unless the caller answers both:

- `--supersedes ADR-NNN[,ADR-NNN] | none`
- `--kind decision | finished-work`

The refusal happens before anything is written. It names every missing answer at once, points at the
in-force index to find candidates, says `none` is valid, and quotes the retention rule.

## Design
1. New module `shared/scripts/lib/adr_answers.py`: answer validation, the refusal text, and the
   release-side status line. The writer and aggregator are near their size limits.
2. Drop JSON: `kind` always; `supersedes` (array, unchanged) when there are targets, else
   `supersedes_none: true`. A separate key for "none" keeps an older aggregator able to fold the drop
   (it rejects an empty or non-array `supersedes`). Both new keys join the idempotency key and the schema.
3. `finished-work` together with targets is refused: replacing a decision is a decision, and the
   target would leave the in-force index with no successor in force.
4. Release: a `finished-work` drop gets `- **Status:** deprecated` under its heading. Full text stays in
   the log; the in-force index already hides retired statuses. A drop without `kind` folds as a decision.
   An unknown `kind` value keeps the drop and reports it, like a bad `supersedes` list.
5. Finalize bundle: `decision.supersedes` and `decision.kind` become required payload keys, checked
   before any sub-tool runs.
6. Instructions: iterate F3 reference (both examples), finalize-bundle reference, guide, pipeline reference.
7. Remove the live-index 80,000-byte assertion from the retention repair test (spec).

## Tests (red first)
Refusal with nothing written (missing supersedes, missing kind, `none` mixed with ids, finished-work with
targets); `none` and a real target accepted and recorded; finished-work folded with its text and absent
from the in-force index; a drop without the keys aggregates as a decision; unknown kind kept; bundle
payload without the answers rejected before any subprocess; round trip writer to aggregator to index.

## Not changed
`write_decision_log.py` (plan, build, deploy), whether an answer is right (review), the F11 ADR check.

## Risk
Every caller of the writer must pass the answers. One caller is harness code of a converted plugin that is
frozen by hash and needs operator approval before it can change.
