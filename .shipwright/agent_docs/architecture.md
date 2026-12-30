# Architecture — shipwright
<!-- shipwright:architecture v=2 last-sync=932e0d221ea1 -->

## System Overview

```mermaid
flowchart TB
  CC["Claude Code host<br/>loads plugins from ~/.claude/plugins/cache/shipwright/ (runtime cache)"]

  subgraph "Monorepo (this repo)"
    plugins["plugins/ — 14 phase plugins<br/>run · project · design · plan · build · test<br/>security · deploy · changelog · compliance<br/>iterate · preview · adopt · grade"]
    shared["shared/ — cross-plugin code<br/>contracts (ADR-077) · profiles · templates<br/>prompts · schemas · config · scripts"]
  end

  subgraph "Target project (per repo)"
    artifacts["CLAUDE.md · .shipwright/config/ (settings)<br/>event log (append-only)<br/>.shipwright/ — agent_docs · planning<br/>compliance · designs · triage.jsonl"]
  end

  gh["GitHub<br/>CI gates (ci · security · pr-review · codeql)<br/>PR auto-merge · findings API"]

  CC -->|runs| plugins
  plugins -->|import| shared
  plugins -->|read / write| artifacts
  plugins -->|push · PR| gh
  gh -->|findings to triage| artifacts
```

## Stack

| Layer | Technology | Notes |
|-------|-----------|-------|
| Frontend | — | — |
| Backend | — | — |
| Database | — | — |
| Auth | — | — |
| Runtime | python | — |

## Layers Detected

- **docs**: `docs`
- **infrastructure**: `scripts`
- **tests**: `integration-tests`

## Key Architecture Decisions

See `decision_log.md` for detailed ADRs. Profile-level decisions (stack, auth pattern, DB strategy, folder structure) are defined by the stack profile (`shipwright-monorepo`, a project profile in `.shipwright/profiles/`).

## Data Flow

Shipwright is a monorepo of Claude Code plugins — one per SDLC phase — that
operate on a **target project** (this monorepo grades itself, so it is also its
own target). Work is never ad-hoc: each phase is a skill, and the phases
coordinate through four shared channels described below. This document states
what holds now. Why it is so lives in `decision_log.md` (index first, then the
entry), what it was before lives in git. How it changes: see *Agent docs and
decisions*.

### Plugins

**Layout.** Every phase is a plugin under `plugins/<phase>/` with the standard
Claude Code layout: `.claude-plugin/plugin.json`, `hooks/hooks.json`,
`skills/<phase>/SKILL.md`, `agents/` (subagent definitions), `scripts/`
(`checks`, `hooks`, `lib`, `tools`), `tests/`, and `pyproject.toml`. Cross-plugin
code lives under `shared/` (`scripts`, `contracts`, `profiles`, `templates`,
`prompts`, `config`, `schemas`).

**Cross-plugin imports.** `shared/contracts/` (ADR-077) is the *only* supported
entry point for one plugin to import another — the re-export facades
(`shared.contracts.compliance`, `shared.contracts.iterate`) shield consumers from
refactors of the underlying internals. Direct deep imports across plugins are a
convention violation.

**How phases communicate.** Four channels, all rooted in the target project:

- **`SHIPWRIGHT_SESSION_ID`** — one unified session id across every plugin in a
  run, so hooks and artifacts written by different phases correlate.
- **`.shipwright/config/shipwright_*_config.json`** — settings, baselines and
  registers of the target project. `shipwright_run_config.json` is authoritative
  for pipeline mode and step state (`phase_tasks[]`); the file of that name at the
  root is only a pointer stub for older plugins.
- **The event log** — append-only, per tree, committed with the PR
  (`phase_started`/`phase_completed`/`phase_failed`, `work_completed`,
  `test_run`, `grade_snapshot`, …). Every derived view (RTM, dashboard, campaign
  status, WebUI rails) is reduced from it. Layout: see *Event log and project files*.
- **`hooks.json`** — the single source of truth for between-phase actions and
  quality gates. What fires when is documented in `docs/hooks-and-pipeline.md`.

**Pipeline mode.** `single_session` is the sole pipeline mode: one conversation
drives every phase as a subagent (the external per-phase-session engine was
removed). The orchestrator loop resolves each phase, claims it, runs the
phase-runner, and applies the result; `gate_catalog.json` + `lib/gate_policy.py`
decide which gates auto-answer vs. require approval vs. hard-stop.

