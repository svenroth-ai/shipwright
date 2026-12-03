# Appending units to a running loop, and the generator's extend

Campaign dfp-generator, unit G8. Spec: the unit spec and brief section G8. Complexity medium.

## Decision

`loop_claim.py add-units` (logic in the new `lib/add_units.py`) appends units to a running `kind == "sub_iterate"` loop. `conversion_campaign.py extend` (logic in `lib/conversion_extend.py`, texts in `lib/conversion_extend_units.py`) uses it after gate 1: it validates the operator's decisions file once, builds Ts (only if T0's inventory plans a seam), T1, Tp, T2..Tn (one per distinct `cli:` block of the inventory), Tw, Tr, Tz and one fix-wave unit per take-along finding and gate (each depending on Tz only), appends them, and clears the gate hold in the same write.

## Decision: three stores, one lock, a safe write order

A unit lives in the spec file and the `campaign.md` row, in `status.json` and in `loop_state.json`. `add_units` runs under `loop.lock`, refuses first (nothing written), then writes spec files, `campaign.md`, `status.json` and `loop_state.json` LAST, each file atomically. A unit is claimable only through the loop row, so an interruption leaves only inert rows; running the same append again heals them (an identical row or file is kept, a different one refused with a hint). The hold is cleared in the loop-state write (`gate_hold.clear_in_state`, the one clearing rule, shared with `clear_hold`), so there is no moment with the units missing and the hold gone, which would let `next-batch` finalize. `campaign_progress.py` (`start`, `update-status`, `regenerate`) now takes the same lock (`status_lock`), so a status update and an append lose neither the update nor the rows; the campaign status goes back from complete to active.

## Decision: reading the answers once

