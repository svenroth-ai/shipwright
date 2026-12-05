# A state-based Stop guard for autonomous campaigns

Run-ID: iterate-2026-12-05-campaign-stop-guard
Spec: `.shipwright/planning/iterate/2026-12-05-campaign-stop-guard.md` (AC1-AC11; Review Reconciliation lists every review finding and its answer)

## Context
An autonomous campaign orchestrator could end a turn with a status line while units were still open. The standalone iterate guard deliberately stands down for a campaign invocation, so nothing held the orchestrator. A real Codextender session showed it: the orchestrator built a unit inline and stopped mid-unit, and the transcript format was identical to native Claude Code.

## Decision
A second Stop hook, `campaign_stop_guard.py`, decides from durable state (the campaign session lock, `loop_state.json`, the run pointer, the Stop payload), never from the `--campaign` flag. Three outcomes: block with the named next step, wait for live background work, or stop with one catalogued reason that is logged. The guard's own failures fail open and are recorded.

## Why a second hook and not one dispatcher
The existing `hooks.json` fan-out is established, the standalone script stays byte-identical in its decision logic, and the two failure domains stay separate. Both-hooks-together is tested.

## Consequences
- Operator-ordered blockers, a gate hold, a finalized campaign, a stalled campaign and a quiet lock (2 h, asked once) each have a catalogued exit.
- The kill switch (`SHIPWRIGHT_CAMPAIGN_STOP_GUARD=0`) is the one unlogged allow.
- Accepted residual risk: a model that edits the state files, or an inline unit that works over 2 h without renewing the lock or changing status, can still end its own stop; both are visible in the decision log (`ownership-stale`, honoured blockers).
- Phase 0 evidence: a Stop block is enforced and its reason reaches the model on native Claude Code and on Codextender; obedience to the reason is model dependent, so the bounds (3 futile, 40 per stretch) and the block text matter.

Self-Review:
  1. Spec Compliance:    pass AC1-AC11 implemented and tested, spec-reviewer PASS on the final text
  2. Error Handling:     pass every internal error fails open and is logged; no path traps a session
  3. Security Basics:    pass unit ids sanitized and capped, foreign session cannot record a campaign blocker, kill switch not named to the model
  4. Test Quality:       pass 72 behavioural tests plus 7 hook-boundary tests using the real lock and loop writers
  5. Performance Basics: pass one process per Stop, incremental transcript scan, no I/O on the kill switch
  6. Naming & Structure: pass helpers, state and decision split into three modules under 300 lines each
  7. Affected Boundaries:pass lock file, loop_state.json, run pointer, Stop payload, blocker store
  8. Test Hygiene Probe: pass scan_test_hygiene.py --diff found nothing

Action: All clear, proceed to commit
