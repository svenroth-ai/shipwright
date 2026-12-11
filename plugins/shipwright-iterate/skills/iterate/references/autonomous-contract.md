# Autonomous contract (`--autonomous`)

An `--autonomous` iterate is **done only when its PR is MERGED with green required checks (F11 delivery) and F12 has printed its summary.** Nothing before that is a result.

## What counts as a contract violation

- A closing summary, status report or "should I continue?" before F12 — including right after a green build or a green F0.
- Skipping a phase the Phase Matrix (SKILL.md §6) requires for the run's complexity: Mini-Plan, plan review, the review cascade (Step 8), F0–F5c, F6, F11.
- Ending the turn to "wait" without a pending background task you can name.

Ending a turn while a background task you started (F0 suite, delivery watch) is still running is fine **only** if you resume when its notification arrives.

## Phase checklist (create it at the first action)

Right after the worktree exists, create one task per phase with `TaskCreate` (or `TodoWrite` when that is the available tool), in this order, and close each as you finish it — open tasks are what keeps the remaining work visible after a long build:

`Scout` · `Mini-Plan` (small FEATURE / medium+) · `Plan review` (medium+) · `Build (TDD)` · `Self-review` · `Review cascade (spec → code → doubt → external)` · `F0 / F0.5` · `F1–F5c` · `F6 commit` · `F11 push + PR + delivery MERGED` · `F12`.

Drop the rows the Phase Matrix marks `skip` for the run's complexity, and say so in the planned run summary.

## The only legitimate early stop: a recorded hard blocker

Complete every step the blocker does not prevent, then record it **before** you stop:

```bash
uv run "{shared_root}/scripts/tools/record_hard_blocker.py" --project-root "{project_root}" \
  --run-id "{run_id}" --reason-code "{code}" --detail "{what blocks and what happens next}"
```

| Reason | Use only when |
|---|---|
| `operator-only-decision` | Only the operator can choose scope or design (including acceptance criteria), approve a frozen file change, decide a visual review round, authorize parallel units, or confirm a handoff after testing on their device. |
| `action-denied` | A required tool call or guard denied an action, including an action only the operator may run; name the exact action and missing authorization, never recast it as a decision or retry it another way. |
| `blocked-by-dependency` | A separate defect outside this run blocks delivery after in-scope repairs are exhausted; file or reuse its triage card, pass `--card <id>`, report the id, and wait for the fix instead of asking for a decision. |
| `non-converging-delivery` | Delivery exhausted its own safe remediation attempts (exit 8) and there is no separately tracked defect blocking it. |
| `admin-merge-required` | Delivery genuinely requires an admin merge and no standing authorization or explicit operator instruction already governs it. |
| `external-outage` | A required external service remains unavailable after its documented recovery and fallback paths. |
| `credential-missing` | An indispensable credential is missing and the run has no authorized alternative. |
| `resource-limit` | A usage, rate, or host-capacity limit prevents further work and the run can resume when capacity returns. |
| `abandoned-by-operator` | The operator explicitly told you to pause, stop, abandon the run, or switch to other work. |

A failed check is not itself an operator decision. Diagnose `PR Review` under the existing [iterate delivery](F11.md) or [campaign merge-readiness](campaign-step-3g-merge-readiness.md) rules and the operator's instructions. These reason codes grant no merge authority and do not change either stop procedure. In the normal repair path, fix in-scope CodeQL findings without new approval and rerun verification.

For an open acceptance-criterion question (`operator-only-decision`) use exactly this fixed `--detail` sentence, never interpolated text: `an acceptance-criterion question is open; the operator answers it through ac_decision.py answer and the run continues`.

When reporting a blocked stop, name the recorded reason and detail, and report the `card` field when present. The hook prints the blocker when it allows the Stop; include the same information in F12 if summarizing a previously blocked run.

## Enforcement

