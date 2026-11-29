# A driven release waits for its PR merge, then closes (close-phase runs twice)

Run: `iterate-2026-11-28-u6-changelog-pipeline-waits` · campaign `dfp-changelog-followups`, unit U6 · FINDINGS D113(7), D2, D110 · FR-01.09.AC11 (restored, auto mode).

Operator decision 2026-11-28 (brief rev 2, sections 1 and 5): a pipeline-started release also waits for its pull request to be merged before tagging. Until now a driven (pipeline) release from a feature branch pushed its tag on the release commit with the PR still open (D2, AC11 violated); after a squash merge that tag was off the trunk (D110). U5 gave the run loop a `waiting` answer; this unit makes the changelog phase emit it.

**Flow.** `release_verify.waits_for_merge` is now true for any feature-branch release, hand-invoked or driven. A driven run's first pass ends after `record-event`: `push-tag` answers `waiting_for_merge` and marks the release run state (`release_run.json` in the git directory) `waiting_for_merge`; `close-phase --release-status waiting` writes the dashboard and the handover note but no `phase_history` entry (the gate reads that only from the pass that finishes), verifies the claim (the PR is OPEN on the host, the tag is not on origin, the release is not on the base yet) and returns `waiting: {reason, pr_url}`, which the phase-runner hands to apply. After the merge and Resume the same task is dispatched again: `prepare` answers `resume` from the marker before the setup script runs (`release_resume.py`), so no second version, PR or tag is made, and the phase goes on at `push-tag` (waiting again, `pr_closed_unmerged`, or U3's proof after a squash and the tag push). The second `close-phase` writes all three canon records, requires the tag on origin and the release on the base, and clears the marker. SKILL.md says close-phase runs twice in a release that waits.

**Guards.** A marker whose release is not whole (no record, no local tag, no PR, a trunk release) stops `waiting_release_incomplete`; a dispatch of another run (its `SHIPWRIGHT_RUN_ID` differs from the stored one) stops `waiting_release_other_run` and never adopts the release (external code review: a run ended as failed while waiting leaves its marker). A failed final close keeps the marker so a recovered re-dispatch resumes.

**Run plugin (carried in from the U4/U5 reviews).** The Stop banner's "end the run as failed" line is now `orchestrator.py mark-phase-failed ...`, which ends the task and the run (`recover-phase-task --force-status failed` failed only the task); it is printed only when every id is a plain token. The PR link pattern has no Markdown link characters (`[ ] ( ) ! * '`), in the contract, the hook mirror and the changelog producer (a test pins all three equal). An unreadable loop state refuses a result for a changelog task (`loop_state_unreadable`) before anything is written.

**Not done here.** The pinned prose is not re-pinned: the wait is a step-order rule in `scenario_core.release_flow`; no replay command changed. Re-pinning would pull in D116's merge-line switch, which moves every autonomous trace, so the AC16 exemption (`UNIT_TESTED_UNTIL_U6`) outlives U6 (FINDINGS D117). A driven close has seven checks, not eight (no `tree_clean`, F10; FINDINGS D118). The optional ask-human override item is deferred.

**Golden.** Approved deltas (D113(7), brief unit U6) for SKILL.md, release-workflow.md, scenario_core.py, driver_cli.py, driver_replay.py, scenarios_modes.py, oracle.py and S13.trace.json; S13 now replays the two-pass wait with a merge in between and the gate passing.

**Reviews.** Architecture (external GPT + GLM approve; internal opus) and plan (external revise, internal opus): push-tag sets the marker on the wait (crash-safe) and clears it on a closed PR; the waiting claim is checked, not believed; the waiting pass writes no phase_history; an incomplete release under a marker stops. Rejected with reason: "clear the marker on any non-waiting close" (a failed final close keeps it so a recovered re-dispatch resumes). Spec review (opus): pass; guide 4.8 updated. External code review (GPT revise, GLM approve): the waiting pass now asks the host that the PR is OPEN (a squash merge leaves the release commit off the base); another run never adopts a waiting release; all three link patterns pinned equal. Code review (opus): pass; the resume answer carries `paths` and `release`, the banner names the claim owner and the project, and offers no re-run that cannot recover a closed PR. Doubt review (opus): pass; the waiting pass records the owning run id, a new prepare that reuses the state drops the mark, the incomplete-release stop names the run-state file, an unreadable PR state in a driven run is `merge_state_unknown` (retryable), the banner refuses an orchestrator path with shell characters.

## Self-Review

1. Spec Compliance: pass. 2. Error Handling: pass. 3. Security Basics: pass. 4. Test Quality: pass. 5. Performance Basics: pass. 6. Naming & Structure: pass. 7. Affected Boundaries: pass (the close-phase `waiting` block round-trips into the run plugin's apply in the e2e test; the run-state marker round-trips push-tag/close-phase to prepare). Details: `.shipwright/planning/iterate/iterate-2026-11-28-u6-changelog-pipeline-waits/self-review-payload.json`.

## Confidence Calibration

Boundaries: (1) changelog close-phase `waiting` block to the run plugin's result contract and apply; (2) release_run.json marker written by push-tag/close-phase, read by prepare; (3) the PR link pattern in three copies. Probes: real-git e2e with a bare remote and the gh stub (first pass, re-dispatch, squash merge to gate pass, closed PR, trunk). The external review then found the squash-window gap (finding), fixed and re-probed by the e2e with a waiting claim after the merge and a closed PR (no finding). The doubt review found the owner-id gap (finding), fixed and re-probed by the re-dispatch test with an owner and another run, then the full changelog and run test roots (no finding, twice). Asymptote reached. Not probed: a real GitHub host (the stub carries the `gh pr view --json state` contract).

## External-Code-Review-Findings

| Finding | Disposition |
|---|---|
| (high, GPT) another run adopts a pending release after the run ended failed | accepted-and-fixed: `waiting_release_other_run`, owner recorded by the waiting pass |
| (medium, GPT; low, GLM) waiting close treats "release commit not on base" as "PR open"; wrong after a squash | accepted-and-fixed: the waiting pass requires the PR OPEN on the host |
| (medium, GPT) AC2 says 8 of 8, the test asserts 7 | rejected-with-reason: a driven close has no tree_clean check by F10; all its checks pass (FINDINGS D118) |
| (low, GLM) KeyError on a marker without version | rejected-with-reason: `release_runstate.load` refuses a state without a version |
| (low, GLM) driver_cli waiting heuristic could move guided traces | rejected-with-reason: the full golden suite moved only S13 |
| (low, GLM) the producer's link pattern has no equality test | accepted-and-fixed: all three copies pinned to the contract |
