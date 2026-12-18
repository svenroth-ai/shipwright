# Iterate: review handback salvage and per-run pointer

Run-ID: iterate-2026-12-18-review-handback-and-pointer
Type: BUG, complexity medium (cross_component: hooks)

## Goal
A reviewer that answers through `SubagentHandback` must still leave a review candidate, and a second iterate in the same session must not hide the first run's worktree from the salvage hook.

## Acceptance Criteria
- AC1: With no final assistant text, the SubagentStop salvage hook writes the last `SubagentHandback` `input.message` of the final turn to `review-candidates/<pin>/<type>_review_reply.json`, byte-identical.
- AC2: A handback from an earlier round is not reused after a new user prompt; text beside a usable (non-blank) handback never outranks it; a blank latest handback falls back to the final text, never to an earlier verdict.
- AC3: After a second iterate replaces `iterate_active/<session_id>.json`, the hook still resolves the first run's worktree through `iterate_active/by_run/<run_id>.json`, subject to the same run, session, registered-worktree and not-main checks.
- AC4: The per-run copy is invisible to flat `iterate_active/*.json` scans and to the no-iterate fast path, and is removed by prune (any copy whose worktree is gone), retirement, and confirmation teardown when the session pointer names that worktree.

## Spec Impact
NONE (affected FR-01.29/AC28, FR-01.11 behaviour unchanged for existing paths).

## Out of Scope
Making the session pointer itself multi-run (every other consumer reads it by session id and acts on the session's current run).

## Affected Boundaries
Hook stdin payload and reviewer transcript JSONL (read); `.shipwright/iterate_active/` files (write, read); `review-candidates/` (write).

## Confidence Calibration
- **Boundaries touched:** SubagentStop payload, transcript JSONL, pointer files.
- **Empirical probes run:** hook driven end to end with a real git worktree and replaced session pointer (test_review_payload_handback_and_run_pointer.py); byte comparison with a newline in the verdict.
- **Test Completeness Ledger:** see F5c entry; every behavior tested.
- **Confidence-pattern check:** negative cases for each trust check (other session, unregistered worktree, main checkout), stray non-object pointer file.

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-12-18-review-handback-and-pointer/architecture_brief.md`
- **Verdicts:** glm=approve · openai=approve (run after the build; the plan review below ran after it too)
- **Smallest thing that would do (per reviewers):** as proposed
- **Findings:** glm low: share one trust-check function between the two pointer reads - rejected: the hook may not import shared lib (ADR-044), both reads sit in one loop in `review_unit_root._session_worktree`.
- **Reconciliation:** Option B (multi-run session pointer) stays out of scope: six other consumers read the session pointer by session id and act on the session's current run.

## External Plan Review
- **Verdicts:** glm=revise · openai=revise
- **Findings:** turn boundary pinned (stop at last real user prompt) and tested - fixed; non-ASCII/escape byte test - fixed; write order (per-run copy first, session pointer unchanged on failure) with test - fixed; traversal-shaped run id never reaches the filesystem, tested - fixed; orphan per-run copies: prune removes any copy whose worktree is gone - already so; run id comes from the transcript assignment, not the stop payload, tests use the real shape - already so.
- **Honest note:** the plan review and architecture review ran after the build, not before it.

## Internal Reviews (after the build)
- **architecture_internal:** approve. Condition: say why the worktree registry cannot resolve the run id without a new file. It can (scan registered worktrees for the run's `reviews.json`), but (1) `test_a_malformed_loop_state_degrades_to_the_session_root` pins that worktrees the hook cannot attribute are not salvaged into, which a scan would change for campaigns, and (2) the scan drops the session binding the pointer carries. Judgement call, left open to the operator.
- **plan_internal:** approve. Fixed: a handback whose tool result is an error is not delivered (test added); contract test between the hook's copy of the path and `run_pointer_by_run`; AC4 reworded; per-run retirement checks the file's `run_id`. Judgement call: the per-run write happens before the session pointer, so a failing per-run write blocks iterate start (consistent pointers over a fallback).
