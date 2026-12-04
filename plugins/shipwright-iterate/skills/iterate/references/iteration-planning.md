# Iteration Planning Reference

Consolidated protocol for: Repo Scout, Mini-Plan, Escape Hatch, External LLM Review trigger.

---

## Repo Scout Protocol

**Purpose:** Confirm or upgrade the Stage 1 complexity estimate via structured repo analysis.

### Quick Scout (trivial/small estimate)
1. Read `.shipwright/config/shipwright_sync_config.json` — identify affected FRs
2. Check affected file count (glob or git diff preview)
3. **Run the diff-driven detectors over that file list** and apply their
   floors — `is_cross_component_change`, `is_ci_supplychain_change`,
   `is_io_boundary_change`, `touches_build_files` (all importable from
   `classify_complexity` / `risk_detectors`). **This step is load-bearing, not
   a nicety.** Stage 1 has no diff: it fires `cross_component` and the rest
   only from *message* keywords, so a change that touches `hooks.json` or
   `churn_merge.py` without naming it raises nothing. `cross_component` floors
   at **medium** — that is a *classification* floor: it escalates the run, and
   is not what decides whether the F11 gate enforces. The F11 verifier
   `check_integration_coverage` recomputes the flag from the diff and enforces
   at **every** complexity, so a detection missed here is still caught
   mechanically at finalization (iterate-2026-08-01-coverage-gate-recompute-order).
   **That is a backstop, not a substitute.** Being caught at F11 means being
   blocked *after* the work is built, with the integration test still to write;
   catching it here is what lets the run be scoped correctly from the start. The
   file list from step 2 is already in hand; this is the first point in the run
   where a diff-shaped signal exists at all.
4. Verify risk flags from Stage 1 are accurate
5. Check if the change crosses split boundaries (cheap: the FRs from step 1)
6. Output: confirm estimate or upgrade

> **Why Quick Scout carries these two steps.** The fall-through prior is capped
> at `small` (SKILL.md §E), so most no-keyword runs now arrive here rather than
> at Thorough Scout. The cap's whole justification is that under-classification
> is recoverable *at Stage 2* — which is only true if the Stage 2 that actually
> runs can still see cross-component and cross-split changes. Steps 3 and 5
> are what make that true; without them the recovery mechanism would have been
> weakened by the same change that started relying on it
> (iterate-2026-07-31-it5-classification-calibration, doubt review objection 1).

### Thorough Scout (medium estimate)
All of Quick Scout, plus:
1. Read affected spec sections (`.shipwright/planning/*/spec.md`)
2. Scan FR neighborhood — what else is nearby?
3. Check if change crosses split boundaries
4. Identify shared components/utilities affected
5. Output: final complexity with reasoning

### Required Outputs (printed in Planned Run Summary)
- Affected files list (estimated)
- Affected FRs (from sync config or spec scan)
- Risk flags triggered (from canonical risk taxonomy in SKILL.md)
- Cross-split: yes/no
- Final complexity determination with reasoning

---

## Model Tier Resolution (SKILL.md §F)

Run once, before printing the summary:

```bash
uv run "{shared_root}/scripts/tools/resolve_model_tier.py" \
  --project-root "{project_root}" \
  [--review-model {flag}] [--finalization-model {flag}] [--plan-review-model {flag}]
```