**Decision & memory trail.** See *Agent docs and decisions*.

**Worktree isolation.** Every `/shipwright-iterate` run executes in its own git
worktree under `.worktrees/<slug>/` on branch `iterate/<slug>`, cut from
freshly-fetched `origin/<default>`. A leak-guard (`check_iterate_isolation.py`)
diffs the main tree against a per-run snapshot and fails closed on any write that
escapes the worktree.

**Runtime plugin cache.** Claude Code loads plugins at runtime from
`~/.claude/plugins/cache/shipwright/`, **not** from this repo. Plugin-side edits
(`plugins/*`, `shared/*`, any `SKILL.md`) reach runtime only after
`scripts/update-marketplace.sh`; `scripts/check_plugin_cache_sync.py` detects
drift. (End users consuming the published plugins do not need this step.)

The cache carries three trees and the check gates **all three**: the versioned
plugin dirs, `shared/` (reached as `{plugin_root}/../../shared`, home of the F11
verifier every iterate runs), and the cross-plugin mirror `cache/plugins/<name>/`
(behind `{plugin_root}/../../plugins/shipwright-X`, joined last).

For the `plugins` tree, sync and check both read
`~/.claude/plugins/installed_plugins.json` to pick the version dir, so a leftover
stale dir cannot make them disagree. When that file is unreadable the check takes
the highest cached version and records which rule it used as `version_basis`. For
`plugins` and `shared` the repo side is `git ls-files` (the cache is copied from a
clean clone holding exactly the tracked files) and the cache side is a filesystem
walk without build artefacts. `scripts/cache_tree_compare.py` holds the
primitives, `scripts/cache_sync_report.py` the rendering.

The mirror tree has its own comparison (`scripts/cache_mirror_compare.py`): its
source is each plugin's newest cached version dir, never `installed_plugins.json`,
and its `basis` is always `"cache"`. The session-start healer
(`ensure_shared_cache`) uses the same source and detects **absent** files (a
file-set comparison, no hashing); the check detects **stale** ones
(line-ending-normalized content hashes).

A zero is never read as agreement on any tree: not an empty `ls-files` listing,
not a listing with no readable file, not an empty or absent mirror source. The
verdict names the trees it covers (`verified`), those it does not (`ungated`,
empty today) and how each was established (`basis`).

**Secrets.** Secrets live exclusively in `<project_root>/.env.local`, scaffolded
by `/shipwright-adopt` (ADR-021) and read by
`shared/scripts/lib/env.py::load_shipwright_env` — the framework external-review
keys (`OPENROUTER_API_KEY`, `OPENAI_API_KEY`) plus the active
profile's `required_env_vars`. The file is git-ignored before write; a
`.gitignore` enforcement failure aborts the scaffold.

### GitHub

GitHub is both a **gate** (CI must be green to merge) and a **findings source**
(alerts and failed runs flow back into the local backlog). Both directions are
wired into the pipeline.

**CI gates (`.github/workflows/`).** The Required Checks that gate merge to
`main`:

- `ci.yml` — the hard lint gate (`uvx ruff@0.15.15 check .`, no `|| true`) + the
  Python test suites + the **diff-coverage gate** (`.github/actions/diff-coverage-gate`;
  <80% of changed lines vs `origin/main` fails closed) + the **keystone AC gate**
  (`shared/scripts/tools/check_keystone_ac_gate.py`, `pull_request` only): an
  acceptance criterion this PR changed must still be bound to a test, and that
  test must have run green *in this run*. It reads the manifest the preceding
  drift step regenerated in place, never the committed bytes. Two sibling
  `pull_request`-only feeder gates run immediately after, same manifest,
  ASYMMETRIC by design: the **AC coverage ratchet**
  (`shared/scripts/tools/check_ac_coverage_ratchet.py`) blocks a *newly*
  unbound AC not already in the committed `shipwright_ac_coverage_baseline.json`
  (a real legacy backlog exists — 259/268 minted ACs, so this one is
  anti-ratcheted, not hard); the **orphan AC binding gate**
  (`shared/scripts/tools/check_orphan_ac_binding.py`) blocks a binding whose AC
  id the current spec no longer mints, or (a second arm) a binding dropped on
  an AC whose criterion text is unchanged — hard from day one, no baseline
  (no legacy backlog for this predicate).
- `security.yml` — the scanner chain (Semgrep/Trivy/gitleaks) → `findings.json`
  + SARIF; the critical-gate fails **closed** on a degraded or critical scan.
