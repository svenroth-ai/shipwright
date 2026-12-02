# Mini-plan: U9 / Q3 refuse a hand release while an automatic one runs (medium)

Spec: .shipwright/planning/iterate/campaigns/dfp-changelog-followups/sub-iterates/U9-q3-refuse-concurrent-release.md

## Approach
- New `lib/release_concurrent.py`: `check(rec, mode, autonomy, override, now)`. Runs in `prepare` right after `release_resume.check` and before the setup script, so a refusal runs no tool beyond the mode check and writes nothing.
- Asker is a hand release when `mode == standalone` and its own autonomy is not autonomous/unattended. A driven dispatch is answered by `release_resume`; an autonomous run is never refused by itself.
- A stored state is an automatic release when `mode == pipeline` or `autonomy in (autonomous, unattended)`. It is in progress when not `release_closed`, not `cancelled`, and: `pr_closed_unmerged` or `waiting_for_merge` (any age), else younger than 48 h (`release_runstate.fresh`).
- `close-phase` sets `release_closed` on a passed non-waiting pass; `cancel` sets `cancelled`; `resolve` drops both when it reuses a state.
- Override flag `prepare --take-over-release`: goes on, records `took_over` {version, run_id, running, mode, started_at, at} in the new state, prints a notice. `prepare` also stores `branch` early so the message can name it.
- Docs: SKILL.md (stop reason list; golden approved delta), guide 4.8 + Appendix B, hooks-and-pipeline.

## Tests (L1, tests/test_release_concurrent.py)
refusal + changes nothing; waiting and closed-PR marks (carried-in must); override recorded; finished/cancelled/old/hand state not blocking; driven dispatch and autonomous asker unaffected; pipeline-prepare -> hand-prepare round trip; close-phase / cancel set the markers; flag only on prepare.

## Alternative approach considered
Separate lock file: rejected because the run state already is the record of the release, and a lock would need its own stale handling.

## Risks
Old-format states lack `release_closed`: a pipeline release closed before this change blocks a hand prepare for up to 48 h (override documented). Decision recorded in FINDINGS.
