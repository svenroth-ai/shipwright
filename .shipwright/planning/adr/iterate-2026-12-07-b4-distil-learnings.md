# The dated lists are gone and the size ceiling is required here (agent-docs B4)

Run: iterate-2026-12-07-b4-distil-learnings. Ledger (one line per removed bullet):
`../iterate/iterate-2026-12-07-b4-distil-learnings/disposition-ledger.jsonl`.

## What happened to the 601 Learnings bullets

| Decided by | Disposition | Count |
|---|---|---|
| code (pre-pass) | delete | 5 |
| model | delete | 420 |
| model | rule | 151 |
| model | constitution (1 new proposal) | 24 |
| model | check (waits for a tool, card trg-71bbdb84) | 1 |

The brief counted 578; the list had grown to 601. Judging took 15 batches of at most 40, read by the unit's own
model: no subagent classified and nothing was sent outside for classification. `check --base 4471588b1` passed
with the three one-time scripts, which this unit then removed (they are in git history at that base).

B2's `conventions-only-carriers.jsonl` lists 51 held runs. 11 were no longer named by the document when B4
started (B3 dealt with them). Of the 40 the Learnings list still named, 37 sat in deleted bullets and got a carrier
(their own iterate spec or decision record, plus one script), each opened and compared with the removed note; the
other 3 sat in bullets kept as rules, and each has its own iterate spec.

Sizes: `conventions.md` from 260,111 to about 35,000 bytes, `architecture.md` unchanged by this unit.

## Decision: the finishing checks judge notes, not documents

`check_agent_doc_budget` and `check_agent_doc_shape` read the notes waiting in the doc inbox. What a document
already holds is not judged, so a customer project with the old lists is never failed for them and nothing there is
rewritten. The refusal of a new dated line in one of the three lists stays. Rejected: deleting both checks (a note
written by hand would be unlimited and a union merge could refill the lists); judging list content forward-only
(fails a customer for rewording an old line).

Gap, accepted: an undated line added by hand to a closed list is no longer judged (before, only if over 600
characters). Refusing a new over-long line there was looked at again after review and not taken: it can fail
content a project already has (a reworded old line, a dated line that lost its date, a document absent at the
base), and AC128 says only waiting notes are held to the length rule. Removed CLI flag: `--since` on both tools;
no caller in this repository or its shipped prose.

## Decision: the ceiling is blocking here, at the loader and in CI

`agent_doc_ceiling.blocking: true` in this repository's iterate config, and a repository test runs the tool, so a
document over 80,000 bytes also fails CI. No finishing verifier. The shipped default stays report only.
`decision_log_index.md` is at 65,413 bytes: releases grow it, and the test will say when it needs trimming.

## Not changed: merge=union for managed projects

A managed project's two documents are not append-only any more once its tools are current, so union can silently
combine two edits of one sentence. The template is unchanged: such projects may still hold the lists, the self-heal
only adds lines and cannot take the driver back from an existing repository, and the brief does not put it in this
unit. Triage card trg-6763ca60.

## Constitution proposals (collected, not applied; the operator answers once)

1. Show that a test written for a defect fails with the defect put back before trusting it green. (B3)
2. Check a claim taken from a card, decision record or document at its source before relying on it. (B3)
3. Say that something was filed or fixed only after seeing it. (B4)

All three lines stand in `conventions.md` marked "(pending constitution answer, end of B4)". A rejected
proposal stays there as a plain repository rule: the marker is dropped and the line is kept. Deleting such a line
needs its own decision.

## Decision: the bloat-baseline profile rule follows the constitution

`bloat-baseline-discipline` in this repository's profile said the recorded size of an entry is never raised. It now
says it is raised only with a bloat-exception ADR, which is the exception path `shared/constitution.md` (line 56)
already gives. Rejected: leaving the stricter wording, because the always-read block and the constitution would
then tell an agent two different things. `render_architecture_rules.py --check` reports the block unchanged.

## Customer residual

A customer project that still holds the lists keeps its long documents. The product does not distil them; the
report-only ceiling row at each iterate is the signal it gets.

## Also

