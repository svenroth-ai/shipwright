# Architecture brief: campaign stop guard

Question: should this be built at all, and is a second Stop hook the right shape?

Problem: an autonomous campaign orchestrator can end its turn with a status line while units remain; the model decides how often (observed on native Claude Code and on Codextender). The only Stop protection today is the standalone iterate guard, which excludes campaign invocations by design.

Chosen shape: one more Stop hook that reads durable campaign state (session lock, loop_state.json) instead of the transcript wording of the skill start. It adds no new state machine: it reuses the guard's hard-blocker store, its background-task tracker and its bounds. Permanent additions: 2 new library modules, 1 hook script, 2 blocker codes, 1 CLI flag, one runtime log directory under `.shipwright/runtime/campaign-stop-guard/`.

Options not chosen: (a) extend the standalone guard (conflicts with its PR-centric contract and with the unchanged-behavior requirement); (b) rely on prompt text telling the model not to stop (measured: obedience is model dependent); (c) an external watcher process (not available inside the session, and the operator wants no assistant beside the run).

Proven before building: a Stop block is enforced and its reason reaches the model on native Claude Code and on Codextender; obedience to the reason is model dependent, so the bounds matter.