`--review-model`/`--finalization-model`/`--plan-review-model` come from this
invocation's own flags, if present, else omitted. Parse the JSON and keep
`review.resolved` / `finalization.resolved` / `plan_review.resolved` —
`review` feeds Step 8's cascade spawns and its `record_review_pass.py
--model-tier` calls; `finalization` feeds campaign-mode's step 3c
(`sub-iterate-runner`) and step 3f-bis (delegated cascade — see
`campaign-mode.md`); `plan_review` feeds the Internal Plan Review sub-step
below (medium+ only). `execution` is also in the tool's output (it always
resolves all four roles in one call) but has no live Agent-tool spawn inside
this skill's own tree — browser-fixer's spawn is build's (see
`references/F0.5.md`) — so a standalone iterate reads only the three fields
above. Absent `.shipwright/config/shipwright_model_config.json` and no flag ⇒ all resolve to
`"inherit"`, bit-identical to today's behavior (the Agent tool's `model`
parameter is omitted at every spawn). Use only the CLI's own JSON fields —
`resolved` for the `Model tiers:` summary line and every `--model-tier`
recording, `agent_param` for the Agent tool's `model=` parameter (already
`null` for `"inherit"`, so "omit the parameter" is just "the field was
null") — never a raw value read back out of `.shipwright/config/shipwright_model_config.json`
directly; the CLI is the only place invalid/hostile config values are
filtered out.

---

## Iterate Spec (medium+ only)

**Location:** `.shipwright/planning/iterate/{date}-{short-description}.md`

Create BEFORE mini-plan. Status lifecycle:
- `draft` → created now
- `implemented` → set during finalization when ACs checked off
- `superseded` → if escalated to full pipeline

Template: See SKILL.md Path A Step 1 (inline template). The template
includes a `## Verification (medium+)` section that pins surface +
runner + evidence path for the F0.5 gate.

### Acceptance Criteria — Verification Shape (medium+)

ACs in iterate specs MUST be assertion-shaped, not story-shaped — so
the F0.5 runner can verify them mechanically. Story-shaped ACs cannot
be empirically driven through the surface and silently degrade F0.5
to spec-only authorship (counts as no test).

**Story-shaped (do NOT use):**

- "User can save the form"
- "Settings persist across reloads"
- "API endpoint works"

**Assertion-shaped (use these):**

- "POST /api/forms with valid payload returns 200; subsequent GET
  returns the saved record with `status = 'submitted'`"
- "After clicking Save and reloading, the input
  `[data-testid='form-name']` still contains the entered value"
- "GET /api/health returns 200 with `{ status: 'ok' }` body"

### Two ACs at medium+

For each user-visible behavior, write two ACs:

- **AC-N-agent (mandatory).** Live E2E run by the agent before F6.
  Recorded in `.shipwright/config/shipwright_test_results.json.iterate_latest.surface_verification`.
  F6 blocks without it.
- **AC-N-user (optional).** User UAT walk-through before merge. Does
  NOT gate iterate finalization — it's a sanity check, not a
  blocker. Helpful for changes whose visual or interaction quality
  the agent can't fully assess (animation timing, perceived
  responsiveness, copy tone).

---

## Mini-Plan Protocol

**When:** FEATURE + small/medium, CHANGE + medium, BUG + medium

### Content
1. **Files to create/modify** — list with expected change type (new/edit)
2. **Work breakdown** (medium only) — numbered implementation steps in order:
   - Each step = one logical unit of work (1 component, 1 route, 1 migration)
   - Include test expectation per step
   - Steps are executed sequentially within one iterate run
3. **Component hierarchy** (if UI) — parent→child tree
4. **Data model changes** (if any) — tables, columns, RLS
5. **Test strategy** — which tests to write/update, E2E needed?
6. **Alternative approach** (medium only) — one alternative + why rejected

### Persistence

Save as `.shipwright/planning/iterate/{date}-{desc}-miniplan.md` at **every**
complexity tier that runs this protocol — including `small`. A `small`-tier
mini-plan is session-only in conversation until this fix, which is exactly
the state-loss risk this document exists to close: it has no disk
representation and a mid-session compaction destroys it outright. Only the
*persistence*, not the *content depth*, changes for `small` — Content items
2 (work breakdown) and 6 (alternative approach) above stay gated
`(medium only)`.

- Include `run_id` in header
- This file is passed to `review.py --plan-file` (medium+ only — `small`
  never reaches External LLM Review, so this file has no such consumer there,
  but it is still a resumable, on-disk record of what was agreed)

---

## Escape Hatch Protocol

**Trigger:** Stage 2 Repo Scout finalizes complexity = large.

### Banner
Print the scope assessment with two options (see SKILL.md Section 8).

### Option 1: Semi-automatic pipeline transition
1. Write handoff file: `.shipwright/planning/iterate/{run_id}-handoff.json`
   - Schema: run_id, source, target, scope_description, affected_frs, risk_flags, repo_scout_findings, iterate_spec_path, reason
2. If iterate spec exists, update status to `superseded`
3. Print: "Handing off to /shipwright-project --extend --from-iterate {path}"
4. Invoke `/shipwright-project` with handoff context
5. **Failure:** If project plugin unavailable, print manual instructions + handoff file path

