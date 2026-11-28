# Mini-plan: U6 — changelog in pipeline mode waits for the merge, then closes (D113(7))

Run: iterate-2026-11-28-u6-changelog-pipeline-waits · Complexity: medium · Spec: sub-iterates/U6-changelog-pipeline-waits.md

## Problem

A driven (pipeline) release from a feature branch pushes its tag on the release commit while the PR is still open (FINDINGS D2,
AC11 violated). After a squash merge that tag is off the trunk (D110). U5 gave the run loop a waiting result; nothing emits it yet.

## Approach

Changelog plugin:
1. `release_verify.waits_for_merge`: true for any feature-branch release in `standalone` or `pipeline` mode (was standalone only).
   `tag_may_be_pending`: a driven run's tag may be off origin at the closing verify too (a person merges its PR).
   push-tag then answers `waiting_for_merge` for an open PR in a driven run and runs U3's proof after a squash/rebase merge.
2. `close-phase`, driven run, `--release-status waiting`: writes the three canon records (phase_history outcome
   `waiting_for_merge`, not `tagged`), verifies, and on success returns `waiting: {reason: waiting_for_merge, pr_url}` (the U5
   block the phase-runner hands to the master) and marks the run state `waiting_for_merge: true`; a later non-waiting close
   clears it.
3. `prepare`, driven run: when the stored run state is a driven feature-branch release marked waiting, its release record and
   local tag exist, answer `status: "resume"` (exit 0) with the version and PR URL before the setup script runs — so a
   re-dispatch after Resume never makes a second version, PR or tag; it goes straight to push-tag, which reports waiting again
   (PR still open) or proves and pushes.
4. `SKILL.md`: the `resume` answer; Step 7 for a driven run (waits, returns the waiting block); D113(7) "close-phase runs twice in
   a release that waits for the merge". `release-workflow.md` line 5. docs/hooks-and-pipeline.md and docs/guide.md 4.x.

Run plugin (carried in from U4/U5 reviews):
5. Stop-hook waiting banner: "stop the run there" prints `mark-phase-failed --session-uuid <claim> --version <v> --error ...`
   (ends the run failed), not `recover-phase-task --force-status failed`; a test runs the printed command.
6. `PR_URL_RE` (contract and the hook's mirror): no `[ ] ( ) ! * '` in the path.
7. `waiting_gate`: an unreadable loop state for a task whose phase can wait refuses `loop_state_unreadable` (fail closed, like
   `apply_waiting`); other phases unchanged.
8. CLI test: `single-session-apply` of an ok result for the held dispatch exits 2 with `held_for_outside_event`.
9. Optional low item (ask-human card override while waiting): deferred, recorded.

Golden harness (approved deltas, D113(7) + brief unit U6): `scenario_core.release_flow` — a driven run waits like a guided one;
`driver_cli.step_close_phase` — no page step ran → `--release-status waiting --release-note "waits for the PR merge"`;
`scenarios_modes` S13 — first pass waits (AC11 now holds, D2 fixed for driven runs), the master holds the phase, a person merges
(stub, merge commit), Resume, second pass push-tags/release-page/close-phase, apply with the gate; `oracle.expect_ac11_violated_today`
removed (no scenario reproduces D2 any more); `S13.trace.json` moves. No new frozen file → no re-pin.

Pinned prose (D116): not re-pinned. The driven-run wait is a step-order rule stated in `scenario_core.release_flow`; no replay
command or citation changes. Re-pinning would pull in D116's merge-line switch, which moves every autonomous trace — outside a
driven-run unit. AC16 stays unit-tested (exemption unchanged).

## Tests

- New `test_release_pipeline_waits_e2e.py` (changelog root): driven release on real git with bare remote + gh stub: first pass
  leaves the tag local and returns the waiting block; a re-dispatch with the PR open answers resume → waiting again, one PR only;
  squash merge → resume → push-tag proves and retags onto S, the guard allows the push, page, close-phase all checks ok, apply
  passes the gate; a driven release on the trunk does not wait.
- Unit tests for waits_for_merge / tag_may_be_pending / prepare resume refusals (not waiting, trunk, standalone).
- shipwright-run: new test file for items 5-8; existing banner test updated.

## Alternative approach considered

Leave `prepare` alone and teach the phase-runner to skip to Step 7 from the master's dispatch payload — rejected: the phase
would have to re-derive the release version and PR from files itself, and a second prepare would mint a new version.

## Risks

Golden traces: only S13 should move; any other moved trace is a STRICT-STOP. Windows/Linux trace equality: regenerate and
compare, Linux check via WSL if available.
