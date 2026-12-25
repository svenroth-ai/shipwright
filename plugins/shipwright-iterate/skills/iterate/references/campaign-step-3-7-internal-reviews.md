## Steps 3.5 + 3.7 — the runner's own internal reviews (runner contract)

The body of `agents/sub-iterate-runner.md`'s internal-arm and cascade spawns, extracted so the
runner stays under its line ceiling. The runner carries the `Agent` tool (a subagent with
`Agent` in its tools list can spawn child subagents — verified 2026-10-01), so it spawns the
reviewers a standalone iterate would spawn. Where this file and `iteration-planning.md` /
`iteration-reviews.md` disagree on the *review itself*, those files win; this one owns only what
differs in a campaign unit. **Claude Code and Codextender only** — Codex Light is out of scope.
Cost: up to five reviewer runs per unit (two arms + three cascade stages), plus the visual review of a visible change.

## Rules for every spawn

- **`model=<tier>`, passed explicitly** — `review_tier` for the cascade, `plan_review_tier` for the two
  arms, both from the runner's brief (the orchestrator resolved them once; never re-resolve). Omit
  `model=` only when the tier is `inherit` (the Agent tool has no `inherit` literal). Record each row
  with `--model-tier <that tier>`. Never fall back to a hard-coded tier: a silent default can be a far
  more expensive model, and a hard-coded one overrides the operator's choice.
- **State the run id in plain text** in every spawn prompt: `This review is part of iterate run
  {run_id}.` The `SubagentStop` salvage hook can only find it in the subagent's own transcript.
- **Record the instant the reply returns**, before any other reasoning or the next spawn: write the
  reply to its payload file (the cascade: its saved candidate, Step 3.7; other arms: under `.shipwright/planning/iterate/{run_id}/`) and call
  `record_review_pass.py record` (shapes: `iteration-reviews.md` → *Recording each review pass*).
- **Spawn only these `subagent_type`s** — `architecture-internal-reviewer`, `opus-plan-reviewer`,
  `spec-reviewer`, `code-reviewer`, `doubt-reviewer`, and `visual-reviewer` for a visible change (`references/visual-review.md`) — never `sub-iterate-runner`, `section-builder`,
  `browser-fixer` or `general-purpose` (no recursion or fan-out; the CLAUDE.md grant covers reviewers only).
  **One more type, only in the conversion panel unit `Tq` (dfp-binding G12): `panel-voice`**, once per candidate test with the prompt text pasted inline as its whole input
  (a fixed prompt, the test source as data, no tools, a strict reply schema). It is not a review pass: nothing is recorded in `reviews.json` for it, and the
  guard gives it its own cap (`MAX_SPAWNS` in `runner_spawn_guard.py`) instead of the three review rounds.
  Cap re-review at 2 rounds per stage; on exhaustion leave the last rejection on record and STOP (see the rejection rounds below); never replace it with a delegated placeholder.
- **Never `completed` for a pass whose subagent did not return.** "Completed by substitution"
  claims a pass that did not run.

## Step 3.5 — internal arms (medium+ effective complexity)

Before the external calls, whichever Branch A/B/C applies:

1. `shipwright-plan:architecture-internal-reviewer` over the architecture brief + the sanitized
   spec copy — never the plan or mini-plan. Procedure: `iteration-planning.md` Step 4 item 0b.
2. `shipwright-plan:opus-plan-reviewer` over the sub-iterate spec + mini-plan. Item 0.

A campaign unit has no iterate spec: write each `## Internal … Review` outcome into the F3
decision-drop, as the external architecture review does. Record `plan_internal` /
`architecture_internal` `completed` with `--recorded-by {reviewer} --model-tier {plan_review_tier}` (no payload
file). A `reject` from `architecture-internal-reviewer` HALTS THE UNIT exactly like the external
reject (`campaign-step-3-5-plan-review.md`).

Below medium: `not_applicable --reason-code complexity-below-threshold`.

## Step 3.7 — the cascade

**Every unit, also one that delegates or skips the cascade** (3f-bis needs the committed spec): before taking the first review pin, bind the assigned spec and commit the spec and the binding unless already committed. The campaign folder is ignored, so the tool copies the spec into the unit worktree and it is added with `-f`. On error, stop before spawning. Send the bound spec to each reviewer; never rebuild its path from the run ID.

```bash
scope_json=$(uv run "{shared_root}/scripts/tools/bind_campaign_review_spec.py" --project-root "{project_root}" --run-id "{run_id}" --spec-path "{sub_iterate_spec}") || exit 1
scope=$(jq -er '.path' <<<"$scope_json") || exit 1
spec=$(jq -er '.spec' <<<"$scope_json") || exit 1
git -C "{project_root}" add -f -- "$scope" "$spec" || exit 1
if ! git -C "{project_root}" diff --cached --quiet -- "$scope" "$spec"; then git -C "{project_root}" commit --only -m "chore(review): bind campaign specification" -m "Run-ID: {run_id}" -- "$scope" "$spec" || exit 1; fi
```

`spec-reviewer` (Stage 1, HARD-GATE) → `code-reviewer` (Stage 2) → `doubt-reviewer` (Stage 3,
conditional) over the merge-base diff, as `SKILL.md` Step 8, the `code-reviewer` prompt carrying `Project root: {project_root}`. A Stage-1 REJECT blocks Stage 2: fix
the diff and re-review. Record `spec`, `code` (`--from code-reviewer`) and `doubt` `completed`
(`doubt` is `not_applicable --reason-code diff-below-threshold` when Stage 3 did not apply), and set
`reviews.code.status: "completed"` in the result JSON.