### Option 2: Force iterate
- Full test suite + full code review mandatory
- ADR notes: "scope exceeded iterate threshold, user chose to continue"

---

## External LLM Review Trigger

**Self-review is mandatory for ALL complexity levels** (see
[iteration-reviews.md](iteration-reviews.md) — "2x denken" protocol).
External LLM review is layered on top for medium+ complexity.

### Trivial / small complexity

External review is **NOT** run by default. Opt in via `--review` flag when
invoking iterate. Fallback is always the self-review checklist in
`iteration-reviews.md`.

No `external_review_state.json` marker is written for trivial/small iterate
runs — the self-review outcome lands in the iterate ADR.

### Medium / large complexity — default external review with interactive opt-out

Mirrors `/shipwright-plan` Step 5 Branch A / B / C flow.

0. **Internal Plan Review (medium+ only — always before Branch A/B/C at this
   complexity; never runs for trivial/small, which close `plan_internal` as
   `not_applicable` per Step 7 instead).** Mirrors
   `/shipwright-plan` Step 5-int, over the iterate spec + mini-plan instead of
   `plan.md`. Runs exactly once per run — if `## Internal Plan Review` already
   exists in the iterate spec **and records `Ran: yes`** (a resumed session),
   skip straight to step 1; a recorded `Ran: no` is not a completed pass —
   retry it, **overwriting the existing `## Internal Plan Review` section in
   place** (never append a second heading — the skip predicate above assumes
   exactly one).

   **Resume reconciliation.** The spec section and the `plan_internal`
   review-record row are two separate writes (section first, row second) — a
   crash between them must not leave a record that contradicts the spec. On
   resume, if the section already records `Ran: yes` but `plan_internal` is
   still `pending`: **record the row from the existing section's content,
   do not re-spawn.**

   Spawn `shipwright-plan:opus-plan-reviewer` (Read/Grep/Glob only) over the
   iterate spec + mini-plan, passing `plan_review.agent_param` (from §F above)
   as the Agent tool's `model=` parameter when non-null. **No mini-plan file
   present** (a forced-large run reaches this section via the Escape Hatch
   without the Mini-Plan Protocol trigger firing — see
   [escape-hatch](escape-hatch.md)): spawn over the iterate spec alone and say
   so in the `## Internal Plan Review` section's Summary line; this is not
   degraded handling, since the spec is still a complete, reviewable input.
   **Cross-plugin dependency:** this reuses `/shipwright-plan`'s agent
   definition rather than a duplicate — a consumer with `shipwright-iterate`
   installed but not `shipwright-plan` will have the spawn fail; that failure
   is degraded handling (below), not an error.

   **Degraded handling.** If the subagent cannot be spawned (Agent tool
   unavailable, or `shipwright-plan` not installed), its reply has no
   parseable JSON block, or the JSON lacks a recognizable `findings` array or
   `summary`: the internal pass did NOT run. Record `Ran: no` (reason:
   `shipwright-plan not installed` / capability / parse failure, as
   applicable) and **continue to step 1 as normal** — do not fall back yet.
   Do not record `plan_internal`'s review-record row here: SKILL.md Step 7's
   mandatory sweep closes every still-`pending` type before F11, including
   this one — `not_run --reason-code unavailable` with a `--disposition`
   naming the same failure reason.
   This pass is additive, layered alongside the mandatory self-review (line
   189 above) and the external review below, not a trigger for either —
   iterate's self-review runs unconditionally at every complexity regardless
   of this pass's outcome, unlike `/shipwright-plan`'s Self-Review Fallback
   (which runs only when nothing else reviewed the plan). A missed internal
   pass here means one fewer independent review, not a gap the run is left
   unreviewed by.

   **Triage every finding — one of three, always with a reason:**
   - **fix** — integrate into the mini-plan (and spec, if it names a spec
     gap) now.
   - **disclose** — accepted as a known limitation, not acted on now. Record
     under `**Known limitations:**` below.
   - **decline** — record why. **Scope-ratchet guard:** a finding that would
     add scope the iterate spec itself calls out of scope must be declined,
     not integrated.

   A declined or disclosed `severity: high` finding is not the driving
   session's call alone: **STOP and ask the user** before Step 6 (build), in
   the same shape as `/shipwright-plan` Step 5a's `reject` prompt. Under
   `single_session`, `gate_catalog.json`'s
   `plan.internal-review-high-severity-declined` entry carries the
   auto-default — reused as-is; `gate_policy.py`'s `COVERED_PHASES` has no
   `"iterate"` entry, so this arm does not mint an `iterate.*` id of its own.

   **Write, always**, into the iterate spec (mirroring `## Architecture
   Review`'s destination — never `plan.md`, which this run does not have):

   ```markdown
   ## Internal Plan Review (opus-plan-reviewer)
   - **Ran:** {yes | no (capability failure) | no (parse failure) | no (shipwright-plan not installed)}
   - **Severity:** {low|medium|high, or n/a if Ran: no}
   - **Summary:** {reviewer's one-line assessment, or the failure reason if Ran: no}
   - **Findings:** {one line per finding: category, severity, disposition, one-line reason}
   - **Known limitations:** {each disclosed finding, one line, or `none`}
   - **Status:** {clean | N fixed | N fixed, M disclosed, K declined | not_run}
   ```

   Note the outcome in the iterate ADR too (one line: `Ran: yes|no` +
   `Status:`), same as the Architecture Review pass.

   When `Ran: yes`, record a review-record row (this run has a `run_id`,
   unlike `/shipwright-plan`'s standalone Step 5-int). No `--from` adapter
   applies — `opus-plan-reviewer`'s `{reviewer, severity, findings, summary}`
   shape isn't one of `lib.review_payloads.ADAPTERS`'s closed set
   (`code-reviewer`/`spec-reviewer`/`doubt-reviewer`/`self-review`/
   `external-review-json`/`external-prose`/`none`) — so this is a
   metadata-only row (status + tier), same as `plan`/`external_code` without
   `--payload-file`; the findings themselves live in the iterate spec section
   above, not in this record. Accepted trade-off, not an oversight: a
   metadata-only row cannot be distinguished from a fabricated one by the
   record alone — the same bar already accepted for `plan`/Architecture
   Review, whose provenance is likewise "read the artifact, not the row".
   **This means the row's `findings_count` is structurally always `0`** —
   never treat it as "no findings were raised"; check the iterate spec's
   `## Internal Plan Review` section (or the ADR's `Status:` line) for the
   actual count:
   ```bash
   uv run "{shared_root}/scripts/tools/record_review_pass.py" record \
     --project-root "{project_root}" --run-id "{run_id}" \
     --review-type plan_internal --status completed \
     --recorded-by opus-plan-reviewer \
     --model-tier "{plan_review.resolved from §F}"
   ```
   No marker of its own (same precedent as Architecture Review) — provenance
   is the iterate spec + the iterate ADR.

0b. **Internal Architecture Review (medium+ only — always before Branch
   A/B/C, immediately after step 0; never runs for trivial/small, which
   close `architecture_internal` as `not_applicable` per Step 7 instead).** A
   separate fresh-context pass from step 0 above, not an extension of
   `opus-plan-reviewer` — the whole point is escaping the plan's own
   reasoning frame, the same reason step 2a's *external* architecture review
   is a second call rather than a reuse of the plan-review call. Mirrors
   `/shipwright-plan` Step 5-int-arch. Runs exactly once per run — if
   `## Internal Architecture Review` already exists in the iterate spec
   **and records `Ran: yes`**: **reconcile the review-record row FIRST, before
   skipping anywhere.** If `architecture_internal` is still `pending` (a crash
   between writing the spec section and recording the row is exactly this
   case), record it now from the existing section's content — do not
   re-spawn. Only once the row is no longer `pending` does "already ran"
   mean skip straight to step 1. A recorded `Ran: no` is not a completed
   pass — retry it, **overwriting the existing section in place** (never
   append a second heading).

   **Write the brief first.** `mkdir -p
   ".shipwright/planning/iterate/{run_id}"` — do not rely on step 0's
   `record` call to have created it, since that call is skipped under
   degraded handling (same reason step 2 below needs its own `mkdir -p`).
   Then author `.shipwright/planning/iterate/{run_id}/architecture_brief.md`
   from `shared/templates/architecture_brief.md` NOW — this pass runs before
   step 2a, which used to author the brief and now re-reads/refreshes this
   same file instead. List the options **without** the reasons any were
   rejected; do not copy the mini-plan's rejection rationale into it (the
   rule step 2a's brief has always followed). **Do this before the Codex
   check below** — a Codex-CLI-driven run still needs the brief on disk for
   step 2a to re-read.

   **Codex CLI driver — dedicated `architecture_internal` role.** Only when
   the harness itself is Codex CLI (no Claude `Agent` tool — the harness
   identity, NOT the resolved `--driver` value, which is also `codex` under
   Codextender), do NOT spawn the Agent-tool subagent: after the sanitize
   step below, run `review_via_codex.py --role architecture_internal` with
   `--brief-file` the brief, `--spec-file` the SANITIZED copy and `--out-dir`
   `.shipwright/planning/iterate/{run_id}/` per
   `shared/prompts/codex_review_dispatch.md`. It writes its own
   `architecture_internal_reply.json` (never step 0's `plan_review_reply.json`),
   at high reasoning effort; use its `findings`/`summary` exactly as a
   spawned reviewer's return and record `Ran: yes`. **Under Codextender the
   Agent tool works (the proxy maps the subagent to `sol`): spawn it like the
   other reviewers and record `Ran: yes`.**

   **Sanitize the spec before spawning.** By this point the iterate spec
   already carries step 0's `## Internal Plan Review` section (and, at
   medium+, `## Self-Review`) — handing the agent that file's path directly
   would leak the very rationale its fresh-context design exists to
   withhold; an agent with its own Read/Grep/Glob access can simply re-read
   the original, so a prose "ignore this section" instruction alone is not a
   real defense — the external architecture pass already closes this exact
   gap in code. Run:
   ```bash
   uv run "{shared_root}/scripts/tools/prepare_architecture_internal_spec.py" \
     --project-root "{project_root}" --run-id "{run_id}" \
     --spec-file "{iterate_spec_path}"
   ```
   which writes the stripped copy to
   `{project_root}/.shipwright/runs/{run_id}/architecture-internal-spec.md`
   (same ephemeral, gitignored location `surface_verification.py` uses for
   per-run scratch evidence — never committed) and prints that path.

   Spawn (or, under Codex CLI, dispatch per the paragraph above)
   `shipwright-plan:architecture-internal-reviewer` (Read/Grep/Glob
   only) over the architecture brief + **that sanitized copy — never the
   real iterate spec, the plan, or the mini-plan**. Pass
   `plan_review.agent_param` (from §F above — the SAME role step 0 resolved;
   this pass is not a fifth role) as the Agent tool's `model=` parameter
   when non-null.

   **Degraded handling.** Same rule as step 0 — unreachable subagent,
   unparseable reply, a JSON missing `findings`/`summary`, **or a nonzero
   exit from `prepare_architecture_internal_spec.py`** (a refused run-id,
   symlink, or filesystem failure preparing the sanitized copy — the tool's
   stderr names which): record `Ran: no` (reason as applicable) and
   **continue to step 1** without blocking. Do not record the review-record
   row here — SKILL.md Step 7's mandatory sweep closes it as
   `not_run --reason-code unavailable` with a `--disposition` naming the
   failure reason.

   **Triage every finding** — fix (integrate into mini-plan/spec now),
   disclose (known limitation, recorded below), or decline (with a reason;
   **scope-ratchet guard**: a finding that would add out-of-scope work per the
   iterate spec must be declined, not integrated). A declined or disclosed
   `severity: high` finding **STOPs and asks the user** before Step 6, same
   shape as step 0. Under `single_session`,
   `plan.architecture-internal-review-high-severity-declined` carries the
   auto-default — its own gate id, not step 0's.

   **Write, always**, into the iterate spec:

   ```markdown
   ## Internal Architecture Review (architecture-internal-reviewer)
   - **Ran:** {yes | no (capability failure) | no (parse failure) | no (shipwright-plan not installed)}
   - **Severity:** {low|medium|high, or n/a if Ran: no}
   - **Summary:** {reviewer's one-line assessment, or the failure reason if Ran: no}
   - **Findings:** {one line per finding: category, severity, disposition, one-line reason}
   - **Known limitations:** {each disclosed finding, one line, or `none`}
   - **Status:** {clean | N fixed | N fixed, M disclosed, K declined | not_run}
   ```

   Note the outcome in the iterate ADR too (one line: `Ran: yes|no` +
   `Status:`), same as step 0 and the Architecture Review pass.

   When `Ran: yes`, record a metadata-only row (no `--from` adapter matches
   this reviewer's shape, same accepted trade-off as step 0/`plan`/
   Architecture Review — `findings_count` is structurally always `0`; the
   actual count lives in the spec section above). Under the Codex CLI path,
   replace `--model-tier ...` with `--transport codex --transport-note
   "{transport_note}"` (the dispatch result's field verbatim):
   ```bash
   uv run "{shared_root}/scripts/tools/record_review_pass.py" record \
     --project-root "{project_root}" --run-id "{run_id}" \
     --review-type architecture_internal --status completed \
     --recorded-by architecture-internal-reviewer \
     --model-tier "{plan_review.resolved from §F}"
   ```
   No marker of its own — provenance is the iterate spec + the iterate ADR.

1. Compute `external_review_status` via the shared helper (same detector
   used by /shipwright-plan, behavior is identical):
   ```bash
   uv run "{shared_root}/scripts/checks/check-external-review-keys.py"
   ```
   Parse the JSON output. One of: `available`, `missing_keys`, `user_disabled`.

2. **Branch A — `available`:** run external review as today.
   ```bash
   mkdir -p "{project_root}/.shipwright/planning/iterate/{run_id}"
   uv run --project "{plan_plugin_root}" "{shared_root}/scripts/tools/external_review.py" \
     --mode iterate \
     --spec-file "{iterate_spec_path}" \
     --plan-file "{miniplan_path}" \
     --plugin-root "{plan_plugin_root}" \
     --project-root "{project_root}" --run-id "{run_id}" \
     --driver "{driver}" \
     > "{project_root}/.shipwright/planning/iterate/{run_id}/external-plan-review-raw.json" 2> "{project_root}/.shipwright/planning/iterate/{run_id}/external-plan-review-raw.stderr.txt"
   ```
   (`--driver` is **required, no default** — `claude` when this session runs
   under Claude Code, `codex` when it runs under Codex CLI. It picks the
   independent-review identity: `claude` keeps `{glm, openai}`; `codex` swaps
   to `{glm, opus}`, because a Codex-authored diff (`gpt-6.2-sol`) reviewed
   by another OpenAI-family model would not be independent. Never hardcode
   this — resolve it from which harness is actually driving the session.
   **Resolution rule:** this is self-evident to the program executing these
   instructions, not detected or inferred — a Claude Code session is always
   `claude`; a session invoked through Codex CLI's own agent loop is always
   `codex`. No env var, config file, or heuristic is consulted for the
   *harness* question — Sven explicitly rejected env-sniffing and a default
   value alike (Escape Hatch / Rejected Alternatives history), so the
   executing agent states its own identity plainly.
   **Codextender is a separate axis, not a re-opening of that rejection:**
   under Codextender mode the harness is still, self-evidently, `claude` —
   but `CODEXTENDER_ACTIVE`, when set in the environment, is an explicit
   marker (not a guess) that the model backend behind that harness is
   Codex-backed. Check it after resolving the harness: `codex` when
   `CODEXTENDER_ACTIVE` is set, else the harness-identity value above. This
   is a separate axis from `shared/scripts/lib/codex_runtime.py`'s
   `is_codex_runtime()` (a plugin-bundle-shape check) — do not fold the two
   together; see `docs/hooks-and-pipeline.md`.)
   (The `mkdir -p` is not always redundant: step 0's `record` call is what
   normally creates this directory as a side effect, but it is skipped
   entirely under degraded handling above — a bare redirect would then fail
   with "no such directory" the first time step 0 degrades on a medium+ run.
   The redirect itself writes the ONE canonical basename for this kind — see
   "Recording each review pass" in [iteration-reviews.md](iteration-reviews.md);
   step 5 below reads it from there. `record_review_pass.py record` REJECTS a
   `--payload-file` under a different name, exit 2 — trg-3b206c08.)
   (`uv run --project` points uv at the plugin that declares the `openai`
   dependency `external_review.py` imports — without it, `uv run` resolves
   package context from cwd, which has no such declaration outside this
   monorepo, and the import silently fails. Resolution + a non-zero-exit /
   bad-stdout failure branch: [iteration-reviews.md](iteration-reviews.md) →
   "`{plan_plugin_root}` resolution and `uv run` failure".)
   (`--run-id` records this call's real boundary as an `external_review` timing
   span, parent `planning` (see [iterate-timings](iterate-timings.md)), and stamps the
   capture with the run: an `unavailable` row is refused without that stamp.)
   (`--plugin-root` is the plan plugin root — used only for plan-mode prompt
   lookup. For iterate-mode it is not consulted, but the argument remains
   required for CLI shape compatibility.) Present findings, integrate into
   the mini-plan, log decisions to the iterate ADR. Then run the second call
   (step 2a) and write the marker (step 5 below).

2a. **Architecture Review — the second call** (Branch A only; skipped under
   B/C with the first, since it needs the same provider).

   One extra call in the same step — not a second step and not a new gate. It
   asks the one question no other pass asks: *should this be built at all, and
   what is the smallest thing that would do?* The cascade and the plan review
   above both judge the change **within** the frame the plan set.

   **What makes it work is the input, not the prompt.** The mini-plan carries
   `Alternative approach — rejected because X`; a reviewer handed that document
   has been handed the answer. So this call reads a short **brief** instead,
   written from `shared/templates/architecture_brief.md`, which lists the
   options **without** the reasons any were rejected. Measured twice: same two
   models, same change, `approve` over the plan and `reject` over a brief
   (`iterate-2026-07-28-derived-snapshots-refresh`, and again on PR #498).

   ```bash
   # 1. Re-read the brief step 0b already wrote (medium+ always runs step 0b
   #    first, so this file already exists). Update it in place if step 0b's
   #    own triage OR step 2's integration (above) changed the chosen option
   #    or the permanent additions — never re-author it from scratch, and
   #    never copy the mini-plan's rejection rationale into it.
   #    → .shipwright/planning/iterate/{run_id}/architecture_brief.md

   # 2. Ask the same two models.
   uv run --project "{plan_plugin_root}" "{shared_root}/scripts/tools/external_review.py" \
     --mode architecture \
     --spec-file "{iterate_spec_path}" \
     --brief-file "{project_root}/.shipwright/planning/iterate/{run_id}/architecture_brief.md" \
     --plugin-root "{plan_plugin_root}" \
     --project-root "{project_root}" --run-id "{run_id}" \
     --driver "{driver}"
   ```
   (Same `{driver}` as step 2's call above — the same two reviewer identities
   answer both calls in this step.)

   The CLI **refuses `--plan-file` here** (usage error, exit 2) — a silently
   accepted plan would restore the anchoring while the envelope stayed identical.

   **It runs on every medium+ Branch A of a standalone iterate, not behind a
   trigger.** A trigger the author sets fails first on exactly the changes that
   most need the question asked, and both external reviewers said so
   independently when this pass was reviewed with itself. The brief being three
   lines when nothing permanent is added is what keeps that affordable.
   **Campaign sub-iterates run it too** (`sub-iterate-runner` Step 3.5 Branch A,
   body in [campaign-step-3-5-plan-review.md](campaign-step-3-5-plan-review.md)).
   The one difference: the runner cannot ask an operator, so on a `reject` it
   **halts the unit** and returns an `escalated` /
   `architecture_review_rejected` result carrying both verdicts and the
   recommended alternative; the orchestrator surfaces it at campaign end.

   **On a `reject` from either reviewer — STOP and ask the operator.** Do not
   build first and report after; the whole value is a human seeing it while the
   code does not yet exist. `{second_reviewer}` below is `openai` under
   `--driver claude`, `opus` under `--driver codex` — read the actual key from
   the JSON output, never hardcoded:

   > The architecture review says this should not be built this way.
   > {glm} says **{verdict}**, {second_reviewer} says **{verdict}**. They recommend:
   > **{the alternative, in one line}**. The mini-plan had considered that and
   > rejected it because: **{the reason, from mini-plan item 6}**.
   >
   > How should I proceed — take the alternative, keep the plan (I'll record
   > why the objection does not hold), or rework and re-review?

   **Where the result goes — NOT the `plan` review row.** Step 5 records that row
   from ONE `--payload-file`, and the *first* call's envelope is what fills it; a
   completed row is immutable, so there is no second write. Both reviewers'
   verdicts, their findings and the reconciliation go into the **iterate spec
   under `## Architecture Review`** and into the iterate ADR — the same
   destination `/shipwright-plan` Step 5a uses for `plan.md`, and both ship in the
   commit. Write it whatever the operator decides; that section is where the
   withheld reasoning re-enters the record. `revise` is not a stop: integrate it
   like any other finding. The pass adds no review row and no marker of its own.

   ```markdown
   ## Architecture Review
   - **Brief:** `.shipwright/planning/iterate/{run_id}/architecture_brief.md`
   - **Verdicts:** glm={approve|revise|reject} · {second_reviewer}={…} ({second_reviewer} is `openai` under `--driver claude`, `opus` under `--driver codex`)
   - **Smallest thing that would do (per reviewers):** {one line, or `as proposed`}
   - **Findings:** {each, with accepted-and-fixed | rejected-with-reason}
   - **Reconciliation:** {what the plan had rejected, why, and the decision}
   ```

3. **Branch B — `missing_keys`:** STOP and ask the user verbatim:

   > External LLM review is the recommended quality gate for this medium+
   > iterate, but no `OPENROUTER_API_KEY` or
   > `OPENAI_API_KEY` was found in `.env.local`.
   >
   > **Option 1 (recommended):** Add a key to `.env.local` and say "ready" —
   > I'll re-check and run the review.
   > **Option 2:** Skip external review. I'll rely on the mandatory
   > self-review ("2x denken") already run in the previous step and log the
   > opt-out in the iterate ADR.
   >
   > Which option?

   - Option 1 → re-check via `check-external-review-keys.py`, then Branch A.
   - Option 2 → log opt-out (with user's reason) in the iterate ADR. Self-review
     was already completed — no second pass required.

4. **Branch C — `user_disabled`:** config explicitly sets
   `feedback_iterations: 0`. Print a notice and skip external review. Rely on
   the mandatory self-review that already ran.

5. **Record the pass** (all branches) so downstream phases, compliance and the
   Mission view can see both the decision and what the review found:
   ```bash
   uv run "{shared_root}/scripts/tools/record_review_pass.py" record \
     --project-root "{project_root}" --run-id "{run_id}" \
     --review-type plan \
     --status "{completed | not_run}" \
     --marker-status "{completed | skipped_user_opt_out | skipped_config_disabled}" \
     --provider "{openrouter | null}" \
     [--from external-review-json --payload-file \
       "{project_root}/.shipwright/planning/iterate/{run_id}/external-plan-review-raw.json"] \
     [--reason-code "{missing-keys | user-opt-out | config-disabled | unavailable}"] \
     [--disposition "{the rule that applies — optional beside the code}"]
   ```
   `not_run` REQUIRES the `--reason-code` (Branch B → `missing-keys`, Option 2 →
   `user-opt-out`, Branch C → `config-disabled`, a `uv run` / capability failure
   → `unavailable`); F11 refuses a codeless row.
   This writes the run's review record AND dual-writes the legacy
   `external_review_state.json` marker — once under the run-scoped planning dir
   `.shipwright/planning/iterate/{run_id}/` (what the Mission view reads) and
   once at the historic shared path (what existing verifiers read). See
   "Recording each review pass" in [iteration-reviews.md](iteration-reviews.md).

### Handling results (Branch A)
- Parse JSON output: `reviews.glm.feedback` + `reviews.openai.feedback` (or
  `reviews.opus.feedback` under `--driver codex`; `reviews.model-1/2.feedback` when
  `provider` is `gateway`; required, no default, never hardcoded)
- Print findings summary to user
- For high-severity findings: discuss with user before proceeding to build
- For low/medium: note in ADR, proceed
- If review fails mid-run (both providers error): fall through to Branch B
  Option 2 flow, log in ADR with `reason: "both providers failed"`
