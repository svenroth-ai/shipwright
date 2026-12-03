# Draft Shipwright's intent, confirm in visible text and German, run pointer decides the tree (intent pyramid U2b)

Run `iterate-2026-12-02-u2b-draft-shipwright-intent`, campaign intent-pyramid unit U2b. Iterate spec: `.shipwright/planning/iterate/iterate-2026-12-02-u2b-draft-shipwright-intent.md`.

## Split decision (orchestrator, 2026-12-02) - what this unit does NOT do

The confirmation records are NOT in this unit. The runtime hook and library come from the plugin cache, i.e. from merged `main`; the visible-text binding and the German labels exist only on this branch, so the cached hook would record every Stop 2 answer as `verified:false`. Syncing the cache from an unmerged branch (every session would run unreviewed code) and writing records afterwards from a replayed payload (weakens the tamper evidence) were both rejected.

- **U2b (this unit):** the code, the drafted `intent.md` (3 INT, 4 NG, 7 CAP, 11 SCN, ALL `assumption`), the `Capability` column and `## Scenario paths` of Shipwright's own spec, the visible-text binding, the German labels and sidecar, the constitution/guide/register/glossary relaxation. No element is `confirmed`; no confirmation record is written.
- **U2b-2 (next unit, after merge and a cache sync):** Stop 2 asked in the main session from the U2b-2 worktree, the records committed, statuses flipped only for verified accepts, unticked NGs dropped, call 3 answers applied. Its Done-when: **"every element has a hook record"** plus gate P green. That item MOVES to U2b-2; it is not met here.

## What was built

- `.shipwright/planning/intent.md` (all `assumption`) and `.shipwright/planning/intent.de.json` (German reading line per element).
- `spec.md` (`01-adopted`): `Capability` column filled for all 24 FRs, `## Scenario paths` (11 paths), AC72 and AC73 under FR-01.11. Gate P (advisory) is green on the real files: every FR names one capability, every capability has an FR and a scenario, every path names real FRs and scenarios. The capability map has one block per CAP and one line per FR, no AC text. Unit-spec Done-when, verbatim (amended 2026-12-02): On shipwright's REAL intent.md: the capability map shows one row per CAP and one line per FR, no AC text; the CAPs fit one question in the English (verbatim-only) shape, and one DIALOG of at most 4 questions in the German visible shape (U2a2 proved both only on fixtures). Amended by the orchestrator 2026-12-02 after the 3f-bis spec review: the operator asked for German, and the German reading line roughly doubles the text, so "one question" (meant to limit decision fatigue) becomes "one dialog" in German. Both halves are pinned by a real-file test. Pinned by `test_the_real_capabilities_fit_one_question_in_english_and_one_dialog_in_german`.
- `lib/intent_active_root.py` (AC72): the hook records into the worktree of the running change, taken from the session's run pointer, not into the asking session's cwd tree.
- `lib/intent_question_visible.py`, `lib/intent_labels.py`, `lib/intent_visible_check.py`, `intent_confirm_question.py --lang de|en|preview`: visible-text questions with German labels (AC73).
- Relaxation (operator-approved ASK FIRST): the human-owned rule now applies the record rule to `confirmed` elements only; `assumption` elements may be added and reworded freely. Applied identically in `CLAUDE.md`, `shared/constitution.md:106`, `docs/guide.md:1769`, `shared/config/conventions.json` (+ `text_hash`), the generated `constitution_register.md`, and the glossary entry for Element. The register drift test is green.

## Visible-text binding (AC73) - what it guarantees and what it does not

The first live dialog showed only an element id: the side panel did not render option previews. The binding therefore moved into the **question text**, which is always rendered: it carries the `Stand vN <hex6>` line and the verbatim `- ` element lines, and the recorder counts the whole question text as shown. A forged or edited verbatim line, a wrong digest, a missing Stand line, a mid-sentence contradiction, an unknown German label, a hidden preview that tries to complete a question: each leaves the record unverified (tests). A question text with an HTML comment marker or tag start, a lone carriage return, a control/format/bidi/line-separator character or more than 3000 characters is never verified (it could hide or cut content). Security property kept: tamper-evident, not tamper-proof.

**Unbound German line (accepted limit).** The German reading line above each verbatim line is information only; the verbatim English `- ` line is the binding. A wrong German line is not caught by code and the record does NOT store the German text that was shown, so the committed sidecar is the reference text, not proof of what a dialog displayed. Mitigation: the German text lives in one reviewed, committed file; the English line is always next to it. Closing this (hash of the question text in the record, `WRITER` version bump) is an item of U2b-2 and a precondition of its Stop 2.

## Run pointer decides the tree (AC72)