- `pr-review.yml` + `pr-review-run.yml` — the Tier-3 external-LLM PR review. The
  first stage holds no credentials; the second decides the tier (external
  contributor, sensitive path such as `plugins/*/{hooks,skills,agents}/` or
  `.github/workflows/`, or a `needs-review` label) and posts the required
  `PR Review` status.
- `codeql.yml` (code scanning), `bloat-check.yml` (anti-ratchet file-size
  regression), `grade-empirical.yml` (Control-Grade projector suite).
  `windows-tests.yml` runs the shared test roots on Windows (not required).

**Findings → Triage Inbox.** A single throttled `SessionStart` hook
(`import_github_findings.py`, registered once in shipwright-iterate) pulls three
GitHub sources via the `gh` CLI and emits them as `source="github"` triage
action-units (dedup-keyed, auto-resolve scoped so a failed fetch never
mass-resolves):

- code-scanning / Dependabot / secret-scanning alerts + the latest failed
  default-branch CI run per workflow (`github_api.py`, `github_triage/`). A CI
  unit is emitted only for a workflow the repo still has: the runs feed reports
  what a workflow *did*, never what it *is*, so the lifecycle state is read per
  failing workflow from `actions/workflows/{id}` (`github_workflow_api.py`) and
  a `deleted` one is dropped. An unestablished state keeps the finding —
  over-filtering here would hide real CI breakage.
- `gh-security:{owner}/{repo}` — when GHAS Code Scanning is unavailable (typical
  on private repos), it falls back to the `security.yml` `security-scan-results`
  artifact (freshness-gated), parsing `findings.json`/SARIF directly.
- `gh-pr-ci:{pr}` — failed hard-gates on an **open** PR, so an armed auto-merge
  can't sit waiting on a red PR unnoticed (`github_pr_api.py`).

**Findings sink.** All producers append to `<project_root>/.shipwright/triage.jsonl`
(git-tracked, per-tree, append-only) via
`triage.py::append_triage_item_idempotent`. A gitignored per-tree **outbox** +
sweep-to-PR-branch mechanism ensures appends made off the main tree still reach
origin. Consumers regenerate `triage_inbox.md` and the Command Center WebUI
Triage tab; `refresh_ci_security.py` folds the latest `security.yml` findings into
a tracked `.shipwright/compliance/ci-security.json` that lights the compliance
dashboard's CI-Security section and the Control-Grade Security dimension.

**Delivery.** With all Required Checks green (and GHAS review threads resolved), iterate
F11 brings the branch current through `integrate_main` and hands the PR to
`deliver_pr.py`, the capability ladder: it confirms the PR is this run's, arms
`gh pr merge --auto --squash`, and — where the host structurally *cannot* arm, i.e. the
base branch is unprotected — waits for green, refreshes, verifies the head that will
merge and merges it pinned to that commit. "Delivered" means merged + green either way (no
shoot-and-forget). `watch_pr_delivery.py` remains the read-only diagnostic.

## Components and flows

### Iterate and its finalization gates

An iterate runs intent, spec, build, review and the F-phases in its own worktree.
F11 (`verify_iterate_finalization.py`) is the closing gate on what the run
claims: new claim checks plug into `verifiers/_finalization_claims.py` with
reason codes from the closed list in `lib/reason_codes.py`. It checks among
others that a changed test names its requirement (`verifiers/tag_binding_gate.py`),
that a requirement-free change declares a matching `change_type` or spec impact
(`lib/fr_gates.py`), that the end-to-end surface ran (`verifiers/surface_check.py`),
that the review record is complete (medium and larger: at least one code review
completed), that
merging the default branch reverted nothing (`verifiers/silent_revert.py`), and
that the recorded complexity is not below the one the diff demands
(`lib/diff_risk_recheck.py`).

### Reviews

- **Internal cascade:** `spec-reviewer` (hard gate), `code-reviewer`, then
  `doubt-reviewer` when the change is non-trivial. Plans get an internal plan and
  architecture reviewer first. Model tiers come from `resolve_model_tier.py`.
- **External passes:** `external_review.py` reviews plan and code, and asks in a
  separate `--mode architecture` call, over a short brief, whether the change
  should be built at all. Legs are GLM, an OpenAI identity (Codex CLI or API), an
  Opus leg via the `claude` CLI when Codex drives (`--driver`), or an operator
  gateway. Routing config: `shared/config/external_review.json`. A leg that did
  not run is recorded `unavailable` with its captured error, never as a pass.
