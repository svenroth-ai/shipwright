# Mini-plan: campaign stop guard (iterate-2026-12-05-campaign-stop-guard)

Written after the first build pass (process deviation, recorded in the review record); the plan reviews below therefore also judge the built design.

## Approach (chosen)
A second Stop hook, `campaign_stop_guard.py`, beside the standalone `iterate_stop_guard.py`. It decides from durable state: the campaign session lock (`campaign_session.lock.json`), `loop_state.json` (units, `finalized`) and the run pointer (only to find the worktree). Allowed stops carry one reason from a closed catalog and are logged. Blockers reuse `record_hard_blocker.py` (new `--campaign` key, new codes `action-denied`, `resource-limit`).

## Alternative considered and rejected
Extend `iterate_stop_guard.py` to cover campaigns. Rejected: the standalone guard is deliberately PR-centric (a live run pointer means an open PR), its autonomy comes from transcript parsing (the failure mode being fixed), and AC4 requires standalone behavior to stay unchanged.

## Steps
1. `campaign_stop_state.py`: ownership discovery (lock first; pointer or scan), unit state, counters, decision log.
2. `campaign_stop_guard.py`: decision order: kill switch, finalized, blocker, waiting (per-task clock), stalled, bounds, block with next step.
3. Hook script + `hooks.json` registration; `HARD_BLOCKER_CODES` + 2 codes; `record_hard_blocker.py --campaign`.
4. Tests: unit (decisions), edges (legacy rows, pointer rewrites, scope), hook-boundary integration with the real lock writer.
5. Docs: hooks-and-pipeline registry row, autonomous-contract section, FR-01.11 AC100.

## Risks
Trapping a session (bounded: 3 futile, 40 per loop, fail-open); releasing too early (legacy `complete` is open until `finalized`); pointer rewritten per unit (blocker keyed to the campaign); a hung background task (8 h per-task ask).
