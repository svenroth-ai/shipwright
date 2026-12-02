# Draft Shipwright's intent, confirm in visible text and German, run pointer decides the tree (intent pyramid U2b)

Run `iterate-2026-12-02-u2b-draft-shipwright-intent`, campaign intent-pyramid unit U2b. Iterate spec: `.shipwright/planning/iterate/iterate-2026-12-02-u2b-draft-shipwright-intent.md`.

## Split decision (orchestrator, 2026-12-02) - what this unit does NOT do

The confirmation records are NOT in this unit. The runtime hook and library come from the plugin cache, i.e. from merged `main`; the visible-text binding and the German labels exist only on this branch, so the cached hook would record every Stop 2 answer as `verified:false`. Syncing the cache from an unmerged branch (every session would run unreviewed code) and writing records afterwards from a replayed payload (weakens the tamper evidence) were both rejected.

- **U2b (this unit):** the code, the drafted `intent.md` (3 INT, 4 NG, 7 CAP, 11 SCN, ALL `assumption`), the `Capability` column and `## Scenario paths` of Shipwright's own spec, the visible-text binding, the German labels and sidecar, the constitution/guide/register/glossary relaxation. No element is `confirmed`; no confirmation record is written.
- **U2b-2 (next unit, after merge and a cache sync):** Stop 2 asked in the main session from the U2b-2 worktree, the records committed, statuses flipped only for verified accepts, unticked NGs dropped, call 3 answers applied. Its Done-when: **"every element has a hook record"** plus gate P green. That item MOVES to U2b-2; it is not met here.

## What was built

- `.shipwright/planning/intent.md` (all `assumption`) and `.shipwright/planning/intent.de.json` (German reading line per element).
- `spec.md` (`01-adopted`): `Capability` column filled for all 24 FRs, `## Scenario paths` (11 paths), AC71 and AC72 under FR-01.11. Gate P (advisory) is green on the real files: every FR names one capability, every capability has an FR and a scenario, every path names real FRs and scenarios. The capability map has one block per CAP and one line per FR, no AC text; the 7 CAPs and the rest fit one dialog of at most 4 questions (call 1).
- `lib/intent_active_root.py` (AC71): the hook records into the worktree of the running change, taken from the session's run pointer, not into the asking session's cwd tree.
- `lib/intent_question_visible.py`, `lib/intent_labels.py`, `lib/intent_visible_check.py`, `intent_confirm_question.py --lang de|en|preview`: visible-text questions with German labels (AC72).
- Relaxation (operator-approved ASK FIRST): the human-owned rule now applies the record rule to `confirmed` elements only; `assumption` elements may be added and reworded freely. Applied identically in `CLAUDE.md`, `shared/constitution.md:106`, `docs/guide.md:1769`, `shared/config/conventions.json` (+ `text_hash`), the generated `constitution_register.md`, and the glossary entry for Element. The register drift test is green.

## Visible-text binding (AC72) - what it guarantees and what it does not

The first live dialog showed only an element id: the side panel did not render option previews. The binding therefore moved into the **question text**, which is always rendered: it carries the `Stand vN <hex6>` line and the verbatim `- ` element lines, and the recorder counts the whole question text as shown. A forged or edited verbatim line, a wrong digest, a missing Stand line, a mid-sentence contradiction, an unknown German label, a hidden preview that tries to complete a question: each leaves the record unverified (tests). A question text with an HTML comment marker or tag start, a lone carriage return, a control/format/bidi/line-separator character or more than 3000 characters is never verified (it could hide or cut content). Security property kept: tamper-evident, not tamper-proof.

**Unbound German line (accepted limit).** The German reading line above each verbatim line is information only; the verbatim English `- ` line is the binding. A wrong German line is not caught by code and the record does NOT store the German text that was shown, so the committed sidecar is the reference text, not proof of what a dialog displayed. Mitigation: the German text lives in one reviewed, committed file; the English line is always next to it. Closing this (hash of the question text in the record, `WRITER` version bump) is an item of U2b-2 and a precondition of its Stop 2.

