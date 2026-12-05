# Stop 2 confirmation dialogs: measured display limit and the hook kept as built (U2b-3)

Run `iterate-2026-12-05-u2b-3-stop2-dialogs`, campaign intent-pyramid, unit U2b-3. Spec: `.shipwright/planning/iterate/campaigns/intent-pyramid/sub-iterates/U2b-3-stop2-dialogs.md`.

## What happened
The operator confirmed all 33 elements of `.shipwright/planning/intent.md` (3 INT, 4 NG, 9 CAP, 17 SCN) in German dialogs, each as an AskUserQuestion call from this unit's worktree. All 33 carry `[confirmed]`, none `[assumption]`. The element texts and the German sidecar `.shipwright/planning/intent.de.json` changed from the operator's feedback during the dialogs; every status change rests on a verified accept (below). Spec side: FR-01.13 now serves CAP-08 (take over), FR-01.21 serves CAP-09 (Codex), SCN-12 to SCN-17 were added to the scenario table, and AC101 records the display-limit behaviour.

## Measured visible-text limit (5 December 2026)
The Claude Code terminal question panel shows the first 2000 characters of the question text and then an ellipsis. Method: the operator's screenshot of a live dialog in which a question of 2043 characters lost its last line. `VISIBLE_MAX_CHARS` in `shared/scripts/lib/intent_visible_check.py` moved from the unmeasured 2200 to 1980 (a margin of 20 for the ellipsis); the builder splits at it and the recorder trusts nothing above it. Measured in the terminal panel only; other clients are not measured.

## Defects found in the dialogs
1. The hook decoded its payload as cp1252, so German questions failed the recompute (fixed in U2b-4, PR #1199).
2. A non-goal longer than 200 characters silently turned the pick-list into Accept / Reject (`intent_question_visible.py`, the `multi = multi and ... all(len(...) <= _DESCRIPTION_MAX ...)` condition). The visible shape shows the full text in the question, so the condition was removed; fixed here.
3. The panel cut a question at 2000 characters (measured above). Consequence: the bilingual form of the real intent needs three dialogs; the English single-language form still fits two. Tests were adjusted (`test_intent_question_visible.py`), and `test_intent_confirmation_guard_f11.py` no longer reads this checkout's own record folder.

## Decisions (operator)
- The confirmation hook and gate stay as built: no rebuild and no chat-based confirmation. The AskUserQuestion payload is what gives the hook proof of what was shown.
- The planned builder fix "pick specific elements" was not built. The gate recomputes each question group-wise from `intent.md`, so a question over a subset would fail verification; fixing that is a gate change, not part of this unit.
- Dialogs in the product come in one language only (the project's language). The German sidecar is a convenience for this repository, not a product feature.

## The unverified rows (acceptance criterion read against the gate)
`.shipwright/intent-confirmations.d/c7be30c9-d0a8-4936-98b6-bb359d9e8446.campaign-intent-pyramid--U2b-3.jsonl` holds 24 rows, all `verified: false` (13 edit, 9 accept, 2 unknown; 09:28 to 10:32 UTC on 5 December 2026), written while the hook still had the cp1252 defect: the recompute failed on the Stand line (`verify_note`: "it needs exactly one Stand line holding the file's digest"; in some rows a button label with an umlaut arrived garbled, decoded as cp1252). They confirm nothing and were left untouched: record files are append-only evidence, and editing them by hand would be tampering. The verified records are in `05205016-7b1c-4af8-b854-e4dcbe7a656b.campaign-intent-pyramid--U2b-3.jsonl`: 11 rows, all `verified: true`, written from 19:07 UTC on the same day, later than every unverified row.
`intent_confirmation_check` reads the latest trusted record per confirmed element (`intent_confirmation_rule.evaluate`), so the older unverified rows are superseded; the check reports "2 record file(s); every confirmed element is backed". The first acceptance criterion of the unit ("every record verified at HEAD") is therefore read as: no confirmed element lacks a verified accepting record as its latest record. Read literally (every row of every file) it can never hold for these 24 rows, which no later change can make verified.

## Open finding: SCN-01 to SCN-04 were confirmed on a question the panel cut (found by the doubt review)
The gate never re-measures the length of a recorded question: `intent_confirmation_rule.evaluate` reads the stored `verified` flag, the writer and `question_sha256`, so lowering the constant turns no committed record red and says nothing about what the operator saw. Rebuilding the questions with the builder at the old limit (2200) from the committed `intent.md` and `intent.de.json`: the German SCN-01 to SCN-04 question is 2043 characters at the final texts (2047 at the 606b49 state), above the measured 2000; every other question behind a latest record rebuilds to at most 1953 characters (CAP-01 to CAP-04 1953, SCN-05 to SCN-09 1899, SCN-10 to SCN-13 1810, the later CAP and SCN-14 to SCN-17 questions 1768, 676 and 1694; the CAP-05 to CAP-09 question of the 606b49 state was 2147 but is superseded by the later records). The rebuilt length of SCN-01 to SCN-04 equals the 2043 characters of the operator's screenshot, so it is likely the question that lost its last line, which would be the English binding line of SCN-04; the German reading line of SCN-04 was above the cut. This is an inference: the stored `question_sha256` of those records matched no rebuilt question from any committed state (probably because the dialogs ran on texts that were not committed at that moment; not checked), so the length is a rebuild, not a measurement of the stored question. Not fixed here: only the operator can confirm again. Proposal: one new dialog for SCN-01 to SCN-04, which the builder now splits at 1980, followed by a branch with the new records.

## Other judgement calls left open
- The unit of the 2000 is not measured: `len()` counts code points; a panel that counts UTF-16 units or display width could cut earlier for characters outside the basic plane. The margin is 20 characters.
- SCN-11 and CAP-09 (Codex-backed models through Codextender inside Claude Code) trace to FR-01.21, a plugin bundle for Codex; no requirement names the Codextender route. SCN-14 traces to FR-01.01 although it describes unattended campaign work (SCN-13 traces to FR-01.11). Left as the operator confirmed them.
- `docs/hooks-and-pipeline.md` now names 1980; the older ADR of the draft unit keeps 2200 as history.

## Rejected
Rewriting or deleting the 24 rows (tampering, and a hook guard forbids it); loosening the gate to ignore unverified rows (not needed: it already reads the latest record per element); chat-based confirmation (no proof of what was shown).

## Follow-up (proposal, not built)
Several hook deny guards in shipwright-iterate still decode their payload with `json.load(sys.stdin)` (the console code page) and fail open on bytes cp1252 cannot decode (the siblings are listed in the U2b-4 record). A shared UTF-8 byte-reading helper for them is proposed; it is not built here.
