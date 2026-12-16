# Sub-iterate runner: fix rounds and gate scripts

Read by the sub-iterate runner at Step 4 and by the orchestrator when it revokes a unit's lease.

## Fix rounds after F5 (review findings, red CI, F6-verify red)

A fix round that changes any file outside `.shipwright/` invalidates the test evidence of the round before it. Before the commit (or the amend into the same F6 commit) of that round, in this order:

1. Re-run F0 on the changed tree. Never carry a count over from an earlier round.
2. Rebuild the F5 block: `build_test_results.py` from the freshly staged report files (`F5.md`).
3. Run `git fetch origin` (the merged-evidence check reads the local copy of the remote branch; if the fetch fails, stop the round and never run `--replace` on a stale copy), then renew this run's F5c entry and its evidence with `append_iterate_entry.py ... --replace` (the same `--entry-json` as the first call minus `test_completeness` and `surface_verification`, plus `--blocks-from-results`; refresh any other field the round changed). `--replace` (it requires `--blocks-from-results`) swaps this run's entry and its test-results evidence; the snapshot must name this run id, and the swap is refused once that evidence is on the remote default branch (or when that branch cannot be resolved). Without `--replace` different bytes under the same run name stay an error.
4. After the amend, re-run the F6-verify command of Step 4. The count in the entry must be the count of the F0 run in step 1; if you cannot say so, repeat from step 1.

A round that changes only text under `.shipwright/planning/` or `.shipwright/agent_docs/` (not `iterates/`) needs none of this; `.shipwright/config/` and `.shipwright/profiles/` count as code, because they change what F0 runs or how gates judge it. The runner never asks the operator to run a replacement script for its own entry.

## Gate scripts are not the runner's to edit

A gate script is any script the runner calls to check, claim, touch or verify (`check_unit_lease.py`, `check_campaign_session_lock.py`, `check_worktree_location.py`, `loop_claim.py`, the verifiers under `{shared_root}/scripts/tools/verifiers/` and the rest under `{shared_root}/scripts/checks/`). The runner never edits, copies-and-edits, wraps, stubs or skips the gate it runs, and never removes a call to a gate from a command sequence. Gates run from `{shared_root}` (the installed copy), so a unit whose own work is to change a gate script edits the repository source and its own attempt keeps running against the installed one. A claim, lease, lock or location gate that blocks is a result: record it, stop, return `status:"failed"` with the gate's own reason code. A red finalization verifier is the exception: fix the named artifact per Step 4, never the verifier. A runner that finds a gate wrong reports it in `result.json`; fixing it is a separate iterate. This is a contract, not a code check: an edit of a copy in the plugin cache is invisible to a repo diff.

## A revoked lease ends the runner

When the orchestrator revokes a unit's lease (forced `loop_claim.py mark`, `lease_superseded`, a blocked lease check), that runner is finished: it does not continue and the orchestrator does not ask it to. Outside a STRICT-STOP drain the orchestrator marks the unit `held` (with a reason code) and reassigns it the regular way (`held -> pending`, a new attempt with a new `attempt_id`), so a fresh runner starts under its own lease; `failed` is terminal and is never reassigned; the existing `running, no result.json -> failed` path stays as it is, and "revoked" means only a live lease taken away. During a drain nothing is reassigned (`campaign-mode.md`: a unit whose lease expired is NEVER reclaimed or relaunched). A runner that is asked to continue a revoked unit refuses and returns `status:"failed"`, `reason_code:"lease_revoked"`.
