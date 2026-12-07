# Campaign step 3a: the gate hold, `next-batch` exit 7 (dfp-generator G6)

Linked from `campaign-mode.md` step 3a, on the line that lists `next-batch`'s exit 6. A generated conversion campaign
(`conversion_campaign.py init <plugin>`) starts with two units: T0, and the panel unit Tq, which depends on T0 (G12). The units after them do not exist until the operator has
answered gate 1, so the loop must stay open after both have merged. The hold applies only once every unit is merged, so `next-batch` serves Tq first and answers exit 7 after it. If Tq fails or is escalated after T0 merged, the hold still applies (the report says `panel_not_run`) and the gate document says "panel not run"; `extend` then goes on without a panel record. A loop created before G12 has no Tq and behaves as before. Without this branch the loop would see every unit terminal,
take exit 2, drain, finalize and release the session lock, and `extend` refuses a finalized loop for ever.

## The flag

`init` writes `gate_hold` into `loop_state.json` (`{"gate", "campaign", "set_at"}`), under `loop.lock`, the way `finalized`
is written (`lib/gate_hold.py`). It is a field of the file, not of a session: it survives a new session and a repeated
`autonomous_loop.py init`. Only an explicit `gate_hold.py clear --state ... --reason TEXT` removes it (G8's `extend` clears it in the same write that appends the units). Age never releases it. `gate_hold.py status --state ...` prints the flag and its age.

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
5. Render the gate document and hand it to the operator: `uv run shared/scripts/tools/conversion_report.py gate1 --definition <definition> --template <t0-dir>/decisions.json` (the answers are validated later with its `decisions` command). `gate1` exits **1** and renders nothing while T0's `binding.json` holds a gap (a requirement without a capability, a criterion without a test that runs): it works the gaps out again from the chain in the file and does not read the file's own list, and `decisions` refuses to read the answers while a gap stands. Report the listed gaps to the operator as a finding to settle first, never answer the gate around them. Exit **2** with "produce it again" means the file lists other criteria than the spec holds now: run `conversion_tools.py binding` again. **Run `gate1` and `extend` in the campaign worktree**: the stamp `binding_version.json` lives in the campaign directory, which git ignores, so another checkout does not have it; there `gate1` exits 2 when T0 holds a `binding.json` (it cannot tell a new campaign from an older one) instead of taking the older-loop path.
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

## After gate 1: `conversion_campaign.py extend` (dfp-generator G8)

Run it **in the campaign worktree** once the operator has answered the gate document and says the decisions file is theirs:

```bash
uv run "{plugin_root}/scripts/tools/conversion_campaign.py" extend <plugin> --confirmed-by "<operator name>" --session-id "{session_id}"
```

- **Before it:** sync the campaign worktree to the merged main (T0's outputs are read from it; `extend` checks that T0's merge commit is an ancestor of HEAD) and run the held-merge reconciliation, so T0 is `merged`. Every unit must be `merged`.
- **It never writes the answers.** The decisions file is the operator's confirmation (P17a); code cannot tell who wrote it, so `--confirmed-by` is required and recorded. Pass it only after the operator said the file is theirs. A runner or agent never fills the file in.
- **What it does:** takes the campaign session lock under `--session-id` (a different live session refuses); copies the answers once to `decisions.recorded.json`, validates them with `conversion_report.py decisions`, and records the result, the check code and the file hash in `decisions.resolved.json` (campaign directory). A `no` approval refuses. It then appends Ts (only if T0 planned a seam), T1, Tp, T2..Tn (one per `cli:` block of the inventory), Tw, Tr, Tz and one fix-wave unit per "take along" finding and gate, each wave unit depending on Tz, with `loop_claim.py add-units`, which also clears the hold in the same write.
- **Interrupted:** run the same command again. It uses the record, not the live file, and the append heals what the crash left.
- **`add-units` itself** (`loop_claim.py add-units --state S --campaign-dir D --units-from FILE [--clear-gate-hold REASON]`) works on any running sub-iterate loop: it refuses a duplicate or claimed id, a cycle, a finalized loop. `campaign_progress.py update-status` takes the same `loop.lock`, so the two never lose each other's update. Exit 0 appended, 1 refused, 6 lock timeout.
- **Reset after a refusal that repeats:** a re-run uses `decisions.resolved.json`, but only if its copy of the answers still hashes as recorded and its units are what those answers build. When `extend` refuses for that, or the append refuses for leftover rows of other units, delete `decisions.resolved.json` and `decisions.recorded.json` from the campaign directory (and the leftover unit files and rows the message names) and run `extend` again from the decisions file. A finished run that is run again prints `already_extended` and exits 0.
- **`--session-id` is the orchestrator's own session:** `extend` takes the campaign session lock under it and does not release it when a later step refuses; a session id that is not the orchestrator's blocks the real one until the lock goes stale.

## Between gate 1 and the report (dfp-generator G9)

`uv run "{shared_root}/scripts/tools/conversion_wave.py" ...` (`stop`, `check`, `closure`, `final`; rules and exit codes: `docs/plugin-conversion-rules.md`, "Stop rules, fix-wave checker, closure and final report"). Before a wave unit is claimed run `closure` (exit 1 = a finding or gate has no answer: stop). After a wave unit's build run `check --unit <id> --base origin/main` (exit 1 = refusals, fix them; a `fallback_later` row is recorded `later`, never removed). A stop condition (`stop --observation`) is the instruction to ask the operator, never to answer for them. At the end: The orchestrator measures `after_wave` into `<t0>/savings.json` after the last wave unit has merged, then runs `conversion_wave.py final`. Each removing wave unit has already written its own row to `<t0>/removed/W-nn.json`. `final --out <report>` derives a unit that failed after a retry (and every unit that depends on it) as released and lists it; no stamp is needed. Hand the report to the operator; it asks only for the orphan list.

## Test-removal units, `Wt-T-nn` (dfp-binding G13)

`extend` adds one unit per test the merged panel record resolved `remove`, each depending on Tz. A panel that did not run adds none.

- The runner follows its unit text: remove exactly that test, write `<t0>/removed/T-nn.json`, record `unchanged` criteria only, commit, then run `uv run "{shared_root}/scripts/tools/conversion_wave.py" check --unit Wt-T-nn --run-id <id> ...`. The check reads git only and always against the freshly fetched `origin/main`; a `--base` other than `origin/main`, and `--change`, `--removals` and `--use-pin`, are refused.
- **Never armed.** `deliver_pr.py` refuses to arm auto-merge on a `Wt` unit branch whatever `SHIPWRIGHT_ITERATE_AUTOMERGE` says: only step 3g merges it.
- **At merge time** step 3g of `campaign-mode.md` runs the same check once more with `--merge-tree <pinned head>` and the run id the orchestrator minted at 3b (the commits' `Run-ID` trailers only cross-check it; the definition is the one `extend` recorded). It judges the tree the merge would produce on the freshly fetched `origin/main`, without moving the pinned head.
- **A refusal at 3g** (any non-zero exit) closes the pull request, marks the unit `held` with `removal_refused_at_merge` (a reason the held-merge reconciliation never corrects to `merged`) and is a STRICT-STOP. **Resume** after reading the refusal: `loop_claim.py mark --state <state> --unit Wt-T-nn --status pending --reason TEXT --operator NAME`. The next claim is a fresh attempt (new worktree, branch and run id); its runner's own check says why the test no longer qualifies and records `later`.
- **`fallback_later: true`** from the runner's own check: the unit's branch is changed so that it removes nothing and its row says `"outcome": "later", "cause": "check_failed"` with the reason; check again. Any other refusal is the runner's to fix, never to work around.
- A unit that leaves a test which still qualifies writes `"cause": "runner_gave_up"`; the final report shows it as such.
- Limit: the pin holds the head, not the base. A pull request from outside the campaign that merges in the seconds between the check and the merge is not seen by the check; the final report flags a module that no running test reaches any more.
