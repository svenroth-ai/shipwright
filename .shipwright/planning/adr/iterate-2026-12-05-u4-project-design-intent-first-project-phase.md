# Intent first in the project phase, written and confirmed through code

Run-ID: iterate-2026-12-05-u4-project-design (campaign intent-pyramid, unit U4). Spec: `.shipwright/planning/iterate/iterate-2026-12-05-u4-project-design.md`.

## Context

The project phase wrote requirements first. `intent.md` (purpose, non-goals, capabilities, key scenarios) was never produced there, so nothing sat above the requirements to check them against, and the person confirmed the split structure as raw manifest text.

## Decision

- **Step 1b** drafts `intent.md` before any requirement, in the order intent, non-goals, capabilities, scenarios, then requirements. The agent supplies texts; `intent_write.py draft` assigns ids and forces every status to `assumption`.
- **Step 4** points the person at a rendered page (`intent_render.py --summary`), runs the two dialogs (dialog 1 built by `intent_confirm_question.py`, dialog 2 contrast questions), then approves the split structure by its path.
- **Step 8** runs `intent_write.py confirm` last (a confirmed draft is frozen), then prints the capability summary and the page link. `confirm` flips an element only when the F11 `evaluate` rule accepts it against the hook's records, drops only an unticked non-goal whose latest verified `select` record is about the current text, and exits 1 when `evaluate` still reports problems.
- **Step 6** needs the `intent_write.py ready` guard (missing, unparseable, or without purpose, capability or scenario is exit 1) and writes a `Capability` column and a `## Scenario paths` table.
- `check_intent_first` is a WARNING, strict-exempt until U11. Design flows carry `<!-- Scenario: SCN-nn -->`; a missing or unknown scenario is a warning in the flows gate only.

## Reviews and dispositions

### External plan review (OpenAI revise, GLM approve) and internal plan arms

| Finding | Disposition |
|---|---|
| Step 6 could run after a resumed session without an intent | accepted-and-fixed: `intent_write.py ready` guard in Step 6, test of the resume case |
| A second flow-comment in one design flow was ignored | accepted-and-fixed: `findall`, test with two comments |
| `draft` over a confirmed file | accepted-and-fixed: refused, tested through the CLI |
| Page and summary stale after an edit between dialogs | accepted-and-fixed: re-render before each dialog, test |
| Legacy 7-column project without an intent | accepted-and-fixed: one warning, no error, tested |
| Project check and group P could drift | accepted-and-fixed: permanent parity tests in the compliance suite on the same briefs and on seeded gaps |
| opus-plan-reviewer: unreadable `intent.md` with a confirmed line overwritten | accepted-and-fixed: refuse any unreadable non-empty file |
| opus-plan-reviewer: non-goal dropped by id alone | accepted-and-fixed: drop only on a verified record of the current text |
| opus-plan-reviewer: edit after confirm dead-ends | accepted-and-fixed: `confirm` moved to Step 8 |
| opus-plan-reviewer low: recording hook needs `shipwright-iterate`; "0 requirements" before Step 6; extension FR check | accepted: documented in Step 4, count dropped from the summary, extension check deferred to U5/U11 |

### Architecture reviews

External (GLM approve, OpenAI approve) and internal (approve). One suggestion declined: GLM proposed folding `--summary` into `intent_write.py`. Kept separate: rendering reads, `intent_write.py` writes, and the read tool must never gain a write path.

### Code cascade (all `opus`)

