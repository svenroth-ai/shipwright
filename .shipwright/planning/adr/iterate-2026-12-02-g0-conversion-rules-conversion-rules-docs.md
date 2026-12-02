# Plugin conversion rules as two normative documents

Run: iterate-2026-12-02-g0-conversion-rules (campaign dfp-generator, unit G0). Spec: campaign brief rev 6, section G0.

The 26 rules (P1-P24, P7a, P17a) moved out of the programme brief section 1. 18 general rules ship in `shared/prompts/plugin-conversion-rules.md`; 8 rules that cite this monorepo (P12, P14, P15, P16, P21, P22, P23, P24) plus compact summaries of programme sections 2, 4, 5 are in `docs/plugin-conversion-rules.md`. The programme brief keeps sections 2, 4, 5 normative and records the decision-5a amendments.

## Architecture Review

Options: leave in brief; one monorepo document; two documents (chosen). Verdicts: glm approve, openai approve (codex leg). Note: CLAUDE.md is now at 199 of 200 lines; the general set can collapse into the docs file later if customers do not read it.

## External-Plan-Review-Findings

| Reviewer | Finding | Disposition |
|---|---|---|
| glm | classification must match the brief's markers (ci.yml, verify_local, CODEOWNERS, events_layout, FR ids) | accepted-and-fixed: shared file carries none of those tokens except the generic CODEOWNERS concept; a test asserts it |
| glm | brief section 1 keeps full rule text: two normative sources | accepted-and-fixed: section 1 now states the two documents are authoritative |
| glm | the test needs a hardcoded id set and split | accepted-and-fixed: set and split are hardcoded in the test |
| glm | CLAUDE.md has no headroom | accepted: noted here |
| openai | verify prerequisites and approved wording of P20, P22, P23 | accepted-and-fixed: those rules are kept as they stand, compared by the spec reviewer |
| openai | distinguish requirement from example in the split | accepted-and-fixed: repo paths in general rules were reworded to generic terms |
| openai | match ids at the rule-definition boundary, one declaration per id | accepted-and-fixed: the test matches line-start headings and compares sorted lists |

## External-Code-Review-Findings

| Reviewer | Finding | Disposition |
|---|---|---|
| glm, openai | the diff shows no programme-brief pointer (high) | rejected-with-reason: the review diff excluded `.shipwright/`; the pointer, the section 1 status note and the section 4 amendment are in the commit |
| openai | P13 states repo CI facts (80 % gate, no nightly) as general; CODEOWNERS in the shipped file | rejected-with-reason: P13 is faithful to the brief (spec: nothing invented); CODEOWNERS is a general GitHub file, allowed on purpose and noted in the test |
| openai | guide links are inline code, not Markdown links | rejected-with-reason: matches the file's existing style, test pins the path text |
| glm | `_listed` parse works by ordering | accepted-and-fixed: parses after the last colon |
| glm | body-split regex edge case | accepted: low, existing check is enough for the pinned files |

## Orchestrator-Review-Findings (campaign review at head 1c8788837)

Spec: PASS. Code: PASS with five lows. Doubt: advisory PASS with two mediums and two lows. All were addressed in one follow-up commit; spec and code were re-reviewed at the new head.

| Reviewer | Finding | Disposition |
|---|---|---|
| doubt (medium) | decision-5a fix wave contradicts P17 "no unit fixes a finding" and its stop 2 to stop 3 window | accepted-and-fixed: P17 names its exceptions; the P17a amendment says it lifts that rule for gate-1-approved fix-wave units; gate 1 and Tz glossed |
| doubt (medium) | general rules rely on repo-only machinery (P10 ratchet P12, P13 80 % gate and `cross_plugin` roots, P9 "fails CI") | accepted-and-fixed: each clause now says what applies in the Shipwright repository and what elsewhere |
| doubt (low) | the test checked only eight needles | accepted-and-fixed: needle `merge is blocked` added; meaning preservation stays with the spec reviewer |
| doubt (low) | decision 5a is "Recommended" in a brief marked draft | accepted: the operator started this campaign from that brief (committed to `main` as #1172) with `--campaign dfp-generator --autonomous`; treated as approval of the recommended 5a-5e answers. Reversible by editing the two documents |
| code (low x5) | `_listed` StopIteration; P10/P13 repo facts; campaign-internal terms; "pilot step P0.3" | accepted-and-fixed in the same commit |
