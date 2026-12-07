# Three evidence rules move into the constitution (agent-docs B4b)

Run: iterate-2026-12-07-b4b-constitution-rules. Approval: the unit spec (`B4b-constitution-rules.md`) records the
operator's answer of 7 December 2026 to the question that named the three rules and `shared/constitution.md`.

## Decision

The three rules that stood in `conventions.md` marked as pending are ALWAYS rules of `shared/constitution.md` and
are no longer stated in `conventions.md`. Each is declared `prompt-only (judgement)` in the enforcement register.
The wording differs from the pending lines where a reader of another project would not understand it:
"card" is "triage item" (the constitution's word), "the wiring call" is "the call that connects the fix", and
"drive the real writer" is "where the defect is in something the code writes, run the real code that writes it".

Rejected: the third rule under NEVER (all three are duties to do something); adding "ticket" to the second rule or
"or a named commit" to the third (both widen what the operator answered).

`docs/hooks-and-pipeline.md` is unchanged: it names the constitution and quotes one other rule, none of these three
and no list of the ALWAYS tier. A customer project holds no copy of the constitution; it reads the installation's.

## Architecture Review

External: glm `approve`, openai `approve`.

## Internal Architecture Review

Approve. Register entries claim no enforcement; no size problem.

## Internal Plan Review

Medium, taken: rule 1 still carried this repository's words. Taken: one term for "triage item" (also in the
criterion); the guide keeps both halves of rule 1. Not taken: widening rules 2 and 3 (see above); testing by rule
id instead of text.

## External-Plan-Review-Findings (glm and openai: `revise`)

| Finding | Disposition |
|---|---|
| "triage card" is repository wording; use the constitution's term | accepted-and-fixed: "triage item" |
| Size limit not verified | accepted-and-fixed: ceiling tool run, 80,000 bytes not reached |
| "hooks-and-pipeline restates none" asserted, not checked | accepted-and-fixed: searched, see above |
| Cleanup of `conventions.md` untested | rejected-with-reason: the new test asserts it; the triage verb's pending line stays |

## External-Code-Review-Findings (glm and openai: `revise`)

| Finding | Disposition |
|---|---|
| `docs/hooks-and-pipeline.md` not updated | rejected-with-reason: nothing there restates these rules or the list |
| The guide dropped the second option of rule 1 | accepted-and-fixed |
| The test does not pin that option or the real-writer duty | accepted-and-fixed |
| Cleanup assertion checks only the opening words | rejected-with-reason: enough for a moved line; the marker assertion covers the pending form |
| Register hashes may be hand-entered | rejected-with-reason: computed by the register parser, the drift test is green |

The final wording of rule 1 and the term "triage item" in the criterion came after the external code review, which
did not see them.

## Self-Review

All seven items pass; record: `self-review-payload.json` in the iterate folder.

## Confidence Calibration

| Probe | Finding |
|---|---|
| New test before the edit (the defect put back) | four of four failed, as they should |
| Register check over the real constitution, LF and CRLF | none |
| Register check with one new rule removed | reported, as it should |

Not probed: whether agents follow the rules; they are instruction only.
