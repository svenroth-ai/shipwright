# Mini-plan: G6 generator `init`, T0 only via `campaign_init.py`, and the gate-1 hold

Run: iterate-2026-12-03-g6-generator-init. Campaign dfp-generator unit G6. FR-01.11 (ongoing change); new ACs AC80 (check), AC81 (init), AC82 (gate hold).

## Goal
`conversion_campaign.py check <plugin>` reads the programme's start conditions from a plugin definition; `init <plugin>` writes T0 only through `campaign_init.py`, initializes the loop, and sets a durable `gate_hold` flag so the loop is not drained or finalized while the operator answers gate 1.

## Approach
1. `shared/scripts/lib/gate_hold.py` (new): the `gate_hold` object in `loop_state.json`, set and cleared under `loop.lock` (set is idempotent and refuses a finalized or non-sub_iterate loop; clear needs a reason), `hold_report` (applies only when the flag is set and every unit is `merged`; carries the age and a `stale` flag after one day, never releases), a small CLI (`status|set|clear`). `GATE_HOLD_EXIT = 7`.
2. `loop_claim.py` `cmd_next_batch`: at the all-terminal branch, a hold report (if any) is printed and exit 7 returned instead of exit 2. 5 added lines (519 of 540). `autonomous_loop.py`, `loop_state.py`, `campaign_init.py`, `campaign-mode.md` (line-neutral link) are not grown.
3. `plugins/shipwright-iterate/scripts/lib/conversion_campaign_check.py` (new): Q1 artifacts present, cache sync script (via its own `--strict`), cluster report per scope FR (a splittable FR blocks), overlap from real branch and worktree diffs against the base (a branch whose changed files equal the base's content, i.e. squash-merged, does not count; the campaign's own branches are skipped).
4. `conversion_campaign_units.py` (new): the T0 unit (id, slug, scope text built from the definition and the G5 commands, acceptance criteria, complexity from `unit_profile`). `UNITS.json` is exactly this list.
5. `tools/conversion_campaign.py` (new CLI): `check`, `init`. `init` refuses on a blocking check, on an existing campaign dir or loop state; writes via `campaign_init.init_campaign`, writes `UNITS.json`, runs `autonomous_loop.py init`, then `set_hold`.
6. Docs: exit 7 row in `campaign-dependency-graphs.md`'s table, new `campaign-step-gate-hold.md` (orchestrator action), line-neutral edit of the exit-6 line in `campaign-mode.md`.
7. Tests: gate_hold and `cmd_next_batch` in the shared root, check and init (golden `UNITS.json`, claim by the real `loop_claim.py`, exit 7 end to end, refusal cases) in the iterate plugin root.

## Risks
- A hold that never ends: it is only cleared by `extend` (G8) or an explicit `gate_hold.py clear --reason`; age is reported, never acted on.
- Exit 7 reaching an orchestrator that does not know it: the table and the reference branch name it; an old orchestrator would see an unknown non-zero exit and stop, which is the safe direction.
- A crash between the loop init and the hold leaves a claimable T0 without a hold: `init` prints the recovery (`gate_hold.py set`); the window is two adjacent calls. `finalize` called by hand while the hold is set is not refused (autonomous_loop.py and loop_state.py are at their caps); the reference says never to run it, and this is recorded as a follow-up.
- Overlap check false positives (stale local branches): the operator may `--skip overlap`, and the report names the skip.

## Done when
`init grade` on the fixture produces a one-unit campaign the loop accepts and claims; with T0 merged and the hold set, `next-batch` exits 7; the flag survives a new process and a repeated init; the exit-code table and the reference branch exist.
