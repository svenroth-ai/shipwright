# The golden replay runs the live merge line (D116)

Unit U8b of campaign dfp-changelog-followups. No product behaviour changes: the frozen replay, its pinned prose and its traces.

## Decision

`SKILL.md.pin` is re-pinned to the live `SKILL.md`. The CLI driver's `merge-pr` runs `release.py merge-ready` and the line it prints. The replay driver restates the same answer on its own (it cannot call `merge-ready`: that needs the run state and release record only `release.py`'s own steps write), asking the host `pr view` then `repo view`, so both drivers reach the same traces. FR-01.09/AC16 is asserted by scenarios S2a, S2u (merge commit), S2s (host allows only a squash), S2m (base moved), S2h (request changed after the check) and two promise tests. `UNIT_TESTED_UNTIL_U6` and its exemption code are removed. Golden lock re-pinned; `approved_deltas.json` is empty again (the approved deltas, citing D116 and this unit, are in commit 7e533ca76).

## Architecture Review

Brief reviewed without the plan. Internal reviewer: approve (take option B; low notes below). External: glm approve, openai approve.

- Replay merge line should be tied to the pinned prose (internal, glm): accepted in part. CITES pin the prose line `gh pr merge` and the `merge-ready` line to the re-pinned copy; the equal-traces rule between the drivers catches drift of the printed line. A pin-equals-live assertion was rejected-with-reason: it would force every later SKILL.md edit (U9, U10) to re-pin.
- Cover the refusal path (internal): accepted-and-fixed, S2m and S2h assert no merge call and an open request.
- One scenario would do (glm low): rejected-with-reason, the spec asks for squash and merge commit both reachable.

## External-Plan-Review-Findings

| Finding | Disposition |
|---|---|
| Trace-structure assertion for question order (glm medium) | rejected-with-reason: the CLI/replay trace equality already fails on any order or count drift |
| S2h must really move the head between answer and merge (glm, openai medium) | accepted-and-fixed in part: the late commit lands before the answer, so merge-ready refuses and no merge is attempted; the host-refuses-pinned-line case stays an L1 test (test_release_merge_ready_e2e) |
| Rebase method has no scenario (glm low) | rejected-with-reason: the restatement picks it by the same rule; L1 tests cover it |
| Other markers of the exemption (glm low) | accepted-and-fixed: grepped the repo, only the two named test files and the promise list used it |
| approved_deltas wiped by repin (glm low) | rejected-with-reason: the earlier units' deltas are folded into the lock by design (brief section 2) |
| Full-corpus diff before repin (openai medium) | accepted-and-fixed: only S2a, S2u, S12a-c changed, three traces added |

## External-Code-Review-Findings

| Finding | Disposition |
|---|---|
| high (openai): the diff holds no trace files, the lock would fail | rejected-with-reason: the reviewed diff excluded `*.trace.json` on purpose (size); the traces are in the commit and `golden_lock.py --check` is green |
| medium (openai): `merge_line` must require a `gh pr merge` command | accepted-and-fixed: the replay driver asserts it, lock re-pinned |

## Internal and plan review (opus-plan-reviewer, no high findings)

- Stale doc range AC01 to AC15: accepted-and-fixed (docs/hooks-and-pipeline.md).
- S2h does not exercise the host-side head refusal after the check: accepted-and-fixed in wording (D143, promise list); the host-side case stays an L1 test.
- Replay restates only part of merge-ready; log keys differ between drivers; S2a/S2u compare with the stub's head: accepted as low, documented in the step_merge_pr docstring, not built.

## Code and doubt review (opus, no high findings)

All accepted as low or documented, none built (each would move a frozen file after F0 ran):
- AC16 entry stays `oracle: test` though both promise tests read the stub's argv log (code, medium): the oracle restates the method rule independently of the code; splitting a `trace` entry is a follow-up (FINDINGS D147).
- Promise tests lean on scenario_support helpers; replay settings check looser than merge-ready; `hasattr` clause; `line` vs `argv`; S2a/S2u compare with the stub's head; no scenario for a merge commit with a moved base or a rebase-only host; the machine-path regex ignores a backslash drive path (older hole); reference pins left at their stop-3 state (D142): D147.