- spec-reviewer: PASS, two rounds.
- code-reviewer: no high finding. Medium (new tests did not carry the new AC tags): fixed. Lows: reason report on `confirm` (fixed later as `unresolved`), duplicated "latest record" loop (fixed: public `latest_by_id` in `intent_confirmation_rule`), duplicated page write (rebutted: two lines in two read tools, a shared helper would couple them), regex for scenario ids and hard-coded intent path in `check-design-gates.py` (rebutted: the design plugin loads `design_gate_extras` flat, where `lib` is the plugin's own package, so importing `lib.intent_parser` there would collide; the gate file is at its 300-line cap), pointer test and misnamed test (fixed).
- external code review (GLM revise, OpenAI revise): Brief package path bypassed Step 1b (fixed), legacy Extension exempt from `ready` (fixed in Step 6 text), summary count mismatch between approval and end (fixed: no counts), purpose not required (fixed), unreadable `intent.md` aborting the flows gate (fixed), unknown scenario in path rows (fixed), `check-design-gates.py` `project_root` (verified defined).
- doubt-reviewer, three rounds plus the coordinator's fresh round:
  - Round 1: renumbering on re-draft (fixed: ids kept by name or text), check not strict-exempt (fixed), `_unticked` ignoring action and status (fixed: `action == select`, not already confirmed), `confirm` not reporting what F11 reds (fixed: `unresolved`), `[confirmed]` substring guard and non-atomic write (fixed), dead-end advice in Step 6/8 and git prerequisite (fixed in text).
  - Round 2: an orphaned old id reused after drop or rename (fixed: old ids stay reserved), follow-on stale untick, unnamed capability crash, tests not pinning the `action` branch (fixed).
  - Round 3: hole refilled two drafts later, name match order dependence, capability without text crash, shared temp name (fixed: ids named by confirmation records and spec rows stay reserved, two-pass name then text matching, text guard).
  - Coordinator round on the merged head: `confirm` must exit 1 on `unresolved` (fixed: code, not prose, is the guard), refusal text must never say delete for a file mentioning confirmed (fixed), reserve ids even without an old `intent.md` (fixed: records and spec rows reserve ids after a worktree reset), unique temp file and no lost draft (fixed: `tempfile.mkstemp`, `confirm` refuses when the file changed while it ran; single-session is the contract, a residual window between the re-read and the replace is accepted).
  - Coordinator code review: UTF-8 stdout (fixed: bytes to `sys.stdout.buffer`), `utf-8-sig` for `--from-json`, dead `ctx` parameter and wrong docstring, unused `_KINDS` field, redundant expression, wrong "no AC is claimed" comments (all fixed), `_project_check` decoding (fixed). `_unticked` stricter than F11 `evaluate` on an edit-with-untick: kept stricter on purpose and made `unresolved` equal to what F11 reds, with a test through the real hook (tick one, type Other).
  - Round 2 on d5e5f5744 (spec PASS, doubt PASS with two advisories, code review one medium):
    - `confirm` wrote the confirmed statuses before exiting 1 on `unresolved`, and a confirmed element freezes `draft`, so a person re-answering dialog 1 was pushed into the iterate change flow (fixed: on `unresolved` it prints the report and exits 1 WITHOUT writing; test: tick one, type Other, file byte-identical, `draft` succeeds). `confirm` is a pure function of the records and can be re-run.
    - Lows fixed: the tick-one-type-Other test asserts exit 1 and the `NG-02: unticked ...` line; the round-trip probe asserts its claim and its docstring names the multi-select shape; the `intent_write.py` docstring documents the third outcome; the temp file takes the old file's mode (else umask default) before `os.replace`. The loop shape of `_fresh_by_id` in `intent_confirmation_rule.py` stays as is (boy-scout item, no behavior at stake).
    - Doubt advisory (prose): any `unresolved` line from `confirm` means asking dialog 1 again for exactly those elements; a fresh verified accept clears "no recorded confirmation" and a hash mismatch; the phase does not complete (no `phase_completed` record) while `confirm` exits 1 (Step 8 and Step 4 text now say so).
    - Doubt advisory (rebutted): `draft` has no re-read-and-compare before `_write` (`intent_write.py:89`). The tool is single-session by contract, the confirmation records survive a lost draft, and a re-run of `confirm` restores the flips when the text is unchanged; a compare there would only narrow a window the contract excludes.
    - Exit-code note: exit 1 means both "refused" (message on stderr, no JSON on stdout) and "unresolved" (JSON report on stdout plus the lines on stderr); a caller tells them apart by whether a JSON report is on stdout.

## Confidence calibration (Step 3.8)

Boundaries: draft -> hook record -> confirm -> F11 `evaluate`; human-edited `intent.md`; JSON input and stdout encoding.

| Probe | Result |
|---|---|
| Doubt rounds 1 to 3 on id stability, untick and overwrite paths | found bugs each round, all fixed |
| Non-ASCII capability name through a real process with a cp1252 pipe and a BOM in the JSON input | found: stdout raised on non-ASCII; fixed (bytes) and tested |
| Round trip: draft, real hook accepts one multi-select over the non-NG ids (a shape the real builder does not produce), `confirm`, F11 `evaluate` | no finding; asserts `unresolved == []`, exit 0 and exactly those five confirmed |
| BOM and CRLF `intent.md` through `ready` and `confirm` | no finding |

Two consecutive probes without a finding: the asymptote is reached for this boundary. Not probed: a real person answering the live dialogs (`requires-interactive-tty`), concurrent sessions writing `intent.md` (single-session contract).

## Consequences

Every new project carries an intent before its first requirement. Gate P is green on two briefs written the skill way. Legacy projects only see warnings. Non-interactive runs leave every element `assumption`. The adopt producer still emits the 7-column header (U5).

## Rejected

Prompt-only writing (the agent could set `confirmed`); a blocking project check now (deferred to U11); changing the adopt template here (U5); folding `--summary` into `intent_write.py`.

## Round 3 on 48f2d92 (delta review, opus code and doubt)

- **Code review, medium (architecture):** `_write` and `_apply_mode` re-implemented mode carrying that `lib.atomic_write.durable_atomic_write` already does (same-directory temp, destination mode carried, fsync, Windows replace retry); guessing `0666 & ~umask` through `os.umask` is rejected there because it flips a process-wide value. Fixed: both helpers are removed, `intent_write` calls `durable_atomic_write`. This also closes the doubt review's Windows leftover (a read-only `intent.md` made the temp file read-only and the cleanup unlink raised).
- **Code review, medium, and doubt review, medium (livelock):** the prompt sent every `unresolved` line, including a broken record chain, to "ask dialog 1 again", which cannot clear a chain problem (the hook appends to the same per-session file, so every later answer is distrusted too) and loops under a hard stop. Fixed in step 4 and step 8: lines that start with an element id mean re-run `intent_confirm_question.py` for the group holding that id, unchanged; record-file lines, an answer still unverified after one re-ask, and every line in a non-interactive run mean stop and hand it to the operator, never loop, never touch the record folder.
- **Doubt review, low-medium:** "exactly those elements" invited a hand-built question, which the hook marks unverified. Fixed by the same wording (the builder's question, passed unchanged).
- **Not changed, stated plainly:** no code gates the `phase_completed` record (`check_intent_first` stays a warning until U11), so "the phase does not complete" is prompt-enforced; the exit code is the code guard. U11 owns the hard gate.
- **Code review, lows left:** the round-trip probe does not read statuses back from disk (the clean-path write is covered in `test_intent_project_phase.py`); the held-back recovery path after a second `confirm` is reasoned, not tested.
## Round 4 on 8719ad8 (final opus spec, code and doubt: PASS, PASS, PASS)

- **Doubt review, three lows (prompt wording), fixed in step 4 and step 8:** the two prompts now share one bound defined by outcome, not by answer type ("the same line is still printed after ONE re-ask: stop"), which also covers an untick of an already confirmed non-goal; both say to stop when `intent_confirm_question.py` itself exits 1.
- **Code review, low (catch-all), fixed in the same two prompts:** "the line is any other shape" stops and hands to the operator, so the split is total.
- **Code review, low, accepted without a code change:** the stderr hint of `intent_write confirm` still says "ask dialog 1 again or fix the element" for every unresolved line. The stdout report and the prompts carry the split remedy and an agent follows the prompt; changing the string would force another review round for a message. Candidate for the shared hook-bytes follow-up unit.