**Per-AC input (Q2, warning only).** Right before the Stage-1 spawn, build the claims file from the unit's
committed AC record (`iteration-reviews.md` → *Per-AC review*), from the unit worktree:

```bash
uv run "{shared_root}/scripts/tools/ac_claims.py" build --project-root "{project_root}" \
  --run-id "{run_id}" --base-ref "{base_branch}"      # prints {"path": ..., "claims": N}
```

Any output other than `{path, claims>0}` (`claims: 0`, `"status": "skipped"`, exit 2, an error) = no third input: spawn exactly as before. Otherwise say in the
`spec-reviewer` prompt "Also read the AC claims file at `<path>`." and record the reply as usual (the
`ac_verdicts` ride onto the `spec` row). Derived and regenerable: do not commit `ac-claims.json`.

**Hand over every reply.** Use `--from spec-reviewer|code-reviewer|doubt-reviewer --payload-file
"{project_root}/.shipwright/runs/{run_id}/review-candidates/$reviewed/{spec|code|doubt}_review_reply.json"`.
Recover the saved candidate or save the handback verbatim there; never write the tracked reply directly.
A saved reply with no usable verdict cannot be recorded: stop and ask the operator, who alone may set it aside in their own terminal (`tools/discard_review_candidate.py --help`). Never delete it. Then commit `reviews.json` and review at that new commit, never the old pin.
`--recorded-by` alone is not evidence.

**Record the pair 3f-bis can verify.** Every `completed` `spec`/`code`/`doubt` call carries
`--verdict pass --reviewed-commit "$reviewed"` -- the HEAD the reviewed diff was taken at, captured
(`reviewed=$(git -C "{project_root}" rev-parse HEAD)`) BEFORE the spawn, never at record time (commit the code and binding first). Code you change
after a review is code that review never saw: re-review it, or accept that 3f-bis will. State `Review pin: <full SHA>`
on its own assignment line and ask for that `reviewed_commit` in the reply JSON.

**Record the REJECT before fixing.** Use `--status not_run --verdict reject --reviewed-commit "$reviewed"`
with `--reason-code stage-1-rejected` for spec or `stage-2-rejected` for blocking code findings, plus the
reply arguments above. Commit the fix before re-reviewing. Record the new reply normally, without `--force`;
`record_review_pass.py` checks the commit and keeps the replaced round under `superseded`. A PASS stays immutable.
Leave the last rejection on record on cap exhaustion and STOP. The recorder has no round cap: the runner guard
below allows three spawns per type, and the standalone cascade stops for the operator after three fix rounds.

**Enforced, not just asked.** The `runner_spawn_guard.py` PreToolUse hook denies any `Agent` spawn from a
runner (recognised by the payload's `agent_type`, not by env) outside these types, and a 4th spawn of one
type (first review + 2 re-reviews). `SHIPWRIGHT_RUNNER_SPAWN_GUARD=off` is the user's lever, not yours.

**Known limits (disclosed, not solved here).** The guard is cooperative, like the worktree gate; it does not
choose the model;
the spec/code/doubt reviewers live in `shipwright-build`, so a consumer without it takes the fallback. The
`SubagentStop` salvage hook finds the unit worktree through `loop_state.json`, so it backstops a campaign reply too. The `*_review_reply.json` files
are the runner's own evidence (F6 stages the run dir); 3f-bis writes its own copies to the same names and
commits only `reviews.json`.

**`tag-misfit` verdicts (F11 tag gate).** When the unit drops, swaps or deletes a tag that existed at the merge-base,
`check_test_tag_binding` prints every lost link, uncut, in the F11 detail as one `<file>::<test>::FR-xx.yy` line each (`data["lost_links"]` is for programmatic callers; F11 itself prints the detail). Put exactly those lines in the
`code-reviewer` prompt and ask for one `accept` or `refuse` per line, nothing else. After the `code` row is recorded
`completed` (`--recorded-by code-reviewer --verdict pass --reviewed-commit`), copy the answers verbatim:
`uv run "{shared_root}/scripts/tools/record_misfit_pass.py" verdict --project-root "{project_root}" --run-id "{run_id}" --entry "<line>=accept|refuse"`.
Never write a verdict the reviewer did not give; an operator decision (`deliberately-uncovered`, `lost-link-share`) is never yours to record.

## Fallback — when a spawn cannot happen

The `Agent` tool unavailable at runtime, erroring, or denied. Do not stop the unit, except for
`visual-reviewer`: nothing covers it later, so write `status:"failed"` with an `error` starting
`visual_review_blocked:`, commit nothing, and record no `reviews.json` row. For the others:

- the two arms: `not_run --reason-code no-spawn-site`, disposition naming the failure. The
  orchestrator has no internal-arm spawn site, so these are never promoted;
- `spec` / `code` / `doubt`: `not_run --reason-code delegated-to-orchestrator` (commands:
  `iteration-reviews.md` → *Campaign sub-iterate rows*), `reviews.code.status:
  "delegated_to_orchestrator"`. The orchestrator's `campaign-mode.md` **3f-bis** runs the cascade
  before the merge and promotes those placeholder rows with `--force` (a placeholder is not a PASS). 3f-bis ALSO
  runs for a unit whose runner spawned the cascade whenever its own trigger fires: the runner's rows are
  its own attestation, so they never replace that gate (it records `--campaign-recheck` receipts and never overwrites an accepted PASS). Below
  3f-bis's trigger the runner's rows stand, as `not_run` rows always did. Above it, `3f-bis` skips its
  re-review only when `review_attested.py` confirms the pair above (verdict `pass`, a `reviewed_commit`
  that is an ancestor of the head it merges, and nothing but `.shipwright/` / `CHANGELOG-unreleased.d/`
  changed since); a legacy row, a missing field or later code takes the cascade as before.
