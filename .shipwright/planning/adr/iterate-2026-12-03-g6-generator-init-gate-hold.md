# Generator init: T0 only, and the gate-1 hold

Campaign dfp-generator, unit G6. Spec: the unit spec and brief section G6. Complexity medium.

## Decision

`conversion_campaign.py check <plugin>` reads programme section 2 from a plugin definition (the Q1 artifacts, the plugin cache, the cluster report per scope FR, and overlap with open branches and worktrees). `init <plugin>` writes T0 only, through `campaign_init.init_campaign`, writes `UNITS.json` beside it, runs `autonomous_loop.py init`, then sets a durable `gate_hold` object in `loop_state.json` (new module `lib/gate_hold.py`, written and cleared under `loop.lock` the way `finalized` is). `next-batch` answers exit 7 instead of exit 2 when the flag is set and every unit is merged (a 5-line change in `loop_claim.py`, 519 of 540; `autonomous_loop.py`, `loop_state.py`, `campaign_init.py` and `campaign-mode.md` do not grow). Exit 7 is in the exit-code table of `campaign-dependency-graphs.md`; its branch is the new reference `campaign-step-gate-hold.md`, linked line-neutral from `campaign-mode.md`.

## Decision: when the hold applies

Only when every unit is `merged`. A failed or held T0 is the ordinary all-terminal case (exit 2, drain, finalize): no gate follows a unit that did not produce an inventory. The hold is cleared only by an explicit call that names a reason (`gate_hold.py clear`, which G8's `extend` uses); its age is reported, `stale` after a day, and nothing ever releases it on age.

## Decision: overlap from real diffs

A branch counts only for files it changed since it forked AND that still differ from the base tip, so a squash-merged branch is no overlap; a campaign's own branches and worktrees are skipped; open worktrees count by their `git status`. Briefs are never read.

## Decision: where init runs, where T0 writes

`init` runs in the campaign worktree `.worktrees/campaign-<slug>` and refuses any other root (the campaign directory is gitignored; campaign mode reads it only there). T0's tool outputs go to the tracked `.shipwright/planning/campaigns/<slug>-t0/` beside the findings file, because the gitignored campaign directory of a per-unit worktree never reaches T0's PR or gate 1. `init` prints the `loop_id` (campaign mode's own `init` then reports `resumed` without one), passes the root session id on, and its failure messages name the recovery commands.

## Known limit (superseded in part)
The first cut left `finalize` unguarded. After the orchestrator's review it refuses in code: `autonomous_loop.py finalize` exits 7 under a hold (`gate_hold.finalize_gate`, line-neutral in the capped files), and campaign-mode.md step 4 maps exit 7 to release, report, stop.

## Documented follow-ups
- `status.json` shows `complete` under a hold: G8's `extend` must reset the campaign lifecycle to `active`.
- A detached-HEAD worktree with committed plugin changes is invisible to the overlap check.
- `gate_hold_history` lives in the untracked loop_state.json.
- `readiness` does not expose the hold.

## Known limit (original text)

`finalize` called by hand while the hold is set is not refused: the guard would have to live in `autonomous_loop.py` or `loop_state.py`, both at their caps. The reference tells the orchestrator never to run it on exit 7; a guard in a new module is a follow-up named in the unit report.

## Architecture Review

External (glm: revise, openai: approve) and internal (architecture-internal-reviewer: approve): recorded in `architecture-review-raw.json` and `reviews.json`; no reject. glm's smaller option (let `extend` reopen a finalized loop) widens what "finalized" means for every loop and contradicts the brief's decision; kept as the rejected alternative.

## External-Plan-Review-Findings

| Finding | Disposition |
|---|---|
| Repeated init: refuse vs resume is unclear | accepted-and-fixed: init refuses an existing campaign or loop state and prints the recovery (`gate_hold.py status|set`); the AC says "writes nothing" |
| Crash between loop init and hold leaves a claimable T0 without a hold | accepted-and-fixed: documented window of two adjacent calls and the recovery message; test of the recovery command |
| Hold applies to a terminal non-merged T0 | accepted-and-fixed: the hold needs every unit merged; tested with failed and held units |
| `init` must target the campaign worktree (review, high) | accepted-and-fixed: refuses any other root; reference and tests updated |
| T0 outputs under a gitignored per-unit path (review, high) | accepted-and-fixed: tracked path `.shipwright/planning/campaigns/<slug>-t0/`, AC says `git ls-files` lists them |
| `resumed` init prints no loop id; root session id not passed (review, medium) | accepted-and-fixed: `init` prints `loop_id`, passes `--root-session-id`, reference says where to read it |
| gate_hold writer lacks the Windows PermissionError retry (review, medium) | accepted-and-fixed: same retry wrapper |
| Paths hard-coded against the layout module (review, medium) | rejected-with-reason: the layout module moves root files; `.shipwright/loop_state.json` and the planning tree are not among them |
| Overlap performance and squash false positives (review, medium) | accepted-and-fixed: `--no-merged` prefilter, `--ignore-ref` (echoed in the report); a squash-merged branch with later main changes can still show, the operator ignores it by name |
| Own-campaign skip by substring (review, low) | accepted-and-fixed: exact path segment match |
| Clear leaves no trail; hold on a finalized loop confusing (review, low) | accepted-and-fixed: `gate_hold_history`, `finalized` in status |
| Overlap semantics: tip-to-base vs fork-point, uncommitted worktree edits | accepted-and-fixed: three-dot and two-dot intersection plus `git status` of other worktrees; tested |

## Self-Review
All seven checklist items pass (payload: `.shipwright/planning/iterate/iterate-2026-12-03-g6-generator-init/self-review-payload.json`).

## External-Code-Review-Findings
| Finding | Disposition |
|---|---|
| openai: detached worktree with committed changes is not seen by the overlap check | rejected-with-reason: documented limit; a detached HEAD with unmerged plugin commits is rare in a campaign; follow-up for G7 |
| openai: findings file not in the overlap touch set | rejected-with-reason: the findings file is T0's own output named by the definition; the brief defines the touch set as the plugin tree, skill, prose, runtime inputs and tests |
| openai: branch diffs without -z mis-parse quoted non-ASCII paths | rejected-with-reason: low likelihood in this repo's plugin trees; follow-up |
| openai: definition path with spaces in generated commands | rejected-with-reason: definition paths are repo-relative and space-free by convention |
| glm: loop_id read outside try, init lock | accepted-low: noted, not changed |

## Doubt-Review-Findings
| Finding | Disposition |
|---|---|
| medium: finalize ignores the hold (STRICT-STOP under a hold) | rejected-with-reason for this unit: autonomous_loop.py and loop_state.py are at their bloat caps; the reference campaign-step-gate-hold.md forbids it; reported as the first follow-up for the operator (a code guard in cmd_finalize) |
| held/merge_confirmation_timeout finalizes (round 1) | accepted-and-fixed: hold_report counts it as merged, test added |
| low-medium: drain_timeout counted as merged can leave an unmerged T0 at exit 7 | rejected-with-reason: narrow reach; exit 7 is a stop, the operator clears with a reason; follow-up |
| low: init existence check not atomic | accepted-low |

## Confidence Calibration
Boundaries: loop_state.json (gate_hold, gate_hold_history), UNITS.json, the next-batch exit code. Probes run: set then read in a new process; next-batch exit 7 in a real subprocess; clear then history entry; next-batch exit 2 after the clear; repeated init leaves the flag; golden UNITS.json; held-but-merged unit. One probe finding (held/merge_confirmation_timeout) was fixed and re-probed; two consecutive probes then found nothing. Not probed: concurrent init runs; a stale-state upgrade path. Asymptote reached for the flag round trip.
