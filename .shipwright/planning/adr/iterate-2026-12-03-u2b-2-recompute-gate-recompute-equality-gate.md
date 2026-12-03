# Recompute-equality gate for the intent confirmation recorder

Run: iterate-2026-12-03-u2b-2-recompute-gate (campaign intent-pyramid, unit U2b-2). Code only: no record written, no element status changed.

## Context

The recorder checked that the element lines of a question equal `intent.md`, but not the prose, header, multi-select flag or options around them. A question could say "tick the ones that are wrong" and be recorded as select = accept (U2b doubt review, "Known limits").

## Decision

- `lib/intent_recompute.py` rebuilds the expected question with the real builders (de and en) from the on-disk `intent.md`, the German sidecar and the question's own Stand line (its six hex characters must be the file's digest; `vN` stays a reading aid) and requires EXACT equality of question text, header, `multiSelect` (the exact boolean), every option label and description, with no extra option key and no preview. `multiSelect` only for NG ids. The reason names the first differing field.
- The record carries `question_sha256`; the writer is `intent_confirmation_hook/2`. `is_verified` (current writer, 64-hex hash, verified) replaces `verified is True` in the F11 rule; a `/1` record or one without the hash stays chained but is read as unverified (it stops confirming, which is intended: no record is committed yet).
- The German sidecar is read as COMMITTED at HEAD (`git show`), never the working copy, and only from there (German lines come only from the sidecar; framing prose and labels are fixed in builder code).
- `intent_confirm_lock.py`: stale takeover is serialized by a guard file, re-checks an (inode, mtime_ns) token after the move and puts a live lock back; release unlinks only the holder's own lock.
- `resolve_active_root` returns `(root, reason)`: refusals are named (owner, main checkout, gone or foreign worktree, finished run = its iterate entry exists, wave unit). The hook prints the reason.
- `mark_oversize` docstring and test name no longer claim the record carries the OVERSIZE fact.

## Spec wording: "records nothing"

The spec says a mismatch is "not recorded". Implemented as: recorded UNVERIFIED with the named field. Reason: the module's existing rule is that a later unverified answer becomes the element's latest record, so a rejected or garbled dialog cannot leave an earlier verified accept standing; the reason also needs a place to live. Nothing a mismatching question says can ever confirm an element. Returned to the orchestrator as a design note in result.json.

## Decided or documented, and the test that covers each

| Item | Way | Test |
|---|---|---|
| stale-lock takeover race | implemented | `test_a_second_taker_is_turned_away...`, `test_a_live_lock_that_replaced_the_stale_one...` (forced interleaving, mutation-checked) |
| pointer to the main checkout | implemented, named | `test_a_pointer_to_the_main_checkout_is_refused...` |
| stale pointer after a finished run | implemented, named | `test_a_pointer_left_after_a_finished_run...` (limit: a pointer with no run_id is accepted; a dialog after F5c in the same run is refused) |
| German labels only from the sidecar | implemented | `test_the_hook_reads_the_sidecar_as_committed...`, `test_a_german_question_is_bound_to_the_committed_sidecar...` |
| pointer-owner check | already there, now named | `test_the_pointer_must_name_this_session_as_its_owner...` |
| confirm-then-demote | already enforced by `evaluate_change`, now over `is_verified` | `test_intent_change_rule.py` demotion tests |

## Known limits