`extend` copies the decisions file bytes to `decisions.recorded.json`, validates that copy with `conversion_report.py decisions --json`, and records the resolved answers, the check code (`t0_fingerprint`), the file hash, `--confirmed-by` and the built units in `decisions.resolved.json`. A re-run after an interruption uses the record, never the live file (disposition lines edited after gate 1 change the live fingerprint, as G7's review noted). Every approval must be yes: a no is valid input, and what it stops is `extend`. Free text of the answers (`expectations`, `tp_test`) is quoted as data in a unit's text, never as an instruction.

## Decision: readiness is checked in code

`extend` refuses unless the loop holds the gate hold, is not finalized, every unit is `merged`, and T0's `merged_commit` is an ancestor of the worktree's HEAD (so T0's outputs, which the decisions command reads, are in the worktree: the sync G7 left to G8). The campaign session lock is taken fresh under `--session-id`; a different live session refuses.

## Documented limits

- The decisions file is the operator's confirmation (P17a). Code cannot tell who wrote it: `--confirmed-by` is required and recorded, and the reference tells the orchestrator to pass it only after the operator says the file is theirs.
- Other writers of `status.json` (the per-unit finalize regeneration, the churn resolver) run in other worktrees or at merge time and take the same `loop.lock` as `add_units` (the shared `write_campaign_status`), each through its own temp file.
- The session-lock staleness threshold is the existing default of `campaign_session_lock`.

## Alternatives rejected

A second campaign and loop for the later units (more standing machinery); merging new units into the loop's start command (breaks "resumed means no change" and a finished loop staying closed); all units at start with some skipped (their number depends on the answers).

## Review dispositions (external plan, architecture)

- Plan review, GLM: hold clearing is already explicit (only with a reason), so the command stays general: rejected-with-reason. A traceback on lock timeout in `campaign_progress.py`: accepted-and-fixed (clean error, exit 1). Other writers of `status.json`: audited, `regenerate` now locked, the rest listed above. A claim in the append window: claims read `loop_state.json` only, which changes last; a test claims between a crash and the retry. Recovery hint for differing leftovers: accepted-and-fixed. Wave units blocked behind a failed Tz: the loop's existing blocker report names it.
- Plan review, OpenAI (revise): crash recovery protocol: covered by the write order and the healing retry, tested at each write boundary including a claim in between: rejected-with-reason that a persisted append identity is needed (identical units heal, different units are refused). A stale `extend` racing a replaced hold: the under-lock clear refuses when no hold exists and duplicate ids are refused; a replacement hold is not a supported flow: rejected-with-reason. Lock audit: accepted-and-fixed for `regenerate`.
- Architecture review (GLM approve, OpenAI approve): no findings that change the design; write order already puts the loop row last.
- Internal architecture review (revise, no reject): keep the append general (the unit spec asks for refusals of a finalized loop and of claimed units, so it must work on a running loop): rejected-with-reason. Hold cleared only with a committed append, in one write: already so, tested. Idempotent retry, claimability-last order: already so. `update-status` lock: done. Fix-unit ids built only from `F-nn` / `W-nn` shapes: accepted-and-fixed. Campaign status `complete` while the hold is set is read only by the board; G9's closure check, not the Tz edge, keeps the wave from claiming with open findings (stated limit, G9). Writing through the owning modules' writers: rejected-with-reason; a contract test pins the rows byte for byte to what `init_campaign` writes.
- Internal plan review (approve with fixes): `tp_test`, weight entry ids and block names are checked before they go into a code span (no backtick, no control character; block names `[a-z][a-z-]*`), answer ids must be `F-nn` / `W-nn`: accepted-and-fixed. The record is written atomically, and on resume its copy of the answers must hash as recorded and its units must equal what the recorded answers build (a torn or tampered record is refused with the reset steps): accepted-and-fixed. `add_units` refuses when the state and the campaign directory do not share one `loop.lock`: accepted-and-fixed. `campaign_progress._save_status` and `write_campaign_status` replace atomically; the finalize projection stays outside `loop.lock` (stated limit above): accepted-and-partly-fixed. Table titles with any line break, CRLF specs on retry, a finished run run again (exit 0, `already_extended`), `fsync` before the replace, `.get` on the decisions command's JSON: accepted-and-fixed. A leftover `campaign.md` row is compared by id only: rejected-with-reason (the status row and spec file are compared by content and decide the refusal).

## External-Code-Review-Findings

| Finding | Disposition |
|---|---|
| Unguarded record read when no hold is set (glm, medium) | accepted-and-fixed: refuses cleanly, with the reset steps |
| A `no` answer leaves the recorded copy; the test does not check it (glm medium, openai medium) | accepted-and-fixed: the copy is written as a temp file and published only after every check; a refused run leaves no copy and takes no session lock; the refusal test now checks both |
| Leftover spec that is not UTF-8 raises (glm, low) | accepted-and-fixed: counts as other content and is refused |
| Status row healed with another status or spec path (glm low, openai high) | accepted-and-fixed: slug, status, spec path and dependencies are all compared; a `campaign.md` row of the same id with other content is refused too |
| Sibling campaign directory under the same lock (openai, high) | accepted-and-fixed: the hold's campaign must be this directory's name, and every loop unit must be a unit of this directory's `status.json`; the case of a loop with no hold and a consistent sibling copy is a stated limit |
| Readiness checked before the lock, append after it (openai, high) | accepted-and-fixed: `add_units(require=...)` re-checks under `loop.lock` that the hold is the same one and that every unit is still merged |
| git timeouts escape as a traceback (glm, low) | accepted-and-fixed: refused with a message |
| Heal retry lists already-present ids under added (glm, low) | rejected-with-reason: the loop row is written last, so on a retry every id really is appended to the loop |

## Internal code review findings (round 1, reject)

| Finding | Disposition |
|---|---|
| `test_add_units.py` 301 lines (high) | accepted-and-fixed: two lock tests merged, 296 lines, no baseline entry |
| Units built after the lock and the copy were published (medium) | accepted-and-fixed: the units are built first; an operator text that cannot be quoted refuses before anything is published or locked, with the builder's own message; end-to-end test added |
| Windows replace without retry in `_save_status` and `write_campaign_status` (medium) | accepted-and-fixed: both use `retry_on_permission_error` |
| The concurrency test may not overlap (medium) | accepted-and-fixed: the test holds `loop.lock`, starts the six update-status processes, proves they are still waiting after 3 s, then releases and appends |
| Timeout leaves the temp copy; `already_extended` read outside the guard (low) | accepted-and-fixed |
| `git merge-base` run while holding `loop.lock` (low) | accepted-and-fixed: under the lock only the hold, the merged state and T0's merged commit are re-checked; the ancestry check runs before |
| Readability of `_plan` (low) | accepted-and-fixed: two plain checks and `_pick` |
| `status_lock` lives in `add_units` (low, optional) | rejected-with-reason: moving it touches more modules than this unit's scope; the helper is small and tested |

## Internal code review findings (round 2, pass with one medium)

| Finding | Disposition |
|---|---|
| Fixed temp-copy name shared by concurrent runs (medium) | accepted-and-fixed: the temp copy is named per process |
| Dead `TimeoutExpired` branch around the append (low) | accepted-and-fixed: removed |
| A failed record write leaves a published copy and the message says nothing written (low) | accepted-and-fixed: both copies are removed on that path |
| A record of the wrong shape raises instead of refusing (low) | accepted-and-fixed: `TypeError` and `AttributeError` are caught on resume |

## Internal code review findings (round 3, pass, three low)

| Finding | Disposition |
|---|---|
| Message "nothing written" when the append refuses after the record was written (low) | rejected-with-reason: the stores are unchanged and the record is what the next run resumes from; the refusal text names the cause; a wording change would need another review round for no behaviour change |
| Fixed temp name of the record leaks when its write fails (low) | rejected-with-reason: the next run overwrites the same name, so nothing accumulates and nothing reads it |
| Two round-2 fixes untested (low) | accepted-and-fixed: a test for the failing record write and for wrong-shaped records was added (test file only) |

## Doubt review findings (no high)

| Finding | Disposition |
|---|---|
| The record's answers are not tied to the hashed copy (medium) | accepted-and-fixed: on resume the copy is read back and the resolved answers, expectations, check code and "all approvals yes" are re-derived from it and must equal the record; a test edits the answers and the units together |
| Seam ids from T0's inventory reach the Ts spec raw (medium) | accepted-and-fixed: seam ids and scenario ids go through the same inline check |
| update-status can wait behind `mark`'s git fetch for more than the 30 s lock wait (low) | rejected-with-reason: no deadlock, the callers retry, and a longer wait would make every other waiter slower; accepted as a stated limit |
| `write_campaign_status` is an unlocked writer (low, found in review; later raised to medium by the final doubt round) | fixed in the final code commit: it now reads `campaign.md` and writes `status.json` under the same `loop.lock` (`status_lock`), through its own temp file per writer (the shared atomic write), so finalize and the churn resolver can no longer land a stale projection over an append. A lock timeout is reported per campaign and never blocks finalize (best effort, at most 30 s wait). Two changes in what is written: `status.json` has LF line endings on Windows, and the Windows replace retry budget is shorter (0.5 s, the shared primitive's) than the earlier hand-rolled 1.95 s |
| Inventory read twice (low) | rejected-with-reason: it is a committed file at the merge commit the run checked; the record stores the units built from it and the resume rebuilds them |
| Session lock stays held after a late refusal (low) | accepted-and-fixed in the reference: `--session-id` must be the orchestrator's own session |

## Doubt review findings, round 2 (no high)

| Finding | Disposition |
|---|---|
| Resume rebuilds the units from the live T0 inventory, not the one the answers were checked with (medium) | accepted-and-fixed: the record keeps the sha256 of the inventory bytes the units were built from, the build reads those bytes once, and a resume refuses when the file changed; test added |
| `confirmed_by` is not compared on resume (low) | rejected-with-reason: the name in the record is who ran the first, checked, run; a resume run by another name only continues it, and the name is not a security control (stated limit: code cannot tell who wrote the answers) |

Reviewed commits: spec 4111c0a8, code 4e7f37db, doubt 50207d71; the last fix (inventory hash on resume) and test-only additions came after the last reviewer ran and are covered by their own tests.

## Confidence Calibration

Boundaries: the four stores of a unit (spec file, `campaign.md` row, `status.json` row, `loop_state.json` row), the decisions answers file, T0's inventory.

| Probe | Finding | Re-probe |
|---|---|---|
| Append output byte-compared with `init_campaign` output for the same unit | none | none needed (two consecutive clean probes with the unit builder test) |
| Real processes: six `update-status` against three appends, with the lock held while they start | the first version of the test never overlapped (found by review): fixed | clean |
| CRLF spec, title with U+2028, vertical tab, pipe; retry after an interrupted append | CRLF spec made a retry refuse; a title line break split the table row: both fixed | clean |
| Interrupt at each of the four writes, with a `next-batch` between | none | clean |
| Answers file: tampered record, torn record, BOM, edited inventory, backtick and newline in free text | resume trusted the record's answers and the live inventory: both fixed | clean |

Not probed: another worktree running `finalize` while an append runs (it now takes the same `loop.lock`; a wait of up to 30 s is possible and best effort); a Windows reader holding `status.json` open (covered only by the retry, not forced).
