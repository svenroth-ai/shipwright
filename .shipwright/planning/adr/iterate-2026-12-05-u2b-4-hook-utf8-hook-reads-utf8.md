# The confirmation hook reads its payload as UTF-8 (U2b-4)

Run `iterate-2026-12-05-u2b-4-hook-utf8`, campaign intent-pyramid, unit U2b-4. Spec: `.shipwright/planning/iterate/campaigns/intent-pyramid/sub-iterates/U2b-4-hook-utf8.md`.

## Decision
`intent_confirmation_hook.py` reads `sys.stdin.buffer` and decodes strictly as UTF-8 (`read_payload`). Invalid bytes print one stderr note and record nothing; `main()` stays fail-open (exit 0, no stdout). Not taken: `sys.stdin.reconfigure(encoding="utf-8")` (mutates global stream state) and `PYTHONUTF8=1` in `hooks.json` (the command line differs per shell and the hook would still be wrong when started any other way).

## Architecture Review
External (`--mode architecture`): glm approve, openai approve, no finding that changes the plan (glm: the sibling-hook audit is a to-do list someone must read; recorded below). Internal (`architecture-internal-reviewer`, opus): approve; asks for the env-var alternative to be named (done above), the exit code of the refusal path (0, asserted in the test) and the output side (the hook's reads name `utf-8`, records are written as bytes, stdout carries only `json.dumps` ASCII).

## External-Plan-Review-Findings
| Finding | Disposition |
|---|---|
| glm medium: other I/O of the hook may use the console code page | accepted-and-checked: reads use `encoding="utf-8"`, records are written as bytes (`open(target, "ab")`), stdout is `json.dumps` ASCII |
| glm low: stderr note must be asserted, control test must be explicit | accepted-and-fixed: the test asserts `not valid UTF-8` on stderr; the control decodes the bytes as cp1252 and runs the real `handle_payload` |
| openai: closeout steps (ADR, cascade, F11) and the sibling audit destination | accepted: this record |
| opus-plan-reviewer medium: test (a) must also check the action is not `unknown` | accepted-and-fixed: asserts `action == "accept"` and `answer_label == "Annehmen"` |
| opus-plan-reviewer low: the deny path through the new reader | accepted-and-fixed: subprocess test of the PreToolUse guard under cp1252 |
| opus-plan-reviewer low: BOM; misleading `.replace` in test (c) | BOM: rejected-with-reason (Claude Code sends none; a BOM fails JSON parsing and fails open, probed); test (c) simplified |

## Confidence Calibration
Boundary: Claude Code (UTF-8 stdin) to hook to record file. Probes run in a real subprocess with `PYTHONIOENCODING=cp1252`: German payload with umlauts, sharp s and middle dot (verified); ASCII-escaped JSON (verified); an emoji in an extra field (verified); CRLF inside the JSON (verified); empty stdin (exit 0, nothing recorded); BOM-prefixed payload (exit 0, nothing recorded, silent: the one finding, accepted as above); non-UTF-8 bytes (exit 0, stderr note, nothing recorded). The probes after the BOM finding found nothing: asymptote reached. Not probed: a UTF-16 payload (not Claude Code behaviour).

## Doubt-review answers (Stage 3, opus)
- Medium, sibling guards: accepted and rated as a guard bypass, not cosmetic garbling. On Windows `json.load(sys.stdin)` raises on any payload with a character whose UTF-8 bytes include 0x81, 0x8D, 0x8F, 0x90 or 0x9D (for example U+1F44D, `Á`); the guards below catch that and fail open, so no deny. Follow-up for the owners, not changed here (spec: only this hook).
- Low, guard test could not go red: accepted-and-fixed. The probe now carries `Á` and U+1F44D; run against the old `json.load(sys.stdin)` the recorder test, the invalid-bytes test and the guard test are all red, against the new code all green.
- Low, strict decode on the PreToolUse path: rejected-with-reason. Claude Code serialises well-formed UTF-8 (lone surrogates are escaped to ASCII by JSON.stringify), so invalid bytes do not reach the guard in practice; decoding with `errors="replace"` would muddy AC99.
- Code review (Stage 2) lows: strict `.decode("cp1252")` in the control, `BinaryIO` annotation and moving `_git` into the fixtures: rejected-with-reason (optional, no behaviour change; kept the reviewed code unchanged).
- External code review: openai/glm "revise/approve" findings only ask for this very record (audit, ADR, cascade, F11), which the diff they were given could not contain: accepted, this file.

## Sibling hooks in shipwright-iterate (report only, not changed)
These use `json.load(sys.stdin)` (console code page decode), the same pattern: `bare_python_stdin_guard`, `codex_activation_mint`, `codex_pretooluse_gate`, `ensure_shared_cache`, `iterate_stop_finalize` (reads and discards the payload), `iterate_stop_guard`, `iterate_worktree_gate`, `runner_spawn_guard`. `run_if_cache_ready` already reads `sys.stdin.buffer`.
Where non-ASCII payload text is compared they are affected: `bare_python_stdin_guard` and `codex_pretooluse_gate` (command text, paths with a non-ASCII user name), `iterate_worktree_gate` and `codex_activation_mint` (prompt text, cwd and paths), `runner_spawn_guard` (cwd). Mostly ASCII fields (ids, event names, transcript path): `iterate_stop_guard`, `ensure_shared_cache`; none: `iterate_stop_finalize`. cp1252 also raises on its undefined bytes (0x81, 0x8D, 0x8F, 0x90, 0x9D) that occur inside some UTF-8 sequences; an affected hook then fails open silently, which for a guard means no denial. Follow-up, if the owners agree: one shared byte-reading helper for all hooks, not copied fixes.
