# The conventions document states the rules in force (agent-docs B3)

Run: iterate-2026-12-07-b3-distil-conventions. Ledger (one line per removed bullet):
`../iterate/iterate-2026-12-07-b3-distil-conventions/disposition-ledger.jsonl`.

## What happened to the 319 Convention Updates bullets

| Decided by | Disposition | Count |
|---|---|---|
| code (pre-pass) | delete | 33 |
| model | delete | 177 |
| model | rule (65 rule lines) | 103 |
| model | constitution (2 proposals) | 6 |
| model | check | 0 |

The brief counted 302; the list had grown to 319. The pre-pass decided 34; one of them was the only written trace
of a B2 delete and carries a checked `carrier` as a judged row. Judging took 8 batches of at most 40 bullets, read
by the unit's own model: no subagent classified and nothing was sent outside for classification.

Check, from the repository root:
`uv run scripts/distil_agent_doc.py check --doc conventions.md --section "Convention Updates" --ledger <ledger> --base 66dcabf35`

`conventions.md` went from 359,324 to about 260,000 bytes. The 80,000-byte ceiling is reached only in B4: the
untouched Learnings list is about 236,000 bytes.

## What counts as a rule here

A bullet survived only as a line someone changing this repository could break that CLAUDE.md, the generated profile
block, a skill reference or the enforcing check does not already say. The lines sit under `## Rules`, where a release
appends answered notes (they land under its last subsection, "Added at release").

## Constitution proposals (collected, not applied; one answer at the end of B4)

1. Show that a test written for a defect fails with the defect put back before trusting it green.
2. Check a claim taken from a card, decision record or document at its source before relying on it.

Both lines stand in `conventions.md` marked "(pending constitution answer, end of B4)".

## Merge attributes of this repository (both overrides of ADR-191)

ADR-191 gave `architecture.md` and `conventions.md` `merge=union`. This repository now overrides both with a later
`merge=text` line: B2 did it for `architecture.md` (its decision record omits this), B3 for `conventions.md`.
Reason: nothing appends dated lines to either document any more (notes go to the doc inbox, the finishing check
refuses new dated lines), so union would only combine two edits of one rule silently, or bring back a line the other
side removed. The union lines stay because the iterate self-heal appends them again otherwise. Releases still add rule
lines, one release at a time. Managed repositories are unchanged; the consumer template stays a question for B4.

## Correction to B2's record

B2 added three maintainer scripts (`scripts/distil_agent_doc.py`, `distil_bullets.py`, `distil_refs.py`), not two.
B4 removes all three together with their two tests.

## Other

- One pointer in Learnings named the replaced ADR-019; it now names ADR-020, which states the same lesson. No other
  byte of Learnings changed.
- One pending convention-impact drop (a4-adr-retention) was documented only by a removed bullet; it has an applied
  record under `decision-drops/routing/`.
- No architecture.md edit (F2): no route, component, schema, service or write surface changes.
- Many held runs of `conventions-only-carriers.jsonl` are written about only in Learnings; B4 has to carry them.

## Architecture Review

External: glm `approve`, openai `revise`. openai proposed dropping the merge attribute "and use ordinary Git merges":
rejected, because the attribute is what restores the ordinary merge in place of the existing union merge.

## Internal Architecture Review

`approve`. Conditions: state the reason for the attribute (above); rules need evidence (the plan reviewer checked each
rule against the code); `check` collect-only (no `check` disposition used); nobody keeps the rules true after this unit
beyond the doc inbox and review.

## Internal Plan Review

Medium. All findings accepted and fixed: two rules overstated the code (action pinning test, main-root resolution),
four smaller wordings, six ledger pointers, seven deletes that dropped a live rule (six now in a rule line, one
points at the docstring that states it).

## External-Code-Review-Findings (plan and code passes: all four voices `revise`)

| Finding | Disposition |
|---|---|
| Delete gate should be machine-verified with a named carrier for every delete | rejected-with-reason: carriers are enforced for the held runs; a per-delete carrier does not exist for records of finished work, reviewers sample instead |
| Merge attribute conflicts with releases still adding rule lines | rejected-with-reason: releases are one at a time; the attribute is about dated appends and silent combination |
| Generated block and Learnings preservation not checked by the new tests | rejected-with-reason: the block is pinned by `test_conventions_md_carries_the_current_rendered_block`; Learnings was compared byte for byte in this run and is removed by B4 |
| No test proves one disposition per bullet | rejected-with-reason: `check --base` proves it (command above); a repository test would depend on the base commit and on a ledger that is closed after this unit |
| Constitution proposals need a named destination | accepted-and-fixed (section above, marked lines) |
| `.gitattributes` comment claims Learnings is closed | rejected-with-reason: held by the finishing check since B1 |

## Self-Review

All seven items pass; record: `self-review-payload.json` in the iterate folder.

## Confidence Calibration

| Probe | Finding |
|---|---|
| Ledger against the base document (`check --base`) | one dead pointer (ADR-019), fixed; then none |
| Generated block, Learnings, Contributing compared byte for byte with the base | none |
| Release routing, bullet and shape tests against the new document | none |
| Rules read against the code by an independent reviewer | two overstated rules, fixed |

Not probed: WebUI end-to-end tests; whether each of the 210 deletes is right (about 120 sampled by the plan reviewer, 128 by the code review round with none wrong).

## Review round after the first push (code and doubt reviewers)

| Finding | Disposition |
|---|---|
| The note above the Learnings list still asked for dated lines | accepted-and-fixed: the list is declared closed, new notes go through `write_doc_bullet.py`; the list entries are unchanged, so Learnings now differs from the base in that note and the one pointer |
| The document test missed dated lines under a `###` subsection | accepted-and-fixed: the whole slice from `## Rules` to `## Learnings` is checked; shown red with three planted line shapes under `### Tests` |
| The size-cap rule contradicted the constitution | accepted-and-fixed: the bloat-exception path is part of the rule |
| Ledger carriers and reasons; the two lib-collision traps were lost | accepted-and-fixed: traps are one Scripts rule; rows 15, 19, 213, 223, 224, 250 and 265 corrected |
| Six wording points (low) | accepted-and-fixed; the line repeating the constitution on overrides was removed |
