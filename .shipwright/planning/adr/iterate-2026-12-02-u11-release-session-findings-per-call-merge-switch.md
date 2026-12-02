# A release stops on a stale trunk, leaves the audit report alone, and merges only on a per-call switch

Run `iterate-2026-12-02-u11-release-session-findings` (campaign dfp-changelog-followups, U11). Spec: `.shipwright/planning/iterate/campaigns/dfp-changelog-followups/sub-iterates/U11-release-session-findings.md`. Three findings from one real `/shipwright-changelog` release.

## Decision

1. **Stale trunk.** A release cut on a trunk fetches `origin/<branch>` first (`release_trunk_fresh.py`) and stops, changing nothing, when the local branch is behind or diverged (`trunk_behind_origin`), when origin has the branch but it cannot be fetched (`trunk_fetch_failed`), or when the count cannot be taken (`trunk_compare_failed`). No origin, or an origin that answers but has no such branch (`ls-remote --exit-code` exit 2): a notice. A release branch is not judged: U3/U4 own the merge-time question. The check runs before `no_unreleased_changes` because a stale trunk can hide unreleased work.
2. **Audit report.** `/shipwright-compliance` owns `.shipwright/compliance/audit-report.md`, so the release does not count it as its own: `release_sync` puts the bytes back (in a `finally`) after the evidence refresh. Rejected: a flag through `update_compliance`, counting the file into the release commit, removing the stale stamp.
3. **Merge switch.** A per-call `--autonomous` on `release.py prepare` (default: ask before merging). A driven release takes its pipeline run's autonomy; the project's `autonomy` key is no longer read for a hand-invoked release. The stored run-state value the merge and verify steps read is written per call.

## Architecture Review

Brief: where the merge switch lives (project config, run state, per call). External: glm approve, openai revise (fetch fail-open, develop vs default branch comparison, hint for a forgotten flag): all accepted and fixed. Internal (opus): approve.

## External-Plan-Review-Findings

| Finding | Severity | Disposition |
|---|---|---|
| A fetch that cannot run proceeds silently | high | accepted-and-fixed: `trunk_fetch_failed` for an origin that exists |
| develop judged against the default branch | medium | accepted-and-fixed: the branch is passed |
| Forgotten `--autonomous` on a re-run reads as a take-over | medium | accepted-and-fixed: the refusal names the flag |
| `_put_back` outside `try/finally`; fetch brings in tags | medium, low | accepted-and-fixed |

## External-Code-Review-Findings

| Finding | Severity | Disposition |
|---|---|---|
| Origin address printed by the origin-exists lookup | high (openai) | accepted-and-fixed: scrubbed, test with a credentialed address |
| Pipeline mode reads the project-level key | medium | rejected-with-reason: in a driven release that config IS the run's own switch (spec item 3) |
| Failed comparison lets the release go on | medium | accepted-and-fixed: `trunk_compare_failed` |
| Sync overwrites a concurrent audit report | medium | rejected-with-reason: the report is restored only to what the sync found; a concurrent compliance run during a release is out of scope (D175) |
| Merge test never reaches the autonomy gate | medium | accepted-and-fixed |
| Trunk check before the setup refusal check | low | rejected-with-reason: a stale trunk is the more useful answer |

## Doubt-Review-Findings

Round 1: reachable origin without the branch reported as unreachable (medium, fixed: `ls-remote` probe); no override for an unreachable origin (accepted by design); shared ref refreshed while messages said "nothing changed" (reworded); rebase advice vs a local release tag, in-flight run state across the upgrade, golden driver run-config path (accepted lows, D175). Round 2: stale `main` after a default-branch rename, wrong advice when the probe succeeds (fixed), probe timeout (fixed).

## Self-Review

All 7 items pass (record `self`): spec compliance, error handling, security basics (credential redaction, no prompts), test quality (26 tests, real git for the trunk cases, control test for the put-back), performance, naming and structure, affected boundaries (run-state `autonomy` producer `prepare`, consumers merge-ready, verify, gates, concurrent).

## Confidence Calibration

Probes: (1) real bare origin and a clone that is behind, diverged, current, on develop, with no origin, with an unreachable origin, with an empty origin; (2) sync then commit with a stamped tracked audit report, plus a control without the put-back; (3) the golden CLI driver through the real release code with a reachable origin (S14b, S5a). Two consecutive no-finding rounds after the fixes. Not probed: a concurrent compliance run during a release, a default branch renamed on the remote (D175).