## Run pointer decides the tree (AC71)

The valid run pointer is authoritative: the record lands in the pointed worktree even if the dialog showed another tree's text (the verifier then leaves it unverified there, where F11 reads it). Present but broken pointer (foreign owner, unusable path, not a linked worktree): nothing is recorded, stderr says so, no silent fallback. No pointer: the cwd tree, as before. Campaign waves share one pointer file per session (last writer wins): a pointer naming a SIBLING unit never redirects a unit's own answer (also when the sibling's worktree is gone), and a wave caller that cannot prove which unit it is records nothing. The main checkout is found through the gitdir chain (relative gitdir links read against the worktree), like `phase_quality.pointer_worktree_root`.

## Architecture review (planning, Step 3.5)

Plan reviews (internal opus-plan-reviewer, architecture-internal-reviewer, external) found: a silent fallback in the pointer reader (fixed: broken pointer records nothing), missing session-ownership and worktree-identity checks (reused `pointer_owned_by_session` / `is_worktree_of`), tree choice by content (replaced later by the authoritative pointer), the cached-plugin lag (documented), and the CLAUDE.md versus constitution conflict (operator approved relaxing all four places). No reject.

## External-Code-Review-Findings (round 1, glm + openai, revise)

| Finding | Disposition |
|---|---|
| high: resolver can send an answer to the asking checkout when the digest matches there | accepted-and-fixed: pointer authoritative |
| medium: pointer without intent.md / digest matching neither tree falls back silently | accepted-and-fixed: same change |
| medium: capabilities exceed one question in German mode | rejected-with-reason: Done-when asks for one dialog of at most 4 questions (met: call 1); the real-data test asserts at most 2 calls |
| medium: question and preview pooled | accepted-and-fixed: a question with Stand line and `- ` lines stands on its own text; test with a hidden preview |
| medium/low: CLI default `--lang de` breaks callers without sidecar | accepted-and-fixed: default is `de` only when the sidecar exists, else `en` |
| low: AC72 not in the spec impact | accepted-and-fixed |
| low: flagship test used two identical trees | accepted-and-fixed: distinct intents |

## Review cascade (recorded, model tier opus)

spec-reviewer PASS (twice), code-reviewer round 1 (high: wave siblings share the pointer, fixed; medium: main-root detection, fixed; lows fixed), round 2 (medium: relative gitdir, stale sibling, tag starts, fixed; lows fixed), doubt-reviewer round 1 (one blocking disclosure fixed; markup hiding, lone CR, German name injection fixed) and round 2 (no blocker).

**Deferred, advisory for this diff (no record exists, intent.md is all assumption), to U2b-2 BEFORE its Stop 2:** hash of the question text and a `WRITER` version bump in the record; German length check for pick-list descriptions; `evaluate_change` detection of an in-branch confirm-then-demote; markup rejection in the parser for element text; line-count limit for blank-line padding; markup check of previews on the older U2a1 path; verify that the asking session owns a pointer for the unit's worktree (AC71 is proven for the pointer layout, not yet for an orchestrator that asks under its own session id). Earlier U2a2 follow-ups labelled U2b (oversize-record note, `Intent!` group, invalid-status marker) stay deferred.

## Known limits

- The cached plugin hook/lib is the old one until the cache syncs after merge: it will not verify preview-less questions or German labels. Stop 2 happens only after the sync (U2b-2).
- The live AskUserQuestion payload shape is unverified at a real dialog until U2b-2.

## Test cost

30+ new in-process tests (`test_intent_confirmation_active_root.py`, `test_intent_question_visible.py`), well under 1 s per file, no spawned process; selection by diff reaches every unit (spec.md and shared/** changed), so F0 ran all 18 units (WSL, certified, about 10.9 min, 29,297 passed, 107 skipped, 0 failed; diff coverage 94%).
