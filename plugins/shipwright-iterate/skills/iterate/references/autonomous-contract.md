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

When you truly cannot proceed (delivery exit 8 non-converging, the merge needs an admin override, a decision only the operator can take, an external outage, a missing credential, a run the operator abandoned), record it **before** you stop:

```bash
uv run "{shared_root}/scripts/tools/record_hard_blocker.py" --project-root "{project_root}" \
  --run-id "{run_id}" --reason-code <non-converging-delivery|admin-merge-required|operator-only-decision|external-outage|credential-missing|abandoned-by-operator> \
  --detail "<one sentence: what blocks, what the operator must do>"
```

For an open acceptance-criterion question (`operator-only-decision`) use exactly this fixed `--detail` sentence, never interpolated text: `an acceptance-criterion question is open; the operator answers it through ac_decision.py answer and the run continues`.

The F12 summary must name the recorded blocker (`code: detail`) so a self-release is visible in review; the hook also prints it to stderr when it lets the Stop through.

## Enforcement

The `iterate_stop_guard.py` Stop hook blocks every Stop of an `--autonomous` iterate whose run pointer is still live (`deliver_pr.py` retires it at MERGED/CLOSED) and names the next unfinished phase in the block reason. It lets a Stop through only while a launched background task is unfinished (below), after a recorded hard blocker, once its PR is MERGED out of band (below), or when the counters run out (3 consecutive blocks without a tool call in between, 40 per run). Interactive iterates are never blocked.

A run whose PR is already MERGED (merged by auto-merge or by hand, so `deliver_pr.py` never retired the pointer) is released: before blocking, the guard asks `gh pr list --head <branch> --state all` once per 2 minutes (8 s timeout; a `gh` failure counts as not merged) and records `delivered` in its state. Only a PR merged after the run started counts (a reused branch name must not release a new run); `SHIPWRIGHT_ITERATE_STOP_GUARD_GH=0` skips the call. **Waiting is not stopping.** The guard stays silent (no block, nothing counted) while a background task the session launched is unfinished — a reviewer subagent or a background shell; it reads the launch (the structured `toolUseResult` must say so: `isAsync`, `backgroundTaskId` or a non-persistent monitor's `taskId`, so a command that merely prints a launch sentence does not count) and the completion notice from the transcript; persistent monitors are not tracked, and a task that never reports stops counting after 2 hours (agent) or 30 minutes (shell). This exists because the guard's own advice, "end the turn without tool calls and resume on the notification", otherwise triggered the very block it warns about. A pointer whose worktree directory is gone never blocks; a stale pointer of an abandoned run or a long CI wait is bounded by the 40-per-run cap. Operator escape in a live session: interrupt with Esc, or have the agent record `abandoned-by-operator`; `SHIPWRIGHT_ITERATE_STOP_GUARD=0` is a launch-time kill switch (the hook inherits the environment Claude Code started with). A run pointer older than 48 h is ignored, and a session-less pointer (setup ran without `$SHIPWRIGHT_SESSION_ID`) is matched by the run id the transcript names. Autonomy is read from the LATEST iterate invocation in the transcript, so an interactive iterate started later in the same session is not held to this contract. If another Stop hook (bloat gate) also blocks, both reasons reach the agent; each is independent.

## Campaign enforcement

A campaign orchestrator is held by `campaign_stop_guard.py` (FR-01.11/AC100), which reads campaign state (the session lock, `loop_state.json`), not the transcript. A unit that is not merged, failed or held blocks the Stop and names the next step, including a unit the orchestrator builds itself and a legacy `complete` row that still owes its merge. The campaign is over only after step 4 (`finalize` wrote `finalized`, the lock is released). Waiting on a live background task is allowed and uncounted; a task still running after 8 h is asked about once ("check its state"), not called failed. A required action that is denied, a usage limit or an outage, and a stop the protocol itself orders (the 3i no-progress rule) are blockers: record one first with `record_hard_blocker.py --project-root "{project_root}" --campaign campaign-{slug} --reason-code <code> --detail "<exact action and missing prerequisite>"` (`action-denied`, `resource-limit`, `operator-only-decision`, ...), and never retry a denied action another way. A campaign blocker is campaign-wide and ends as soon as work resumes (a tool call or a unit-status change); one the operator ordered or that needs the operator (`abandoned-by-operator`, `admin-merge-required`, `operator-only-decision`, `action-denied`, `credential-missing`, `non-converging-delivery`) ends only on a unit-status change plus work, or when you run the same command with `--clear` after the operator says to continue; a blocker for one unit is recorded with `--run-id` and means mark that unit held or failed and continue. If the operator moves you to other work while a campaign lock is held, record `abandoned-by-operator` first; a campaign lock quiet for 2 h is asked about once. A gate hold (all units merged, loop deliberately not finalized) is never a reason to finalize. Every allowed stop is logged under `.shipwright/runtime/campaign-stop-guard/`; the operator's kill switch is `SHIPWRIGHT_CAMPAIGN_STOP_GUARD=0`.
