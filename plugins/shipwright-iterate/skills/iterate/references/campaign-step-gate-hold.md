# Campaign step 3a: the gate hold, `next-batch` exit 7 (dfp-generator G6)

Linked from `campaign-mode.md` step 3a, on the line that lists `next-batch`'s exit 6. A generated conversion campaign
(`conversion_campaign.py init <plugin>`) starts with one unit, T0. The units after T0 do not exist until the operator has
answered gate 1, so the loop must stay open after T0 merges. Without this branch the loop would see every unit terminal,
take exit 2, drain, finalize and release the session lock, and `extend` refuses a finalized loop for ever.

## The flag

`init` writes `gate_hold` into `loop_state.json` (`{"gate", "campaign", "set_at"}`), under `loop.lock`, the way `finalized`
is written (`lib/gate_hold.py`). It is a field of the file, not of a session: it survives a new session and a repeated
`autonomous_loop.py init`. Only an explicit `gate_hold.py clear --state ... --reason TEXT` removes it (G8's `extend` does that
once the decisions file validates). Age never releases it. `gate_hold.py status --state ...` prints the flag and its age.

## The exit code

`loop_claim.py next-batch` takes this branch only where it would otherwise answer "all units processed" (exit 2): the flag is
set and every unit is `merged`. It claims nothing and prints one JSON object with `"done": false`, `"gate_hold": true`, `gate`,
`campaign`, `set_at`, `age`, `age_seconds` and `stale` (true once the hold is a day old), then exits **7**. A hold with any unit
`failed` or `held` is the ordinary all-terminal case: exit 2, drain and finalize as before (no gate follows a failed T0).
Exit 7 is in the exit-code table of `campaign-dependency-graphs.md`.

## What the orchestrator does on exit 7

1. **Stop cleanly.** Do NOT run `campaign_drain.py`, do NOT run `finalize`, and do not treat it as STRICT-STOP: nothing failed.
2. Run the held-merge reconciliation first (`held_merge_reconciliation.py`, the step 4 command): a T0 held with
   `merge_confirmation_timeout` or `drain_timeout` may have merged since. Read the report's `merge_unconfirmed` list: when it is
   not empty, report "T0 merge unconfirmed" (name the unit), never "T0 merged".
3. Release the session lock normally (`check_campaign_session_lock.py release ...`, the command step 4 uses). The lock is a lease tied to one
   session id and cannot be held across a gate; `extend`, possibly in a new session, acquires it fresh.
4. Report to the operator in plain words: the campaign, that T0 is merged (or unconfirmed, see 2), that the campaign waits for gate 1, and the hold's `age`.
   A hold with `stale: true` is reported as open for days, with the same words; the orchestrator never clears it.
5. Render the gate document and hand it to the operator: `uv run shared/scripts/tools/conversion_report.py gate1 --definition <definition> --template <t0-dir>/decisions.json` (the answers are validated later with its `decisions` command).
   The operator's answers go into the decisions file; G8's `extend` reads it, clears the hold and appends the next units.

A resumed session that reaches `next-batch` and gets exit 7 again does the same: report, release, stop.

## Starting a generated campaign (`conversion_campaign.py init`)

- Run it **in the campaign worktree** `.worktrees/campaign-<slug>` (campaign-worktree.md "Setup"): the campaign directory is
  gitignored, so a campaign written at the main root is invisible to campaign mode. `init` refuses any other root (`--allow-root` is for tests).
- `init` has already run `autonomous_loop.py init`, so campaign mode's own step-2 `init` reports `resumed` and prints no `loop_id`:
  read it from `init`'s output (`loop_id`) or `jq -r .loop_id .shipwright/loop_state.json` and export `SHIPWRIGHT_LOOP_ID`.
- T0's tool outputs live in `.shipwright/planning/campaigns/<slug>-t0/` (tracked, merged with T0's PR; G7 renders the gate document from there).
- An interrupted `init` is recovered by hand, never by running `init` again (it refuses an existing campaign): its error names the
  `gate_hold.py status|set` commands. A loop without a hold must get one before campaign mode starts, or the loop finalizes after T0.
- **`finalize` refuses under a hold, in code.** `autonomous_loop.py finalize` exits **7** (stderr names `gate_hold`, the state is untouched) while the hold applies, so a STRICT-STOP after T0 merged (exit 6 at 3a, a 3h/3i bookkeeping failure, the reconciliation `|| STRICT-STOP` arm) cannot close the loop under the gate. Step 4 reads exit 7 as "the loop stays open": go on to the session-lock release line, report the hold, stop. `finalize` runs only after the operator abandons the campaign (`gate_hold.py clear --reason ...`).
- A unit `held` with `merge_confirmation_timeout` or `drain_timeout` (its PR may well be merged) counts as merged for the hold: exit 7, not exit 2; reconcile it (held-merge reconciliation) before `extend`. A unit held for any other reason, and a failed one, is the ordinary terminal case.
- A hold on a finalized loop (T0 failed) is inert: `gate_hold.py status` prints `finalized: true` beside it.
- A crash between the T0 write and the hold (`UNITS.json` present, no `gate_hold` in `gate_hold.py status`) is detected with that status command and repaired with `gate_hold.py set`.
- Clearing a hold appends the old hold with `cleared_at` and the reason to `gate_hold_history` in `loop_state.json`.
