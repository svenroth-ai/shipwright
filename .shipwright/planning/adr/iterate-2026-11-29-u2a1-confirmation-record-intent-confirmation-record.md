# Recorded human confirmation of intent.md elements

Campaign intent-pyramid, unit U2a1 (brief rev 11 section 4). Run `iterate-2026-11-29-u2a1-confirmation-record`.

## Payload finding (verified first, as the spec demands)

What a PostToolUse hook for AskUserQuestion receives could NOT be captured live: a subagent cannot fire a hook. The finding comes from recorded Claude Code transcripts (the `tool_use` input and the `toolUseResult` object that the hook's `tool_response` mirrors). **The live check is still open** (first real dialog, U2b Stop 2); a wrong assumption fails closed and visibly.

- `tool_input.questions[]` carries `question`, `header`, `multiSelect`, `options[{label, description}]` and the full `preview`, on the question and/or on each option (both shapes seen).
- `tool_response` = `{questions (previews stripped), answers {question text: chosen label, or free text for Other}, annotations {question text: {preview (of the chosen option), notes}}}`.
- A multi-select answer is one string; how its labels are joined was not observable, so the hook matches known option labels inside it (longest first) instead of assuming a separator.
- Under Codex there is no AskUserQuestion hook: confirmation is unavailable, elements stay `assumption`.

Fallback: a digest-only record (answer plus file digest, named weaker) exists and is tested, but is DORMANT (`PREVIEWS_IN_PAYLOAD = True`): the review caught that an agent could otherwise pick it per question by sending a question without a preview, which would confirm every element.

## Decision

A PostToolUse hook (shipwright-iterate only, deduped by `tool_use_id` under a lock) re-parses intent.md and writes one chained record per confirmation question to `.shipwright/intent-confirmations.d/<session_id>.<worktree>.jsonl`; a PreToolUse guard denies writes to that folder (`dwell_s` is read from the session transcript's tool_use timestamp, tail only, null on any failure); F11 `check_intent_confirmation` applies the brief's rule. Deviation: the file name carries the worktree folder name (the brief said per session) because one session can confirm in two trees; the brief's Storage line was updated.

Verified means: every verbatim element line in the preview equals the file (id, CAP name, text AND status), the shown digest is the file's, and every ticked multi-select candidate was shown. An unparseable intent.md (P0) is verified false and F11 red, never clean. The element hash covers id, name and text (a CAP rename needs the change flow). F11 also checks that record files only grow against the merge-base.

## Honest limits

Tamper-evident, not tamper-proof: a naive hand-written line is visible, a scripted forgery via the library (copied `writer`, recomputed chain) is not detectable by F11 (no secret exists in the repo), the shell guard is a pattern match, the last line of a file can be cut before the first commit, and a later generic accept resolves an edit (the change-flow linkage arrives with the U2a2 builder), and the meaning of a question is not bound (single-select and many elements per accept as well as a multi-select asking what to remove): that arrives with the U2a2 builder; only a cheap shape check runs now (registry labels, a reject option). `dwell_s` is taken from the transcript because a PreToolUse hook on AskUserQuestion was judged an untested risk to every dialog.

## Review dispositions

External plan review (GPT + GLM, revise): dwell stamp, lock, mode field, P0 record, guard scope were already in the code and are now in the plan; trusted provenance (rejected: no secret available, brief accepts tamper-evident), cross-file latest by ts (brief-defined), real-process smoke test (rejected: campaign test-cost rule). Architecture review (both revise): drop the chain and dwell_s (rejected: the brief and Done-when require the chain; git history does not help because the same agent commits the records). Internal arms (opus): architecture-internal revise, plan review revise; fixed: digest-only agent-selectable, multi-select fallback, guard hardening (case, cd, git checkout), unreadable base red, blind diff evaluated, append-only vs base, file per worktree.

Stage 1 spec review: round 1 REJECT (file name divergence undocumented; payload finding overstated), round 2 PASS. Stage 2 code review: 12 findings (5 medium); all fixed except two accepted (extra process per tool call, folder-name slug collision), both documented. External code review (GPT + GLM): fixed multi-select shown-check, status compare, quoted redirect paths, guard fail-open outside a git project, stamp kept on failed append, hermetic test; rejected a branch-merge test with real git (test-cost rule) and trusted provenance.

## Test cost (campaign rule)

49 new in-process tests in `shared/tests/test_intent_confirmation.py`: about 0.6 s warm, 4-6 s cold on Windows. No subprocess, no git, no new always-on suite (it runs when the shared root runs; the F11 check itself is skipped unless a branch changes intent.md or a record file). One uncommitted manual real-process probe of the registered hook script (3.7 s, deny JSON as expected). Existing tests touched by the change were run once (constitution register, claims registry, gitignore canon, bloat baseline).

## Self-Review

1. Spec Compliance: pass. 2. Error Handling: pass (fail-open hook; lock failure writes nothing; unreadable base and blind diff are red). 3. Security Basics: pass with the limits above. 4. Test Quality: pass. 5. Performance Basics: pass (one extra process per matched tool call, named). 6. Naming and Structure: pass. 7. Affected Boundaries: pass (hook-written file read by F11 in every test). 8. Test Hygiene Probe: pass.

## Stage 3 doubt review (after the code review fixes)

Two high doubts, both addressed: a reject left out of the commit by staging order (F11 now compares working tree and commit), and a verified match in an option the human never picked (only the chosen option's preview, else the question-level one, counts as shown; question text, labels and descriptions may not contradict the file). Also fixed: CRLF chain break (`-text` attribute, CRLF-safe append), dormant digest-only record red in F11, duplicate question texts unverified. Deferred to U2a2 and named in the register note: binding a question's meaning (a multi-select asking what to remove), who answered, a quarantine path for a broken record file. The doubt reviewer ran once; its fixes were checked by tests, not re-reviewed (3f-bis re-reviews).