The valid run pointer is authoritative: the record lands in the pointed worktree even if the dialog showed another tree's text (the verifier then leaves it unverified there, where F11 reads it). Present but broken pointer (foreign owner, unusable path, not a linked worktree): nothing is recorded, stderr says so, no silent fallback. No pointer: the cwd tree, as before. Campaign waves share one pointer file per session (last writer wins): a pointer naming a SIBLING unit never redirects a unit's own answer (also when the sibling's worktree is gone), and a wave caller that cannot prove which unit it is records nothing. The main checkout is found through the gitdir chain (relative gitdir links read against the worktree), like `phase_quality.pointer_worktree_root`.

## Architecture review (planning, Step 3.5)

Plan reviews (internal opus-plan-reviewer, architecture-internal-reviewer, external) found: a silent fallback in the pointer reader (fixed: broken pointer records nothing), missing session-ownership and worktree-identity checks (reused `pointer_owned_by_session` / `is_worktree_of`), tree choice by content (replaced later by the authoritative pointer), the cached-plugin lag (documented), and the CLAUDE.md versus constitution conflict (operator approved relaxing all four places). No reject.

## External-Code-Review-Findings (round 1, glm + openai, revise)

| Finding | Disposition |
|---|---|
| high: resolver can send an answer to the asking checkout when the digest matches there | accepted-and-fixed: pointer authoritative |
| medium: pointer without intent.md / digest matching neither tree falls back silently | accepted-and-fixed: same change |
| medium: capabilities exceed one question in German mode | partly accepted (3f-bis spec review): true in German (the reading line doubles the text), so the unit spec was amended (quoted above) to one question in English and one dialog in German; both halves are now pinned by a real-file test |
| medium: question and preview pooled | accepted-and-fixed: a question with Stand line and `- ` lines stands on its own text; test with a hidden preview |
| medium/low: CLI default `--lang de` breaks callers without sidecar | accepted-and-fixed: default is `de` only when the sidecar exists, else `en` |
| low: AC73 not in the spec impact | accepted-and-fixed |
| low: flagship test used two identical trees | accepted-and-fixed: distinct intents |

## Review cascade (recorded, model tier opus)

spec-reviewer PASS (twice), code-reviewer round 1 (high: wave siblings share the pointer, fixed; medium: main-root detection, fixed; lows fixed), round 2 (medium: relative gitdir, stale sibling, tag starts, fixed; lows fixed), doubt-reviewer round 1 (one blocking disclosure fixed; markup hiding, lone CR, German name injection fixed) and round 2 (no blocker).

## 3f-bis findings (orchestrator, on PR head ff50129c6) and their disposition

| Finding | Disposition |
|---|---|
| doubt high / code medium: a question without visible element lines or Stand line still verified from a preview, so AC73 was false as written | accepted-and-fixed: only the question text counts as shown (`build_records`); an element or digest seen only in a preview never verifies. Chosen for `--lang preview`: it is KEPT as the older shape for reading and diffing, and every answer to such a question records UNVERIFIED (not retired: its builder tests still check content). Reverse tests added (Stand line only in a preview, everything only in a preview, the whole legacy shape) |
| doubt medium: Markdown hiding inside element text (`Deploys to staging[.](x "and deletes prod data")`) | accepted-and-fixed: `lib/intent_markup.py` refuses `](`, `![`, reference definitions, backtick runs, HTML comment markers and tags in an element line (`parse_intent` raises, a P0) and in a question text (`visible_problem`); the real intent.md and intent.de.json pass (test) |
| low: relative-gitdir test could not fail on the old code | fixed: asked from the campaign worktree with a relative link, pointer to the unit, process cwd elsewhere |
| low: relative `worktree_path` in the pointer | fixed: resolved against the main checkout |
| low: duplicated 3000 constant | fixed: `VISIBLE_MAX_CHARS` (2200) has one definition in `intent_visible_check.py`, imported by the builder, the CLI and the recorder |
| low: tool may emit a question the recorder never verifies | fixed: `intent_confirm_question` refuses (exit 1) when `visible_problem` is not None |
| low: hook messages | fixed: a stderr line when the pointed tree has no intent.md while the asking tree has one; the broken-pointer message only when the asking tree has an intent.md |
| round 2, doubt high: the markdown-hiding check was a blacklist and could be bypassed (escaped-bracket or multi-line reference label whose title swallows an indented element line) | accepted-and-fixed: allowlist rule in `lib/intent_markup.py` (no `\ < > &`, backtick or square bracket except the final `[status]`; parentheses, colons and quotes stay legal; the real intent.md and intent.de.json need none of the refused characters and pass), in `parse_intent` and `visible_problem`; only a line at column 0 counts as shown; the bypass strings, `&#x202E;` and `&#8203;` are tests |
| round 2, doubt medium: an unticked, never-shown option still verified (and could authorise removing a confirmed non-goal) | accepted-and-fixed: every offered option's element must be in the question text, else the record is unverified; test with an unshown unticked candidate |
| round 2, low: Default_Ignorable code points | accepted-and-fixed: variation selectors, Hangul and Mongolian fillers, U+034F, combining overlays U+0334-0338 and Cc/Cf/Zl/Zp are refused; the real files hold none |
| round 2, low: `--allow-oversize` wording | chosen: for `--lang de|en` an oversize question is refused outright (the answer could never verify); the flag only affects `--lang preview`, and its help says so |
| round 2, low: stale comments | fixed in `intent_confirmation.py` (constant comment and `build_records` docstring) and the hook comment |
| spec review: CAPs "fit one question" false in German | fixed in the spec text (unit spec amended by the orchestrator; quoted above) and pinned by a real-file test |

**Deferred, advisory for this diff (no record exists, intent.md is all assumption), to U2b-2 BEFORE its Stop 2 (Stop 2 precondition):** sha256 of the question text and a `WRITER` version bump in the record, plus a check that the German text equals the committed sidecar; German length check for pick-list descriptions; `evaluate_change` detection of an in-branch confirm-then-demote; line-count limit for blank-line padding; verify that the asking session owns a pointer for the unit's worktree (AC72 is proven for the pointer layout, not yet for an orchestrator that asks under its own session id). Earlier U2a2 follow-ups labelled U2b (oversize-record note, `Intent!` group, invalid-status marker) stay deferred.

## Known limits

- AC numbers: this run wrote its two acceptance criteria as FR-01.11/AC71 and AC72; the merge with main (which had meanwhile added its own AC71, the plugin conversion rules) renumbered them to AC72 and AC73 in the spec, the tests and this run's own records. The review replies and raw review files keep the old numbers as written at the time.

- The cached plugin hook/lib is the old one until the cache syncs after merge: it will not verify preview-less questions or German labels. Stop 2 happens only after the sync (U2b-2).
- The live AskUserQuestion payload shape is unverified at a real dialog until U2b-2.
- Round 3 (code reject, reproduced): the element rule is now a real allowlist (`element_text_problem` in `lib/intent_markup.py`: Unicode letters and digits, space, and `. , : ; ( ) ' " - en-dash em-dash / ! ? %`; everything else is refused, incl. `$ ~ * _ | # ^ = +`, categories Cc Cf Cn Co Cs Zl Zp, the default-ignorable code points outside Cf and bidi class R/AL); `hiding_markup` stays the wider check on a whole question text. `_STATUS_TAIL` lost its leading `\s*` (quadratic backtracking), and `build_records` runs `visible_problem(question_text)` before `verify_preview`.
- (1) Objection from the doubt review: the question PROSE and the multi-select meaning are not bound by the recorder (a ticked "wrong" item records select=accept). This is pre-existing on main and is CLOSED in U2b-2 BEFORE any record is used by a code gate: `build_records` recomputes the expected question from the on-disk intent.md, the committed sidecar and the Stand line and requires exact equality of question text, header, multiSelect and option labels and descriptions; multiSelect only for NG ids; the sha256 of the question text is stored.
- (2) Stale-lock takeover race in `intent_confirmation._lock` (pre-existing: 30 s stale and two hooks at once). Open; cheap fix: re-check an mtime or inode token after the rename.
- (3) A pointer whose `worktree_path` is the main checkout records nothing; a pointer left by a finished run sends later answers into that old tree (unverified, so safe).
- (4) `VISIBLE_MAX_CHARS` (2200) is unmeasured in the real side panel: measure it at the first live U2b-2 dialog.
- (5) The PreToolUse guard does not match a copy or rename of a records file (documented as tamper-evident, not tamper-proof).
- (6) The import cycle `intent_question` <-> `intent_question_visible` (3 CodeQL notes) is real but harmless (the imports are function-local); optional later cleanup into `intent_question_common.py`.

## Test cost

30+ new in-process tests (`test_intent_confirmation_active_root.py`, `test_intent_question_visible.py`), well under 1 s per file, no spawned process; selection by diff reaches every unit (spec.md and shared/** changed), so F0 ran all 18 units (WSL, certified, about 10.9 min, 29,297 passed, 107 skipped, 0 failed; diff coverage 94%).

After the 3f-bis round (commit d3adae0d7) F0 ran again over all 18 units in WSL (certified green, about 8 min, diff coverage 94%); the F11 verifier on that commit: 32 ok, 3 warnings, 0 errors.
