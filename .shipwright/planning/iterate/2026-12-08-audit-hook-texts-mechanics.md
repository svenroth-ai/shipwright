# Iterate Spec: audit-hook-texts-mechanics

- **Run ID:** iterate-2026-12-08-audit-hook-texts-mechanics
- **Type:** change
- **Complexity:** medium
- **Status:** draft

## Goal
Fix the dated hook texts and mechanics of the 8 December 2026 harness audit (points F3, F4, F5, F6, F7,
F10, M1; triage card trg-c747ae78), so that what the harness tells the model matches what it does.

## Acceptance Criteria
- [ ] F3: every `SHIPWRIGHT_PLUGIN_ROOT=` line a session receives names the one plugin it belongs to.
- [ ] F4: the file-size note says the edit is not blocked but the end-of-turn gate blocks a new crossing.
- [ ] F5: no tool-call count pauses a build; the counter, its hook registration and its reset are gone.
- [ ] F6: the prompt router names no phase skill; the /shipwright-iterate hint is unchanged.
- [ ] F7: the session-start quality block is information: no order to stop, no override instruction.
- [ ] F10: at medium and large the change workflow requires no self-review and F11 accepts a `self` row
      closed `not_applicable`; at trivial and small the self-review stays mandatory.
- [ ] M1: all five reviewer agents pin `effort: medium`.

## Spec Impact
- **Classification:** modify
- **ADD:** none
- **MODIFY:** FR-01.10 (session-start findings are information), FR-01.11 (prompt offer; self-review by size), FR-01.20 (the tool-count warning is retired)
- **REMOVE:** none

## Out of Scope
- F1, F2, L2 (done in #1266), F8, F9, M2, M3, L1, record gap, the generator retire step.
- The build plugin's own self-review step and the plan plugin's self-review fallback (no iterate size there).
- The `mandatory review` keyword classification and the external review routes.

## Design Notes
- `self` stays a recordable review type (the WebUI Mission view reads the row). At medium+ it closes
  `not_applicable` with the new reason code `independent-review-follows`; F11 refuses that code at trivial
  and small and for any other type.
- `track_tool_calls.py` stays as a no-op stub: the cache sync deletes removed files, and a session that
  already loaded the old `hooks.json` would otherwise report a hook error on every tool call.
- `estimate_context_pressure.py` stays with its measured-cost source only (FR-01.20 reporting).

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| record_review_pass.py | verifiers/review_record_closure.py, iterate_stop_guard, handoff_iterate | reviews.json |
| plugins/shipwright-build/hooks/hooks.json | Claude Code | hooks JSON |

## Confidence Calibration
- **Boundaries touched:** reviews.json `self` row; build `hooks.json`.
- **Empirical probes run:** hooks run as subprocesses with real payloads (router, session id, size note,
  quality block, retired counter with a 1 MB payload); a `reviews.json` written to disk read back by the F11
  gate at all four sizes; the retired CLI forms; the classifier on the router's sample prompts.
- **Test Completeness Ledger:**

| Behaviour | Status | Evidence |
|---|---|---|
| plugin-root line names its plugin | tested | test_capture_session_id.py |
| size note names the Stop block and its condition | tested | test_check_file_size_cross_repo.py |
| no tool count pauses a build; old forms stay harmless | tested | test_context_pressure.py, test_context_cost_hook_registration_additive.py |
| router offers the change workflow only | tested | test_suggest_iterate.py |
| quality block is information | tested | test_phase_quality_newest_run_per_phase.py |
| self-review required by size; consumers agree | tested | test_review_record_self_by_size.py, test_review_record_tier.py, test_session_plan_matrix.py |
| five reviewers pin medium effort | tested | test_reviewer_agents_pin_effort.py |
| Stop hook writes, router reads the same phase state (integration) | tested | test_handoff_suggest_iterate_compose.py |
| the model's behaviour under the new texts | untestable | requires-external-nondeterministic-service |

- **Confidence-pattern check:** depth: the last review round (doubt) still found one contract gap (runner
  schema), fixed and tested. Breadth: every changed hook, gate and CLI form has a test; prose was searched for
  the old rules by two reviewers.

## Verification (medium+)
- **Surface:** cli
- **Runner command:** run the changed hooks with sample payloads (see F0.5 evidence)
- **Evidence path:** .shipwright/planning/iterate/iterate-2026-12-08-audit-hook-texts-mechanics/

## Internal Plan Review
- **Ran:** yes (`opus-plan-reviewer`, tier opus). **Status:** completed, severity medium, 10 findings.
- **Accepted:** the self-review exemption needs an evidenced independent code review, fails closed on an
  unknown size and is refused for other review types; the row is written at the Step 7 position; the PR-review
  waiver, stop guard and timing hook accept the new closure; `--counter-file` stays accepted as a retired no-op;
  the handoff/router composition test moves to the surviving post-test branch; skill texts that read the plugin
  root name their plugin; the prose pinned by tests is updated in the same diff.
- **Declined:** rewording the file-size note for a baselined file that grows (the note fires on a new crossing only).
- **Noted:** the iterate hint now also fires on prompts the removed phase patterns used to take first; that is
  the intent of "the iterate hint stays".

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes (tier opus). **Status:** completed, severity medium.
- Exemption tied to a recorded independent review: accepted.
- The effort pin is a default a call or `CLAUDE_CODE_EFFORT_LEVEL` can override: documented as such.
- Session-start findings are information by operator decision; the phase audit still records them.
- The `track_tool_calls.py` stub needs a removal condition: stated in its docstring (two releases).

## Architecture Review
- **External, `--mode architecture`:** glm approve, openai approve. No rejection, nothing to reconcile.

## External Plan Review
- glm revise, openai revise. Taken over: consumers of the `self` row, fail-closed size check, old
  `--counter-file` calls, one plugin root line per plugin, router overlap tests. Intended and unchanged: the
  removed intent-mismatch warning.

## Self-Review
This run follows the rule that was in force when it started, so the author's review is on record.
1. Spec Compliance: pass, each of the seven audit points has a code or text change and a tagged test where code decides.
2. Error Handling: pass, the retired hook and CLI flag exit 0; the new gate branch fails closed.
3. Security Basics: pass, the PR-review waiver accepts the new closure only beside completed spec, code and doubt passes.
4. Test Quality: pass, gate, router and hook texts are asserted through their real entry points.
5. Performance Basics: pass, one PostToolUse hook fewer.
6. Naming & Structure: pass, one reason code, one constant.
7. Affected Boundaries: pass, `reviews.json` written and read back through the F11 gate in a test.

## External Code Review
- glm approve, openai revise.
- **Fixed:** the `--force` fallback command for a closed `self` row; the size note names the baseline condition;
  a bundle install's unmarked plugin-root line is named in the skill texts; stale context-cost sentence in the
  hooks reference; `--source toolcall` answers `retired` instead of failing.
- **Declined (openai, high):** counting the campaign delegation as a review. It is the rule the code-review floor
  already applies: campaign step 3f-bis completes `code` with evidence before any merge or stops. Now tested.
- **Declined (glm, low):** size check in the stop-guard hint and the PR-review waiver. The hint gates nothing, and
  the waiver demands completed spec, code and doubt passes, which is more than the rule requires.

## Internal Code Review Cascade
- Spec reviewer: pass. Code reviewer: 12 findings (3 medium: stale self-review rule in the runner table, the F11
  reference and the guide), all fixed. Doubt reviewer: 3 doubts (runner result schema, stub not draining stdin,
  duplicated reason-code literal), all fixed with a test each.