- **Fallback:** `review_via_codex.py` runs internal reviews where no subagent can
  be spawned.
- **Triggers:** medium and larger, a risk flag, or a diff over the threshold in
  `lib/review_diff_threshold.py`. Records are written by `record_review_pass.py`.
- **PR review (Tier 3):** two workflows; the required `PR Review` status is posted
  only by the second one from default-branch code. `pr_review.py --base` is a
  local preflight, not a waiver. A waiver needs an approval of the exact head, the
  delivered review record and a one-time label.

### Campaigns

A campaign is a set of sub-iterate units with `Depends On` edges. State lives in
`loop_state.json` (`lib/loop_claim.py` claims ready units in waves, fenced by an
attempt id); each unit builds in its own worktree (`setup_unit_worktree.py`)
with a lease. The `sub-iterate-runner` spawns only its reviewers (and
the conversion panel voice; `runner_spawn_guard.py`) and never merges. The orchestrator re-verifies the
review attestation, asks `campaign_merge.py` whether the PR may merge, merges one
PR at a time with a pinned head, and drains on a strict stop. A gate hold
(`lib/gate_hold.py`) stops new claims. `status.json` of a campaign is projected
from the event log.

### Hooks and guards

Hooks are registered per plugin in `hooks.json`; `docs/hooks-and-pipeline.md` is
the registry. The ones that shape a run: the worktree gate
(`iterate_worktree_gate.py`) denies edits in the main tree until the iterate
worktree exists; Stop guards hold an autonomous iterate or campaign while work is
open (bounded, fail-open); compliance hooks block a commit on missing requirement
coverage and soft-block a deploy on critical security findings, each with a logged
one-time override; the pre-commit hook enforces the bloat anti-ratchet; a salvage hook saves a reviewer's reply
before compaction can lose it; `track_context_cost.py` prices each session.

### Requirements, tests and intent

Requirements are tables of one shape with stable `FR-xx.yy` ids; acceptance
criteria carry their own ids (`lib/ac_identity.py`), and tests bind to them by
tag. The compliance collector builds `test-traceability.json` from those tags
plus executed results. CI proves it: the keystone gate (a changed criterion has a
green test in this run), the coverage ratchet and the orphan-binding gate;
`ci_provenance.py` and `ci_execution_evidence.py` accept only CI-produced
evidence, from which `promote_required_layers.py` raises required test layers.
Removing a requirement or changing behaviour without covering tests fails F11.
Design feedback rounds and build sections declare their requirement impact.
Above the requirements sits `.shipwright/planning/intent.md` (purpose, non-goals,
capabilities, key scenarios; `lib/intent_parser.py`): a person confirms it through
questions built by `lib/intent_question.py`, and a hook records each answer.

### Compliance evidence

The documents under `.shipwright/compliance/` are generated. They are refreshed
by iterate finalization, by a release (staged into the release commit) and by
`/shipwright-compliance --refresh-pr`. The detective audit runs through
`audit_compliance_lifecycle.py` with explicit authority scopes; a release audits
before its commit, and no audit outcome blocks a release. CI security results
enter through `refresh_ci_security.py`.

### Event log and project files

Two event layouts, chosen by `events_layout` in the sync config: one tracked
`shipwright_events.jsonl`, or one drop file per run under `.shipwright/events/`
(this repo). `lib/events_read.py` is the one reader and `lib/events_write.py` the
one writer; `fold_events.py` folds aged drops and integrity checks refuse edits to
closed files or an unknown layout. Project files resolve through
`lib/shipwright_paths.py`; a broken layout raises `LayoutError`.
`migrate_root_files.py` moves an older project into `.shipwright/config/`.

### Triage and reminders

`.shipwright/triage.jsonl` is append-only with append, status and amend events;
parked items carry a revisit date. Items written off the main tree go to a
gitignored outbox that is swept into a PR branch, and the reader also reports
what sibling worktrees hold. Producers emit one action unit per problem, not one
per finding (schema `shared/schemas/triage_item.schema.json`). Personal reminders
are a separate local store (`reminder_cli.py`).

### Release and delivery

