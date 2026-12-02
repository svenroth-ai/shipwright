# Mini-plan: U11 findings from a real release session (medium)

Spec: .shipwright/planning/iterate/campaigns/dfp-changelog-followups/sub-iterates/U11-release-session-findings.md

## Approach
- Item 1: new `release_trunk_fresh.py`; `prepare` asks the remote for the trunk right after setup, and when the current branch is a trunk it runs `git fetch origin +refs/heads/<trunk>:refs/remotes/origin/<trunk>` (no prompt, URL redacted) and `rev-list --left-right --count HEAD...origin/<trunk>`; behind (or diverged) = stop `trunk_behind_origin`, exit 1, nothing written. Fetch/count failure = notice. A release branch is not judged (U3/U4 own the merge-time question).
- Item 2: ownership = the audit (`/shipwright-compliance`) per the artifact-write matrix, so `release_sync.sync` snapshots `audit-report.md` bytes before the evidence run and puts them back after it (also on failure). One local change, no cross-plugin flag.
- Item 3: `release.py prepare --autonomous` (default asks). `prepare` stores `autonomy` = autonomous|guided from the call; in pipeline mode it takes the autonomy of the pipeline run's config; the project key is read for no hand release. Downstream readers (gates, verify, merge-ready, concurrent guard) keep reading the run state, so they need no change. Docs: SKILL.md, first-actions, release-workflow, guide 4.8 + Appendix B, hooks-and-pipeline.
- Golden freeze: the CLI driver passes `--autonomous` when the scenario's run config says autonomous (what a person does per call); four frozen files move, approved deltas, no trace moves.

## Tests
New `test_release_u11.py` (real git, bare origin, clone behind: stops; diverged; current; release branch; no origin = notice; sync+commit with a tracked stamped audit report, with a control; autonomy per call/pipeline/project; CLI flag). Existing tests that set autonomy through the project config now pass the flag.

## Alternative approach considered
Item 2 via a flag through update_compliance (three layers, cross-plugin) or the commit step counting the file in: rejected, the file is not the release's.

## Risks
`trunk_behind_origin` adds a network call to every prepare on a trunk (30 s lookup + 120 s fetch bounds). A re-run of an autonomous release must repeat `--autonomous` (documented).
