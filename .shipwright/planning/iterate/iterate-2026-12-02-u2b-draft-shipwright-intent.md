# Iterate Spec: u2b-draft-shipwright-intent

- **Run ID:** iterate-2026-12-02-u2b-draft-shipwright-intent
- **Type:** feature
- **Complexity:** medium (campaign intent-pyramid, unit U2b; Step 3.4 re-check: medium, no upgrade)
- **Status:** split by the orchestrator (2026-12-02): this unit ships everything except the recorded confirmations; those move to U2b-2

## Goal
Draft Shipwright's first `.shipwright/planning/intent.md` (all elements `assumption`), fill the `Capability` column of the FR table of Shipwright's own spec and add its `## Scenario paths` section. Make the confirmation hook record into the worktree of the running change, so later Stop 2 answers land where F11 reads them. Also: visible-text binding, German labels and sidecar, and the constitution/guide/register/glossary relaxation.

## Acceptance Criteria
- [ ] FR-01.11/AC72: a confirmation answered in a different working copy than the running change's is recorded in the running change's working copy (pre-build record: `ac-record` of this run).
- [ ] Gate P is green on Shipwright (advisory): all 24 FRs name one capability, all 7 capabilities have an FR and a scenario, every path names real FRs and scenarios.
- [ ] Unit spec Done-when, verbatim (amended 2026-12-02): On shipwright's REAL intent.md: the capability map shows one row per CAP and one line per FR, no AC text; the CAPs fit one question in the English (verbatim-only) shape, and one DIALOG of at most 4 questions in the German visible shape (U2a2 proved both only on fixtures). Amended by the orchestrator 2026-12-02 after the 3f-bis spec review: the operator asked for German, and the German reading line roughly doubles the text, so "one question" (meant to limit decision fatigue) becomes "one dialog" in German. Both halves are pinned by a real-file test. Pinned by `test_the_real_capabilities_fit_one_question_in_english_and_one_dialog_in_german`.
- [ ] intent.md stays all `assumption`: no element is `confirmed` and this unit writes no confirmation record. "Every element has a hook record" MOVES to U2b-2 (Stop 2 runs after merge and a plugin-cache sync, because the cached hook would record every answer as unverified).
- [ ] The CLAUDE.md ownership sentence applies the record rule to `confirmed` elements only.

## Spec Impact
- **Classification:** modify
- **MODIFY** (existing FR changed): FR-01.11 gets AC72 (recorded in the running change's working copy) and AC73 (the visible-text binding: the always-rendered question text carries the Stand line and the verbatim element lines). The FR table gains the filled `Capability` column and the spec a `## Scenario paths` section (AI-owned links, no FR text changes).
- **ADD:** none. FR-01.23 stays one FR (the "split in two" question is asked at Stop 2 in U2b-2).
- **REMOVE:** none.

## Out of Scope
- Splitting FR-01.23 or FR-01.01 (U7). Gate P blocking (U11). Revisiting the Capability column's exclusion from the baseline digest.
- The other U2a2 review follow-ups labelled U2b (oversize-record note, `Intent!` group, invalid-status marker): filed in the ADR as deferred, not touched here.

## Design Notes
No UI. Capability ids in the FR table follow the brief section 8 placement; FR-01.24 (update the marketplace install) goes with FR-01.23 into Install.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `intent_confirmation_hook.py` (record) | `intent_confirmation_rule.py` / F11 (reads drop files of the tree) | JSONL drop file per session and worktree |
| `iterate_active/<session>.json` (run pointer, written by worktree setup) | `lib/intent_active_root.py` | JSON, key `worktree_path` |
| spec FR table `Capability` column | `intent_page.py`, gate P, webui `fold-map.ts` | markdown table, header-driven |

Round-trip probe: hook payload -> record file -> `evaluate()` is covered by the existing U2a1 tests; the new pointer path is probed by `test_intent_confirmation_active_root.py` (record lands in the pointed tree only) and, empirically, by the real Stop 2 dialog.

## Confidence Calibration
- **Boundaries touched:** run pointer -> hook; FR table column -> readers.
- **Empirical probes run:** gate P on the real files (7 checks pass); real page and capability map rendered from the real files (7 rows, 24 FR lines, no AC text); the builder's call 1 prints one dialog of 4 questions.
- **Test Completeness Ledger:**

  | # | Testable behavior | Disposition | Evidence / reason_code |
  |---|---|---|---|
  | 1 | record lands in the pointed worktree, not the cwd tree | tested | test_record_lands_in_the_pointed_worktree_not_the_cwd_tree PASSED |
  | 2 | no pointer -> cwd tree as before | tested | test_without_a_pointer_the_cwd_tree_is_used_as_before PASSED |
  | 3 | unreadable pointer or no session id -> cwd tree; unusable, stale, foreign or unlinked pointer -> nothing recorded (no silent fallback, plan review finding); a valid pointer is authoritative, also when the dialog showed the cwd tree's text or the run has no intent yet (external review round 1); in a campaign wave a pointer naming a sibling unit never redirects a unit's own answer, and an unprovable wave caller records nothing (code review round 1) | tested | test_an_unreadable_pointer_counts_as_no_pointer, test_a_pointer_without_a_usable_path_or_owner_records_nothing, test_a_stale_foreign_or_unlinked_pointer_writes_to_neither_tree, test_the_pointer_is_authoritative_even_when_the_dialog_showed_the_cwd_trees_text, test_a_pointer_to_a_run_without_an_intent_yet_still_records_in_that_run, test_a_unit_of_a_wave_is_never_redirected_to_a_sibling_unit_that_wrote_the_shared_pointer, test_a_wave_caller_that_is_no_unit_records_nothing_when_the_pointer_cannot_be_tied_to_it, test_no_session_id_means_the_cwd_tree PASSED |
  | 3b | visible-text binding: forged line, wrong digest, missing Stand, mid-sentence lie, hidden preview cannot complete a visible question, HTML-comment / control / bidi / over-length question text never verifies (doubt review round 1), German name cannot inject a line, German labels, CLI default English without sidecar | tested | test_intent_question_visible.py (14) PASSED |
  | 4 | real intent.md parses, schema-valid, gate P green | tested | gate P run on the real files; the existing gate P tests cover the rules |
  | 5 | live dialog payload shape and hook record | untestable | requires-interactive-tty (Stop 2 itself is the live probe) |

## Verification (medium+)
- **Surface:** cli
- **Runner command:** `uv run shared/scripts/tools/intent_render.py --detail` and gate P (`group_p.run`) on the unit worktree; the hook test file.
- **Evidence path:** `.shipwright/runtime/intent-read-page.md`, `.shipwright/runtime/intent-capability-map.md`.

- leadwright readers checked: lib/*.ts, daemon/*.ts and scripts/* (tracked, non-test source): none splits a Markdown table row or indexes FR-table cells by position, so no reader there depends on the Capability column. Header-driven readers need no change; no deferral to U10.