`release.py` (changelog plugin) runs `prepare` (gates, key-scenario suite),
`aggregate`, `sync`, `commit-and-tag`, `record-event`, `merge-ready`, `push-tag`
and `close-phase`; it writes project manifests' versions into the release commit,
routes the doc inbox, and publishes condensed GitHub release notes. For an
iterate, F11 brings the branch current through `integrate_main.py`
(`ensure_current.py`, because GitHub cannot run the regenerate-at-merge resolver)
and `deliver_pr.py` arms or performs the merge; delivered means merged and green.
`main_health.py` names the first bad commit when the default branch turns red.

### Agent docs and decisions

Agents read `.shipwright/agent_docs/`: this document, `conventions.md` and the
decision index. Each iterate writes its decision as a drop under
`decision-drops/`; a release turns drops into `ADR-NNN` entries in
`decision_log.md`. The index lists decisions in force; replaced ones go to
`decision_log_index_superseded.md`. Notes about structure, conventions and
lessons wait in `decision-drops/bullets/`; a release applies only answered notes
(`lib/doc_inbox.py`, answered by a person or a reviewer panel); an answered rule
lands under `## Rules`.

**Changing this document.** A change with architecture impact files a note in the
doc inbox (`write_doc_bullet.py`; compliance Group F and F11 check it) and, where
it makes a sentence here wrong, corrects that sentence in the same diff. It never
adds a dated line.

### Phase plugins

