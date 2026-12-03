# Mini-plan: u2b-2-recompute-gate

Run ID: iterate-2026-12-03-u2b-2-recompute-gate (campaign intent-pyramid, unit U2b-2). Code only: no record is written, no element status changes, no operator question.

## Work breakdown
1. `shared/scripts/lib/intent_recompute.py` (new): `recompute_problem(question, intent_text, de_text)` rebuilds the expected question with the real builders (`group_questions` / `visible_diff`, languages de and en) from the on-disk `intent.md`, the committed German sidecar and the question's own Stand line (its six hex characters must be the file's digest). Exact equality of question text, header, `multiSelect`, every option label and description; no extra option keys, no preview; `multiSelect` only for NG ids. The reason names the first differing field. `bind` adds it to the verifier's check (`verified` false).
2. `intent_confirmation.build_records` calls `bind`, stores `question_sha256`; `WRITER` becomes `intent_confirmation_hook/2`; `is_verified(rec)` (current writer + 64-hex hash + verified) replaces `verified is True` in `intent_confirmation_rule` (the chain still accepts the `/1` writer, so an old record stays chained but is read as unverified).
3. The hook reads `.shipwright/planning/intent.de.json` of the target tree and passes it as `de_text`.
4. `intent_confirm_lock.py` (new, moved out of `intent_confirmation`, which sits at the 300-line cap): stale takeover is serialized by a guard file and re-checks an (inode, mtime_ns) token after the rename, putting a live lock back.
5. `intent_active_root.resolve_active_root` returns `(root, reason)`; refusals named: pointer owner, main checkout, foreign or gone worktree, finished run (the run's iterate entry exists). `active_root` stays as a thin wrapper; the hook prints the reason.
6. `mark_oversize` docstring and the test name no longer claim the record carries the OVERSIZE fact.
7. Decided and documented: German labels only from the sidecar (test: no sidecar = mismatch); pointer-owner check (test); confirm-then-demote (existing `evaluate_change` tests, now over `is_verified`).

## Test strategy
In-process only (campaign cost rule): new `test_intent_recompute.py` (19 tests incl. a forced-interleaving lock test and an end-to-end hook test), 4 pointer tests, existing intent test files adapted (a `verifier_only` fixture for the ad hoc verifier tests, German sidecar passed to the question tests). About 290 tests, ~11 s. F0 selects by diff.

## Alternative approach considered
Store the whole expected question in the record and compare at F11: rejected for now, the record would grow by the question text and F11 has no sidecar of the time of asking; the hash plus the recompute at record time is enough because the hook is the only writer.