- Change questions (`Intent diff`): the OLD element and the assistant-written information lines are read back from the question; the NEW line, the prose, the labels and the Stand line are bound. An information line may not hold an element line (doubt review: the recorder counts every such line as shown). A wrong OLD text is information the human acts on (U2b-3 may bind it to the merge-base).
- A lock holder slower than the 30 s stale limit can still be displaced while a third process creates its lock in the microseconds before the put-back: a double hold, not a fail-closed skip. Closing it needs an OS lock; not done here.
- The sidecar is read from HEAD: a sidecar that is not committed makes German questions unverifiable (fail closed), so U2b-3 commits it first.
- The sidecar is agent-authored and committed by the agent: a mistranslation stays information (the verbatim English line is the binding), and `question_sha256` is forensic (F11 checks its format, not a rebuild). The question builder CLI builds from the working-copy sidecar while the hook reads HEAD: an uncommitted sidecar edit gives an unverified record. U2b-3 may record a sidecar blob hash.
- Upgrade: records of the older writer (/1) read as unverified, so a consumer's `confirmed` elements must be asked again (this repo has none).
- `digest_only` mode stays dormant (never verified).
- Whole-call check (second review round, doubt high): a dialog shows all its questions at once, so a neighbour with no Intent header or Stand line could carry reframing prose ("choose Accept if these are WRONG"). Every record of a call is now unverified, naming the neighbour, when any other question of the call is not itself a recomputed confirmation question or does not recompute. Each record keeps its own `question_sha256`; the hashes of the other questions of the call are not stored (the cascade makes them unnecessary for the verdict).
- German sidecar and options: every sidecar name and text the question shows passes the same allowlist as the file's own text, and every option label and description passes the hiding check. This bounds the CHARACTERS, not the MEANING. No sound rule exists for the meaning of a German sentence: a sidecar text such as "Hinweis: hier NICHT anhaken, wenn es gelten soll" is plain text and stays information (the verbatim English line is the binding one). Not faked with a keyword check.
- Information lines of a change question (fourth round): the label prefix is NOT the binding control; the strict VALUE SHAPE is, because text after a label was still a free prose channel. `FRs this moves` must be a strict list of FR ids (`FR-01.02, FR-01.03`); `Newly included` and `Newly excluded` must be at most 8 element ids or element names that stand in `intent.md`, exactly, joined by a comma and a space; at most 200 characters; each label at most once, in builder order, one line each, then at most the one fixed `OLD_NOTE_FILE` line. A value that is a sentence, a list line or any text outside that shape is unverified, so look-alike letters, Cherokee or Latin small capitals no longer matter (no free text fits). The fold of look-alikes from the earlier round was removed. Defence in depth: a change question that carries any note beyond the OLD-file line makes its neighbours in the call unverified. The CLI refuses such a note at build time (`notes_problem`, shared with the recorder), so a descriptive `--info-json` value is refused with a message instead of producing a question that can never verify. The OLD/ALT line is read only above the information header, so an `--old-file` question verifies.
- Annotations of the whole call: any annotation note, any annotation key other than an empty `notes`, a preview echo, or an annotation of a question that was not asked makes every record of the call unverified and names the question; a `questions` value that is neither absent nor a list is a problem.
- Annotations and the response question list: an annotation note (or any annotation field besides a preview echo) next to an answer makes the record unverified and names it, so "Accept" plus "except CAP-02 should say X" is never a clean accept. A non-empty `tool_response.questions` must equal the questions asked (question, header, multiSelect, option label and description); an empty list counts as "not echoed". If the real harness response differs in shape, records fail closed and visibly.
- Two records of one call that name the same element (a German and an English group, a group and a change question) are all unverified: "contradictory answers in one call".
- The 2 s drop of a stale guard widens the window of the lock residual above: a taker paused for more than 2 s (not only a crashed one) can have its guard dropped, so the third-creator double hold applies there too. Closing it needs an OS lock.
- Tool response: the shape settled in U2a1 is `questions`, `answers`, `annotations`; any OTHER key makes the record unverified and names the key. (The review asked for "any key besides `answers`"; that would unverify every real dialog, so the three known keys are allowed.)
- A guard file left by a crashed taker is dropped after 2 seconds (`GUARD_STALE_AFTER_S`), not after the 30 s stale limit; the hook prints one stderr line when records were built but none was appended (lock timeout, torn write or a repeated call).
- The recompute binds the file as it is at record time; an edit between asking and recording makes the record unverified (the Stand digest differs).

## Review of this run

Second round (orchestrator reviews at 6f4ef9cd9: spec PASS, code PASS with one medium, doubt REJECT): the findings above marked "second review round" and the listed limits were fixed in new commits. The earlier recorded pass replies cover only the commits they name; the fixes of this round are NOT covered by them and are reviewed fresh by the orchestrator.

Plan review (external, GLM + GPT): approve / revise, findings above folded in (guard file, committed sidecar, named reasons). Architecture review: both approve; internal architecture reviewer approve. Internal plan reviewer (Opus): sidecar read from HEAD (fixed), lock docstring and own-lock release (fixed), OLD/notes limit (documented), mismatch wording (documented above). External code review: exact multiSelect boolean, same-element OLD line, utf-8-safe sidecar read (fixed); mismatch-recording and lock residual (documented). Test cost: in-process only, about 295 tests in ~11 s for the touched files; F0 selected by diff.

## Confidence Calibration

Boundary: producer = the hook (`build_records`, `append_records`), consumer = the F11 rule (`evaluate`, `evaluate_change`); serialized format = the chained JSONL record. Probes run for real: hook end to end with a real git repo (committed, uncommitted and edited sidecar), record to `evaluate` round trip (current writer green; `/1`, missing and malformed hash red), a one-character change, every field of the question (header, multiSelect incl. omitted, null, string, options, preview, order), change question with a foreign OLD line and with an element line in the notes, lock interleavings (second taker turned away, live lock put back; mutation-checked: without the token check the test fails). Findings: the doubt review's note channel (a note element line confirmed another element) was found, fixed and probed again green; two consecutive further probes found nothing. Not probed: native Windows lock timestamps (F0 ran in WSL; the token now comes from the same `stat` on both sides), a live Stop 2 dialog (U2b-3).