`run` drives the pipeline; a phase gate (`orchestrator_pkg/phase_gate.py`) is
enforced by default. `project` and `adopt` write specs, intent, `CLAUDE.md` and
`AGENTS.md`; `project` and `design` can take a Brief package from the WebUI
wizard. For a Brief package, `test` compares screenshots with the design. `deploy` chains
test gate, deploy, smoke test and automatic rollback. `grade` is read-only: it
projects any git repo into the same scorer the compliance dashboard uses, and its
JSON (like adopt's snapshot) is a versioned contract with the WebUI. Stack
profiles render their architecture rules into `conventions.md`.

### Codex runtime

`build_codex_plugin.py` builds an installable Codex bundle from the Claude
plugins; `codex_hooks_sync.py` installs its hooks into Codex's own config, and a
Codex-only activation gate denies tool calls of an iterate until its worktree is
set up. `lib/plugin_root.py` resolves the plugin root for both hosts.

### Plugin conversion tooling

Converting a skill from prose to code is tool-driven: `conversion_tools.py`
(inventory, coverage, prose pins), `conversion_wave.py` (stop rules and fix
waves), `conversion_panel.py` (test removal by three voices),
`check_plugin_conversion.py` and the CI gate `check_prompt_mechanics.py`. Run
harnesses in `shared/testkit/` replay a plugin against recorded traces.
Registered as converted (`shared/config/converted_skills.json`): changelog
(CLI `release.py`) and grade (CLI `grade.py`).

### Test execution and CI

F0 (`run_test_suite.py`) runs the test roots the diff can reach, one process per
root, under a host-wide resource pool, measures diff coverage and runs
`verify_local.py`; `scripts/f0.py` starts it in WSL. CI runs every root in
parallel groups behind one required check. `check_ci_gate_coverage.py` refuses an
unreferenced test directory or a silently loose gate. A hook matrix runs every
registered hook against project states.

## Rules

Standing rules for changes to this structure.

- Discover planning folders only through shared/scripts/lib/planning_discovery.py; never walk .shipwright/planning/ in a new place.
- A caller of the project-layout resolver answers LayoutError explicitly (gates and writers fail closed with its fix text, hooks and readers take their default and say why); shared/tests/test_layout_error_inventory.py lists every caller.
- Pipeline step state lives in run_config.phase_tasks[]; the retired current_step/completed_steps fields are never written again.
- An inline scanner suppression (# nosemgrep) is only added through the inline-suppression ratchet and its baseline, never silently.
- A producer that changes a triage status passes expected_status, so it cannot overwrite a decision a person recorded in between.
- Write shared state files through lib/atomic_write (durable_atomic_write); it also handles the Windows sharing violation a plain os.replace hits.
- Requirement tables have one shape (shared/scripts/lib/fr_table_shape.py); every producer and parser imports it instead of writing its own columns or markers.
- Write shipwright_run_config.json only through run_config_store (atomic, path-locked).
- A change to merge/churn/event-log resolvers, hooks or their fan-out, pipeline validators or the campaign drain carries the cross_component risk flag and needs an integration test.
- The .shipwright/ ignore rules come from shared/templates/shipwright-gitignore.template; change the template, not a project's block.
- Escape every event-derived markdown table cell with shared/scripts/markdown_table.escape_cell.
- Rendered documents take their timestamp from events_log.latest_event_dt(), not the wall clock, so a re-render is byte-stable.
- Append to a JSONL log only through the record-boundary contract in lib/jsonl_records (probe the newline before appending).
- Read requirement tables only through shared/scripts/lib/fr_table_reader.py.
- An F11 gate that asks what the branch changed reads git_helpers._iterate_changed_paths (merge-base to HEAD), never one commit.
- Resolve a project file through shared/scripts/lib/shipwright_paths (path, path_for_write, rel_at, known_rels); never join its file name by hand.
- Write .shipwright/reminders.jsonl only through shared/scripts/tools/reminder_cli.py; no other code, and not the WebUI, appends to it.
- A campaign Stop guard (shared/scripts/lib/campaign_stop_guard.py, state in campaign_stop_state.py) holds an autonomous orchestrator from durable state (session lock, loop_state.json, run pointer, Stop payload); it writes a counters file and a bounded decision log under .shipwright/runtime/campaign-stop-guard/.
- adopt Step E writes .shipwright/planning/intent.md (assumption only, never over an existing file), a Capability column and Scenario paths in spec.md, and .shipwright/adopt/intent-questions.json from the optional enrichment intent block (intent_artifacts.py).
- RTM one-page view: _rtm_capability_view (rows by capability, one status), _rtm_status (event and triage lookups), _rtm_timeline (history folded per requirement, newest 10); test_links manifest carries optional capability and scenarios keys (contract fixture 4.1).
- Release audit before the commit (A1b): refresh_compliance_docs.py --stage --release runs audit_compliance_lifecycle.py --scope candidate (A-I on the working tree, Group E against the staged index, never mirrors), writes release-audit.json with open_ids, renders the documents again and stages both; the post-commit audit reads the record from the release commit and only compares. [-> iterate-2026-12-06-a1b-audit-before-commit].
- Test-removal units Wt-T-nn of a plugin conversion: extend builds them from the hashed panel record; conversion_wave.py check judges each on origin/main (lib/conversion_wave_removal.py); final reports test counts, removals and frozen-file approvals; unit id shapes live in lib/conversion_ids.py.
- the conversion panel asks GPT through a locked-down Codex CLI (shared/scripts/lib/conversion_panel_codex*.py: local no-tool check before any reservation, event-stream backstop) and GLM through OpenRouter; panel-voice has an empty tool list.
- finalize_iterate reads the retained F0 manifest (tools/f0_run_scope.py) into work_completed.tests.scope; compliance reports treat scope=diff as not a full suite.
- Reviewer stop hooks share transcript selection and reply parsing; the orchestrator still records reviews. The doc-note Codex voice shares the checked review home without inheriting the review-leg environment.
- Iterate delivery validates the application-bound visual receipt produced by the Test capture worker and independent review; the monorepo GitHub pilot reads the exact PR head without checking it out.
- Freeze revisions serialize on a per-run lock, publish to the acceptance record first, and then refresh the readable plan.
- Native reviewer replies are staged separately from accepted proof; the recorder publishes the accepted reply under its lock and keeps each replaced rejection in the row's flat history, while campaign recovery binds each reviewed range before dispatch.
- Review salvage resolves a run's worktree through iterate_active/by_run/<run_id>.json when the session pointer was replaced; the hook also takes the final turn's SubagentHandback message.
- release.py prepare starts one read-only subprocess, shared/scripts/tools/intent_drift_sweep.py (the audit's I11 code, advisory notice, never a gate); the grade's text reports carry an Intent line passed beside the report model, no model field. -> decision_log.md [ADR via Run-ID: iterate-2026-12-05-u6c-release-grade].
- The SBOM collector merges its dependency rows once (ecosystem, canonical name, version) and sbom_generator writes sbom.md (summary plus folded table) with sbom.cdx.json (CycloneDX 1.5, gitignored, a derived snapshot) beside it; change-history.md is a pointer and the dashboard fold Change activity carries the per-capability counts.
- Decisions can replace earlier ones (--supersedes; lib/adr_supersede.py), and decision_log_index.md lists only those in force, the rest in decision_log_index_superseded.md.
- doc notes are routed at release (lib/doc_inbox, tools/route_bullets.py): only answered notes change architecture.md / conventions.md; records live in decision-drops/routing/.

## See also

_Existing user-facing documentation discovered by /shipwright-adopt._

- [`README.md`](../../README.md)
- [`docs/guide.md`](../../docs/guide.md)