- Not changed here: the run-id cross-check before a test-removal merge reads `Run-ID` with git's trailer parser and
  so compares nothing on real commits. It is outside this unit, and making it fire can stop a running campaign, so
  it needs a replay over real unit branches first. Card trg-a639f4be.
- B3 ledger rows 15 and 19 name the ADR that states principle D7.
- C2 follow-ups: the loader names the third exit-2 cause and says the mode flags are the operator's; the error text
  no longer suggests a flag. Duplicated document list and shell quoting: checked, a test pins the list and both
  paths are quoted.
- No architecture.md edit (F2): no route, component, schema, service or write surface is added.
- WebUI `doc-updates.ts` read in source: an absent heading yields no entries and no error. Its tests were not run.

## Architecture Review

External: glm `approve`, openai `approve`.

## Internal Architecture Review

No reject. Taken: the customer residual is stated; a test covers a removed list that returns. Not taken: keeping
only one enforcer of the ceiling (the brief asks for the project setting; the test only runs the same tool).
Constitution wording stays in the document, marked pending.

## Internal Plan Review

Medium, all taken except the undated-line refusal (it would newly fail customers): one rule overstated the code
(stderr), the run-pointer docstring contradicted a deleted trap (fixed in the docstring), three deletes became
rules, the size-cap rule gained "lower an entry last", the rules-block anchor names only the known headings.
42 rule lines and 48 deletes were sampled.

## External-Plan-Review-Findings (glm and openai: `revise`)

| Finding | Disposition |
|---|---|
| A copied note text would be treated as old | accepted-and-fixed: identity is file name plus text |
| Placement with several anchors is undefined | accepted-and-fixed: earliest anchor, tested |
| Removing `--since` may break callers | rejected-with-reason: no caller found; named in the changelog |
| 601 judgements need a second look | accepted-and-fixed: the internal plan reviewer sampled them |
| Comparison without a git base undefined | rejected-with-reason: forward mode skips as before, full mode never uses a base; both tested |
| Pending constitution text in the document | rejected-with-reason: this repository's own document, marked pending |

## External-Code-Review-Findings (glm and openai: `revise`)

| Finding | Disposition |
|---|---|
| The diff lacks the distillation, ledger and tool removal | rejected-with-reason: the reviewers got the code diff only; all three are in this commit |
| Shape check passes when the base inbox cannot be read | accepted-and-fixed: it reports it |
| `--all` fails an unchanged list line dated after the lists closed | rejected-with-reason: unchanged behaviour of the manual mode; the finishing check is forward-only |
| Removed functions may have outside importers | rejected-with-reason: repository-wide search found none |
| A reworded waiting note is judged again | rejected-with-reason: intended, a changed note is a new note |

## Code and Doubt Review Findings (run by the orchestrator)

| Finding | Disposition |
|---|---|
| Four deletes were wrong (204 sampled): trailer reading, schema defaults, `git update-ref`, the missing triage verb | accepted-and-fixed: three are rules again, the verb is a card (trg-71bbdb84) with its line marked pending |
| A rejected proposal's fate is not stated | accepted-and-fixed: stated above |
| The profile-rule change has no decision of its own | accepted-and-fixed: stated above |
| Stale wording, an assertion that could not fail, two rules worded too narrowly or without reason, wrong counts | accepted-and-fixed |
| An over-long undated line in a closed list is not refused | rejected-with-reason: see the gap above |

The sample found 4 wrong deletes in 204. The other deletes were not all read a second time, so more of the same
kind can be among them; every removed bullet is in git history and in the ledger.

## Self-Review

All seven items pass; record: `self-review-payload.json` in the iterate folder.

## Confidence Calibration

| Probe | Finding |
|---|---|
| First full test run | two: a deleted learning that a test pins (end-to-end verification, now a rule) and a test pinning the old check command in F2 |
| Ledger against the base document (`check --base`) | none |
| Real note writer to both checks, LF and CRLF, committed and new | none |
| Old document with BOM, CRLF, non-ASCII, then rewritten with LF | none |
| Ceiling setting with BOM, a string value, an empty file | none (the last two are errors, as designed) |

Not probed: WebUI tests; whether each of the 425 deletes is right (48 sampled by the plan review, 204 by the doubt
review, which found 4 wrong ones).