The `iterate_stop_guard.py` Stop hook blocks every Stop of an `--autonomous` iterate whose run pointer is still live (`deliver_pr.py` retires it at MERGED/CLOSED) and names the next unfinished phase in the block reason. It lets a Stop through only while a launched background task is unfinished (below), after a recorded hard blocker, once its PR is MERGED out of band (below), or when the counters run out (3 consecutive blocks without a tool call in between, 40 per run). Interactive iterates are never blocked.

A run whose PR is already MERGED (merged by auto-merge or by hand, so `deliver_pr.py` never retired the pointer) is released: before blocking, the guard asks `gh pr list --head <branch> --state all` once per 2 minutes (8 s timeout; a `gh` failure counts as not merged) and records `delivered` in its state. Only a PR merged after the run started counts (a reused branch name must not release a new run); `SHIPWRIGHT_ITERATE_STOP_GUARD_GH=0` skips the call. **Waiting is not stopping.** The guard stays silent (no block, nothing counted) while a background task the session launched is unfinished — a reviewer subagent or a background shell; it reads the launch (the structured `toolUseResult` must say so: `isAsync`, `backgroundTaskId` or a non-persistent monitor's `taskId`, so a command that merely prints a launch sentence does not count) and the completion notice from the transcript; persistent monitors are not tracked, and a task that never reports stops counting after 2 hours (agent) or 30 minutes (shell). This exists because the guard's own advice, "end the turn without tool calls and resume on the notification", otherwise triggered the very block it warns about. A pointer whose worktree directory is gone never blocks; a stale pointer of an abandoned run or a long CI wait is bounded by the 40-per-run cap. Operator escape in a live session: interrupt with Esc, or have the agent record `abandoned-by-operator`; `SHIPWRIGHT_ITERATE_STOP_GUARD=0` is a launch-time kill switch (the hook inherits the environment Claude Code started with). A run pointer older than 48 h is ignored, and a session-less pointer (setup ran without `$SHIPWRIGHT_SESSION_ID`) is matched by the run id the transcript names. Autonomy is read from the LATEST iterate invocation in the transcript, so an interactive iterate started later in the same session is not held to this contract. If another Stop hook (bloat gate) also blocks, both reasons reach the agent; each is independent.

## Campaign enforcement

A campaign orchestrator is held by `campaign_stop_guard.py` (FR-01.11/AC100), which reads campaign state (the session lock, `loop_state.json`), not the transcript. A unit that is not merged, failed or held blocks the Stop and names the next step, including a unit the orchestrator builds itself and a legacy `complete` row that still owes its merge. The campaign is over only after step 4 (`finalize` wrote `finalized`, the lock is released). Waiting on a live background task is allowed and uncounted; a task still running after 8 h is asked about once ("check its state"), not called failed. Use the reason table above, including for the 3i no-progress rule; pass `--campaign campaign-{slug}` instead of `--run-id` only for a campaign-wide blocker. A campaign blocker ends as soon as work resumes (a tool call or a unit-status change); persistent reasons (`abandoned-by-operator`, `admin-merge-required`, `operator-only-decision`, `action-denied`, `credential-missing`, `non-converging-delivery`, `blocked-by-dependency`) end only on a unit-status change plus work, or through the existing authorized `--clear` action. For one blocked unit, use `--run-id` only while its own live run pointer exists; otherwise use the durable unit hold with the actual blocker reason, including the existing card id in the reason text for `blocked-by-dependency`. Do not use another unit's pointer. A unit hold is not an exception to the loop-wide `STRICT-STOP`. Continue independent work only where the campaign procedure allows it, and use the existing resume path once the blocker is resolved. If the operator moves you to other work while a campaign lock is held, record `abandoned-by-operator` first; a campaign lock quiet for 2 h is asked about once. A gate hold (all units merged, loop deliberately not finalized) is never a reason to finalize. Every allowed stop is logged under `.shipwright/runtime/campaign-stop-guard/`; the operator's kill switch is `SHIPWRIGHT_CAMPAIGN_STOP_GUARD=0`.
