# Iterate Spec: campaign stop guard

- **Run ID:** iterate-2026-12-05-campaign-stop-guard
- **Type:** feature
- **Complexity:** medium (classifier said `small` from the message alone; the diff touches `hooks.json`, the Stop-hook fan-out and campaign state, i.e. `cross_component`, so the Stage-2 scout raises it)
- **Status:** draft

## Goal
An autonomous campaign must not end a turn while it has an actionable next step and nothing is running. A new Stop guard decides from durable campaign state (the session's run pointer, the campaign session lock and `loop_state.json`), not from the `--campaign` flag in the transcript, so it holds on native Claude Code and on Codextender alike, and for a campaign orchestrator that builds a unit inline. Every allowed stop carries one catalogued reason and is recorded; the guard's own failures are recorded, never silent.

Source: the operator spec `Spec/autonomous-campaign-continuation.md` (gitignored; read from the main checkout). Phase 0 of that spec (a Stop block is enforced and its reason reaches the model, native and Codextender) was proven on 2026-12-05.

## Acceptance Criteria
- [ ] AC1 Continue: a session that owns an active campaign with an open unit and no live background task is blocked at Stop; the reason names the next step (start the next ready unit; reconcile a returned runner; finish an inline unit through MERGED).
- [ ] AC2 Wait: a live background task (payload `background_tasks`, or the transcript tracker) allows the Stop without counting the continuation budget; once the notification arrives the next Stop sees the current state.
- [ ] AC3 Stop honestly: a recorded hard blocker, a verified terminal campaign (every unit terminal and finalize ran), a gate hold, or a stalled campaign (no unit open, pending units blocked) allows the stop; each carries a catalogued reason. The operator kill switch (`SHIPWRIGHT_CAMPAIGN_STOP_GUARD=0`) also allows it, as the one allow that is not logged (it is read before any I/O). Prose is never evidence.
- [ ] AC4 Scope and bounds (futile = no tool call and no change in the unit-status fingerprint; the 40-block total resets when a unit reaches a terminal state; counters and a recorded blocker do not outlive the owning session): no interception without ownership (lock owner = this session, run pointer is a campaign worktree); not for a runner (it has its own session id, which no lock names; an exported `SHIPWRIGHT_LOOP_ID` is no exemption), a pointer naming a plain run or another session's campaign; missing or unreadable state allows the stop (recorded) and never implies success; 3 consecutive futile blocks / 40 per campaign, reported when reached. Standalone iterate guard decision logic unchanged (it shares the two new blocker codes and the `recorded_at` stamp, both inert for it).
- [ ] AC5 State, not flag: ownership and openness come from lock + `loop_state.json` + run pointer.
- [ ] AC6 Inline work is protected: an `in_progress` unit with no live runner is the orchestrator's own and is held to MERGED.
- [ ] AC7 A failed wait is not a wait: a background entry older than its bound leads to a block that says handle the failure (retry, documented fallback, then a recorded blocker).
- [ ] AC8 Every allowed stop (except the kill switch, AC3) has one reason from a closed catalog (`STOP_REASONS`) and is appended to a durable decision log with the continuation counters.
- [ ] AC9 Guard failures fail open and are recorded (`fail-open`); repeated fail-open on one campaign is named in the decision log and on stderr.
- [ ] AC11 A gate hold (`gate_hold`, all units merged, loop deliberately open) is allowed as `operator-gate` and never nudged toward `finalize`; a lock lost before `finalize` is logged as `ownership-lost`.
- [ ] AC10 A denied standard step is recordable as a hard blocker (`action-denied`, plus `resource-limit` for limits/outages); no workaround is suggested and no list of steps or rules is kept here.

**Pre-build AC record (Step 2a):** frozen in `ac-record.jsonl` by `ac_decision.py` (computed from the diff).

## Spec Impact
- **Classification:** modify
- **ADD:** none
- **MODIFY:** FR-01.11 — new AC100 (campaign Stop guard), beside AC43 (standalone guard)
- **REMOVE:** none

## Out of Scope
- Standalone iterate guard behavior, Auto Mode, reviewer routing, delivery authorization, coverage thresholds, the WSL F0 sequence, any running campaign.
- Any list of standard steps or allow rules (the plugin conversion owns that).
- Restarting a session that really ended (limit, crash).
- `external_review_opus_leg.py` (triage item trg-71841c8c, separate session).
- Writing the decision into `shipwright_events.jsonl` (the decision log lives under `.shipwright/runtime/`; event-log integration is a follow-up).

## Design Notes
- `shared/scripts/lib/campaign_stop_guard.py`: `run(payload, cwd)` is the hook entry; `_decide` returns the block reason (pure helpers in `campaign_stop_hints.py`) or `None` and writes state and the decision log as it decides (every allow is logged with a catalogued reason); `campaign_stop_state.py`: discovery (own run pointer + lock + loop_state; lock ownership proves liveness, so no 48 h pointer age bound), counters, decision log. Each background task has its own first-seen clock. Reuses `iterate_stop_guard` (state file, hard blockers, `live_pointer`) and `iterate_stop_guard_background.waiting`.
- Hook `plugins/shipwright-iterate/scripts/hooks/campaign_stop_guard.py`, registered as a Stop command in `plugins/shipwright-iterate/hooks/hooks.json`.
- Blocker codes `action-denied`, `resource-limit` are added to `HARD_BLOCKER_CODES` (the existing tool and message pick them up).
- Docs: `docs/hooks-and-pipeline.md` (hook registry), `references/autonomous-contract.md` (campaign enforcement paragraph).

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `campaign_session_lock.acquire/touch` | `campaign_stop_state.find_owned_campaign` | JSON (`campaign_session.lock.json`) |
| `autonomous_loop.py` (`loop_state.json`) | `campaign_stop_state.load_units` | JSON |
| `campaign_stop_state.append_log` | operators / later tooling | JSONL decision log |
| Claude Code Stop payload | `hooks/campaign_stop_guard.py` | JSON on stdin |

## Confidence Calibration
- **Boundaries touched:** the four rows above.
- **Empirical probes run:** Phase 0 probe on native Claude Code and Codextender (block enforced, reason delivered, payload keys observed); a replay of the real Codextender transcript through `scan_transcript` (campaign invocation parsed as campaign, so the old guard stood down by design).
- **Test Completeness Ledger:** filled at F5 from the test list in the mini-plan.
- **Confidence-pattern check:** hook-boundary integration test composes lock + loop_state + guard state with a real subprocess.

## Verification (medium+)
- **Surface:** cli
- **Runner command:** `uv run pytest plugins/shipwright-iterate/tests/test_campaign_stop_guard_hook.py -v`
- **Evidence path:** F0.5 surface_verification block

## Review Reconciliation (plan and architecture, internal and external)
- **Kept: two Stop hooks (not one dispatching entry).** OpenAI and GLM suggested one entry; the existing `hooks.json` fan-out is established, the standalone script stays byte-identical (AC4) and the two failure domains stay separate. Both-hooks-together is now tested (`test_standalone_and_campaign_guards_registered_together_agree`).
- **Lock staleness: first rebutted, later adopted in a narrow form.** Ownership is still the lock owner; liveness is not inferred from `last_touch`. But a lock quiet for 2 h with nothing running is asked about once and then allowed as `ownership-stale` (doubt pass 2, N1: an interrupted campaign must not drag later unrelated turns on).
- **Fixed from the plan review:** gate hold (AC11), silent lock loss (`ownership-lost`), blocker keyed by campaign only, scope per owning session with blocker clearing, status fingerprint for progress and budget reset, ended background entries ignored, id-less tasks keyed by position, unit ids sanitized and capped, kill switch checked first and not named to the model, empty unit list unreadable, `StateUnreadable` carries its slug, tighter inline-unit hint.
- **Fixed from the architecture review:** blockers counted and shown per release, bounded log, contract test with the real `autonomous_loop.py` writer, one-decider test.
- **Fixed from the code and doubt reviews (final state):** `gate_hold` now means `gate_hold.hold_report(state)` (the loop's own rule), so a hold written at conversion init no longer unguards T0 and a hold with a failed unit is the ordinary finalize case; a clean end (finalized, or a released gate) is logged as such and `ownership-lost` once per stretch only; the `SHIPWRIGHT_LOOP_ID` exemption is gone (ownership is the test); background tasks are kind-aware (monitors ignored, shells 30 min, more ended statuses); a campaign blocker ends when work resumes in the same session; the unit-level route is named in the block message; a pointer naming a plain run is not dragged into an abandoned campaign; a non-campaign error leaves no files; `operator-kill-switch` left the catalog (the one unlogged allow); explicit `ValueError` instead of `assert`.
- **Accepted risk:** a model that edits the state files or never-ending shells it started can still end its own stop; the log shows blockers and reasons, not file edits. The claim is bounded to an honest model. Stop-payload key names and status values were observed on one native probe, not recorded as fixtures for both clients.
- **Fixed from the second doubt pass:** an interrupted campaign followed by unrelated work in the same session (N1): a lock untouched for 2 h makes the guard ask once (record `abandoned-by-operator` or touch the lock and continue), then allow as `ownership-stale`; operator-ordered reasons (now also `action-denied`, `credential-missing`, `non-converging-delivery`) end only on a status change AND work, or `--clear`; a held-for-merge-timeout dependency is reconciled before a stalled stop (N4); `--campaign` with `--run-id` is rejected (N7).
- **Accepted (second doubt pass):** N5 (tracker-only waits give up after 2 h on a client without the payload key; the hint asks to check liveness before taking a unit over), N6 (a blocker recorded just before the old owner died survives one scope change: one logged allow), N7 lock-owner check on `--campaign` (honest-model bound).
- **Doubt pass 3:** D1 fixed (the normal block message names "other work" from the operator as a stop reason). Accepted: D2 (an inline unit that works for over 2 h without renewing the lock or changing status is released as `ownership-stale`, logged with `lock_age_s`: the price of not dragging an abandoned campaign on), D3 (resuming mid-unit after an operator stop stays unguarded until the next status change or `--clear`; errs toward allowing, every release counted).
- **External code review (GLM revise, OpenAI revise): fixed.** `finalized` counts as terminal only when every unit is terminal (else an allowed `state-unreadable`, never a trap); `record_hard_blocker --campaign` (record and `--clear`) refuses a caller whose `SHIPWRIGHT_SESSION_ID` differs from the lock owner (unset: allowed with a warning, so the model is never locked out of recording one); a pointer naming another session's campaign returns at once (no scan of the session's older campaigns); an expired background task is asked about even while another is live, the tracker's own bounds vouch for tracker tasks (OR, not exclusive); a decision-log write failure is reported on stderr; `ownership-lost` is not reported while the lock still names the session; `after_release` log rows carry the counters.
- **External code review: not changed.** GLM: a blocker recorded while a gate hold is open is not consumed (the hold already allows; the blocker is consumed on the next normal Stop). GLM: runner-driven status changes re-ask the stale question once per change (bounded by one block each; a working orchestrator stays guarded, which the doubt review asked for). GLM: `session_id` as a filename: already sanitized by `read_run_pointer`.
- **Process deviation (recorded):** the first build pass preceded the mini-plan and plan reviews; all review findings were applied afterwards.
