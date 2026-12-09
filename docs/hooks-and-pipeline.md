# Hooks & Pipeline Reference

> Single source of truth for understanding what fires when and the impact of pipeline changes.
> **Rule:** When modifying hooks, pipeline phases, validators, or between-phase actions, update this document.
>
> **See also:** `shared/constitution.md` — declarative ALWAYS / ASK FIRST / NEVER boundary rules.
> Hooks enforce a programmatic subset; the constitution covers the complete set.

## Pipeline Flow

```mermaid
flowchart TD
    START([/shipwright-run]) --> PROJECT[Project]
    PROJECT --> DESIGN[Design]
    DESIGN --> PLAN_LOOP{More splits?}

    PLAN_LOOP -->|Yes| PLAN[Plan]
    PLAN --> BUILD[Build — all sections]
    BUILD --> SPLIT_CHECK{All splits done?}
    SPLIT_CHECK -->|No| PLAN_LOOP
    SPLIT_CHECK -->|Yes| TEST[Test]

    TEST --> CHANGELOG[Changelog]
    CHANGELOG --> DEPLOY[Deploy]
    DEPLOY --> DONE([Complete])

    %% Out-of-band skills, never inserted by the state machine:
    %%   - /shipwright-security  → manual after test, or .github/workflows/security.yml
    %%   - /shipwright-compliance → on-demand detective audit (run_audit.py)

    %% Side-effects (dashed): compliance is not a pipeline phase. Its documents are
    %% updated as a non-blocking side effect after every completed phase.
    PROJECT -.->|incremental| COMP_INC[Compliance Doc Update]
    DESIGN -.->|incremental| COMP_INC
    PLAN -.->|incremental| COMP_INC
    BUILD -.->|incremental| COMP_INC
    TEST -.->|incremental| COMP_INC
    CHANGELOG -.->|incremental| COMP_INC
    DEPLOY -.->|incremental| COMP_INC
```

### Who produces the tracked compliance documents (and what counts as a snapshot commit)

- `.shipwright/compliance/{rtm,test-evidence,change-history,sbom,dashboard}.md` are produced only by
  `iterate-finalize` (`finalize_iterate.py` at F5b) and by the per-phase
  `update_compliance.py --phase <name>` calls in the orchestrator's phase-completion path. No Stop
  hook regenerates them.
- `/shipwright-adopt` Step H: one brownfield-onboarding commit with trailer
  `Run-ID: adopt-<YYYY-MM-DD>-<repo>`, message built by
  `plugins/shipwright-adopt/scripts/lib/adopt_commit_template.py` (regex-enforced,
  date-deterministic via a test seam).
- `/shipwright-security` Step 7.5 (pipeline mode only):
  `plugins/shipwright-security/scripts/tools/finalize_security_compliance.py` runs
  `update_compliance.py --phase security`, then stages and commits
  `chore(compliance): refresh after security scan` with trailer `Run-ID: security-<scan_id>`. No
  compliance diff, no commit. Skipped in standalone mode (Step 8 hands off to iterate), in CI and in
  non-interactive sessions.
- `update_compliance.py` PHASE_REPORTS: `adopt` is the full 5-document set (initial baseline),
  `security` is the 4-document set without the RTM.
- **Group E audit (`audit_staleness.py`)** compares the on-disk documents with the version in the
  last snapshot commit. `find_snapshot_commit` accepts a commit that modified
  `.shipwright/compliance/` and has either a `Run-ID:` trailer or a `chore(release)` subject (two
  `--grep` patterns under `--fixed-strings`). A manual `chore(compliance)` regeneration is not
  recognised, so a hand edit is still caught. The project/design/plan/build/test/deploy phase
  commits carry no `Run-ID:` trailer, so a greenfield pipeline reports `snapshot_unavailable=true`
  until its first iterate.
- **B7** (`group_b._check_b7`) links event and commit through the commit's `Run-ID:` footer and the
  event's `adr_id` (`work_completed` events ship `commit:""`), with the `commit`-field SHA match as
  fallback. `apply_retention_rules` Rule D (`exclude_release_commits`) excludes a `chore(release)`
  commit as the changelog phase's tracked output; other chore/ci/docs commits stay surfaced as
  drift.

### Merge reconciliation of churn artifacts (`integrate_main.py`)

When `origin/main` advances while an iterate branch is open, a merge collides
**only** on generated/"churn" artifacts (never real source). Reconciliation is
automatic via `shared/scripts/tools/integrate_main.py` (the command an iterate
runs instead of a bare `git merge origin/main`), which delegates conflict
resolution to `shared/scripts/tools/resolve_churn_conflicts.py`. Each churn
artifact has exactly one documented resolution strategy:

| Churn artifact | Strategy on merge |
|---|---|
| `shipwright_events.jsonl` | **union** (`.gitattributes`, scaffolded into managed repos) + unconditional validate/dedup |
| `.shipwright/triage.jsonl` | **union** (`.gitattributes`, scaffolded into managed repos) + unconditional `_reconcile_triage` (exact-line dedup, no id-collision warning because an append and its status share an id, + header/JSON validate) |
| `.shipwright/compliance/dashboard.md` | **regenerate** (from merged tree) |
| `.shipwright/compliance/sbom.md` | **regenerate** |
| `.shipwright/compliance/test-evidence.md` | **regenerate** |
| `.shipwright/compliance/traceability-matrix.md` | **regenerate** |
| `.shipwright/compliance/change-history.md` | **regenerate** |
| `.shipwright/compliance/ci-security.json` | **regenerate** (structured CI-security summary; best-effort refresh from the latest `security.yml` run, else the mainline `--theirs` placeholder stands) |
| `.shipwright/compliance/test-traceability.json` | **regenerate** (requirement→test traceability snapshot from the `test_links` collector, re-derived by `_update_compliance --phase iterate`, else the `--theirs` placeholder stands) |
| `.shipwright/agent_docs/build_dashboard.md` | **regenerate** |
| `.shipwright/agent_docs/session_handoff.md` | **regenerate** (`finalize_iterate._generate_handoff` re-stamps the canon marker for the resolving run; not reached on the iterate path, which carries the note's bytes across the merge) |
| `.shipwright/agent_docs/triage_inbox.md` | **regenerate** |
| `.shipwright/planning/adr/INDEX.md` | **regenerate** (from the merged ADR folder, `lib.adr_index.rebuild_adr_index`) |
| `.shipwright/agent_docs/decision_log_index.md` | **regenerate** (from the merged `decision_log.md`, `lib.decision_log_index.rebuild_decision_log_index`) |
| `.shipwright/agent_docs/decision_log_index_superseded.md` | **regenerate** (second render of the same refresh as the row above) |
| `.shipwright/compliance/performance/iterate-throughput.md` | **theirs** (cleared like the regenerated snapshots; `regenerate_tracked_snapshots` has no branch for it, so it stays stale until the next F5b run, see `iterate_throughput_report.py`) |
| `shipwright_test_results.json` | **ours** (PR-owned snapshot) |
| `.shipwright/config/shipwright_test_results.json` | **ours** (the same snapshot in its second location) |

Notes on single rows:

- **`test-traceability.json`:** when a spec declares a `## FR-Fold-Map`, a tag on a folded FR id is
  filed against the surviving FR (the link carries `resolved_from`) and the manifest also carries
  `fold_map` and `fold_defects`; without a fold map those keys are omitted. A requirement node may
  carry `capability` (CAP id from the FR table's `Capability` column) and `scenarios` (SCN ids whose
  `## Scenario paths` row names the FR), both omitted when empty. `schema_version` stays the integer
  `4` (the WebUI checks the major); the published fixture is `4.1`. The RTM reads this file for its
  layer remark and groups rows by capability (`_rtm_capability_view`, `_rtm_timeline`).
- **ADR index and decision-log indexes:** not `DERIVED_SNAPSHOTS` members and not `merge=union`; an
  iterate branch carries them (F3 refreshes the ADR index in the same commit as its ADR). The
  decision-log index is written by `write_decision_log.py` and by `aggregate_decisions.py`. After a
  merge `integrate_regenerate.regenerate_after_merge` refreshes all of them, after
  `restore_derived_to_head`; the manual `resolve_churn_conflicts.py --mode regenerate` does not.
  Refresh by hand with `uv run {shared_root}/scripts/tools/rebuild_adr_index.py --project-root .` or
  `rebuild_decision_log_index.py`.
- **No churn entry** for `decision-drops/*.json` (uniquely named files merge cleanly, like
  `CHANGELOG-unreleased.d/`) or for `decision-drops/INDEX.md` (gitignored; concurrent writes in one
  checkout are guarded by a file lock).

#### Derived snapshots stay off iterate branches

- An iterate branch carries **none** of the 15 `DERIVED_SNAPSHOTS` paths (registry:
  `shared/scripts/lib/derived_snapshots.py`), so on that path they cannot conflict. The strategies
  above still apply to a legacy branch, a non-worktree flow and the post-merge refresh producer.
- **Gate:** `verifiers/derived_snapshot_gate.check_no_derived_snapshots_committed`. Its subject is
  the whole branch, not the tip commit: every gate asking what a branch changed reads
  `git_helpers._iterate_changed_paths` (merge-base…HEAD), and an empty answer is reported
  **skipped**, never clean.
- **`integrate_main`** calls `regenerate_tracked_snapshots(only=set())` (campaign `status.json`
  only), then `stash_run_written()` and `restore_derived_to_head()` **before** the merge, because
  F5a/F5b write these files mid-run and `git merge` refuses a dirty path that mainline also touched.
- **Restore set:** `RESTORABLE_SNAPSHOTS` is 10 of the 15. The excluded five paths (four files) are
  never reset mid-run (counts pinned by `test_derived_snapshots_run_written.py`):
  - `shipwright_test_results.json` (both locations): the run writes it (F5 ledger) and nothing can recompute it.
  - `.shipwright/compliance/intent-report.json` and `sbom.cdx.json`: this run's own regeneration
    (F5b, F11), gitignored, never a churn artifact, outside the seven-file refresh set
    (`compliance_refresh.EXCLUDED`); committing them on the default branch is the operator's
    decision. In a repo whose `.gitignore` lacks the line they are carried best-effort.
  - `.shipwright/agent_docs/session_handoff.md`: its canon marker is run identity, which no producer
    on the integrate path can rebuild; read by `check_session_handoff_fresh` (F11) and Canon C3.
    Never re-stamp it after a merge.
- A **deleted** copy of any of these is still restored. The exclusion decides who may reset them,
  not who may commit them: all stay in `DERIVED_SNAPSHOTS`.
- When any offender is run-written, `_restore_flags` narrows the gate's printed remedy to `--staged`
  for the whole offender set. On a branch that never integrates, finish with
  `git restore --source=<base> --staged --worktree -- <the re-derivable paths>`.
- **Carry, not leave dirty:** `stash_run_written()` reads the bytes and runs `git checkout HEAD --`;
  `unstash_run_written()` writes them back in a `finally` around the whole merge, so it runs after
  any `git merge --abort` (which refuses unstaged changes). Both live in
  `shared/scripts/lib/run_written_ledger.py`, never raise and return the paths they could not
  handle. A dirty path left in place makes the merge abort and `ensure_current` return exit 6.
- **Best-effort versus terminal:** for the members of `BEST_EFFORT_CARRY` (handoff note, intent
  report, CycloneDX inventory) a failed read resets the file to `HEAD` and a failed write-back is
  only a step. For the test results a failed write-back is the terminal `ledger_writeback_failed`.
- **Write matrix:** no phase writes these snapshots onto the default branch. The seven compliance
  documents are written by the **release** and by an **on-demand documents-only PR**; the others
  stay frozen by classification (next section).

### Refreshing the compliance evidence (release, `--refresh-pr`, adopt)

The seven compliance files are recomputed where a human is already looking, never by an automation
that holds write access to the default branch. This table is path-keyed and must stay under its own
`###` heading, because `test_churn_merge_doc_sync` scrapes the churn section by heading.

| Path | Class | Refreshed by |
|---|---|---|
| the five `.shipwright/compliance/*.md` | `derives_from_tree` | release Step 5.5 · `/shipwright-compliance --refresh-pr` · adopt Step H (`--stamp-adopted`, the onboarding baseline) |
| `.shipwright/compliance/test-traceability.json` | `derives_from_tree` | same (side effect of the same `_update_compliance` call) |
| `.shipwright/compliance/ci-security.json` | `derives_from_ci_history` | same, but it carries the latest completed `security.yml` run: excluded from the fixpoint claim, reported with `stale` and `scan_date`, never blocks a release |
| `.shipwright/agent_docs/build_dashboard.md` | `release_produced` | the release (below) |
| `.shipwright/agent_docs/session_handoff.md` | `session_scoped` | nobody: gitignored local view, never committed |
| `.shipwright/agent_docs/triage_inbox.md` | `derives_from_tree` | nobody: gitignored local view of `.shipwright/triage.jsonl`, never committed |
| `.shipwright/compliance/performance/iterate-throughput.md` | `derives_from_tree` | nobody here: its own producer `iterate_throughput_report.py` at F5b |
| `.shipwright/compliance/intent-report.json` | `derives_from_tree` | nobody: written beside `dashboard.md`, gitignored, outside the seven-file set (`compliance_refresh.EXCLUDED`) |
| `.shipwright/compliance/sbom.cdx.json` | `derives_from_tree` | nobody: written beside `sbom.md`, same rule as the intent report |
| `shipwright_test_results.json` | `run_written` | nobody: a run writes it and nothing can recompute it |

- **Build dashboard:** `refresh_compliance_docs.py --stage --release` calls
  `tools/release_dashboard.py`, which writes it with `Release: vX.Y.Z (changelog)` in the header (no
  run id), stages it and adds it to the evidence pathspec, so it is part of the release commit. In
  an iterate-driven project this is the only commit of the file; pipeline phases still commit it.
  "Recent Changes" keeps the 20 newest rows. A producer failure warns, keeps the committed file and
  never stops a release.
- **Handoff class versus restore set:** `session_scoped` answers "can the release recompute this?"
  (no); `RESTORABLE_SNAPSHOTS` answers "may the mid-run restore reset it?" (no, it is run-written).
  Do not harmonise the two.
- **Registry and classification:** `shared/scripts/lib/compliance_refresh.py` (`unclassified()`
  fails a test on any `DERIVED_SNAPSHOTS` member without a class). Producer:
  `shared/scripts/tools/compliance_refresh_produce.py` (fixpoint loop, failed-pass detection,
  content floor). Delivery: `shared/scripts/tools/refresh_compliance_docs.py` (`--stage` · `--pr` ·
  `--restore` · `--verify-commit` [`--release-audit` modifier] · `--stamp-adopted`; onboarding path
  in `compliance_adopt_stamp.py`).
- **Onboarding:** `--stage` and `--pr` resolve `HEAD` themselves; `--stamp-adopted` never does.
  Adopt Step H passes the `adopted` event's `commit_at_adoption` as `--base`; absent, malformed, the
  literal `"HEAD"` or unresolvable all yield `no_base`, which writes nothing and lets onboarding
  finish. It does not recompute (Step F just did); it stamps in memory and validates the set before
  writing, so a missing banner aborts without mutating the tree. Step H then runs `--verify-commit`,
  skipped only on `no_base`.
- **After the release:** the release never calls `update-step`; a hand-invoked
  `release.py close-phase` ends by restoring every derived snapshot to `HEAD`, so the committed
  stamped copies win and the tree is not left dirty.
- **Stamp:** each markdown document's `Source-State:` banner carries `base=<commit>` and, for a
  release delivery, `release=<tag>`. The deliverer applies it (`stamp_fixed_point`), not the
  renderer; both tokens are absent by default.

#### Local views `session_handoff.md` and `triage_inbox.md` (`lib/local_views.py`)

- Both are in the canonical gitignore block and are not committed. A project that still tracks them
  gets the removal **staged** at its next iterate setup (after the ignore self-heal; never in CI,
  never over other staged work, never committed on its own), only when a committed `.gitignore` rule
  covers the path. The removal ships with the iterate's commit and PR.
- The files stay on disk. A copy of the main checkout's file goes to
  `.shipwright/runtime/untracked-views/` first, because pulling the merged removal deletes the file
  there, or refuses while it has local edits (`git checkout -- <path>`, pull again).
- `git restore --staged <path>` keeps one tracked for this iterate only; a committed `!/<path>` line
  after the Shipwright `.gitignore` block keeps it for good.
- Where git neither tracks nor sees a view, the Stop hooks rebuild it at its usual path when a turn
  ends, only when the file is absent or is the session end's own unedited output (marker line with
  checksum); a note written by anyone else stays until its writer rewrites it.
- After a modify/delete merge conflict the file holds the version of the side that still tracked it.
  `restore_derived_to_head`, the merge carry and the churn resolver leave the staged removal in
  place, and F11's derived-snapshot gate accepts the removal of these two paths only
  (`local_views.committed_rule_covers`).

### Triage outbox routing and the sweep

**`.shipwright/triage.outbox.jsonl` is not a churn artifact:** it is gitignored and per-tree, never
merged and never in `CHURN_ALLOWLIST`.

- **Routing:** the compliance audit, drift, phase-quality and `triage_add` write to the outbox only
  when HEAD is on the default branch **with an `origin` remote**, so idle main accrues no
  tracked-log drift. Status flips route the same way (`should_route_to_outbox`), else they follow
  their append's file.
- **Reading:** `triage.read_all_items` returns the union of tracked log and outbox. On a main tree
  it also folds in status/amend events for known ids from every sibling worktree's tracked log
  (`lib.triage_cross_tree`, filesystem-only discovery, `(path, mtime)`-cached); such a decision is
  marked pending with `originBranch`/`originBranches` in `list --json`. This fold writes nothing and
  never seeds an unknown id.
- The sweep folds the outbox into the iterate PR branch and garbage-collects it. `triage_gc` and
  `_reconcile_triage` work on the tracked log only.
- **Do not rewrite the tracked log without committing it:** removed lines make
  `plan_main_tracked_drift` refuse `main_tracked_diverged`, and every later sweep returns `skipped`.
  `triage_gc --apply` reports whether it left the log uncommitted (`--commit` folds the compaction
  into a `chore(triage)` commit behind the `lib.main_tree_guards` preconditions, refusing when the
  log already had drift). `reconcile_main_triage` rolls its rewrite back when the commit fails, only
  if HEAD has not moved and the file is still byte-for-byte what it wrote.

**What the sweep does:**

- **Adopts** append-only drift in main's tracked log into the outbox
  (`shared/scripts/lib/sweep_drift.py`) and restores the tracked log to HEAD with `git checkout --`,
  so the sweep writes main's tracked `triage.jsonl`.
- **Plans before it mutates:** the adoption is decided against the log it would produce.
- Never quarantines a `status` whose append id is known from main's tracked log (`sweep_quarantine.decide`).
- **Refuses** (`skipped`, nothing mutated) on `main_tracked_diverged` (not an append-only prefix of
  HEAD), `main_tracked_index_diverged` (staged delta), `main_tracked_unparseable`,
  `main_tracked_glued_line` (a producer event glued to other content on one line; both name
  `triage_repair.py`) and `main_tracked_changed_during_adopt`. `main_tracked_no_head_blob` and
  `main_tracked_headerless_head_blob` do not block delivery.
- **Reports** `SweepResult.quarantined` / `.held` / `.adopted` through `sweep_warnings()`
  (`setup_iterate_worktree` stderr and `warnings[]`); `held` is reported on every status.

| Disposition | When | Effect on the outbox |
|---|---|---|
| `clean` | the materialized log validates | delivered; GC drops lines once origin-delivered |
| `hold` | a `status` whose append is in main's tracked log, not deliverable yet | retained and retried; the rest ships |
| `quarantine` | no append anywhere, or no usable id | moved to `triage.outbox.quarantine.jsonl`; the rest ships |
| `block` | bad/missing header, duplicate append, unrecoverable fragment, empty log, or any defect in the worktree-tracked log the sweep cannot rewrite | nothing mutated; each message names a remedy (`triage_repair.py` where it applies) |

`decide` parses with `lib.jsonl_records.split_records` (the reader's parser, also used by
`validate_events_text`), so a recoverable concatenation is not corruption. A bare-scalar line is a
fragment; only `str` ids take part in identity.

**One-shot helpers must not call `should_route_to_outbox()` blindly.** It returns `False` on any
non-default branch, so a helper that adds cards from a chore or WIP checkout would strand them
there. Pass `to_outbox=True` explicitly. The `triage_add` CLI is exempt (it ships in the calling
branch's PR); direct `append_triage_item()` callers are not.

### Churn resolver rules, campaign `status.json` and `.gitattributes`

The churn table above is the single source for `resolve_churn_conflicts.CHURN_ALLOWLIST`
(`shared/tests/test_churn_merge_doc_sync.py` fails on drift in either direction).

- **`.shipwright/agent_docs/architecture.md` is deliberately NOT a churn artifact:** a conflict on
  it (or on any source file) trips the resolver's hard pre-flight gate and reaches a human; the
  resolver touches nothing then.
- **Regenerated MDs land in a *separate, non-merge* follow-up commit** with a `Run-ID:` trailer,
  because `audit_staleness.find_snapshot_commit` uses `git log --diff-filter=AM`, which skips merge
  commits.
- **`.shipwright/planning/iterate/campaigns/*/status.json`** is a churn artifact matched by glob
  (`churn_merge.is_campaign_status`, single-segment `fnmatchcase`), outside the table. F5b Step 6
  (`campaign_status_io.finalize_campaign_status` → `write_campaign_status`) projects it from the
  `campaign.md` skeleton and `shipwright_events.jsonl` (top-level `campaign`/`sub_iterate_id`,
  never-downgrade), and F6 ships it for a tracked campaign. `campaigns/` is gitignored, so a fresh
  campaign exists only in the main tree and F5b writes the board there (`main_tree: true`, not
  staged). On merge it is regenerated only for the conflicted campaigns
  (`regenerate_tracked_snapshots(campaign_status_rels=…)`): a legacy `campaign.md` does not
  round-trip. The skeleton parser strips wrapping markdown emphasis (`**C1**` → `C1`).
- A branch older than the `.gitattributes` commit must merge it before `union` applies. The resolver
  validates the merged log regardless.
- **Managed repos** get the attributes fragment (`shared/templates/gitattributes-union.template`,
  source `shared/scripts/lib/gitattributes_union.py`): `merge=union` for the append logs and
  `-text -diff` for `iterates/*.test-results.json` (no EOL normalisation of that evidence).
  Scaffolded at adopt Step E.13c (idempotent merge into the root `.gitattributes`) and self-healed
  on the next iterate (`setup_iterate_worktree` → `self_heal_gitattributes`, one guarded `chore`
  commit).
- `merge=union` applies to **local** merges only. GitHub's server-side merge and mergeability check
  ignore it, so two open PRs appending at the same place can show CONFLICTING. `integrate_main.py`
  merges locally; `resolve_churn_conflicts.py` then dedups and validates.

### F11 delivery: refresh, local re-check, auto-merge

**GitHub auto-merge is safe only for a single iterate whose branch is current.** GitHub cannot union
the JSONL logs or run the producers against the merged tree, so concurrently open branches conflict
or merge stale.

- **A single iterate (F11), also one of several independently concurrent ones,** runs
  `shared/scripts/tools/ensure_current.py` (refresh-if-behind over `integrate_main`) before arming
  auto-merge. Directly after the refresh and before the push it re-runs the guarded
  `scripts/verify_local.py` mirror on the regenerated tree. A failing re-check is an accepted
  **late STOP** after F6 committed: it blocks the push. The delivery ladder repeats the re-check
  after any later refresh, before that push.
- Before merging, `ensure_current` commits a dirty tracked `.shipwright/triage.jsonl` on its own as
  `chore(triage): absorb background triage writes` (`_absorb_dirty_triage_log`; the commit is scoped
  to that one path), because the compliance-backlog Stop hook can dirty it again after F6.
- Because the refresh runs first, the verifier's `--commit HEAD` can be a merge commit:
  branch-scoped checks must use `git_helpers._iterate_changed_paths`, not `_commit_changed_paths`.
- Being behind is not a merge requirement of the `main-protection` ruleset; `ensure_current` integrates anyway.
- **Local PR-review preflight, before push.** F11 runs `pr_review.py --base <default>` on the
  merge-base diff of the unpushed branch (module `pr_review_local`, private temporary index), with
  CI's prompts, model and generated-file filter. It is a preflight, never a waiver: it posts
  nothing, writes nothing that `review_record_tier.decide()` reads, and cannot satisfy the required
  gate. Exit 1 (BLOCK) and exit 3 (`EXIT_USAGE`: bad invocation, unresolvable `--base`, unreadable
  `--diff-file`) stop F11; exit 2 (no `OPENROUTER_API_KEY`, model or transport failure) is advisory
  and surfaced in F12; any other exit code (e.g. 127) also stops.
- **Silent-revert check** (`verifiers/silent_revert.check_no_silent_revert`, F11): for each merge of
  the default branch that this branch performed (`<default>..HEAD`), what the merged-in side gained
  over the common ancestor must still be in the branch's tree. A branch that has not integrated is
  behind, not reverting. A deliberate removal is declared in
  `iterate_latest.declared_removals[{path, reason}]`; an entry without a reason does not count.
  - Filters (`silent_revert_filters.py`, `silent_revert_reading.py`) only remove findings, each a
    proof, no thresholds: (1) both trees already agree on the file; (2) the default branch itself
    deleted or replaced the line and this branch followed; (3) the line was rewritten in place, in
    the same minimal (`-U0`, whitespace-insensitive) hunk, by a line present in neither the merge
    base nor the branch's own pre-merge side. Token containment proves the words survive, not the
    meaning (accepted, pinned by a test).
  - It compares against `origin/<default>` when the local ref is behind and names that ref. An
    unreadable side suppresses nothing: findings are reported as from an incomplete comparison, and
    with none the check is a visible SKIP, never a pass.
- **Autonomous campaign:** `SHIPWRIGHT_ITERATE_AUTOMERGE=0`, so a sub-iterate's F11 does not arm. A
  wave of ready sub-iterates builds concurrently, each with its own open PR; the merge lane is
  serial (reviewed and merged in fixed order), and the next wave's ready set is computed from the
  advanced `origin/<default>` (`campaign-mode.md`). Two siblings of one wave that touch the same
  derived file can still hit the regenerate problem (known gap).
- The mechanism uses git and `integrate_main`, no GitHub-only API, and softens no gate.

**Delivery is the merged PR, not the armed PR.** F11's last step runs
`shared/scripts/tools/deliver_pr.py`, which polls
`gh pr view --json state,mergeStateStatus,statusCheckRollup,url,baseRefName,headRefOid,headRefName`
until the PR is merged (delivered), a required check fails (STOP: diagnose, fix, re-push, re-watch),
the PR is closed, or the poll times out while pending (not done). A `needs:`-skipped Tier-1/2
`PR Review` counts as a pass.

`deliver_pr.py` runs in the consumer project under a bare `uv run`, so its import chain must not
need PyYAML: `lib.automerge_readiness` imports `yaml` inside `workflow_report` only, and
`shared/tests/test_iterate_scripts_need_no_yaml.py` imports every F-phase script with `yaml`
blocked.

**A repeating `PR Review` block is not fixed by another push.** When the failing check is
`PR Review` (no other check is read, and the gate stays stateless per commit), `deliver_pr.py` runs
`gh pr view --json comments,commits,headRefOid,reviews` and, via `lib.pr_review_convergence`, asks
whether the two most recent authentic BLOCK comments repeat a finding. All of this must hold: same
file (exact); claim vocabulary overlapping past a threshold on normalised text; authored by the
reviewer login and unedited; a sibling `CHANGES_REQUESTED` review posted within seconds; bound to
two distinct commits (the sibling review's `commit.oid`, preferred over `committedDate`), the later
one being the PR's current head. A match turns `checks_failed` into `non_converging`, **exit 8**,
terminal like exit 3 (closed unmerged) and exit 6 (no merger can exist): F11 hands both verdicts to
the operator. It never makes a review more lenient.

**Who merges depends on what the host can do** (`deliver_pr.py`):

- It confirms the PR is this run's, then arms auto-merge. If arming is refused it reads
  `allow_auto_merge` on the repository and `protected` on the base branch (not `/rules/branches/…`,
  which reports rulesets only).
- `protected: false` means arming can never succeed, so it delivers itself: wait for green →
  `ensure_current` → verify the head that will merge →
  `gh pr merge --squash --match-head-commit <verified-sha>` → confirm `MERGED` → delete the remote
  ref separately (never `--delete-branch`, which checks out the default branch inside the worktree).
- Protected base with `allow_auto_merge` off is **exit 6** (remedy: the repository setting). An
  unreadable fact, a draft or a conflict stays transient and keeps watching.
- Self-merge is on by default; `SHIPWRIGHT_ITERATE_SELF_MERGE=0` disables it (unparseable values
  fail closed); a campaign's `SHIPWRIGHT_ITERATE_AUTOMERGE=0` suppresses arming and self-merge. A
  test-removal unit branch (`iterate/campaign-*-Wt-T-nn[-aN]`) is never armed or self-merged (exit 7
  when the variable is not `0`): only campaign step 3g merges it, after re-checking the removal on
  the tree the merge would produce.
- Invariants: what merges is what was verified (a mid-wait refresh is re-verified and the merge
  pinned), and a freshly pushed head with an empty check rollup is not "green".
- Pure decisions in `shared/scripts/lib/pr_delivery.py`, host calls in `pr_delivery_host.py`.
  `watch_pr_delivery.py` is the read-only diagnostic (`--once`) and cannot merge.

**A pending verdict names its blockers.** On `pending` the watcher attaches a `blockers` block
(`shared/scripts/lib/pr_blockers.py`) built from `mergeStateStatus`, the PR's review threads (one
`gh api graphql` call) and the base branch's required contexts
(`GET /repos/{o}/{r}/rules/branches/{b}`, no admin needed), probed once on the way out.

- `_pr_blocker_causes._MERGE_STATES` is a closed table: `DIRTY` (conflicts), `BEHIND`, `DRAFT`,
  `BLOCKED`, `UNSTABLE` (a non-required check is red); `CLEAN`/`HAS_HOOKS` are fine; **any other
  value is `unknown`**.
- `blocking` is claimed only where the host cannot merge (`BLOCKED`/`DIRTY`/`DRAFT`); `BEHIND`,
  `UNSTABLE` and unresolved threads depend on repository settings.
- An unreadable source (rules endpoint, truncated thread page, classic branch protection) lands in
  `blockers.unknown` with the reason, never in "nothing found".
- Exit codes (`lib/pr_delivery.py`): 0 merged / 2 checks_failed / 3 closed / 4 pending-timeout / 5
  host error / 6 no merger / 7 refused / 8 non-converging; the probe runs only for pending.

**F2 companion rule:** the agent-doc 600-char budget gate (`test_agent_doc_entry_rules`) is in the
iterate plugin's suite, so run it locally after writing the F2 / F3a note, before pushing.

### Risk flags with F11 gates: `cross_component`, `touches_ci_supplychain`, recorded complexity

**`cross_component`** (`classify_complexity.CROSS_COMPONENT_FILE_PATTERNS`: merge/churn/event-log
resolver, Claude Code hooks and hook fan-out, pipeline phase validators, campaign drain) requires a
`category:"integration"` behavior in the Test Completeness Ledger, i.e. a real-scenario test proving
the pieces compose (reference: `shared/tests/test_parallel_merge_cascade_integration.py`).

- F11 `check_integration_coverage` recomputes the flag from the diff (merge-base..HEAD) and stops
  without the behavior, at **every** complexity (`min_complexity: medium` is only the classification
  floor). It must never import across plugins, so it keeps a drift-pinned local copy of the
  patterns.
- `layer_coverage` infra failures (missing `--commit`, unresolvable base, git fault, collector or
  regeneration failure) fail closed at every complexity; only a non-git context skips, in both
  gates.

**`touches_ci_supplychain`** (`risk_detectors.CI_SUPPLYCHAIN_FILE_PATTERNS`: `.github/workflows/**`,
`.github/dependabot.yml`) requires a recorded **acknowledgement** naming the posture decision the
change is consistent with, not more review.

- Written by `shared/scripts/tools/record_ci_supplychain_ack.py` to
  `.shipwright/planning/iterate/<run_id>/ci_supplychain_ack.json` (staged by F6's directory add). An
  ack in `iterate_latest.ci_supplychain_ack` is still honoured under the same validation.
- F11 `check_ci_supplychain_ack` recomputes the flag from the diff at every complexity, fails closed
  on an unobtainable diff and binds the ack to the run id plus a fingerprint of the diff's CI paths
  only.
- It never means "pin everything": GitHub-owned actions stay on mutable tags by framework decision,
  third-party actions stay SHA-pinned.
- **Authorship:** the recorder refuses while `SHIPWRIGHT_LOOP_UNIT_ID` is set (a campaign runner
  must escalate, never write its own ack). The variable reaches Bash subprocesses through
  `capture_session_id.py`'s `CLAUDE_ENV_FILE` write and is never unset, so an operator resolving the
  escalation runs `unset SHIPWRIGHT_LOOP_UNIT_ID` if in doubt (`references/campaign-mode.md`). This
  is a heuristic, not a cryptographic guarantee.
- The ack carries `provenance` (`"worktree"` or `"commit"`); a per-run ack without it is rejected.
  `--commit <ref>` acknowledges an already-committed change over `merge-base..ref`; after a squash
  or rebase, re-record.

**Recorded complexity (campaign sub-iterates).** The runner's Step 3.4 (`diff_risk_recheck.py`)
persists `effective_complexity` to `.shipwright/planning/iterate/<run_id>/risk_recheck.json`; F11
`check_risk_recheck_recorded` fails when the F5c-recorded `complexity` is lower. That recorded value
feeds `classify_complexity`'s history prior (`prior_source: history`). No artifact means SKIP
(standalone iterates never run Step 3.4). It checks transcription only: a runner could edit the
artifact before F6. **The declared unit tier is a floor:** `campaign_init.py` writes `Complexity:`
into the unit spec; Stage 1 (`classify_complexity.py --spec`) and Step 3.4
(`diff_risk_recheck.py --spec`) take `max(derived, declared)`, record `declared_complexity`, and F11
holds `effective_complexity` to it. A runner that omits `--spec` is not detected.

### Requirement-writing gates: hygiene on touched rows, scope, drift, stale TBD, layer binding

**FR hygiene on touched rows.** Group I's I1 (name), I2 (description) and I7 (criterion shape) are
advisory (`shared/fr-authoring.md` §7), but F11 `check_fr_hygiene_on_touched_rows`
(`shared/scripts/tools/verifiers/fr_hygiene.py`) stops finalization, at every complexity, for what
this run itself wrote:

- It recomputes from merge-base..HEAD (`git_helpers._branch_base_commit`) which FR ids had
  Name/Description cells or the acceptance-criteria digest changed, so appending a criterion to an
  unchanged row (FOLD) counts.
- It judges the delta only: I1/I2 on the changed cell, I7 on criteria new at HEAD. It compares
  per-FR digests (`fr_table_reader.read_fr_rows`,
  `_layer_coverage_ac.criteria_digests`/`spec_text_at`), not text hunks.
- Fails closed on any git gap; a non-git context stands it down; a commit already in the trunk is an explicit skip.
- Detector vocabulary: `shared/scripts/lib/fr_hygiene_detectors.py` (Group I delegates via
  `load_shared_lib`; it lives in `shared/` because the F11 verifier must never import the compliance
  plugin's `scripts/audit`). Criterion-shape rule: `fr-authoring.md` §3b, checker
  `shared/scripts/lib/fr_criterion_shape.py` (separate from the criteria reader `fr_criteria.py`,
  which other gates depend on).

**One requirement, one function (scope rule, I10).** `fr-authoring.md` §3c asks "can this FR still
be split" instead of setting a size number.

- `shared/scripts/lib/fr_clusters.py` groups an FR's criteria by bound tests, the source files those
  tests import and shared wording (evidence from `lib/fr_cluster_evidence.py`, which reads
  `FR-xx.yy/ACnn` references in test files; files imported by many FRs' tests are ignored as hubs).
- Verdict per FR: `yes` (at least half the criteria named by tests and two or more unrelated groups
  of at least three; one or two on their own are "loose"), `no`, or `partial evidence` /
  `no evidence`. The count only sorts the worklist.
- Audit check `I10` (`group_i_clusters.py`) lists the `yes` FRs, counts those without evidence,
  reports status skip for an unreadable catalog, and is advisory. `tools/fr_cluster_report.py`
  prints the same worklist.
- **I11 drift** (`group_i_drift.py`; `lib/ac_drift.py` D1/D3, `lib/ac_drift_fit.py` D2; thresholds
  in `shared/config/ac_drift.json`) routes an FR whose criteria carry a term burst its name and
  description never use and sit in a tight group that does not match them (leave-one-out centroid;
  at least 6 flagged and 25 %). One entry per FR, carrying I10 evidence too. D2 (nearest other FR /
  CAP / non-goal) is a sweep-only count plus evidence; CAP and non-goal parts are "not applicable"
  without `intent.md` and the Capability column. Advisory, no AI call.
- `/shipwright-project` Step 6 (`references/step-6-fr-scope.md`) blocks finishing an FR until its
  criteria groups pass the capability test (AI) and `tools/fr_scope_check.py` exits 0 (readable
  spec, criteria on every Must requirement, no file path or code symbol in a criterion;
  Given/when/then shape, HTTP verbs and "and" in the name are only prompts). No phase validator runs
  it. Iterate Step 2's FOLD/MINT gate points to the same rule.

**Stale TBD (I8, `group_i_tbd_age.py`)** reads from `git blame` how long adopt's
`_TBD — refine via /shipwright-iterate._` placeholder has survived; no state is stamped next to it
(a second non-bullet line under an FR heading would disqualify its criteria). Advisory: MEDIUM in
dashboard/triage once older than 90 days, never a gate.

**Layer binding completeness.** F11 `check_binding_completeness`
(`shared/scripts/tools/verifiers/layer_coverage_binding.py`, evaluator
`_layer_coverage_binding.py`): for every behaviour-changed FR (the same `evaluate_cross_layer`
trigger as the cross-layer gate), an executed-passing test at a higher layer than every layer in the
FR's `Layers` cell makes the binding incomplete. Severity as in the cross-layer gate:
explicit/unknown provenance HARD; legacy source ADVISORY; collision display id ADVISORY. Medium+
only, fail-closed on git/infra faults.

### Architecture brief and the architecture review passes (iterate and plan)

- The brief lives at `.shipwright/planning/iterate/<run_id>/architecture_brief.md` (plan:
  `{planning_dir}/architecture_brief.md`), template `shared/templates/architecture_brief.md`. It
  lists the options **without** the rejection rationale, so no reviewer is handed the answer.
- The internal pass writes it first (iterate Step 0b / plan Step 5-int-arch, before Branch A/B/C);
  the external second call (iterate Step 3.5/2a, plan Step 5a;
  `external_review.py --mode architecture`) re-reads or refreshes it. Both read brief and spec,
  never the plan or mini-plan; the CLI rejects `--plan-file` in `--mode architecture` and reads
  `--brief-file`.
- Neither pass fills the `plan` review-record row (one payload per row, completed rows immutable).
  The internal pass records `architecture_internal` (iterate only). Verdicts and findings go into
  the iterate spec's `## Architecture Review` / `## Internal Architecture Review` sections (plan:
  `plan.md`).

### Curated agent docs use `merge=union` in managed repos

- `.shipwright/agent_docs/architecture.md` and `conventions.md` are curated prose: not in
  `CHURN_ALLOWLIST`, never regenerated.
- `gitattributes_union.CURATED_DOC_UNION_PATHS` puts them on `merge=union`
  (`ALL_UNION_PATHS = UNION_PATHS + CURATED_DOC_UNION_PATHS`; `UNION_PATHS` stays the two JSONL
  logs), so parallel bullet prepends both survive a **local** merge (GitHub ignores it server-side)
  and `integrate_main` does not block. Union is line-based and silent: two edits of the same
  existing line are both kept.
- **This repository overrides it** with later `merge=text` lines in `.gitattributes` (the union
  lines stay, or the self-heal would append them again): its docs are edited prose and new notes go
  to the doc inbox.

### Main-tree triage drift reconcile (`reconcile_main_triage`)

Background producers (compliance audit, `triage_add`) append to the tracked
`.shipwright/triage.jsonl` in the main tree and leave it uncommitted, which blocks `git pull` /
`git merge --ff-only`.

- `shared/scripts/lib/reconcile_triage.py::reconcile_main_triage(project_root)` resolves the main
  repo root, validates and exact-line-dedups the drift and folds it into one `chore(triage)` commit
  (B7-exempt, Rule E) on the default branch, scoped to that one path, serialized on
  `triage._FileLock`.
- It is a structured no-op when: not a repo, operation in progress, detached HEAD, anything staged,
  missing log, CI without `--allow-ci`, or no drift.
- Callers: `integrate_main.py` before its `origin/main` merge (step
  `reconciled-main-triage:<status>`); `setup_iterate_worktree.py` before the main-tree snapshot.
- Manual entrypoint before `git pull`: `shared/scripts/tools/reconcile_main_triage.py`. Tests:
  `shared/tests/test_reconcile_triage*.py`.

### Event-log layout: one file per run

Events (`work_completed`, `phase_completed`, ...) are stored in one of two layouts, chosen per repo:

- `legacy`: one file, `shipwright_events.jsonl`; two branches that both append conflict on merge.
- `drops`: one file per run, `.shipwright/events/drops/<key>--<wt8>--<nonce8>.jsonl` (`<key>` the
  run, `<wt8>` the worktree, `<nonce8>` uniqueness). Old files are folded into
  `.shipwright/events/archive/`.

The layout is the `events_layout` key in `shipwright_sync_config.json`, read at run time; absent
means `legacy`. `/shipwright-project` and `/shipwright-adopt` write `legacy` for a new project and
never overwrite an existing key. The Shipwright monorepo runs on `drops`. `SHIPWRIGHT_EVENTS_LAYOUT`
is a **test-only** override, honoured only with `SHIPWRIGHT_EVENTS_LAYOUT_TEST=1` (never set it in a
plugin or consumer CI template). `shared/scripts/tools/events_replay_gate.py` (a step of `ci.yml`'s
Python job) replays every event-related test file under that override against
`events_replay_known_failing.json`, which may only shrink.

**Switching a repo to `drops`**, as one small change:

1. Update the plugin on **every machine** working on the repo and restart open sessions. A plugin
   that predates the layout silently appends to the legacy file (exit 0) and does not see drops.
2. WebUI **0.31.0 or newer**.
3. Let open iterates merge first. A branch forked before the switch and merged after it may bring
   legacy appends back; a branch rebased across it must re-record its events as drops.
4. Set `"events_layout": "drops"` in `shipwright_sync_config.json` and merge.
5. Optionally wire `checks/check_events_integrity.py` and `checks/check_events_layout_ci.py` into CI
   (the operator's CI trust-boundary decision; both need `fetch-depth: 0`, exit 2 must fail the
   job). Without them only F11's integrity run guards, and nothing reports an old plugin. The layout
   check does not inspect merge commits.
6. Decide who folds: per-write cost grows about 0.34 ms per open drop file, so fold before 300.

**Rolling back.** Do not `git revert` the switch (the layout check would then refuse every write,
`unsupported_events_layout`). `tools/fold_events.py emergency` moves every readable drop to the
archive and sets `legacy`; `full` appends archive and drops to the legacy log (`run` stamp kept) and
sets `legacy`. Both refuse an unusable sync config before moving anything.

**Writers.** `lib/events_write.py` is the only place that appends an event (`record_event`,
`finalize_iterate`, `convert_configs_to_events`; the adopt baseline seeder carries a documented
copy). Under `legacy` the bytes are unchanged. Under `drops`:

- each event carries `run` (its drop key) and a 16-hex-character id. A repeat (same id and content
  apart from `run` and a bumped `ts`) is written once; the same id with a different body keeps both;
- the key comes from `events_layout.drop_key`: explicit run id (`--run-id`, `--adr-id` on
  `work_completed`, or `SHIPWRIGHT_RUN_ID`), else the campaign unit worktree name, else
  `_branch-<slug>`, `_detached-<wt8>`, `_main` (main tree only); at most 80 characters. The adopt
  seeder uses `SHIPWRIGHT_RUN_ID` or `_adopt`;
- a drop is created atomically (hidden temp name, then rename); a file already in HEAD or the index
  (`ls-tree` / `ls-files`) is never edited, the next write starts a new file;
- one name rule, `DROP_NAME` in `lib/events_read.py`, used by writer, reader, staging, fold and integrity check;
- a new file's first `ts` is bumped one microsecond past the newest event of the same run key (the
  archive is not consulted);
- a file without a final newline is never appended to. If its last line is cut off, it blocks that
  run's "absent" verdicts and F6 staging until a person removes the line while the file is untracked
  (after a merge: `fold_events.py quarantine` or `fold --include-corrupt`);
- `attach_commit_to_event` writes an `event_amended {commit}` drop, once per event and commit;
- the duplicate check for `phase_completed` and by-commit events reads the whole log under the
  own-key lock and concludes "absent" only when this run's own drops are readable.

| Step | Tool | Behaviour under `drops` (no-op under `legacy`) |
|------|------|------|
| F5b | `finalize_iterate.py` | `work_completed` written to the run's drop (key = run id); the prior lookup fails closed on a damaged own drop |
| F6 | `stage_event_drops.py` | stages exactly this run's untracked drops by name (key + this worktree's `wt8`), never the folder |
| F11 | `ensure_current.py` | ABSORB: commits this worktree's untracked drops (validated, folder-scoped) before any merge, except the file with this run's own `work_completed` (F6 ships that) |
| F11 | `verify_iterate_finalization.py` | `events.jsonl has commit` runs after the absorb; a drop only in the working copy fails it |
| F7b | `commit_event_followup.py` | seals the main tree's untracked `_main--*` drops; a torn drop stays behind (`left_behind`); only if every drop is torn is nothing sealed (`invalid_drop`) |
| merge | `integrate_merge` / `resolve_churn_conflicts` | validate the legacy log and the drops a merge brought in; `dedup_event_lines` / `event_context_index` ignore the stamped `run` in byte comparison |
| any | `validate_event_log.py` | checks the legacy log, the archive and every drop file (a non-ok drop is an error) |

**Readers.** All read through `lib/events_read.py` (`read_events_assembled`, `read_events_at`,
`events_text`, `event_lines_at`), which also reads the archive and reports a per-file status.

- A missing or unreadable drop blocks an absence verdict for its run (`require_readable_for_absence`).
- Drops are listed before the archive, with one re-read if a file vanished mid-read.
- Path classifiers (change-type bookkeeping, diff threshold, section file list, project-root
  markers, gitignore self-heal, worktree leak guard, churn merge, PR-review generated paths) know
  the three folders `.shipwright/events/drops`, `.archive`, `.quarantine`; `ensure_current`
  validates them and never auto-resolves a conflict inside them.
- `lib/events_references.py` (test `shared/tests/test_events_reference_guard.py`) fails on any
  unregistered file naming the event log.

**Folding, quarantine and integrity.** `tools/fold_events.py` (`lib/events_fold.py`,
`events_fold_full.py`) is the only legal way to modify or delete a drop that exists at the
merge-base. Four modes, each printing one JSON object:

- `fold` moves drops unchanged on the base ref whose every event is older than 14 days (event `ts`)
  into one archive file `fold-<hash of the set>.jsonl`; same set, same file. Run it on its own
  branch and PR, never inside another iterate.
- `emergency` and `full` are the rollbacks above.
- `quarantine` moves a drop with zero recoverable records that was already non-ok at the base ref,
  byte for byte, to `.shipwright/events/quarantine/`.

Rules for every mode: an id with different content than a folded event stops it (exit 1;
`--allow-conflicts` keeps both); a fold leaves the tracked `drops/.keep`; `fold` and `quarantine`
default `--base-ref` to `origin/main` and fail if it does not resolve; `--stage` stages exactly the
touched paths; folds are single-actor release work. A file that cannot be deleted is reported
(`folded_incomplete` / `folded_into_legacy_incomplete` / `quarantined_incomplete`, `not_deleted`,
exit 1); the events are already safe and the rollbacks leave `events_layout` untouched until re-run.
Do not fold inside a live iterate.

**Release fold.** `/shipwright-changelog` Step 5.3 runs `tools/fold_events_for_release.py` before
anything else of the release is staged (the Step 5.5 evidence documents are built from the folded
tree).

- Folds against the repo's trunk (`origin/HEAD`, else `origin/main`, else `origin/master`;
  `--base-ref` overrides), planning base `git merge-base <trunk> HEAD`, and commits exactly the
  touched paths as `chore(events): fold N event files ...` (`git commit --pathspec-from-file`, hooks
  never bypassed, git 2.26+). Files with local changes are skipped.
- Never blocks the release (exit 0). JSON `status`: `folded`, `nothing_to_fold`, `not_applicable`
  (legacy project), `skipped` (with `reason`), `incomplete`, `commit_failed`; plus `open_files`. A
  failure after the fold started restores the tree (`rolled_back: true`). If `rolled_back: false`:
  remove a left-over `.git/index.lock` once no git runs, then
  `git reset -- .shipwright/events/drops .shipwright/events/archive` and
  `git checkout HEAD -- .shipwright/events/drops`; keep the archive until the drops are back.
- The fold is a separate commit only if the release merges without squashing. Reverting a release:
  revert only the `chore(release)` commit, never the fold commit.
- Releases are the fold cadence; fold by hand only when the open count nears 300 before one.

**Integrity check** (`checks/check_events_integrity.py`, `lib/events_integrity.py`), against the merge-base:

- only adds, exactly one legal segment under the folder (key `[A-Za-z0-9._-]{1,80}`, no traversal, no symlinks);
- a modified or deleted merge-base file is a violation unless it is a fold (every deleted event, by
  per-event hash, is in an added archive file) or a quarantine (byte-identical twin);
- an added drop needs its own `run` stamp matching its key (a `work_completed` also its own
  `adr_id`); names or folder names differing only in letter case are blocked;
- an added archive file is named `fold-<12 hex>.jsonl` and holds only events of deleted merge-base
  drops (`archive_injection`; `--allow-full-fold` marks an operator rollback commit);
- `--run-id` (repeatable) names the keys the change owns; another key is `foreign_key`. F11 passes
  the run's key and the writer's fallback key. Not enforced while an unfinished `stacked` /
  `single-branch` campaign is on record, and a drop written from this worktree is never foreign. CI
  must pass the run ids.

It is a no-op while no folder exists. F11 runs it as `check_events_integrity` against the trunk fork
point; a git failure inside a work tree fails, it skips only outside git or with no trunk view.

**Old folder location.** The folders are under `.shipwright/events/` (`lib/events_log.py`:
`DROPS_DIR`, `ARCHIVE_DIR`, `QUARANTINE_DIR`). A root-level `shipwright_events.d/`, `.archive/` or
`.quarantine/` is refused (`lib/events_sentinel.py`: `old_event_folders`, `moved_folders_message`):
`require_writable_layout` raises `UnsupportedEventsLayout`, `evidence_refusal` answers
`refused_events_folder_moved`, the integrity check flags `bad_path`; the one change it accepts there
is the exact move (a deleted old file whose identical blob is added under the matching new folder).
No compatibility reader; `tools/migrate_events_folder.py --project-root .` moves them (`git mv`,
never overwrites, re-runnable, `--dry-run`).

**Layout check** (`lib/events_sentinel.py`, `SUPPORTED_LAYOUTS = (legacy, drops)`):

- an unknown `events_layout` value fails closed (`UnsupportedEventsLayout`) at
  `events_layout.resolve_events_write_path` and in the legacy `attach_commit_to_event` (the
  test-only override cannot hide an unknown committed value);
- a legacy write is refused while drops exist and the key is absent; an explicit `legacy` is
  honoured as a rollback, an explicit `null` is refused;
- `finalize_iterate` and `record_event` report `unsupported_events_layout` (exit 1);
  `refresh_compliance_docs.py` and `update_compliance.py` (via `tools/events_sentinel_gate.py`)
  report `refused_unsupported_events_layout`. The adopt seeder `event_seeder.py` is not gated.

**CI layout check** (`checks/check_events_layout_ci.py`, `lib/events_layout_ci.py`), judged at the merge-base:

- once the base declares `drops`, touching `shipwright_events.jsonl` fails
  (`legacy_write_after_flip`); `--allow-full-fold` covers the full-fold rollback, and a head
  declaring `legacy` with no movable drop left passes (emergency fold);
- only the PR's first-parent line can be excused as written before the switch, so a legacy append
  merged from a side branch INTO the PR fails (the other direction is not stopped); it guards
  against accidental old writers, not an attacker;
- a synthetic merge HEAD is judged at its second parent, any other merge commit as given; a removed
  key is `layout_key_removed`;
- a PR in flight at the switch is judged per commit by the layout at the commit's first parent; a
  rebased one is flagged.

`self_heal_gitignore` adds `!` re-include lines (`lib/events_gitignore.py`) only when
`git check-ignore --no-index` on a representative file path shows a drops folder (or the tracked
legacy log there) is ignored; a `legacy` repo is never touched.

### Pipeline Constants

**File:** `plugins/shipwright-run/scripts/lib/orchestrator_pkg/constants.py` (`lib/orchestrator.py`
is a re-export shim).

```python
PIPELINE_STEPS = ["project", "design", "plan", "build", "test", "changelog", "deploy"]

# Not phases: removed from a stored config on load.
_LEGACY_PIPELINE_ENTRIES: frozenset[str] = frozenset({"compliance", "security"})
```

- **Compliance is not a phase.** `update_compliance.py --phase <name>` runs after every completed
  phase; the on-demand audit is `/shipwright-compliance` (`run_audit.py`). A stored `"compliance"`
  pipeline entry is removed on the next `load_run_config()` (kept in `phase_tasks[]` or
  `completed_steps` as a marker, logged as a `pipeline_migration` event).
- **Security is not a phase.** `/shipwright-security` is standalone (manual after `test`, or
  `.github/workflows/security.yml`). `runConditions.securityEnabled` stays in schema v2, always
  `false`, and gates nothing.

**Dashboard display order:** `shared/scripts/tools/update_build_dashboard.py` uses

```python
PIPELINE_PHASES = ["project", "design", "plan", "build", "test", "changelog", "deploy"]
```

After build the dashboard shows the split summary table; after test, the layer results
(unit/integration/pgtap/smoke/e2e/design_fidelity).

**Screenshot check (Brief-package projects, `.shipwright/designs/brief-package-applied.json`):**

- The test phase runs the blocking `screenshot_check.py` (step 3.7b) and records `screenshot_check`;
  the test validator (`phase_validators_late._validate_test`) blocks unless `applies: true`,
  `status: "pass"`, `captured: true` and the standard tolerance 0.15. Projects without a package are
  unaffected.
- Each screen is captured at its own viewport (`screenshot_viewport.py`: the screen-map `viewport`,
  else the mockup's declaration such as a `phone-frame` root, else 1280x800; a `viewport` on a
  screen-routes entry is an `error`; results carry `viewport` + `viewport_source`).
- Autonomous runs (a Brief package governs the run, or autonomy is `autonomous`/`unattended`) fix
  plain CSS and seed-data differences themselves (max 3 rounds); a remaining `fail` is a question
  for the person (no by-rule override, no accepted-cause or neutralised-screenshot evidence).

---

## Pipeline Lifecycle (v2, single-session)

**`single_session` is the only pipeline mode.** `/shipwright-run` drives the pipeline: it writes the
spec, then runs all 7 phases (`project`, `design`, `plan`, `build`, `test`, `changelog`, `deploy`)
as phase-runner **subagents in its own one conversation**, so it advances on every surface (CLI,
WebUI, VS Code, desktop).

- A run is drivable only if its config records `mode: "single_session"`. A mode-less or
  `multi_session` config is refused by every execution entry point (`write-config`,
  `single-session-next` / `-apply` / `-resume` / `-recover`) before any claim, mutation or event;
  the read path does not refuse, so old runs stay inspectable. Migration:
  `docs/migrations/multi-session-to-single-session.md`.

#### Phase gates

- Each phase's `AskUserQuestion` gates follow `shared/config/gate_catalog.json` (documented in
  `gate_catalog.md` beside it): `auto-default` (proceed with the documented answer),
  `orchestrator-approve` (surface to a human), `hard-stop` (always a human: PROD deploy, destructive
  SQL, migration-apply failure, rollback; constitution-locked).
- The seven phase skills read the policy at startup via
  `shared/scripts/tools/resolve_gate_policy.py`; contract:
  `shared/prompts/single-session-gate-discipline.md`.
- With an explicit `--autonomy unattended` (never defaulted from `run_config`) the resolver also
  reports a gate's reviewed `unattended_answer` (`lib/gate_unattended.py`: only non-constitution,
  non-denylisted `orchestrator-approve` gates; `should_stop` unchanged, the master/CLI applies it).
- Any config that is not an explicit `single_session` run resolves every gate to `interactive`
  (`gate_policy.INERT_MODE` = `"standalone"`, a sentinel, not a mode).

#### The orchestrator loop

- `orchestrator.py single-session-next` / `single-session-apply`
  (`orchestrator_pkg/single_session_loop.py`, `single_session_cli.py`) alternate with the
  `shipwright-run:phase-runner` subagent (`agents/phase-runner.md`). Protocol:
  `skills/run/references/single-session-loop.md`.
- **next** resolves the frontier phase task, claims it (`claim_phase_task`) and records a dispatch
  in `.shipwright/run_loop_state.json`.
- **apply** validates the RESULT CONTRACT, verifies every claimed artifact exists on disk
  (`orchestrator_context.verify_artifacts_exist`, else `artifacts_missing`), runs the phase gate
  when enforcing or overriding (`orchestrator_pkg/phase_gate.py`, on by default, see "Driven-run
  gate and override"), freezes splits when design completes, routes through `complete_phase_task`
  (`ok:false` strict-stops via `mark_phase_failed`, no successor) and advances the pointer.
- The phase-runner writes its own outputs (no Stop hook). Every phase-task mutation goes through
  `phase_task_lifecycle`; loop state holds no authoritative phase status; splits are serial.
- On resume, `single-session-reload` (`orchestrator_context.reload_orchestrator_context`) rebuilds
  context from run_config and compact `phase_tasks[].result` summaries, never a transcript.

#### A phase waiting for an outside event (changelog waiting for a merge)

- A changelog result may carry `ok: false` with `waiting: {reason: "waiting_for_merge", pr_url}`
  (validated by `single_session/result_contract.py`). Apply completes nothing
  (`orchestrator_pkg/single_session_wait.py`): the task stays `in_progress`, no successor, run
  status unchanged, and a `waiting` hold is written to the loop state, keyed to run id, phase task
  id and task version.
- A stale result is refused `stale_version`; any other result for the held dispatch
  `held_for_outside_event` (exit 2); an unreadable loop state `loop_state_unreadable`. Nothing is
  written.
- While held, `single-session-next` answers `action: "waiting"` (link, `next_step`) after any
  `ask_human` and claims nothing; the master ends its turn. `single-session-resume` shows the hold;
  `--confirm` releases it and the same task is re-dispatched (new version). A recover drops the
  hold. Loop event `phase_waiting`.
- The master's Stop hook prints a **PIPELINE WAITING** banner with the link (plain https URL only)
  and, for a PR closed unmerged, a `mark-phase-failed` line that ends task and run `failed`.
  run_config shows only `in_progress`; the phase duration includes the wait.

**The release side:**

- A driven release from a feature branch waits for its PR merge (`release_verify.waits_for_merge`):
  `push-tag` answers `waiting_for_merge` while the PR is open;
  `close-phase --release-status waiting` (first of two passes) writes dashboard and handover note
  but no `phase_history`, checks the wait (PR open, tag not on origin, release not on base) and
  returns the `waiting` block. Both mark the run state (`release_run.json` in the git directory)
  `waiting_for_merge`.
- After Resume, `release.py prepare` answers `resume` from that mark before the setup script
  (`release_resume.py`). Stops: incomplete release `waiting_release_incomplete`; dispatch of another
  run `waiting_release_other_run` (`prepare` stores the dispatch context's `runId` as owner; a new
  prepare reusing the state drops the mark); unreadable PR state `merge_state_unknown` (retryable,
  never a wait).
- It then continues at `push-tag`: wait again (one PR, one version), `pr_closed_unmerged` (state
  marked abandoned; the next driven `prepare` stops `abandoned_release_needs_cleanup`, naming local
  tag, release commit and state file, until a person removes them), or push the tag after the merge.
  The second close-phase pass writes all three canon records, requires the tag on origin and the
  release on the base, and clears the mark.

#### Release: autonomy switch, stale trunk, audit report

- `prepare` stores `autonomy` from the call, never from the project: a hand release is `autonomous`
  only with `release.py prepare --autonomous` (else `guided`: it asks, and `merge-ready` refuses
  `merge_left_to_a_person`); a driven release takes the pipeline run config's `autonomy`.
  `autonomy_source` records `default`, `flag` or `pipeline` and `merge-ready` prints it.
- On the trunk, `prepare` checks `origin` exists (`trunk-remote`; none is a notice), fetches
  `origin/<trunk>` (`trunk-fetch`, remote URL redacted) and counts `HEAD...origin/<trunk>`
  (`trunk-ahead-behind`). Behind or diverged: `trunk_behind_origin`; fetch failing against an
  existing origin that cannot be reached: `trunk_fetch_failed`; count failure:
  `trunk_compare_failed` (exit 1, nothing written). An origin that answers but lacks the branch
  (`trunk-on-origin`, `ls-remote --exit-code` exit 2) is a notice. The reference is the remote's
  fetch address. This runs before the unreleased-changes check.
- `sync` restores `.shipwright/compliance/audit-report.md` to the bytes it found after the evidence
  run (only `/shipwright-compliance` writes that file).

#### Release: no hand release over a running automatic one (`release_concurrent.py`)

- A standalone `release.py prepare` reads the stored run state first. A pipeline or autonomous
  release still running (`waiting_for_merge` or `pr_closed_unmerged` at any age; else not ended,
  i.e. neither `closed` by a passed non-waiting `close-phase` nor `cancelled`, and younger than 48
  hours) stops it `automatic_release_in_progress` (exit 1), naming version, branch, PR, run, start;
  nothing written.
- `--take-over-release` is the only override: it starts a new release (own run id, date unless the
  section is written), keeps the dead one's `consumed_drops`, `tree_before` and pathspecs for the
  same version, and records `took_over` (version, run id, reason, mode, start, branch, PR). A new
  dispatch of the displaced run can still start a release.
- A driven dispatch is never asked; a guided hand state never blocks a hand re-run. `--autonomous`
  passes only for the caller's own re-run of a standalone state (same branch, same version if named;
  a detached or unreadable branch never matches).
- Best effort: no lock, this checkout only.

#### Release suite gate (`release_suite_gate.py`)

- Applies only to a project with `shared/config/scenario_selection.json` (Shipwright itself);
  elsewhere nothing runs and `release_suite` is `null`.
- `release.py prepare` runs `shared/scripts/tools/run_release_suite.py` (`release-suite`) after the
  version is checked and before anything is written: every bound scenario of `intent.md` in full
  (one pytest process per test root via `uv run --offline`, id order, no secret-shaped variables,
  `gh` aimed at `gh.invalid`, mark filters off). Skipped, deselected, xfailed or xpassed tests are
  red. The concurrent-release check runs again afterwards.
- It is a gate: a red or timed-out scenario, bindings disagreeing with intent or config, or an
  unusable answer stop with `release_suite_red` (exit 1), naming each scenario.
  `release_suite.budget_minutes` (30) is a deadline for the whole suite (then the process tree is
  killed, `timeout`); the runner timeout is budget + 10 min.
- Override: `release.py prepare --skip-release-suite "<reason>"` (prints a `Notice:`, records
  `status: skipped`). Result recorded in the run state; answer shape `suite_version` 1 (`status`,
  `scenarios[]`, `failed`, `minutes`, `detail`).

#### Release drift sweep (`release_drift_sweep.py`)

- `release.py prepare` runs `shared/scripts/tools/intent_drift_sweep.py` once as its last command
  (`drift-sweep`, 180 s). Read-only (I11 layers D1-D3), reads `spec.md` and `intent.md`, writes
  nothing.
- Answer in the `drift_sweep` key (`status` `ok` / `skipped` / `unavailable`, `routed`, `detail`,
  `intent`); routed requirements or an unrunnable sweep add one `Notice:`. It never changes exit
  code, version, entries or gates.

#### Resume, recovery and telemetry

- A closed or crashed master is a paused run: re-invoking `/shipwright-run` finds the live loop
  state and shows a confirm card.
- `orchestrator_pkg/single_session_recovery.py`, gated on mode and run identity (otherwise a no-op
  rejection): `single-session-resume` (read-only decision; `--confirm` commits),
  `single-session-gate --state pause|resume`, `single-session-recover` (`recover-phase-task` +
  pointer realign).
- `single-session-next` re-dispatches an `in_progress` task idempotently (the runner dies with the master).
- Telemetry: `.shipwright/run_loop_events.jsonl` (gitignored, best-effort; types `dispatch` /
  `phase_result` / `strict_stop` / `human_gate_pause` / `human_gate_resume` / `resume` / `recovery`
  / `phase_waiting`).
- The tracked `phase_started` / `phase_completed` events come only from the loop CLI
  (`record_phase_started` / `record_phase_end`), one pair per split. Proof:
  `integration-tests/test_single_session_sole_mode.py`, `test_single_session_capstone.py`.

### Run-Config Schema v2

`shipwright_run_config.json` written by `orchestrator.py write-config` carries `"schemaVersion": 2`.
The authoritative state is `phase_tasks[]`:

```json
{
  "schemaVersion": 2,
  "runId": "run-a1b2c3d4",
  "runConditions": {
    "securityEnabled": false,             // always false, diagnostic only, gates no phase
    "splitMode": "per_split" | "none" | null,
    "aikidoClientIdPresent": false        // diagnostic only, gates no phase
  },
  "splits_frozen": ["01-core", "02-ui-shell"],
  "completed_phase_task_ids": ["ptk-9f8e"],
  "phase_tasks": [
    {
      "phaseTaskId": "ptk-9f8e",
      "phase": "project",
      "splitId": null,
      "sessionUuid": "<pre-bound uuid4>",
      "version": 1,
      "status": "awaiting_launch | in_progress | done | failed | skipped",
      "slashCommand": "/shipwright-project",
      "prerequisites": [],
      "claimedBySessionUuid": null,
      "claimAttemptedAt": null,
      "executionCount": 0,
      "result": {"ok": true},
      "errors": [],
      "establishedAtAdoption": true   // present + true ONLY on shipwright-adopt-seeded
                                       // entries (see below) — absent on every entry a
                                       // phase-runner actually executed
    }
  ],
  "status": "in_progress | complete | failed | needs_validation",
  "pipeline": [...]                 // drives banner counts
}
```

**Progress authority.** `phase_tasks[]` is the only progress authority on every run shape;
`current_step` / `completed_steps` are retired and no writer stamps them.

- Writers: `phase_task_lifecycle` on a driven run; the v1 `update_step` path (standalone, legacy or
  adopted run) find-or-creates by phase name, without CAS; `shipwright-adopt` seeds one entry per
  pre-adoption completed step (`done`, `skipped` for `test`) with `establishedAtAdoption: true`.
- A non-empty array does not mean an orchestrator-driven run: ask `schemaVersion == 2`, and treat an
  array of only `establishedAtAdoption` entries as provenance
  (`phase_quality._engagement.has_phase_tasks`).
- Shared vocabulary: `shared/scripts/lib/handoff_phase_status.py` (`phase_tasks_progress`,
  `phase_tasks_has_usable_entries`, `completed_phases`, which is empty when the array is unusable).
- `design_checks.py`, `compliance_compliance.py` (Cmp1), `convert_configs_to_events`,
  `phase_quality.resolve_source`, `phase_quality.phase_is_engaged`, `compliance/mermaid.py` and
  `update_build_dashboard` read only `phase_tasks[]`, unconditionally.
- Four readers fall back to `current_step`/`completed_steps` only when there is no usable
  `phase_tasks[]` at all (an old config): `config_factory.create_config`,
  `generate_handoff_on_stop`, `state.detect_current_phase`, `suggest_iterate`. This serves old
  configs only and is never an ongoing fallback for a config the current writers produced.
- A phase skill decides pipeline versus standalone **only** from the dispatch token (see "Invocation
  mode"), never from these fields.

**`runConditions` is frozen at run creation.** Mid-run env changes
(`AIKIDO_CLIENT_ID`) do not retroactively change pipeline shape.
**`splits_frozen` is set when the design phase completes** via
`freeze-splits`. Splits are immutable after that point.

v1 configs (no `schemaVersion`) are **hard-fail** rejected by phase-lifecycle
subcommands — the user must rename and re-run `/shipwright-run`. Standalone
phase invocations (no run config at all) keep working.

#### Reading it: absent, usable, or unusable — never two of these at once

| Reader (`config_io`) | Used by | An unusable config |
|---|---|---|
| `read_run_config() -> (config, present)` | anything that can **advance or change** a run | raises `RunConfigUnreadable` |
| `load_run_config() -> config` | anything that only **displays** | warns, degrades to `{}` |

- *Unusable* is syntactic: unreadable, undecodable, unparsable, or top level not an object. The
  exception carries a `category` (`parse`, `shape`, `decode`, `io`) with matching advice. A UTF-8
  BOM is tolerated (`utf-8-sig`).
- Absent is neither unusable nor empty: presence comes from the read (`FileNotFoundError`), not
  truthiness. Only an absent config is bootstrapped; an unusable one is never overwritten.
- Exception: `create_config` / `write-config` is the recovery path; it replaces bad content and
  propagates only an `io` fault.
- Both drivability guards read strictly: `update-step`'s inert-in-a-driven-run check and `router`'s
  guard on the v2 advancing commands (claim, complete, mark-failed, freeze-splits, plan-next-phase).
- `get-next-step` reports `{"blocked": true, "reason": "config_unreadable"}` on stdout and exits 2
  (`next_step: null` with exit 0 means done). Mutating commands emit the same payload on stderr.

### State Machine

`plugins/shipwright-run/scripts/lib/phase_state_machine.py` is the pure
single-source-of-truth for "given a completed phase, what is next". The
orchestrator wraps it and materialises new `phase_tasks[]` entries.

| Predecessor (phase, splitId)        | Condition                                 | Next (phase, splitId)              |
|-------------------------------------|-------------------------------------------|------------------------------------|
| _none_ (run init)                   | always                                    | `("project", null)`                |
| `("project", null)`                 | always                                    | `("design", null)`                 |
| `("design", null)`                  | `splitMode == "per_split"` (≥1 split)     | `("plan", splits[0])`              |
| `("design", null)`                  | `splitMode == "none"`                     | `("plan", null)`                   |
| `("plan", split[i])`                | always                                    | `("build", split[i])`              |
| `("plan", null)`                    | always                                    | `("build", null)`                  |
| `("build", split[i])`               | `i+1 < len(splits)`                       | `("plan", split[i+1])`             |
| `("build", split[i])`               | `i+1 == len(splits)` (last split)         | `("test", null)`                   |
| `("build", null)`                   | always (split-less)                       | `("test", null)`                   |
| `("test", null)`                    | always                                    | `("changelog", null)`              |
| `("changelog", null)`               | `deploy_target != "none"`                 | `("deploy", null)`                 |
| `("changelog", null)`               | `deploy_target == "none"` (run_config)    | `None` (pipeline-terminal)         |
| `("deploy", null)`                  | always                                    | `None` (pipeline-terminal)         |

Security is not in the state machine: no security phase task is ever planned.

**Run-completion invariant:** `run.status = complete` requires (1) deploy
task is `done` (or, for `deploy_target: "none"`, the changelog task — no deploy
phase is scheduled and `pipeline` omits `deploy`) AND (2) all other `phase_tasks[]` are terminal (`done` or
`skipped`). When (1) holds but (2) doesn't, `run.status =
"needs_validation"` plus a `pipeline_completion_blocked` event; skipping the
open tasks (`recover-phase-task --force-status skipped`) re-checks the invariant and
completes the run once (2) holds. **Failure
is terminal:** any `failed` task immediately flips `run.status = failed`.

### Phase Lifecycle (in-conversation loop)

Phases are advanced by the master's loop, **not by hooks**.

```
USER: /shipwright-run   (any surface — CLI, WebUI, VS Code, desktop)
   |
   v
MASTER writes shipwright_run_config.json (mode: single_session), then LOOPS:
   |
   +--> orchestrator.py single-session-next
   |       - resolve the frontier phase task
   |       - claim_phase_task (CAS, by the task's own sessionUuid claim token)
   |       - record dispatch in .shipwright/run_loop_state.json
   |       - record_phase_started -> shipwright_events.jsonl (tracked)
   |
   +--> Task(shipwright-run:phase-runner)   <-- a SUBAGENT, not a new session
   |       - runs the ONE phase skill (dispatch.slashCommand)
   |       - honours gate policy (auto-default / orchestrator-approve / hard-stop)
   |       - WRITES ITS OWN OUTPUTS TO DISK (does not rely on any Stop hook)
   |       - returns the compact RESULT CONTRACT {ok, phase, summary, artifacts[]}
   |
   +--> orchestrator.py single-session-apply
   |       - validate the RESULT CONTRACT
   |       - verify_artifacts_exist  (a claimed-but-unwritten artifact ->
   |                                  artifacts_missing, NO completion)
   |       - phase gate (phase_gate.py; enforced by default, and on
   |         --override-reason): run_phase_gate for the task's split + runId;
   |         ask issues -> phase_gate_failed, NO mutation (master re-dispatches
   |         with issues[]; MAX_GATE_RETRIES then ask_human | mark_phase_failed)
   |       - freeze_splits when a design phase completes
   |       - a `waiting` result (changelog, waiting_for_merge): NO completion,
   |         NO successor; hold in run_loop_state.json -> next answers `waiting`
   |         until a confirmed single-session-resume
   |       - complete_phase_task (ok:false -> mark_phase_failed, NO successor)
   |         -> plan_next_phase appends the successor task
   |       - record_phase_end -> shipwright_events.jsonl (tracked)
   |
   +--> loop until terminal: complete | failed | needs_validation
   |    (or pause: ask_human | waiting -- the master ends its turn)
```

Phase plugins keep their ordinary SessionStart wrapper (`ensure_shared_cache`, `capture_session_id`,
`check_artifact_drift`, `session_start_using_shipwright`) and Stop chain
(`audit_phase_quality_on_stop`, `generate_handoff_on_stop`, `bloat_gate_on_stop`, …). The 8 phase
plugins register no `UserPromptSubmit` event at all.

**Standalone path** (a phase skill invoked outside a run): gate policy is inert (every gate `interactive`).

### Crash Recovery

If the master conversation dies mid-phase, the phase task is left `in_progress` with
`claimedBySessionUuid` set. This is **not** a wedge: the phase-runner was a subagent of
the dead master, so it died with it — there is no orphaned worker to race. Re-invoking
`/shipwright-run` resumes, and `single-session-next` **re-dispatches the task
idempotently** (re-claims by its own `sessionUuid`, `executionCount` not re-bumped) and
**rotates its `version`** (`phase_task_recovery.redispatch_phase_task`, stamping
`redispatchedAt`; `startedAt` is kept). The same happens on every gate retry. So only the
descriptor the LATEST `single-session-next` returned can apply: a result carrying an
earlier dispatch's version is refused `stale_version` (exit 2) and changes nothing. The
`next` descriptors that apply and `single-session-resume` return are read-only previews,
not dispatches: apply only with what `single-session-next` handed out, and do not call
`single-session-next` again while a phase-runner is still out (that supersedes it). The
artifact persistence-guard still verifies outputs on apply. In-loop recovery is
`single-session-recover` (same lifecycle mutator + a `recovery` event + loop-pointer
realign).

**Escape hatch** for a genuinely wedged task:

```bash
uv run plugins/shipwright-run/scripts/lib/orchestrator.py recover-phase-task \
  --phase-task-id ptk-9f8e \
  [--force-status awaiting_launch|failed|skipped] [--reason "<why>"]
```

Bumps `version`, clears `claimedBySessionUuid` (`executionCount` is left alone; a fresh
claim bumps it) and drops the task's earlier `skipReason`, `gate` record and
`redispatchedAt`. `--force-status skipped` **requires `--reason`** (refused
`skip_reason_required`, exit 1, nothing written — also when it has no letter or digit);
`--reason` with any other status is refused `reason_only_for_skip` (exit 1). The reason is
stored on the task as `skipReason` (one line, control characters removed, max 500 characters; it is committed
with the run config and the tracked log, so never paste a secret) and a `phase_skipped`
event (`detail`: `phaseTaskId`, `splitId`, `runId`, `reason`, `recoveredFrom`) is
appended to `shipwright_events.jsonl`. `single-session-recover` takes the same `--reason`
and also puts it on its `recovery` loop event. The crashed session's later
`complete-phase-task` is rejected with exit 2 (stale_version), so it cannot corrupt state
after recovery.

A skip is also how a `needs_validation` run finishes: when the run sits in the lifecycle's
pause (pipeline-terminal task `done`, no `validation_issues`) and the skip leaves every
`phase_tasks[]` entry terminal, the same locked write sets `run.status = "complete"` and
the result carries `"run_status": "complete"`; the loop pointer
(`.shipwright/run_loop_state.json`) is stamped `complete` too (by every later skip as
well, so a lost loop write is repaired). A `--force-status failed` recover never completes
the run by itself, but like the deploy completion it counts an already-`failed` task as
terminal; a v1 `update-step` pause (it writes `validation_issues`) is never lifted by a skip.

---

## hooks.json Format

`plugins/*/hooks/hooks.json` must wrap the event dict under a top-level `"hooks"` key and use
**string** matchers for `PreToolUse`/`PostToolUse`. Otherwise Claude Code skips the whole file and
no hook fires. Pinned by `shared/tests/test_hooks_json_wrapper.py`.

**Required format** — top-level `{"hooks": {...}}` wrapper + string matchers:

```json
{
  "hooks": {
    "EventName": [
      {
        "matcher": "Bash",
        "hooks": [
          {"type": "command", "command": "path/to/script.sh"}
        ]
      }
    ]
  }
}
```

| Matcher type | Format | Used by |
|-------------|--------|---------|
| Single tool | `"matcher": "Bash"` | PreToolUse, PostToolUse |
| Multi tool | `"matcher": "Write\|Edit"` (regex alternation) | PostToolUse |
| Subagent name | `"matcher": "shipwright-plan:section-writer"` (plain string) | SubagentStop |
| No filter | Omit `matcher` field entirely | SessionStart, Stop, PostToolUse catch-all (e.g. `track_tool_calls.py`) |

Tool names use short form: `Bash`, `Write`, `Edit`, `Read`, `Glob`, `Grep`.

A plugin may also ship a sibling `hooks-codex/hooks.json` (same shape) for a
hook that only the Codex bundle build should register — see "Runtime-scoped
hook registration (R2)" below. Claude Code's own loader never reads it.

**Tests that run every hook.** `shared/scripts/lib/hook_matrix.py` finds every command hook in
`plugins/*/hooks/hooks.json` and `plugins/*/hooks-codex/hooks.json` (an unreadable manifest is an
error), builds one case per tool a matcher names (write tools also edit a moved config) and one per
distinct command.

- `shared/tests/test_hook_output_schema_compliance.py` checks every hook's stdout against the per-event schema.
- `shared/tests/test_hook_matrix_migrated_layout.py` runs every hook in the migrated layout (stub at
  root `shipwright_run_config.json`, moved files in `.shipwright/config/`) and fails on harm: a new
  block, a touched stub, a moved file recreated at its root name or damaged, temp residue, a git
  index or HEAD change, `LayoutError`, a new crash or failing exit.
- Both run with GitHub logged out and kill the whole process tree on timeout.
- Project states (`lib/hook_matrix_states.py`): `idle`, `iterate-active`, `gate-armed`,
  `slash-command`, `review-transcript`, `review-failed`.
- `shared/scripts/tools/hook_matrix_probe.py --ref <tag> [--shared-ref <tag>] [--mirror-ref ...]`
  runs the matrix with an older version's hooks against any release's `shared/` and mirror.
- A **new hook** is picked up automatically and must do no harm in the migrated layout.

---

## Hooks Registry

Every plugin inherits one `run_if_cache_ready` SessionStart command that runs `ensure_shared_cache`
and then `capture_session_id` → `check_artifact_drift` → `session_start_using_shipwright`. The
per-plugin tables below show each plugin's own hooks.

#### Rules for every `uv run` hook command

- **`--no-project` on every `uv run` hook invocation.** Without it `uv` binds to whatever uv project
  the session's CWD is in (on Windows this can fail with `os error 32`). Because it also drops that
  project's packages, two chains pass `--with pyyaml --with jsonschema` wherever they are
  registered: the `run_if_cache_ready.py` SessionStart fan-out and `audit_compliance_on_stop.py`.
- Enforced by `shared/tests/test_hooks_uv_run_pinned.py`: every command starts with `--no-project`,
  and a script invoked by several plugins uses an identical flag prefix (`codex_hooks_sync.py`
  dedups by exact command shape and fails on a mismatch).
- **PEP 723 header on every `uv run` hook entry point:** `# /// script` with
  `requires-python = ">=3.11"` and `dependencies` mirroring the `--with` flags, so no ambient
  project, `.venv` or `.python-version` is consulted on any uv version (`--no-project` stays too).
  Enforced by `shared/tests/test_hooks_pep723_isolation.py`. Chain-run scripts (via
  `sys.executable`) need none. Vendored `run_if_cache_ready.py` copies stay byte-identical to
  `shared/templates/hooks/run_if_cache_ready.py`.
- `audit_compliance_on_stop` declares `packaging` for its SBOM version sort.
- **Not covered:** the bash hooks `validate_command.sh`, `check_secrets.sh` and
  `check_destructive_migration.sh` use `python3` from PATH and can be affected by a CWD
  `.python-version`.
- A plugin-side change reaches a runtime only after `bash scripts/update-marketplace.sh` (Claude
  Code) and, for Codex CLI,
  `uv run shared/scripts/tools/build_codex_plugin.py --project-root . --out dist/codex-plugin` plus
  `codex_hooks_sync.py --bundle-root dist/codex-plugin`.

### Fan-out consolidation (once-per-event guard)

Claude Code fires every enabled plugin's hooks with no active-plugin filter, so a shared hook
registered in N plugins runs N times per event. Every shared hook stays registered in every plugin
(invariant `test_hook_registry_bloat`), and redundant work is wrapped in a fail-open
`event_once.claim_once` guard so one invocation does it per `(event, session)`. Claim files:
`.shipwright/.cache/<event>-<sid>.claim` (`event_once.event_claim_path`; valid for session-unique
events only, SessionStart/Stop, not PostToolUse). Guarded hooks:

| Hook | Event | Behavior |
|---|---|---|
| `ensure_shared_cache` | SessionStart | stdlib-only O_EXCL election keyed by a digest of the payload session/event generation; one winner scans/heals, 11 losers wait for its token-specific atomic completion sentinel; a plugin-local ready guard skips later cache-dependent hooks if the bounded wait ends without readiness |
| `audit_phase_quality_on_stop` | Stop | claim + **session-state phase resolver** (see its section) |
| `generate_handoff_on_stop` | Stop | claim first-wins — 11× identical handoff/dashboard regen → once |
| `check_artifact_drift` | SessionStart | claim around the scan + `additionalContext` emit → once (distinct `sessionstart-drift` claim key from `capture_session_id`'s injection claim) |
| `bloat_gate_on_stop` | Stop | claim (`stop-bloat`) on the **block path only**, after every no-op/pass guard; the pass path stays empty and unclaimed |
| `aggregate_triage_on_stop` | Stop | claim (`stop-triage-inbox`) after the `is_shipwright_project` guard (`triage_inbox.md` regen is a non-atomic write); a failed winner releases the claim |

Not guarded because they are already deduped or convergent: `capture_session_id` (claims its
injection), `check_drift`, `audit_compliance_on_stop`, `plugin_sync_reminder_on_stop`,
`mark_plugin_edit` and `check_file_size`. Pinned by
`integration-tests/test_hook_fanout_consolidation.py`, `test_bloat_gate_fanout.py` and
`test_aggregate_triage_fanout.py`.

### Shared Hook: ensure_shared_cache.py (marketplace-install self-heal)

**Canonical:** `shared/templates/hooks/ensure_shared_cache.py` with helpers `cache_repair_lock.py`
and `run_if_cache_ready.py`, **vendored** byte-identically into every hook-bearing plugin's
`scripts/hooks/` (drift gate: `shared/tests/test_ensure_shared_cache_vendored.py`). Each plugin
registers one `SessionStart` command, `run_if_cache_ready.py`, which joins the healer election,
waits for completion, takes a reader lease, runs the SessionStart targets in manifest order and
merges their `additionalContext` into one JSON envelope.

**Why it exists:** hooks reach `${CLAUDE_PLUGIN_ROOT}/../../shared/` and
`../../plugins/shipwright-X/`, but a plain `claude plugin install` copies neither into the cache
(only `scripts/update-marketplace.sh` creates them).

**What it repairs** (a tree that is missing or incomplete, judged by comparing file sets with the repair source):

- `shared/` from the marketplace full clone `~/.claude/plugins/marketplaces/<name>/shared`.
  Restoring an absent tree accepts any clone carrying the sentinel; topping up a short tree accepts
  only the same-name clone.
- each plugin mirror `cache/<name>/plugins/shipwright-X`, copied from the numerically newest
  installed version (`0.10.0` beats `0.2.0`); no clone needed.

**Properties:**

- stdlib-only and plugin-local, so it never depends on the `shared/` it repairs (its ignore set
  copies `scripts/cache_tree_compare.SKIP_DIRS`, pinned by `test_ensure_shared_cache_walk.py`);
- presence, not content: truncated or stale files are `check_plugin_cache_sync.py`'s job;
- fail-open: any error exits 0 (no clone found prints "run `update-marketplace.sh`"). An unreadable
  tree is *unknown*: neither declared healthy nor copied;
- idempotent: a whole cache and the `--plugin-dir` dev model are no-ops; `.in_use/<pid>` and
  `.orphaned_at` files are ignored;
- about 200 ms once per session start.

**Coordination across the 12 parallel wrappers:**

- An O_EXCL claim under the cache marketplace root elects one healer; the others wait for its
  token-specific completion sentinel. The claim name is a bounded SHA-256 of `session_id`,
  SessionStart `source` and transcript path (no payload path is stat-ed); `resume`/`compact` get
  their own verdict.
- Participants record hashed observation markers. One seen before completion belongs to that
  fan-out; one arriving after completion elects an immutable successor (even inside the 30-second
  TTL). The owner probes 100 ms for peers and, in a fan-out, waits up to 3 s (less once no further
  peer arrives for 1 s) for all installed plugins that register `run_if_cache_ready.py` (falls back
  to the probe without a manifest).
- Claim generations are immutable; completion is a separate owner-only O_EXCL file, published only
  after a second completeness scan. An existing `shared/` is not declared ready without its
  enumerable same-marketplace source, and a plugin-mirror symlink only when it resolves exactly to
  the selected installed version. Known limit: the payload has no event-unique field, so a very late
  member of one fan-out looks like the first of a later event with an identical payload. TTL counts
  from the completion file's mtime (1 s clock tolerance). A running owner is never declared stale
  from wall time. Each election has a random fencing token. A partially written token is "still
  initialising" until the deadline.
- `cache_repair_lock.py`, a cache-global writer lease directly under the marketplace cache root,
  serialises scan and copy across sessions (released on process exit; acquisition deadline 5 s). A
  killed owner's claim is recovered by a peer under that lease.
- The ready wrapper polls 10 s for completion without a lease, then holds a shared reader lease for
  the whole target run. If the wait expires it warns, exits 0 and does not run the cache-dependent
  targets; a later SessionStart retries. Without a usable claim or identity it still requires the
  global lease; without the lease it does nothing.
- Claim, completion and lease files are opened no-follow/non-blocking and validated as single-link
  regular files; anything unsafe takes the fail-open, no-mutation path. Claim files are never
  deleted by a hook.
- Target stderr is preserved; invalid target stdout is warned and skipped; the first non-zero target
  status is retained after the full chain.
- Update all hook-bearing plugins before restarting a session; a half-updated set is unsupported.

Tests: `shared/tests/test_ensure_shared_cache_integration.py`,
`test_ensure_shared_cache_partial_reap.py`, `test_ensure_shared_cache_fanout.py` (fixtures
`ensure_shared_cache_fixtures.py`) and `integration-tests/test_ensure_shared_cache_fanout.py`.

### Shared Hook: capture_session_id.py

**Script:** `shared/scripts/hooks/capture_session_id.py` — the canonical
SessionStart hook used by **every** plugin via
`${CLAUDE_PLUGIN_ROOT}/../../shared/scripts/hooks/capture_session_id.py`.

**Plugin-root resolution** (`shared/scripts/lib/plugin_root.py`, `resolve_plugin_root_str()`), used
by this hook, `audit_phase_quality_on_stop.py` and `audit_compliance_on_stop.py`:
`SHIPWRIGHT_PLUGIN_ROOT` > `CLAUDE_PLUGIN_ROOT` > `PLUGIN_ROOT` (Codex native, last because the name
is generic) > `PluginRootUnresolvedError`, which all three catch as `""` (no-op). The same hook body
therefore runs from Claude's cache or the Codex bundle.

`plugins/shipwright-build/scripts/hooks/cleanup-review-scratch-on-code-reviewer-failure.py` inlines
the same precedence (no `shared/` imports) and must keep the `CLAUDE_PLUGIN_ROOT` fallback, since
`SHIPWRIGHT_PLUGIN_ROOT` is never exported to the OS environment. Its `resolve_shared_root()` tries
`<root>/shared` (Codex bundle shape) first, then `<root>/../../shared` (Claude cache shape).

Injects into Claude's session context:
- `SHIPWRIGHT_SESSION_ID` — current session id
- `SHIPWRIGHT_PLUGIN_ROOT` — active plugin directory
- `SHIPWRIGHT_PROJECT_ROOT` — resolved via `resolve_project_root()`
  (subdirectory-safe for monorepo layouts; falls back to `cwd`)
- `SHIPWRIGHT_ROOT_SESSION_ID`, `SHIPWRIGHT_LOOP_ID`,
  `SHIPWRIGHT_LOOP_UNIT_ID` — only emitted when parent runner set them
  (autonomous-loop propagation)

Also appends `export SHIPWRIGHT_SESSION_ID=...` to `CLAUDE_ENV_FILE` (if provided), because
`additionalContext` does not reach Bash subprocesses; `SHIPWRIGHT_LOOP_UNIT_ID`, when set, is
appended the same way (the CI-ack authorship guard reads it). Idempotent per variable. In a campaign
wave all runners share the sentinel `"__campaign_wave__"`, which is never an identity
(`lib.campaign_wave`).

**Session-id fallback chain.** When the hook has not run,
`shared/scripts/tools/generate_session_handoff.py::resolve_session_id` falls back in stages:

| Stage | Resolution | Side effects |
|-------|-----------|--------------|
| `env` (primary) | `SHIPWRIGHT_SESSION_ID` env var | No warning. |
| `A` derived | `derived-<run_id>`, with `-2 / -3 / …` collision suffix | `hook_warning` event (`source=session_id_fallback`, `stage=A`). |
| `B` persisted | once-per-process UUID, persisted to `.shipwright/session_fallback.json` | `hook_warning` event (`stage=B`). |
| `C` literal floor | literal `"no-session-id"` | `hook_warning` event (`stage=C`) + WARN banner rendered into the handoff. Reached only when stage-B persistence itself fails (read-only FS, bad `.shipwright/`). |

The fallback file (`session_fallback.json`) is git-ignored by the existing
`.shipwright/*` rule. The handoff's "Session Info" block captions which
stage produced the id whenever a non-env stage fired.

### Shared Hook: check_artifact_drift.py

**Script:** `shared/scripts/hooks/check_artifact_drift.py`, SessionStart in all 12 hooks.json files,
after `capture_session_id.py`. It scans the project root for **legacy** top-level artifact
directories whose canonical home is under `.shipwright/` (list: `ARTIFACT_MIGRATIONS` in
`shared/scripts/lib/artifact_migrations.py`).

| Migration status | Behaviour |
|---|---|
| `pending` | not scanned |
| `in_progress` | warn only: stderr + report `.shipwright/stale-folders.md`, exit 0 |
| `migrated` | warn only (SessionStart cannot block): `additionalContext` with the drift summary and `git mv` remediation, plus stderr and the report, exit 0 |

- With no findings the report file is deleted: its absence means no drift.
- Stops after 50 sample files per legacy directory; an `OSError` reports the directory as drifted;
  any exception is caught.
- New migration: append
  `{name, canonical, legacy_dirname, old_path_patterns, ast_check_string, status}` (`pending` →
  `in_progress` → `migrated`); `shared/tests/test_artifact_path_canon.py` and sister tests cover it.
  The four-step pattern is in the module docstring.

### Shared Hooks: Skill Bootstrap Pack (SP2 + SP4)

Registered in all 12 hooks-bearing plugins (not `shipwright-preview`); meta-test
`shared/tests/test_using_shipwright_hook.py`; all fail-open.

- **`session_start_using_shipwright.py` (SessionStart):** when `shipwright_run_config.json` exists
  (`.shipwright/config/`), emits `shared/prompts/using-shipwright.md` as `additionalContext`, once
  per session (sentinel `.shipwright/locks/using_shipwright_bootstrap.<sid>`; `<sid>` from the stdin
  payload, else `SHIPWRIGHT_SESSION_ID`). Silent elsewhere.
- **`mark_plugin_edit.py` (PostToolUse `Write|Edit`):** records plugin-side edits (under `plugins/`,
  under `shared/` except `shared/tests/`, or any `SKILL.md`) in
  `.shipwright/locks/plugin_edit_pending.<sid>.json`.
- **`plugin_sync_reminder_on_stop.py` (Stop):** if the marker exists, blocks **once** per session
  (sentinel `plugin_sync_reminded.<sid>`) with the reminder to run
  `bash scripts/update-marketplace.sh` and `uv run scripts/check_plugin_cache_sync.py --strict`.
  Never block-until-green; files no triage item.
- The reminder is monorepo-only (no-op without `scripts/update-marketplace.sh`).

### Compliance backlog lifecycle authority

Detection and backlog mutation are separate. Only two authorities converge the global compliance backlog:

| Moment | Runner | Groups | Backlog |
|---|---|---|---|
| Stop (branch feedback) | `audit_compliance_on_stop.py`; manual `audit_compliance_lifecycle.py --scope branch_feedback` | A-I + advisory P | never touched |
| After `deliver_pr.py` reports `DELIVERED` | audit of the exact `mergeCommit` in a detached tree | A-D, F-I; E `not_applicable` (release-owned documents) | may converge |
| Release, after the commit and `refresh_compliance_docs.py --verify-commit --release-audit` | lifecycle audit | full A-I | may converge |

A missing, crashed or import-gated expected group is `missing` and leaves the backlog untouched.
`--verify-commit` without `--release-audit` (adopt Step H) only verifies evidence.

#### Release audit: reports, never blocks

- `audit_compliance_lifecycle.py --scope release` exits 0 unless coverage is incomplete. It writes
  `{failing, mirrored, triage}` to `--summary-out` (best effort);
  `refresh_compliance_docs.py --release-audit` adds it as
  `release_compliance_audit.findings_summary` and prints one stderr line
  (`[compliance] release audit: N failing finding(s); ... The release is NOT blocked by them`),
  which `release.py` echoes. Helper: `lib/release_audit_summary.py`.
- A failed, incomplete or mismatching audit never stops the tag: `--verify-commit --release-audit`
  exits 1 only for a bad stamp (`unstamped_in_commit`). The status
  `verified_release_audit_incomplete` (incomplete or mismatch) exits 0. `release_state.json`'s
  `checks_passed` entry `evidence_audit` means the stamp verified, not that the audit was clean.
- `tools/release_audit_flow.py` (`run`) writes the **release audit record**
  `{kind, release, base_commit, ran_at, scope, verdict, open_findings, checks, verified}`
  (`lib/release_audit_record.py`) to the gitignored `.shipwright/runtime/release_audit.json` of the
  **main** checkout (inside the project's own folder). `verified: false` for `audit_failed` (did not
  run), `incomplete` (coverage) and `mismatch` (open-finding check ids differ from
  `--expect-open-ids`, or from the `open_ids` of the record the release commit carries), each with
  one triage card (`source: release-audit`, deduplicated per release and outcome). The release name
  is the audited commit's `chore(release): vX` subject, else `--release`.

#### Release audit before the release commit

- `release.py sync` passes `--release-path` to `refresh_compliance_docs.py --stage --release vX`;
  after the first regeneration and staging, `tools/release_audit_candidate.py` runs
  `audit_compliance_lifecycle.py --scope candidate` (A-I on the working tree). That scope changes no
  triage item. It counts as not run without `--release-path` or when a dirty path is outside the
  release pathspec (`lib/candidate_scope.py`). Group E compares with the staged index
  (`audit_candidate.py`); the real staleness check is Group E after the commit. Group E only
  compares bytes (`--fix` is off in every release audit).
- The result is the committed record (`base_commit` = the commit the release builds on;
  `previous_unverified` names the prior release if unverified; finding ids in `open_ids`). The
  documents are then regenerated and staged again so their banners name this release. No outcome
  stops the release and no card is written before the commit.
- After the commit, the audit reads the record from the release commit
  (`lib/release_precommit_record.py`), only if it names the same release and its base is the parent
  of the audited commit. It compares open-finding id sets, writes the cards, and sets
  `verified: false` on a difference or when the record has no `open_ids`; the tag follows anyway.
  The next release carries it into the committed slot ("previous release audit (vN) unverified").

#### The committed audit slot (`.shipwright/compliance/release-audit.json`)

- `{"last_release_audit": {...}}`: its own file, not in `REFRESH_SET`, not a derived snapshot,
  written by no regeneration. A record names the base commit. Only the release writes it; on-demand
  `run_audit.py` keeps `last_audit` / `last_full_audit` in the compliance config.
- `refresh_compliance_docs.py --stage` calls `release_audit_flow.promote` before regenerating (the
  local record replaces the committed one only when newer); `stage_record` adds the file to
  `evidence_pathspec`, so the release commit carries it, and uses `git add -f` (a failed add is
  `stage_failed`: slot restored, no tag). The `--pr` path carries it too
  (`compliance_delivery.deliver_pr(extra=...)`). Iterate finalize does not.
- The local record is carried only when tag `vN` proves the audited base R is the release and the
  tag's commit is on `origin/<default>` as last fetched (no fetch; a non-`main` default needs
  `git remote set-head origin -a`). Proofs, in order: the tag marks R; or `release_state.json` names
  R as `commit`, the merge commit as `published_commit` and `vN` as `tag`; or the annotated tag
  message `Release vN (<merge|squash|rebase> merge of the release commit R)` (`_tag_marks_record`,
  strict; signed tags do not match). Anything else is skipped with a stderr line and the record is
  lost, not delayed. Another machine carries nothing.
- The banner (`Consistency-audit:` line and the dashboard section, `_audit_disclosure_render.py`)
  reads `Audit for release vX (base abc1234), ran <date>: N open findings[, unverified]`, on-demand
  runs as a second clause.

#### Known residuals of the backlog lifecycle

- Coverage is per group, dismissal per check: a check that degrades to `skip` for an environment
  reason (e.g. A5 without PyYAML) can get its card dismissed; a later audit reopens it
  (`complianceRegressed`, `triage_bundle.py`). All audit invocation sites carry the dependency
  (hooks via `--with`, spawns via `lib.compliance_audit_spawn.lifecycle_argv`).
- `amend_triage_item` changes only `title`/`detail`/`severity`/`kind`; `dedupKey` and
  `launchPayload` are frozen at first append, so the payload can be stale until the next release
  rotates the card. Severity escalation is computed from the newly observed fails only.
- Two deliveries inside one audit window have no ordering guard (self-heals next delivery); the
  worktree-reclaim sweep only recognises orphans under its own `tempfile.gettempdir()`.

### Shared Hook: audit_compliance_on_stop.py

**Script:** `shared/scripts/hooks/audit_compliance_on_stop.py`, Stop-event **branch feedback**,
wired into the `shipwright-iterate` and `shipwright-changelog` Stop chains only, after finalize and
`audit_phase_quality_on_stop`, before `aggregate_triage_on_stop`.

- Non-blocking, idempotent per `(HEAD-sha, session_id)` (runtime marker); no-op off managed projects
  and with `SHIPWRIGHT_COMPLIANCE_AUDIT_ON_STOP=0`.
- Resolves the active worktree from the run pointer, runs A-I plus P and prints failures. It never
  calls the triage mirror, changes `.shipwright/triage.jsonl` or touches the snapshot-provenance
  machinery.
- `phase_quality.phase_from_plugin_root` matches the plugin root's basename, else its parent
  (versioned installs: `.../<plugin>/<version>`); all phase-keyed Stop hooks depend on this.
- Invocation:
  `uv run --no-project --with pyyaml --with jsonschema "${CLAUDE_PLUGIN_ROOT}/../../shared/scripts/hooks/audit_compliance_on_stop.py"`.
  Without PyYAML `group_a5.run` emits one **A5.0 SKIP**; without `jsonschema` Group D's manifest
  schema validation (`_group_d_manifest.py::_schema_valid`) skips.

**A5.8 behavioural gate probe:** A5.4 checks that `.github/workflows/security.yml` has a step
`id: shipwright-critical-gate`; A5.8 executes its `run:` body against fixtures (critical → block,
empty/invalid → fail closed, clean → pass), staging both `sarif/*.sarif` and
`findings.json`/`prompt_risks.json`. Needs `bash` and `jq`; without them, or if the gate cannot pass
a clean fixture or has no `run:` body, it is **SKIP**, never FAIL. Kill switch
`SHIPWRIGHT_A5_GATE_PROBE=0`. Tests: `test_audit_gate_behavior_probe.py`,
`test_gate_probe_orchestration.py`; the template gate:
`shared/tests/test_security_critical_gate.py`.

### Shared Hook: audit_phase_quality_on_stop.py

**Script:** `shared/scripts/hooks/audit_phase_quality_on_stop.py`, the Stop-event entry point of the
Phase-Quality audit. Wired into 11 of the 12 plugins with a Stop hook; not `run` (whose chain is
`generate_handoff_on_stop` → `master_stop_check` → `bloat_gate_on_stop` →
`plugin_sync_reminder_on_stop`), and `preview` has no `hooks.json`.

**Contract:**

- Non-blocking, always exits 0. Gated off with `SHIPWRIGHT_PHASE_QUALITY=0`. Silent no-op in non-Shipwright projects.
- **Roots** (`lib.phase_quality.resolve_project_roots(cwd, session_id)` →
  `(audit_root, via_pointer, plain_root)`): a valid `SHIPWRIGHT_PROJECT_ROOT` sets both. Otherwise
  `audit_root` is this session's iterate worktree from the run pointer (`pointer_worktree_root`,
  gitdir-chain verified by `_worktree_identity.is_worktree_of`), because the Stop subprocess's cwd
  is the main repo; `plain_root` is the unredirected resolution. Checks, finding writes and the
  aggregate render follow `audit_root` (rendered at `plain_root` too when they differ). The
  once-per-Stop claim, `gc_old_findings` and the triage backlog write (`emit_phase_quality_backlog`)
  stay on `plain_root`.
- **Once per (Stop, session):** one of the ~11 invocations wins `event_once.claim_once`
  (`.shipwright/.cache/stop-phasequality-<sid>.claim`, taken after all no-op guards). The winner
  picks the phases from session state (`resolve_engaged_phases()`: `phase_tasks[]`, `status`,
  events), not from `CLAUDE_PLUGIN_ROOT`, which only gates out foreign plugins. Fail-open: a claim
  error audits anyway; missing engagement evidence audits all phases.
- Idempotent per `(phase, run_id, session_id)` (`already_audited`). A recorded finding is not final
  (`_staleness.is_stale_finding`) when it is an error finding, or has
  `reason_code="unresolvable_run_id"` and the run's iterate entry has since appeared.

**Monorepo auto-descent guard:** when cwd is a strict ancestor of the resolved `project_root` (found
by descending into a subfolder), the hook does nothing. It runs when cwd is inside the project, when
`SHIPWRIGHT_PROJECT_ROOT` resolves to exactly that project (an unrelated value does not count), or
on a pointer-verified worktree redirect. Paths are compared after `.resolve(strict=False)`;
resolution errors fail open with a warning. The same guard covers the SessionStart injection in
`capture_session_id.py`.

**Categories:**

- `canon`: C1-C5 Minimum Phase Completion Canon (`verifiers/common.py`), also for standalone phases.
- `workflow`: one wrapper per phase, `verifiers/<phase>_compliance.py`, dispatched by `run_workflow_checks`.
- `infrastructure`, `traceability`, `quality`: `verifiers/{name}_checks.py` with
  `run(phase, project_root)`, behind a plugin-coverage gate.
- `spec`: `verifiers/spec_checks.py` (S1-S10; `lib/spec_parser.py`).
- A broken module yields one error finding and never crashes the Stop chain.

**Findings** carry `id`, `status` (PASS/FAIL/WARN/SKIP), `evidence`, optional `remediation`, and
`tier`=2 for heuristic checks that are never enforced. Marker-based PASSes carry
`provenance: unverified_marker`.

#### Check catalog

**Workflow category:**

| ID | Phase | Default on Missing | Tier | Evidence Source |
|---|---|---|---|---|
| W1 | build | SKIP (never FAIL — R8) | 2 | `shipwright_events.jsonl`: `test_run` timestamp ≤ latest `work_completed` |
| W2 | iterate | FAIL · SKIP if small or `run_id` unresolvable (audit ctx, mirrors S2/S3) | 1 | `.shipwright/planning/iterate/{run_id}-external-review.json` OR `external_review_state.json` newer than spec |
| W3 | iterate | FAIL | 1 | `work_completed` event (source=iterate) + `.shipwright/compliance/test-evidence.md` mtime <24h |
| W4 | test | FAIL | 1 | `shipwright_test_results.json.coverage.total` ≥ `shipwright_test_config.json.coverage.min` (default 70) |
| W5 | plan | FAIL | 1 | `.shipwright/planning/external_review_state.json` status=`completed` OR `skipped_*` with non-empty reason, **and** no unresolved reviewer disagreement (a contradiction, an unreadable verdict, or a single answering reviewer without a `contradiction_resolution`). Judged by `lib.review_marker.evaluate_review_state` — the same function the plan Step-6 gate and the resume gate call; it RECOMPUTES the disagreement from the recorded verdicts rather than trusting the marker's stored block |
| W6 | changelog | FAIL | 1 | Wrapper around `changelog_checks.check_git_tag_exists` |
| W7 | deploy | FAIL | 1 | `shipwright_deploy_config.json.smoke_test_status` OR `test_results.smoke.status` OR latest `test_run` event layer `smoke.status == "pass"` |
| Sec1 | security (out-of-band) | FAIL | 1 | `.shipwright/compliance/security-scan-report.md` mtime ≥ latest `phase_started[security]`. Audits the standalone `/shipwright-security` skill — runs from the security skill's Stop hook, not as a pipeline gate. |
| Sec2 | security (out-of-band) | FAIL | 1 | No pipe-table row containing both `CRITICAL` and `UNRESOLVED`/`OPEN`/`FAIL` — or active override line in `.shipwright/compliance/compliance_overrides.log`. Audits the standalone security skill, not a pipeline phase. |
| Cmp1 | compliance | WARN | 2 | `.shipwright/compliance/dashboard.md` mentions every phase in `run_config.phase_tasks[]`'s completed set (Tier-2, redundant with C2) |
| Cmp2 | compliance | FAIL | 1 | `traceability-matrix.md` coverage ≥ `shipwright_compliance_config.json.enforcement.rtm_coverage_min` (default 80%) |
| D1 | design | FAIL | 1 | ≥1 artifact: `.shipwright/designs/mockups/*.html` OR `.shipwright/agent_docs/screens.md` OR `.shipwright/agent_docs/user-flow.md` |
| D2 | design | WARN | 2 | Both `.shipwright/agent_docs/screens.md` and `.shipwright/agent_docs/user-flow.md` present + non-empty |

**Coverage data flow:**

- `coverage.total` (tracked, repo-wide line rate, read by **W4** against
  `shipwright_test_config.json.coverage.min`, a calibrated floor below the measured total): every
  tier writes its own `.cov-data/.coverage.<label>`; `shared/scripts/tools/combine_coverage.py`
  remaps plugin paths and builds one repo-relative `coverage.xml`; `record_coverage_total.py` writes
  the value (keeping `iterate_latest`).
- `coverage.diff` (PR-local): CI's "Diff coverage (gate)" step runs `diff-cover` via
  `measure_diff_coverage.py --fail-under 80` (= `control_grade._DIFF_COV_WARN_THRESHOLD`). It is a
  **hard gate**. It writes the gitignored `.shipwright/coverage/diff_coverage.json`, shown on the
  dashboard as grade-neutral INFO (`_diff_coverage_block.py`).

**Infrastructure category:** `shared/scripts/tools/verifiers/infrastructure_checks.py`

| ID | Phase(s) | Default on Missing | Tier | Evidence Source |
|---|---|---|---|---|
| I1 | build, iterate | FAIL | 1 | `.shipwright/compliance/traceability-matrix.md` mtime ≥ latest `phase_completed[phase]` (10s tolerance). SKIP if no event (R11). |
| I2 | build, test, iterate | FAIL | 1 | `.shipwright/compliance/test-evidence.md`'s per-phase `Test-Evidence-Phase:` marker matches latest `phase_started[phase]` `detail.runId`. SKIP when that latest event has no usable identity. |
| I3 | build, iterate, changelog | FAIL | 1 | `.shipwright/compliance/change-history.md` mtime ≥ latest `phase_started[phase]`. SKIP if no event. |
| I4 | build, iterate | WARN (never FAIL — Tier-2) | 2 | `.shipwright/compliance/sbom.md` freshness — only surfaces when `pyproject.toml` / `package.json` / `requirements.txt` mtime > SBOM mtime. SKIP on clean runs. |

**Traceability category:** `shared/scripts/tools/verifiers/traceability_checks.py`

| ID | Phase(s) | Default on Missing | Tier | Evidence Source |
|---|---|---|---|---|
| T1 | project, iterate | FAIL | 1 | Every FR from `.shipwright/planning/*/spec.md` (via `drift_parsers.collect_requirements_from_planning`) appears in `.shipwright/compliance/traceability-matrix.md`. |
| T2 | project, iterate | WARN (never FAIL — R12) | 2 | No FR id referenced in RTM missing from every spec. Tier-2 — FR renames produce legitimate FPs. |

**Quality category:** `shared/scripts/tools/verifiers/quality_checks.py`

| ID | Phase(s) | Default on Missing | Tier | Evidence Source |
|---|---|---|---|---|
| Q1 | project, plan, build, iterate | WARN (never FAIL — R13) | 2 | Latest ADR in `.shipwright/agent_docs/decision_log.md` has Context ≥50, Decision ≥30, Consequences ≥30 chars. Uses `lib/adr_parser.py` (handles both bullet-form and section-form). |
| Q2 | build | FAIL | 1 | Every section in `shipwright_plan_snapshot.json` (falls back to `.shipwright/planning/sections/*.md` / `.shipwright/planning/<split>/sections/*.md`) has status ∈ {complete, completed, done} in `shipwright_build_config.json.sections`. SKIP when no plan material. |

**Spec category:** `shared/scripts/tools/verifiers/spec_checks.py`

| ID | Phase(s) | Default on Missing | Tier | Evidence Source |
|---|---|---|---|---|
| S1 | project | FAIL | 1 | `.shipwright/agent_docs/spec.md` exists, non-empty, ≥1 `## FR-...` heading (via `lib/spec_parser.count_fr_headings`). |
| S2 | iterate (medium+) | FAIL | 1 | `.shipwright/planning/iterate/<*run_id*>.md` present when `iterate_history[run_id].complexity` ∈ {medium, large}. SKIPs for trivial/small (R15). |
| S3 | iterate (medium+) | WARN (never FAIL — R17) | 2 | `.shipwright/planning/iterate/<*run_id*>-miniplan.md` present when complexity ≥ medium. SKIPs below medium. |
| S4 | iterate | WARN (never FAIL — R16) | 2 | Git-diff of `.shipwright/agent_docs/spec.md` over last 10 commits: removed FR ids must retain `status: deprecated`. SKIPs without git history. |
| S5 | project, iterate | WARN (never FAIL) | 2 | Every FR heading across `.shipwright/agent_docs/spec.md`, `.shipwright/planning/*/spec.md`, and `.shipwright/planning/iterate/*.md` has Description + Acceptance sections (via `lib/spec_parser.compute_fr_coherence`). |
| S6 | project | FAIL | 1 | `CLAUDE.md` exists at project root, non-empty. |
| S7 | project | WARN (never FAIL) | 2 | `CLAUDE.md` has a `## Structure` fenced code block (via `lib/drift_parsers.extract_structure_block`). |
| S8 | project | FAIL | 1 | `README.md` exists, non-empty. |
| S9 | iterate (type=feature + UI-facing diff) | WARN (never FAIL — R17) | 2 | `README.md` touched within the last 10 commits and the recent diff includes `webui/client/`, `frontend/`, `client/`, `web/`, `src/components/` or `mobile/`. SKIPs otherwise, and unless the audited `run_id` has an exact `iterate_history` entry (campaign and loop runs SKIP). |
| S10 | iterate (type ∈ {feature, bug, bugfix}) | WARN (never FAIL — R17) | 2 | `CLAUDE.md` touched recently when the last 10 commits add top-level directories missing from its Structure block. SKIPs otherwise. Same `run_id` precondition as S9. |

Tier-2 checks (W1, I4, T2, Q1, S3-S5, S7, S9, S10, Cmp1, D2) are never enforced.

#### Artifacts written

All under the gitignored `.shipwright/compliance/skill-compliance/` (never tracked, not in
`audit_staleness.DOC_REGISTRY`), rooted at `audit_root` (a live iterate writes into its worktree).
Aggregate rewrites serialise on `.shipwright/locks/phase-quality.lock`.

| File | Purpose | Retention |
|---|---|---|
| `…/skill-compliance/<phase>-<run_id>-<session_id>.json` | Per-run Finding JSON (atomic write) | GC → `archive/` after 90d |
| `…/skill-compliance/_report.md` | Last 10 runs, markdown | cap 10 |
| `…/skill-compliance/_findings.md` | Last 5 runs, SessionStart-Injection source (`capture_session_id`) | cap 5 |
| `…/skill-compliance/_dashboard.md` | Phase × category status matrix | overwritten each run |

Rollup consumers (`collect_in_scope_fails`, the `_dashboard_render` rewrites) read
`load_actionable_findings`, which drops snapshots whose `run_id` is `""` or `"unknown"`.

#### Which `run_id` an audit is keyed by (`phase_quality.resolve_run_id`)

Used by `audit_phase_quality_on_stop` and `audit_compliance_on_stop`:

| # | Source | Scope |
|---|---|---|
| 0 | `<main_root>/.shipwright/iterate_active/<session_id>.json` → `run_id` | **this session** |
| 1 | `shipwright_run_config.json` top-level `run_id` | project |
| 2 | latest `run_started` event in `shipwright_events.jsonl` | project |
| 3 | `SHIPWRIGHT_LOOP_ID` (+ `SHIPWRIGHT_LOOP_UNIT_ID`) | process (campaign) |
| 4 | the session id, else `"unknown"` | session |

- **Source 0** (the pointer written by `setup_iterate_worktree.py`, read via
  `worktree_isolation.read_run_pointer`) is honoured only when its `session_id` matches, its
  `worktree_path` is a live directory and its `run_id` is a non-empty, non-sentinel string; anything
  malformed falls through, never raises.
- The checks behind `unresolvable_run_id_skip` (S2, S3, W2, S9, S10) also need the run's own
  `iterates/<run_id>.json` in the audited tree (F5c writes it in the worktree).
- **Campaign wave:** all runners share `SHIPWRIGHT_LOOP_UNIT_ID="__campaign_wave__"` and one pointer
  file. Source 3 uses the per-unit worktree basename
  (`lib.campaign_wave.per_unit_worktree_identity`). `pointer_run_id` and `pointer_worktree_root`
  skip a pointer targeting a sibling unit (`_pointer_targets_a_different_wave_unit`) and refuse
  source 0 outright when the sentinel is set and the caller is not provably a per-unit worktree
  (`_in_wave_but_identity_unverifiable`); such a caller resolves to `SHIPWRIGHT_LOOP_ID` alone.
- **Pointer retirement:** when `deliver_pr.py` reaches DELIVERED or CLOSED it calls
  `lib.run_pointer_retirement.retire_run_pointer(main_root, run_id)`, removing every pointer with
  that `run_id` (best effort, never changes the exit code; not on `EXIT_NO_MERGER`/`EXIT_PENDING`).
  Decision record: `.shipwright/planning/adr/127-run-id-lifecycle-fixes.md`.
- Test of the redirect: `shared/tests/test_phase_quality_stop_hook_reachability_e2e.py`.

#### Hook order per plugin

- `project`, `design`, `plan`, `build`, `test`, `security`, `deploy`, `changelog`, `compliance`,
  `adopt`: `audit_phase_quality_on_stop` runs **before** `generate_handoff_on_stop`.
- `iterate`: `iterate_stop_finalize` → `audit_phase_quality_on_stop` → `write_terminal_marker`, so
  finalization evidence is on disk.

#### Enforcement flags
| Flag | Default | Effect |
|---|---|---|
| `SHIPWRIGHT_PHASE_QUALITY` | `1` (on) | Set to `0` to disable the hook entirely — the documented rollback lever |
| `SHIPWRIGHT_PHASE_QUALITY_MODE` | `audit_inject` (on) | Set to `audit_only` to opt out of SessionStart-Injection and keep findings dashboard-only. Default injects ≤5 Tier-1 FAILs. |
| `SHIPWRIGHT_ENFORCE_CRITICAL_GATES` | `0` | Orchestrator blocks on W5/W6/W7 FAIL |
| `SHIPWRIGHT_ENFORCE_ALL_FAILS` | `0` | Orchestrator blocks on any FAIL |
| `SHIPWRIGHT_SKIP_QUALITY_CHECK` | — | Comma-separated check ids to mark as SKIP (e.g. `C4,S9`) |
| `SHIPWRIGHT_AUDIT_OVERRIDE_REASON` | — | Required justification logged alongside a SKIP |

The library `shared/scripts/lib/phase_quality.py` holds the finding schema, the plugin→phase mapping
and the six category runners.

#### SessionStart injection

`capture_session_id.py` reads `…/skill-compliance/_findings.md` (`phase_quality.SUMMARY_PATH`) and
injects up to **5 Tier-1 FAILs** as `additionalContext`, unless
`SHIPWRIGHT_PHASE_QUALITY_MODE=audit_only`. Tier-2 ids are filtered out. It emits once per event
(`lib/event_once.py::claim_once`, TTL claim `.shipwright/.cache/sessionstart-<session_id>.claim`,
fail-open; a later resume/compact emits again). The env context and `CLAUDE_ENV_FILE` write still
run per invocation.

```
Session ends → Stop hook writes finding JSON + regenerates
                .shipwright/compliance/skill-compliance/_findings.md
                    ↓
Next session starts → capture_session_id.py reads summary file
                        ↓
  SHIPWRIGHT_PHASE_QUALITY_MODE == audit_only?
      │
      yes → no injection (explicit opt-out)
      no  → parse ≤ 5 Tier-1 FAILs → append to additionalContext (default)
```

#### Orchestrator critical gate

`plugins/shipwright-run/scripts/lib/orchestrator.py::update_step` turns a `W5`/`W6`/`W7` FAIL in the
newest finding JSON into an ask-level validation issue when `SHIPWRIGHT_ENFORCE_CRITICAL_GATES=1`
(default off).

```
update_step(step, status=complete)
    ↓
not force AND not standalone?
    ↓
validate_phase() → base validator issues
    ↓
SHIPWRIGHT_ENFORCE_CRITICAL_GATES == 1?
    │
    yes → load .shipwright/compliance/skill-compliance/<step>-*.json (newest)
          for each workflow finding with id ∈ {W5, W6, W7} AND status=FAIL
            AND tier != 2:
              append ask-level validation_issue with evidence+remediation
    no  → skip critical gate
    ↓
ask-level issues present?
    │
    yes → config.status = needs_validation, save, return (user-blocking)
    no  → mark step complete, advance pipeline
```

Only `W5`/`W6`/`W7` (plan external review, changelog tag, deploy smoke test) are in the
critical-gate allowlist. Tier-2 findings are never promoted.

### Phase context tool: `get_phase_context.py`

The phase-task lifecycle mutators (`claim_phase_task`, `complete_phase_task`, `mark_phase_failed`,
`freeze_splits`, `plan_next_phase`) are importable from
`plugins/shipwright-run/scripts/lib/phase_task_lifecycle.py` (re-exporting
`phase_task_{core,lookup,planning,recovery}.py`); only the master's loop calls them, and no
per-phase-session hook exists.

**Tools used by Step 0 of every phase skill:**
`shared/scripts/tools/get_phase_context.py --phase-task-id <id> --phase <phase>` returns
prerequisite paths, prior phase artifacts, and `runConditions` for the
phase to load explicitly.

#### Invocation mode (context loading — what every driven phase skill reads at startup)

The same tool is the **sole authority** on pipeline phase versus standalone run (logic:
`shared/scripts/lib/phase_invocation_mode.py`). The phase-runner's Step 0 and each skill's *Detect
Invocation Mode* step use its `mode`. **The dispatch token is the authority**; a skill must not read
run-config state to decide (enforced by
`integration-tests/test_phase_skill_invocation_mode_canon.py`).

| `mode` | Exit | When | Skill behaviour |
|---|---|---|---|
| `pipeline` | 0 | a valid, actionable `phaseTaskId` for THIS phase | Full pipeline integration; artifacts NOT marked standalone |
| `standalone` | 0 | **no token supplied** — the only standalone trigger | Skip pipeline state updates; mark artifacts `"mode": "standalone"`. If `requires_out_of_sequence_warning` is true, a driven run is live at `active_phases` → warn + ASK (gate `<phase>.out-of-sequence-continue`) |
| `error` | 2 | a token WAS supplied but is unresolvable / stale / terminal / wrong-phase / unreadable config | **STOP** and return `ok: false`. Never fall back to standalone — that is what stamps a driven run's artifacts standalone and deadlocks the pipeline |

A token is valid when the task exists in `phase_tasks[]`, its `phase` matches and its status is
`in_progress`. `phaseTaskId` is a correlation id, not an authorization capability.

Driven phases: `project`, `design`, `plan`, `build`, `test`, `changelog`, `deploy`. `security` is
not driven and detects its mode from the presence of `shipwright_project_config.json`.

### shipwright-run

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| SessionStart | — | `capture_session_id.py` (shared) | See Shared Hook section above |
| Stop | — | `generate_handoff_on_stop.py` (shared) | Writes `.shipwright/agent_docs/runtime/session_handoff.md`, and `.shipwright/agent_docs/session_handoff.md` for resume only where git neither tracks nor sees it (only over an absent file or its own unedited output, not in a campaign wave) |
| Stop | — | `master_stop_check.py` | **Observational** master Stop hook: prints pipeline status (in_progress / complete / failed) to stderr from `phase_tasks[]` and `run.status`; never mutates state. |

### shipwright-project

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| SessionStart | — | `capture_session_id.py` (shared) | See Shared Hook section above |
| Stop | — | `audit_phase_quality_on_stop.py` (shared) | Phase-quality audit (canon C1-C5 + T1/T2 traceability + Q1 ADR substance Tier-2 + S1 spec-has-FR, S5 FR-coherence Tier-2, S6 CLAUDE.md, S7 Structure-block Tier-2, S8 README) |
| Stop | — | `generate_handoff_on_stop.py` (shared) | Session handoff |

### shipwright-design

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| SessionStart | — | `capture_session_id.py` (shared) | See Shared Hook section above |
| Stop | — | `audit_phase_quality_on_stop.py` (shared) | Phase-quality audit (canon C1-C5 + D1/D2 workflow) |
| Stop | — | `generate_handoff_on_stop.py` (shared) | Session handoff |

### shipwright-plan

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| SessionStart | — | `capture_session_id.py` (shared) | See Shared Hook section above |
| SubagentStop | `shipwright-plan:section-writer` | `write-section-on-stop.py` | **Non-blocking fallback**: the section-writer writes its own file; the hook is a no-op when it exists, salvages from the transcript when missing, and never blocks (Step 7 `check-sections.py` gates). |
| Stop | — | `audit_phase_quality_on_stop.py` (shared) | Phase-quality audit (canon C1-C5 + W5 external-review marker + Q1 ADR substance, Tier-2) |
| Stop | — | `generate_handoff_on_stop.py` (shared) | Session handoff |

### shipwright-build

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| SessionStart | — | `capture_session_id.py` (shared) | See Shared Hook section above |
| SessionStart | — | `check_drift.py` | CLAUDE.md content drift (Structure block vs filesystem, Development `npm run` vs package.json) |
| PreToolUse | `Bash\|PowerShell` | `validate_command.sh` | Blocks forced pushes to main/master, `DROP DATABASE`, `git reset --hard` and `--no-verify` (see below) |
| SubagentStop | `shipwright-build:spec-reviewer` | `write-review-payload-on-stop.py --review-type spec` | Review-findings backstop: salvages the reviewer reply into `reviews.json` (see below) |
| SubagentStop | `shipwright-build:code-reviewer` | `write-review-payload-on-stop.py --review-type code` | Same backstop, for the code-reviewer pass. |
| SubagentStop | `shipwright-build:code-reviewer` | `cleanup-review-scratch-on-code-reviewer-failure.py` | Deletes the review diff scratch file when the reviewer returned no parseable review (see below) |
| SubagentStop | `shipwright-build:doubt-reviewer` | `write-review-payload-on-stop.py --review-type doubt` | Same backstop, for the doubt-reviewer pass. |
| PostToolUse | `Write\|Edit` | `check_destructive_migration.sh` | Warns on DROP/DELETE in .sql files without down.sql |
| PostToolUse | `Write\|Edit` | `check_secrets.sh` | Scans written files for API keys, tokens, passwords |
| PostToolUse | `Write\|Edit` | `check_file_size.py` | Non-blocking size nudge and per-session bloat marker writer (see below) |
| PostToolUse | — (catch-all) | `track_tool_calls.py` | Increments tool call counter for context pressure detection |
| Stop | — | `bloat_gate_on_stop.py` | Blocks completion on an anti-ratchet violation or a new size crossing outside the baseline (see below) |
| Stop | — | `audit_phase_quality_on_stop.py` (shared) | Phase-quality audit (canon C1-C5 + W1 TDD-order Tier-2 + I1-I4 infrastructure freshness + Q1/Q2 quality) |
| Stop | — | `generate_handoff_on_stop.py` (shared) | Session handoff (namespaced to `.shipwright/planning/handoffs/<loop_id>/` when `SHIPWRIGHT_LOOP_ID` set) |
| Stop | — | `check_documentation.py` | Verifies documentation artifacts are up to date |
| Stop | — | `write_terminal_marker.py` | Writes `.shipwright/runs/<loop_id>/<unit_id>/DONE` (no-op without loop env vars) |
| Stop | — | `track_context_cost.py` (shared) | Context-cost meter: writes `.shipwright/compliance/context-cost/<session_id>.json` (see below) |

#### `validate_command.sh` (command guard)

- A forced push is also caught when run by a command substitution inside quotes or fed to a shell on
  stdin. `git reset --hard` and `--no-verify` are blocked by `git_bypass_guard.py` (rule ids
  `never-reset-hard`, `never-no-verify`). Every block writes its reason to stderr.
- On by default. Reads `command_guard.enabled` from the project's `shipwright_iterate_config.json`
  (project from `CLAUDE_PROJECT_DIR`, else the hook's cwd), only when a command would be stopped or
  cannot be parsed; only a literal `false` switches these two rules off. `/shipwright-adopt`
  rewrites that config and drops the switch.
- Quoted text, option values and heredoc bodies are data (`shell_commands.py`). The interpreter is
  called directly (works without uv; a uv-managed one is the last candidate). If the guard cannot
  run, a coarse over-blocking check applies per simple command, without the off switch.
- `PowerShell` payloads are first rewritten to POSIX spellings by `powershell_guard.py`
  (`shared/scripts/lib/powershell_command.py`); if it cannot run, a coarse rewrite applies instead.
- A deny list over shell text, not a sandbox: git aliases, `core.hooksPath`/environment overrides,
  variable indirection, calls inside scripts, and in PowerShell `iex` pipelines, `cmd /c`,
  `Start-Process`, `pwsh -Command` are not seen. No delete rule (Claude Code checks critical
  removals itself).

#### Review backstops (`write-review-payload-on-stop.py`, scratch cleanup)

- Both are self-contained (no `lib.*` import: a second `lib` package exists in the build plugin) and never block.
- The payload hook reads the subagent transcript, extracts the `iterate-YYYY-MM-DD-...` run id and
  last reply, and calls `record_review_pass.py` only if `reviews.json` has no terminal record for
  that type. Root: the session root if it holds the run's `reviews.json`, else the one unit worktree
  in `loop_state.json` that does (`review_unit_root.py`), else it refuses.
- The scratch cleanup calls `review_scratch.py cleanup --run-id "$SHIPWRIGHT_SESSION_ID"` when the
  code-reviewer's reply is not a parseable payload; otherwise Step 6c owns cleanup.

#### Bloat marker and gate (`check_file_size.py`, `bloat_gate_on_stop.py`)

Both are registered in every plugin's `hooks.json`.

- Limits: 300 lines source/test, 400 runtime prompts (SKILL.md, CLAUDE.md, agents). A crossing
  prints a nudge and writes `<repo-root>/.shipwright/locks/bloat_pending.<key>.json` (atomic; writer
  in `lib/bloat_marker_write.py`).
- The root is `repo_root.main_repo_root_or(Path.cwd())`, never `Path.cwd()`.
- Key (`bloat_baseline.marker_key`, from `bloat_marker_key.py`): the stdin payload's `session_id`,
  else `SHIPWRIGHT_SESSION_ID`, else `unknown`, plus `.<agent_id>` (collision-free `~XX` escape)
  inside a subagent, so a subagent's in-flight marker never blocks the spawning session.
- The gate runs on `Stop` only, never `SubagentStop`: a subagent's own oversize edit is caught by
  its F0/F11 finalization. It re-measures at decision time, blocks only when a grandfathered file
  grew past its baseline `current` (rule in `anti_ratchet.py`) or a new file crossed the limit
  outside `shipwright_bloat_baseline.json`, and passes silently without a baseline file.

#### Context-cost meter (`track_context_cost.py`)

- Recomputes the whole transcript on every Stop (dedup by `requestId`, phase-tagged from the
  `iterate_phase_groups` marks, priced per token type incl. cache read/write TTL) and overwrites one
  JSON file. `track_tool_calls.py` keeps running beside it.
- Session id: stdin payload first, env var second (`context_cost_core.resolve_session_id`).
  Bash-invoked readers (`estimate_context_pressure.py --source context-cost`, default `toolcall`;
  the F5b fold) read the env var.
- An unknown model is never priced with another's rate: it counts in `unpriced_calls`, sets
  `cost_complete: false` and is listed in `unpriced_models`.
- Never blocks, prints nothing to stdout. F5b folds the figures into the `work_completed` event
  (`context_cost_core.fold_into_event`, first write wins) with `measured_through`/`measured_at`
  (they exclude F6-F12).
- Related non-hooks: `context_cost_statusline.py` (operator-wired), `context_cost_readiness.py`
  (autoCompactWindow and effort advisory).

### shipwright-test

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| SessionStart | — | `capture_session_id.py` (shared) | See Shared Hook section above |
| Stop | — | `audit_phase_quality_on_stop.py` (shared) | Phase-quality audit (canon C1-C5 + W4 coverage threshold + I2 test-evidence freshness) |
| Stop | — | `generate_handoff_on_stop.py` (shared) | Session handoff |

### shipwright-iterate

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| SessionStart | — | `capture_session_id.py` (shared) | See Shared Hook section above |
| SessionStart | — | `check_drift.py` | CLAUDE.md content drift (catches Shipwright-repo self-drift when iterating on Shipwright itself) |
| SessionStart | — | `import_github_findings.py` (shared) | Triage GitHub producer: throttled import of GitHub alerts, failed CI and failing PR checks into the triage log (see below) |
| SessionStart | — | `check_required_checks_hook.py` (shared) | Required-check drift producer (see below) |
| UserPromptSubmit | — | `codex_activation_mint.py` | Codex only: records whether this session is armed (see Codex gates below) |
| PreToolUse | — (catch-all) | `codex_pretooluse_gate.py` | Codex only: first-call gate requiring worktree setup |
| UserPromptSubmit | — | `iterate_worktree_gate.py` | Claude worktree gate: arm and release (see below) |
| PreToolUse | `Skill\|Write\|Edit\|MultiEdit\|NotebookEdit\|Bash\|PowerShell` | `iterate_worktree_gate.py` | Claude worktree gate: enforce |
| PreToolUse | `Bash` | `bare_python_stdin_guard.py` | Denies a `python -` that would wait on stdin forever (see below) |
| PreToolUse | `Agent\|Task` | `runner_spawn_guard.py` | Limits what a campaign `sub-iterate-runner` may spawn (see below) |
| PreToolUse | `Write\|Edit\|MultiEdit\|NotebookEdit\|Bash\|PowerShell` | `intent_confirmation_hook.py` | Intent confirmation guard: protects the record directory (see below) |
| PostToolUse | `AskUserQuestion` | `intent_confirmation_hook.py` | Intent confirmation record (see below) |
| Stop | — | `iterate_stop_guard.py` | Autonomous stop guard for `--autonomous` iterates (see below) |
| Stop | — | `campaign_stop_guard.py` | Autonomous campaign stop guard (see below) |
| Stop | — | `iterate_stop_finalize.py` | Shared handoff and fallback `finalize_iterate.py` (see below) |
| Stop | — | `audit_phase_quality_on_stop.py` (shared) | Phase-quality audit (canon C1-C5, W2/W3, I1-I4, T1/T2, Q1, S2-S5, S9, S10), after finalize; also keeps the phase-quality triage backlog (see below) |
| Stop | — | `audit_compliance_on_stop.py` (shared) | Compliance branch feedback only; see "Compliance backlog lifecycle authority". After phase quality, before the triage aggregator |
| Stop | — | `write_terminal_marker.py` | Writes `.shipwright/runs/<loop_id>/<unit_id>/DONE` (no-op without loop env vars) |
| Stop | — | `aggregate_triage_on_stop.py` (shared) | Regenerates the triage inbox view (see below); registered **last** |
| PostToolUse | `Write\|Edit\|Bash\|PowerShell` | `mark_implementation_span.py` (shared) | Iterate-timing backstop for the `implementation` span (see below) |

#### GitHub triage producer (`import_github_findings.py`)

- Throttled (default 6 h) `gh api` import into `.shipwright/triage.jsonl`; on idle main into the
  outbox. Fail-soft, always exit 0. See guide.md § 4.11.1.
- Action units: `gh-security:{owner}/{repo}` (code scanning + Dependabot roll-up), one card per
  critical/high finding `gh-security:{owner}/{repo}:{cs|art}:{rule}:{path}`
  (`github_triage/finding_units.py`), `gh-secrets:{owner}/{repo}`, `gh-ci:{workflow_id}`,
  `gh-prompt:{owner}/{repo}`, `gh-pr-ci:{pr_number}` (non-draft open PR with a failing hard-gate
  check; fetch in `shared/scripts/github_pr_api.py`).
- Without GHAS (`cs_alerts is None`) security findings come from the latest `shipwright-security`
  workflow artifact's `findings.json` ([security-ci-setup.md](security-ci-setup.md)); prompt risks
  (`prompt_risks.json`) are read on every run. The artifact is the latest fresh one, and the
  artifact feed never closes code-scanning cards.
- Each card has a `launchPayload` frozen at first append. Auto-resolve is per source
  (`githubResolved`; PR CI via `resolve_pr_ci`: `prChecksResolved`/`prMerged`/`prClosed`, skipped
  entirely if any PR fetch fails). Items of the old per-alert shape are migrated once
  (`schemaMigration`, gated per source, `github_triage/resolve.py`).
- The importer's own auto-close is not a durable decision for `gh-security:` items
  (`triage_defer.is_durable_decision`); a human dismissal holds.
- The throttle yields to a newer `security.yml` run than the last one seen (`securityRunId` in
  `github_import_state.json`). This repo's `security.yml` also runs on `push: [main]` (not in the
  adopt template).

#### Required-check drift producer (`check_required_checks_hook.py`)

- Wraps `shared/scripts/tools/check_required_checks.py`, which compares workflow check names with
  the contexts the host requires: `unenforced` (runs, gates nothing) and `phantom` (required, never
  reported). One triage follow-up per divergence; routed with `should_route_to_outbox`.
- Throttled (`.shipwright/required_checks_state.json`, 6 h,
  `SHIPWRIGHT_REQUIRED_CHECKS_THROTTLE_HOURS`). A timeout consumes the window; a producer that
  cannot start does not. `lastSuccess`/`unhealthySince` are tracked, and after `STALE_WINDOWS`
  windows (floor `STALE_FLOOR_DAYS`) one line says the check is not succeeding.
- Runs the producer as a captured, time-bounded subprocess (never imported) and always exits 0; only
  an undocumented exit or a start failure writes to stderr. No-op outside Shipwright projects.
  Registered in `shipwright-iterate` only; nothing dedupes it per event.

#### Codex gates (`codex_activation_mint.py`, `codex_pretooluse_gate.py`)

Both no-op unless `is_codex_runtime()`. Cooperative enforcement, not a security boundary; Codex
hosted tools bypass `PreToolUse`.

- Mint: parses the prompt with `lib.codex_envelope_grammar.parse()` and creates the activation
  record (`lib.codex_activation_record.mint()`, exclusive create), so only the session's first
  prompt decides `armed`.
- Gate: absent or unarmed record always allows. When armed, only the first eligible call is judged
  (then a `.consumed` marker allows everything). Allowed: a `Bash` call whose script basename is
  `setup_iterate_worktree.py`, alone or after `cd <path>` segments joined by `&&`/`;`; any `|`/`||`
  or other tool class is denied with the exact setup command. The match is by basename only, so a
  same-named script elsewhere satisfies it (accepted residual risk).

#### Claude worktree gate (`iterate_worktree_gate.py`)

- **Arm:** a `/shipwright-iterate[:iterate]` prompt or a `Skill` call naming `shipwright-iterate`
  writes `.shipwright/runtime/iterate-worktree-gate/<session>.json` (24 h TTL) and, while not
  isolated, injects the setup command with this session's `--session-id`. Not armed: already
  isolated, `--campaign` runs, Codex, non-Shipwright projects, or a project the skill would refuse
  (run config needs `status: complete`, a non-empty `iterate_history` or a non-empty `adoption`).
- **Release:** a user prompt that is exactly `iterate gate off`; a new `/shipwright-iterate` arms it again.
- **Enforce:** on an armed, non-isolated session it denies write tools targeting the main checkout
  (outside `.worktrees/`) and every shell command not allowlisted by
  `iterate_worktree_gate_policy.py`: the setup call (optionally with `SHIPWRIGHT_*=` prefixes, in
  PowerShell also `$env:SHIPWRIGHT_*=`, and `2>&1`), read-only programs, non-creating `git` forms
  (`fetch`, `-c`, `worktree remove`/`prune`, `branch -D` denied), `list_iterate_branches.py`,
  `main_health.py`, `classify_*.py`, `record_review_pass.py show`. Pipes (also `|&`), a bare `&`,
  redirection (also `&>`, `>|`), `;(`, `$(…)`, backticks, newlines and composite punctuation block.
- Isolated = cwd in a linked worktree or the session's run pointer names one. The first time an
  armed session is seen isolated the marker is released for good. Never-armed sessions cost no git
  process.
- Fail-open on errors, non-git dirs, stale or corrupt markers, cwd outside the repo, or
  `SHIPWRIGHT_ITERATE_WORKTREE_GATE=off`. State: `iterate_worktree_gate_state.py`.
  `test_skill_pre_setup_scripts_are_allowlisted` fails CI if SKILL.md gains an unknown pre-setup
  script.

#### `bare_python_stdin_guard.py`

Denies a Bash `python -` with no heredoc, pipe or `<`, or with an unclosed, empty or whitespace-only
heredoc body. Quoted text and heredoc bodies are blanked first; closed non-empty heredocs and
`-c`/`-m` pass; a variable as interpreter is missed. Fail-open; `SHIPWRIGHT_BARE_PYTHON_GUARD=off`
lifts it.

#### `runner_spawn_guard.py`

A `sub-iterate-runner` may spawn only `architecture-internal-reviewer`, `opus-plan-reviewer`,
`spec-reviewer`, `code-reviewer`, `doubt-reviewer` (prefix `shipwright-*:` ignored; a missing
`subagent_type` is denied), plus `panel-voice` for the panel unit Tq of a conversion campaign (cap
500, one per candidate). A 4th spawn of one other type per runner is denied (counts in
`.shipwright/runtime/runner-spawns/<agent_id>.json`). Recognised from `agent_id` + `agent_type`;
others are untouched. Fail-open; `SHIPWRIGHT_RUNNER_SPAWN_GUARD=off`. Cooperative enforcement, not
an adversarial boundary.

#### Intent confirmation hook (`intent_confirmation_hook.py`)

Registered in `shipwright-iterate` only; fail-open (also without `intent.md`); not available under
Codex (elements stay `assumption`).

- **Guard (PreToolUse):** denies writes under `.shipwright/intent-confirmations.d/` by write tools,
  redirection or a write verb in a shell command (such as `rm`, `mv`, `cp`, `tee`, `Set-Content`,
  `sed -i`, `git checkout|restore|reset`); reads, `git add` and commit messages pass. A best-effort
  pattern match, not a sandbox: a path built from a variable passes. `AskUserQuestion` is not
  matched.
- **Record (PostToolUse):** for each question whose header starts `Intent` or that carries a `Stand`
  digest line, re-parses `intent.md` and appends one chained record to
  `.shipwright/intent-confirmations.d/<session_id>.<worktree>.jsonl`, deduplicated by `tool_use_id`
  under a lock (`lib/intent_confirm_lock.py`): a stale-lock takeover is serialized by a guard file,
  re-checks the lock's inode and mtime token and releases only a lock that is still its own; a
  crashed taker's guard is dropped after 2 s. Known limit: two branches with the same worktree
  folder name and session would still collide at merge. A response without an answers dict records
  nothing, and the question builder CLI refuses a note the recorder would refuse. Fields:
  `ts, session_id, tool_use_id, question_index, group, doc_digest, verified, verify_note, mode, answer_label, other_text, action, dwell_s, elements[{id, sha256, draft_sha256, selected?}], question_sha256, writer, prev_record_sha256`.
  `dwell_s` comes from the transcript and is never gated on. Writer `intent_confirmation_hook/2`;
  older records read as unverified at F11.
- **Payload:** read as bytes and decoded strictly as UTF-8; otherwise nothing is recorded, with a
  stderr note (also when built records were not appended).
- **Verification** (`lib/intent_recompute.py`): the expected question is rebuilt from `intent.md`,
  the committed German sidecar `.shipwright/planning/intent.de.json` (read at HEAD) and the Stand
  line; question text, header, `multiSelect` (non-goals only), every option label and description
  must be equal, with no extra keys or preview (`recompute mismatch in <field>`). `verified`
  additionally needs the element lines and digest to equal the file (a CAP hashes name and text); an
  unparseable `intent.md` is never verified; answers map to accept / reject / edit through
  `lib/intent_confirmation.LABELS` (free text = edit; single-select needs a reject label).
- **Whole call:** every record is unverified if any question of the call is not a recomputed
  confirmation question, the response has extra keys, annotations or a differing `questions` list,
  the `product` name is not a short name (at most 60 characters, 5 words, no sentence punctuation),
  or a change question carries notes (for its neighbours). Records naming the same element twice are
  unverified. A change question's information lines must be the builder's labelled lines.
- Without a preview in the payload a question confirms nothing (the `mode: digest_only` fallback is
  dormant while `PREVIEWS_IN_PAYLOAD` is true).
- **Which tree** (`lib/intent_active_root.py`): the session's run pointer decides; it must name this
  session and a linked worktree under `.worktrees`, else nothing is recorded (also for a pointer to
  main or to a finished run). No pointer means the cwd tree. In a campaign wave a sibling's pointer
  never redirects a unit's answer, and a wave caller that cannot prove which unit it is records
  nothing.

#### Autonomous stop guard (`iterate_stop_guard.py`)

- Blocks a Stop, naming the next unfinished phase, while the session's latest iterate invocation is
  `--autonomous` (read from the transcript's command or `Skill` call) and its run pointer is live
  (retired by `deliver_pr.py` at MERGED/CLOSED). The bloat gate's reason and this one can both reach
  the agent. It is registered without an `if:` filter (never put one on a Stop hook), and its bounds
  are its own counters, not `stop_hook_active`, which is true on every Stop after the first block.
- Allows the Stop after a recorded hard blocker (`shared/scripts/tools/record_hard_blocker.py`,
  state `.shipwright/runtime/iterate-stop-guard/<run_id>.json`, printed to stderr), after 3
  consecutive blocks without a tool call, after 40 blocks per run, while a background task is
  unfinished (2 h agent / 30 min shell; persistent monitors excluded; a finished agent woken by
  `SendMessage` counts again), or when the run's PR is MERGED after the run started (one
  `gh pr list --head` per 2 min; `SHIPWRIGHT_ITERATE_STOP_GUARD_GH=0` skips; a `gh` failure keeps
  blocking).
- No-op for interactive iterates, loop units (`SHIPWRIGHT_LOOP_ID`) and internal errors. Kill switch
  `SHIPWRIGHT_ITERATE_STOP_GUARD=0`.

#### Campaign stop guard (`campaign_stop_guard.py`)

- **Ownership:** the `campaign-*` worktree whose `campaign_session.lock.json` names this session
  (via run pointer or scan; a pointer naming a plain run is left to the standalone guard). No lock:
  stands down (`ownership-lost` is logged if it vanished before `finalize`).
- **Over** only when `loop_state.json` is `finalized` and every unit is terminal. Open = not
  merged/failed/held (a legacy `complete` counts as open); `escalated` waits for a person. All units
  done but not finalized: blocked ("run step 4 and release the lock"). A `gate_hold` is allowed as
  `operator-gate`.
- An open unit with nothing running is blocked and the next step is named. A live background task
  lets the Stop through (own first-seen clock per task; shell 30 min, agent 8 h then "check its
  state"; persistent monitors never count). An expired task is asked about even while another is
  live, then re-arms.
- Every allowed stop has one reason from `STOP_REASONS` (`campaign-terminal`, `campaign-stalled`,
  `recorded-blocker`, `operator-gate`, `waiting-background`, `continuation-bound`,
  `ownership-stale`, `state-unreadable`, `ownership-lost`, `fail-open`), appended to
  `.shipwright/runtime/campaign-stop-guard/<campaign>.log.jsonl` (newest 200). Counters restart on a
  new `loop_id` or owning session (a previous session's blocker is cleared then, unless recorded
  after its last Stop: that one survives once). Releases by a self-recorded blocker are counted
  (`honoured`).
- **Bounds:** 3 consecutive blocks without progress (no tool call and no unit-status change), 40 per
  stretch of work (reset when a unit becomes terminal). A lock untouched for 2 h with nothing
  running is asked about once, then `ownership-stale`. A merge-timeout hold is reconciled before a
  stalled stop.
- **Blocker:** `record_hard_blocker.py --campaign campaign-<slug>` (refused for a non-owner session;
  codes include `action-denied`, `resource-limit`); a single unit's problem uses `--run-id`. It ends
  when work resumes; operator-bound codes (`abandoned-by-operator`, `admin-merge-required`,
  `operator-only-decision`, `action-denied`, `credential-missing`, `non-converging-delivery`) end
  only on a unit-status change plus work, or `--clear`.
- Fail-open and recorded; repeated fail-opens are named on stderr and in the log. Kill switch
  `SHIPWRIGHT_CAMPAIGN_STOP_GUARD=0` (read before any I/O, not logged, not named in the block
  message).

#### Fallback finalize, phase-quality backlog, triage view, timing backstop

- **`iterate_stop_finalize.py`:** resolves the session's worktree via the run pointer, skips if
  `finalize_iterate.py` already ran. Its fallback has no `event_extras`, so the FR gate rejects the
  `work_completed` write (`FinalizeGateError`, logged, nothing recorded): an iterate must run F5b
  itself.
- **Phase-quality backlog** (`phase_quality.emit_phase_quality_backlog`): one rolling item
  `phaseQuality:backlog:<sig>` over the latest in-scope FAILs per engaged phase (`phase_is_engaged`,
  fail-open); stale signatures are dismissed (`phaseQualityRefreshed`), all when clear
  (`phaseQualityResolved`). The hook also rewrites FAIL → SKIP (`provenance="not-engaged"`) for
  unengaged phases. See guide.md § 4.11.
- **`aggregate_triage_on_stop.py`:** renders `.shipwright/triage.jsonl` into
  `.shipwright/agent_docs/runtime/`, and into `.shipwright/agent_docs/triage_inbox.md` only where
  git neither tracks nor sees it and the file is absent or its own unedited output. No
  `additionalContext`. A non-empty `launchPayload` renders as a fenced block; a `source=github` item
  without one gets a visible placeholder.
- **`mark_implementation_span.py`:** in an active iterate, starts `implementation` at the first
  `Write`/`Edit` outside `.shipwright/`, and ends it (starting `review`/`self_review`) at the first
  `record_review_pass.py record --review-type self --status completed`. First wins; never blocks;
  iterate plugin only.

#### B1a worktree isolation (unconditional)

- Every `/shipwright-iterate` run has its own worktree, branch and PR. At startup, before any
  artifact write, `shared/scripts/tools/setup_iterate_worktree.py` detects main repo versus
  worktree; from main it runs `git fetch origin`,
  `git worktree add .worktrees/<slug> -b iterate/<slug> origin/<default>`, snapshots the main tree
  and writes the run pointer `.shipwright/iterate_active/<session-id>.json`.
- It also stamps the `scope` phase-timing mark (`lib.iterate_phase_groups.append_mark`, first wins),
  the run's wall-clock denominator for `iterate_throughput_stats`.
- F0/F11 leak guard `shared/scripts/checks/check_iterate_isolation.py` fails closed if the run is
  not in a worktree or leaked changes into the main tree (snapshot diff). No hook is registered.
- B1 classifies `iterate/*` branches with `list_iterate_branches.py` (`stale`/`locked`) for the resume menu.

#### B1a step 4.5: opportunistic FR Layers promotion

- Right after the worktree is cut, **before** the canon self-heal, the outbox sweep and the
  main-tree snapshot (so no unrelated commit enters the promotion PR), `setup_iterate_worktree.py`
  calls `lib/layer_promotion_sweep.run_layer_promotion_sweep` on the new `HEAD` (= freshly fetched
  `origin/<default>`), which runs `tools/promote_required_layers.py` (predicate in its docstring).
- A promotion never lands on `iterate/<slug>`: the written specs and
  `.shipwright/compliance/layer_promotion_ledger.json` are committed, pushed to
  `chore/layer-promotion-<sha12>`, opened as their own PR
  (`lib/layer_promotion_delivery.deliver_as_own_pr`), and the worktree is reset to its previous
  `HEAD`. Auto-merge is **not** armed (the PR gets no review cascade; a human merges it). Every `gh`
  call pins `--repo` (`repo_identity.resolve_repo_identity`; falls back to `gh` inference when
  origin is not github.com).
- Advisory specs are never promoted: `lib/layer_promotion_policy.is_advisory_spec` skips every FR of
  a `01-adopted` split (`advisory_spec_never_promoted`).
- Never a gate and never fails iterate setup: missing manifest, no network, `gh` auth failure,
  unconfirmed evidence, an open promotion PR or `SHIPWRIGHT_ITERATE_NO_FETCH=1` give
  `skipped`/`no_change`/`not_delivered`. Only `delivered`, `not_delivered`, `error` or an escalation
  reach `sweep_warnings()`.
- **`rollback_failed`** (unreadable pre-state or failing reset) is reported in `warnings[]`; the
  agent must drop the stray top commit before continuing (SKILL.md §B1a), and setup then skips the
  canon self-heal and outbox sweep so nothing buries that commit. The untracked-file cleanup uses
  `--literal-pathspecs`.
- Result shape: `lib/layer_promotion_sweep_result.py`. Tests: `test_layer_promotion_sweep.py`,
  `test_layer_promotion_delivery.py`, `test_setup_iterate_worktree_sweeps.py`.

#### B1b shared-branch health (`main_health.py`)

- Read right after B1a and again at F11 before auto-merge is armed (SKILL.md §B1b,
  `references/F11.md`; pinned by `test_main_repair_hooks.py`). Read-only, no hook; one `gh run list`
  call when green. Repair procedure: `references/main-repair.md`.
- Under the drops layout with 150 or more open drop files
  (`lib/events_open_warning.OPEN_FILES_WARN_THRESHOLD`) it prints one advisory `WARN` on stderr (the
  exit code is unchanged; the legacy layout is silent), which says the next release folds the old
  files, files under 14 days stay open, and an operator on main can run `fold_events.py fold` now;
  F0 prints the same through `main_health.py --events-warning-only` (no `gh`, exit 0). An iterate
  never folds.

#### Campaign worktree

- A `--campaign --autonomous` orchestrator mints one worktree per campaign slug
  (`.worktrees/campaign-<slug>` on `iterate/campaign-<slug>`, created by
  `setup_iterate_worktree.py`) at loop step 0 and re-enters it on resume. That is the orchestrator's
  `project_root`; each unit's runner gets its own per-unit worktree as `project_root`
  (`setup_unit_worktree.py`).
- `shared/scripts/checks/check_worktree_location.py`
  (`lib.worktree_location.worktree_location_error`) runs at step 3c before every spawn (STRICT-STOP
  on failure) and as the runner's Step 1.0. It is not the leak guard (`check_iterate_isolation.py`),
  which a campaign sub-iterate has no snapshot for. The campaign slug is handed to the runner as its
  own brief field, not re-derived from the campaign path.
- `sub-iterate-runner.md` uses `git -C "{project_root}"` for every git call.

**Session lock** (`shared/scripts/checks/check_campaign_session_lock.py`, `lib.campaign_session_lock`):

- Step 0 runs the identity check `&&`-joined with `acquire`; either failing aborts. `touch` renews
  it every loop iteration (3a) and before `gh pr checks --watch` (3g).
- A `touch` failure distinguishes "no lock held" (acquire first) from "another session holds it".
  The latter is **LOCK-LOST**: stop immediately and do not run Finalize or write shared state. Step
  4 releases the lock first.
- Heartbeat only: another session may reclaim after `DEFAULT_STALE_AFTER_SECONDS` (2 h); the same
  `SHIPWRIGHT_SESSION_ID` always succeeds.
- **Known gap:** the runner Task and the CI watch are not heartbeated and can outlast the threshold
  (`references/campaign-worktree.md`).

**Worktree identity:** both call sites pass `--campaign-slug`, requiring the resolved path to be
exactly `<main_root>/.worktrees/campaign-<slug>` (not a branch or basename match). Omitting it
degrades to location only, shown by `identity_checked: false` in the JSON.

**What the health check adds to iterate's context loading:** the shared branch's CI state is read at
startup, and a run may first open a repair PR `iterate/fix-main-<sha12>`. That branch name is the
atomic claim, and the same grammar gates `ci.yml`'s "Repair-PR safety" step, which runs
`check_repair_safety.py` from the PR's **base** revision.

Exit codes: `0` green · `2` red · `3` running · `4` unknown · `5` escalate (a finding-class workflow
is red: a triage card, no auto-repair). `4` is never treated as `0` and is reported in the F12
summary. Only `ci.yml` decides health; `security.yml`, `codeql.yml` and `bloat-check.yml` findings
go to a triage card, not an automated fix.

### shipwright-changelog

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| SessionStart | — | `capture_session_id.py` (shared) | See Shared Hook section above |
| Stop | — | `audit_phase_quality_on_stop.py` (shared) | Phase-quality audit (canon C1-C5 + W6 git-tag existence + I3 change-history freshness) |
| Stop | — | `audit_compliance_on_stop.py` (shared) | Compliance branch feedback only (see "Compliance backlog lifecycle authority"); after phase quality; idempotent, non-blocking. |
| Stop | — | `generate_handoff_on_stop.py` (shared) | Session handoff |
| PreToolUse | `Bash\|PowerShell` | `release_guard.py` | **Release-in-progress guard** (see below) |

#### Release guard (`scripts/hooks/release_guard.py`, parser `release_guard_commands.py`)

Denies an outward release action while a release is in progress and its record for HEAD is missing:
pushing a tag or the trunk, `gh pr merge`, `gh release create`.

- **Active only** when `release_run.json` (git directory, written by `release.py prepare`) exists
  for this root, is under 48 h old (30 days while `waiting_for_merge`) and `v<version>` is not on
  `origin`. An `origin` that cannot be asked keeps the deny.
- **Counts as a tag push:** `--tags`, `--follow-tags`, `refs/tags/...`, a `v1.2.3`-shaped name or an
  existing local tag. **Trunk push:** a trunk named (also `@`, a glob, `src:<trunk>`),
  `--all`/`--mirror`, or no refspec/`HEAD` while on the trunk. Trunks come from the run state
  (`release_trunks.py`: stored default branch, `main`, `develop`, `master` when the default was a
  fallback; a state without trunk facts means `main`, `master`, `develop`). The hook never asks the
  remote for the trunk.
- A trunk glob that matches any trunk name counts. On the trunk, a push such as
  `HEAD:refs/tags/v1.2.3`, or a `:` refspec beside a tag, is also judged by HEAD. A push that names
  no remote asks `branch.<b>.pushRemote`, `remote.pushDefault`, the branch's remote, then `origin`.
- `git -C <path>` and `cd`/`pushd`/`Set-Location` aim the check (Git-Bash `/c/...` paths are mapped).
- **`gh pr merge`** is held only for the release's own branch, PR URL or number (every merge before
  `record-event`; a `gh pr merge` without an argument on the release branch counts); `-R`/`--repo`
  for another repository passes.
- **Allows** only when `.shipwright/runtime/release_state.json` matches the version and the judged
  commit is its commit, descends from it through event-only commits (checked commit by commit;
  `release_descent.py`; an empty commit, a revert pair, a rename out of another path and a merge
  commit are not event-only), or is the record's proven merge commit (`published_commit`,
  `merged_via`, `proof`; `release_merge_proof.py`). Otherwise `permissionDecision: deny` naming the
  missing step.
- **What is judged:** a tag-only push and `gh release create` by the tag's commit; a trunk push and
  `gh pr merge` by HEAD; also every explicit source pushed to a trunk, every local trunk or tag the
  push would send that the destination remote does not hold, and a rebuilt tag source.
- Cooperative enforcement, not a security boundary. Quoted text and heredoc bodies are data. After
  `popd` or `cd $var` the directory is unknown and the command passes. Git runs with prompts off and
  short timeouts.
- Fail-open on its own parsing or state-locating errors; once a release is active, an error while
  judging denies. `SHIPWRIGHT_RELEASE_GUARD=off` lifts it.
- **Known misses:** run state is per worktree; a declined `prepare` keeps denying trunk pushes for
  up to 48 h; `gh pr merge <number>` from another branch is judged against local HEAD;
  `bash -c`/`eval`, variables or substitutions, `push.followTags`, `gh release edit`, an unbalanced
  quote, a bare tag pattern such as `'v*'`, and another named tag (judged by the release tag).
- Tests: `tests/test_release_guard*.py`, `tests/test_release_merge_proof*.py`,
  `integration-tests/test_changelog_release_guard_hook.py`.

### Release CLI (`plugins/shipwright-changelog/scripts/release.py`)

One call per step, JSON on stdout, the tool's exit code. `SKILL.md` writes no run state; the only
writer is `close-phase`, and no prose line names `update-step`. Run's `orchestrator.py` path is one
constant (`lib/release_paths.py`).

**`prepare`** (setup Steps A-3 through `lib/release_*.py`): `get_phase_context.py` (exit 2 =
`mode_error`), `setup-changelog.py`, `resolve_gate_policy.py --phase changelog --list`,
`git_utils.py parse-commits`.

- Reads `shipwright_run_config.json` (`autonomy`), `shared/config/gate_catalog.json` (the one source
  of the gate policy), `docs/migrations/*.md` (upgrade notes) and `CHANGELOG.md`.
- Answers `gates` (`version`, `preview`, `out_of_sequence`: `auto` or `ask`), release date and run
  id, `upgrade_notes` (written only when no question is open) and `trunk`: the default branch from
  `git ls-remote --symref origin HEAD` (no prompt, 30 s), else `origin/HEAD`, else `main`, with
  `trunk_source` and `on_trunk`. `SKILL.md` Step 7 branches on `on_trunk`; the default branch is the
  PR base.
- Keeps the bytes of every `CHANGELOG-unreleased.d/` file; `release.py cancel` writes back each one
  an Edit changed (refused after the real `aggregate`).

**`aggregate`:** the preview passes `--dry-run` and never `--fail-if-empty`; the real run always
passes `--fail-if-empty`, then runs `aggregate_decisions.py`, using the stored date. Run state is
written only after a successful real run; `cancel` never deletes a new file.

**`sync`** (Steps 5.3-5.5): `fold_events_for_release.py`, `sync_release_manifests.py --stage`,
`refresh_compliance_docs.py --stage --release`; stops on a non-`ok` manifest or evidence status.

**`commit-and-tag`** (Step 6): explicit pathspec, `git commit -- <paths>` first, `HEAD` read after
the commit, both `--verify-commit` runs on it, tag only when all steps exit 0, plus the
tag/CHANGELOG check (a mismatch removes the local tag) and `release_state.json`. The pathspec holds
only paths git knows, plus deletions of consumed drops and the event files of Step 5.5. Files under
`decision-drops/` or `.shipwright/planning/adr/` and edits to a named file count as the release's. A
change outside the pathspec stops with `unrelated_changes`.

**`record-event`** (Step 7): record, stage, commit only event paths, push the head on a feature
branch only; stops at the first failure.

**`push-tag` decides, never pushes:** `status` is `ok` (with the literal `line`),
`waiting_for_merge` or `refused` with a `reason`. A user name or token in a remote URL never reaches
the JSON answer. `prepare`, `record-event` and `push-tag` use the release guard's additive trunk
rule (`release_trunks.py`: the default branch, `main`, `develop`, and `master` while the default is
unknown).

- Feature branch: `git push origin refs/tags/vX` only, and `waiting_for_merge` (exit 1) until the
  release commit is on the PR base on origin (hand and driven releases alike). Trunk:
  `git push --atomic origin <trunk> refs/tags/vX`, only while HEAD is the release commit or an
  event-only descendant.
- After a squash or rebase merge it proves the merge commit (`lib/release_publish.py`: PR head is
  the release or its event commit, merge commit on the freshly fetched base, same tree, directly on
  a base the head held), writes `published_commit`, `merged_via`, `proof` and moves the local tag
  there only while origin has no such tag.
- Refusals write nothing: `merge_commit_unknown`, `merge_commit_changed`, `pr_base_changed`,
  `pr_head_not_the_release`, `merge_commit_not_on_base`, `tag_on_origin_not_the_merge_commit`,
  `foreign_commits_on_base` (lists them and their changelog drops). Git errors after the fetch are
  the retryable `merge_state_unknown`.

**`merge-ready` decides the autonomous merge, never runs it** (`lib/release_merge.py`).

- Only a hand-invoked `autonomous`/`unattended` release from a feature branch whose HEAD is on the
  release branch and is the release (or its event commit) and equals the open PR's head gets
  `gh pr merge <pr_url> --<method> --match-head-commit <head> --delete-branch`.
- `pr_url` must be a plain `https://<host>/<owner>/<repo>/pull/<n>` link in origin's push repository
  (`pr_url_not_a_link`, `pr_repo_not_origin`; `base_not_recorded`). Method from `gh repo view`:
  merge commit if allowed, else squash, else rebase (the repository's merge settings are read, never
  changed; the base is fetched from the push URL). Before squash/rebase the base must be an ancestor
  of the head, else `base_moved` (restart; no automatic update).
- Other refusals: `merge_left_to_a_person`, `driven_run_never_merges`, `repo_settings_unknown`,
  `base_state_unknown`, …; an unusable `gh` test seam is `gh_unavailable` here, in `push-tag` and
  the CLI.

**`close-phase`:** the phase-complete writes (see the write matrix), then `lib/release_verify.py`
(read-only: tag local and on origin on the release or proven merge commit, CHANGELOG matches tag,
`phase_completed` committed, no decision drop left, PR state fits the mode, release page present or
skipped with reason; a failed check exits 1) and the closing summary with a one-line status. The tag
line says "pushed" only when seen on origin.

- `pr_closed_unmerged` is cleared when the host says the PR is open or merged, and by a successful
  `close-phase`. A driven `prepare` lifts its stop once origin holds `v<version>` on the release (or
  proven merge) commit on the base; without a run id it stops `waiting_release_owner_unknown`.
- Flow rules: from a feature branch only the tag is pushed; no tag or release page before the PR is
  merged; a failed `gh pr create`, rejected push or refused tag push stops the release. A tag pushed
  without the merge keeps a driven release stopped.
- `open-pr` and `publish_release_notes.py` stay literal commands in `SKILL.md`, and so do the push
  and merge lines, so the guard sees them. `checks/verify_release_tag.py` uses
  `changelog_checks.check_release_tag`.

**Test seams of the release path** (read only by `shared/scripts/release_seams.py`).
`SHIPWRIGHT_TEST_*` variables are inert when unset or empty; a malformed value is refused loudly; a
prefix leading with the real `gh` is malformed. Other `SHIPWRIGHT_TEST_*` variables belong to other
plugins.

| Variable | Effect |
|---|---|
| `SHIPWRIGHT_TEST_GH_ARGV_PREFIX` | JSON array of strings (interpreter plus stub script). Replaces the leading `gh` of every `gh` call in `checks/setup-changelog.py` and `tools/create_github_release.py`. An argv prefix, because on Windows `gh` is spawned as `["gh", ...]` and a `.cmd` shim cannot be. |
| `SHIPWRIGHT_TEST_CONDENSE_FIXTURE_MODEL` | `ok` or `bad-shape`. `condense_release_notes.py` returns fixed fixture text (`via: fixture`) instead of calling a model; `ok` passes the notes shape check, `bad-shape` fails it. |

**Publish guard.** `create_github_release.py` refuses notes containing the fixture marker, or any
notes while `SHIPWRIGHT_TEST_CONDENSE_FIXTURE_MODEL` is set, unless `SHIPWRIGHT_TEST_GH_ARGV_PREFIX`
is set too (`reason: fixture_notes_refused:...`). Offline proof:
`shared/tests/test_release_offline_proof.py`.

### Release test harnesses, golden traces and the conversion check

**Golden-trace harness** (`shared/testkit/`, stdlib only):

- `release_scratch.py` builds a scratch project with a bare `origin` and an allowlisted environment
  (no API key, `GIT_ALLOW_PROTOCOL=file`, `gh` pointed at `gh_stub.py`; a secret-shaped name fails
  the build; no `SHIPWRIGHT_ROOT`). `gh_stub.py` states its fidelity limits in its docstring.
- `golden_trace.py` records commits, refs, status, whitelisted output and the argv log in normalized
  form, defines the driver interface and checks the freeze.
- The freeze test (`plugins/shipwright-changelog/tests/golden/`): no lock file means unfrozen. A
  test cannot stop a diff that re-pins a trace or weakens the checker, so CODEOWNERS or
  sensitive-path review must cover all `REQUIRED` files of `test_trace_freeze.py`.

**Run harness** (`shared/testkit/runscenario.py`, `fullrun_*.py`): builds a throw-away project for a
model run and compares its trace with the replay; `launch` is refused; `dry` replays without a model
(`shared/tests/test_fullrun_dry.py`). Procedure and refused scenarios: `docs/harness-model-runs.md`.

**Scenarios and replay driver** (changelog `tests/golden/`):

- `driver_replay.py` runs the release one step at a time; each command cites a line of the pinned
  `SKILL.md` copy (`pinned_prose/*.pin`, `replay_commands.py` `CITES`; `NOT_REPLAYED` lists the
  rest). `driver_cli.py` drives the same scenarios through `release.py` and `test_driver_cli.py`
  compares the traces.
- `scenarios_*.py` define S1-S19 and variants; `oracle.py` restates FR-01.09 without importing the
  tools it judges; `scenario_index.py` checks that every FR-01.09 AC is judged and asserted;
  `test_seeded_regressions.py` seeds three regressions.
- Traces `<id>[.<layout>].trace.json` are rewritten only with `SHIPWRIGHT_GOLDEN_REGEN=1`. They
  record where the prose disagrees with its ACs and do not endorse it. Need `bash`, `git`, a warm
  `uv` cache (`UV_OFFLINE=1`).

**Promise tests:** `test_promise_aggregate.py` and `test_promise_release.py` hold one test per
FR-01.09 AC01-AC16 (AC11 only the aggregation half; recorded gap), through the driver interface,
naming no module or `SKILL.md` block, each with its `covers` tag. `promise_list.json` lists the
promises (statuses `passing`, `failing`, `dangling`, `proposed`, `not-run`, `gap`); `scenarios.json`
holds three judgement questions, not run; `test_promises_meta.py` checks them.
`shared/testkit/promise_hash.py` fingerprints a test's normalized AST with all helpers, fixtures and
marks it uses (ignoring formatting, comments, docstrings, import order and `covers`);
`promise_lock.py` keys entries `path::name`, stores AC ids (resolved through `## AC-Move-Map`) and
fails on a missing name.

**Conversion check** (`shared/scripts/tools/check_plugin_conversion.py`, registry
`shared/config/plugin_conversion.json`; run by an operator, not a hook or CI step):

- Static: the removed prose items are gone, the required mechanisms exist, the prose calls every
  `release.py` subcommand, `trace.json` equals the promise list.
- `--bundle` builds the Codex bundle and starts every cited script; `--verify-local` runs
  `scripts/verify_local.py`; `--junit FILE` requires every `passing` promise test, the freeze test
  and the seeded regressions to have run and passed.
- Also registers `shipwright-grade` (`required` tests, four seeded regressions in
  `test_seeded_regressions.py`; report via
  `uv run --extra dev python -m pytest tests --junitxml=FILE`). Exports under
  `.shipwright/planning/campaigns/`.
- Without `golden.lock.json` the freeze sentinel passes.

**The lock** (`uv run shared/testkit/golden_lock.py --plugin <name>` or `--golden-dir`):

- Writes `promise.lock.json` (test → AC ids + fingerprint) and `golden.lock.json` (sha256 of traces,
  every `REQUIRED` file and `golden_trace.py`), byte-stable.
- The operator commits the golden lock file. Changing an existing lock needs `--repin` (which
  empties `approved_deltas.json`); `--promise-only --repin` prints the sha256 pair for its approved
  delta; `--check` writes nothing and exits 1 unless the freeze holds.
- `test_trace_freeze.py` fails on a stale promise lock. `REQUIRED` includes the pinned prose, the
  changelog `pyproject.toml` and the live `SKILL.md` with its references, so editing them needs an
  approved delta.

### shipwright-deploy

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| Stop | — | `audit_phase_quality_on_stop.py` (shared) | Phase-quality audit (canon C1-C5 + W7 smoke-test status) |
| Stop | — | `generate_handoff_on_stop.py` (shared) | Session handoff |

### shipwright-security

> **Out-of-band skill, not part of `PIPELINE_STEPS`:** invoked manually after `/shipwright-test` or
> via `.github/workflows/security.yml`.

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| SessionStart | — | `capture_session_id.py` (shared) | See Shared Hook section above |
| SessionStart | — | `check_drift.py` | CLAUDE.md content drift (Structure block vs filesystem, Development `npm run` vs package.json) |
| Stop | — | `audit_phase_quality_on_stop.py` (shared) | Phase-quality audit (canon C1-C5 + Sec1 report freshness + Sec2 unresolved CRITICAL check) |
| Stop | — | `generate_handoff_on_stop.py` (shared) | Session handoff |

### shipwright-compliance

Two surfaces:

1. **Auto-background doc update:** the orchestrator runs
   `scripts/tools/update_compliance.py --phase <name>` after every completed phase, regenerating the
   affected compliance docs (RTM, test-evidence, change-history, dashboard, SBOM). A missing plugin
   is loud: stderr JSON warning and a `compliance_update_failed` event.
2. **On-demand detective audit:** `/shipwright-compliance` runs `scripts/audit/run_audit.py`.
   - Reads specs, plan.md, configs, the event log, ADRs and compliance docs; writes the gitignored
     `.shipwright/compliance/audit-report.md` and `.json` (stdout stays the JSON contract).
   - Records the run in the tracked `shipwright_compliance_config.json` `last_audit` (`ran_at` /
     `verdict` / `scope` / `checks`; `--only` is partial; best-effort, never changes the exit code).
   - Modifies nothing else unless `--fix` (Group E per-doc regen). The skill then runs
     `update_compliance.py --phase compliance` (Step 2b), regenerating all five evidence documents.

**Audit applicability and single checks:**

- `.shipwright/config/audit_config.json` may set `disabled_checks`; `run_all` turns a listed finding
  into `skip` before the triage mirror. Never auto-detected; default `[]`. The Shipwright monorepo
  disables A5.6, B7 and G2.
- **G2 (commit scope match) is never skipped automatically**, not even for an adopted project whose
  only split is `01-adopted`: declare `g2_alias_map` / `g2_stoplist` (a project list replaces the
  default) or disable G2. Comma-joined scopes are split and each part must resolve (`g2_scopes.py`);
  the evidence names only the unknown parts.
- **G4 (closing token vs triage status, MEDIUM `fail`):**
  `closes|fixes|resolves [triage [card]] trg-<8 hex>` (further ids after `,` or `and`) is a finding
  while the card is `triage` or `snoozed`. Not tokens: `Part of`, a qualified partial close,
  `Related:`, `supersedes`, an id without a verb; `Revert "` subjects are ignored, but the original
  commit of a later revert stays in range. Matching is case-insensitive. `dismissed`/`promoted` are
  silent; an unknown id is `info:`. Range: since the latest release tag, else 500 commits (a close
  left unresolved when a tag is cut drops out). A finding turns the audit red and feeds the
  compliance backlog card. Never appends a status; a git error is `skip`. Known misses: wrapped
  bodies, backticked ids, `Closes: trg-X`, past tense; a negated phrase still matches; outbox-only
  statuses are invisible to CI. Module `scripts/audit/group_g4.py`.
- **D1** uses all-time coverage.
- **D4** keys on genuine failures (`total - passed - skipped`).
- **D5** exempts iterate events with `spec_impact=none` or `change_type` in
  `{tooling,compliance,infra,docs}`. It is advisory: an unlinked feature or change is reported with
  a fix command but stays `pass`; it never flips the exit code or feeds the backlog card.

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| SessionStart | — | `capture_session_id.py` (shared) | See Shared Hook section above |
| PreToolUse | `Bash\|PowerShell` | `check_rtm_coverage.py` | Soft-blocks a real `git ... commit` when requirement coverage in the committed `test-traceability.json` is below 80% (details below) |
| PreToolUse | `Bash\|PowerShell` | `check_security_scan.py` | Soft-blocks **deploy** commands based on `.shipwright/compliance/ci-security.json` (details below) |

#### Both shell gates

- They run on every shell call but act only on `git commit` / deploy commands. Invoked
  `uv run --no-project` and routed through `lib/hook_failopen.run_failopen`: an unexpected exception
  logs to `.shipwright/agent_docs/runtime/hook_errors.log` and allows. The deliberate soft-block
  (exit 2) is unaffected. Test: `integration-tests/test_compliance_hook_failopen.py`.
- **`check_security_scan`** blocks on a present but unusable summary, a `degraded` scan, a critical
  count (`by_severity.critical`) above `enforcement.allowed_critical_findings`, or no count with
  `critical_gate` other than `pass`. It allows an absent summary, a count within the threshold, or
  no count with `critical_gate: pass` (`lib/security_gate.py::decide`).
- **Override** (both): the block (stdout JSON and stderr) names the line to append, in the measured
  repo, to `.shipwright/agent_docs/compliance_overrides.log`,
  `<UTC timestamp> | <hook name> | OVERRIDE | <reason>`. It lets the next blocked command through
  once within 30 minutes with a `WARN`; the hook appends a `CONSUMED` line
  (`lib/compliance_override.py`). An entry needs a reason; a future-dated one is ignored; a matching
  entry outside the window or in the future is named in the block.

#### `check_rtm_coverage`: what counts as a commit (`lib/git_commit_command.py`)

- The command is shlex-tokenised and split on shell separators after joining continuations. Fires on
  `git [-C <path>|-c k=v ...] commit` (also `git.exe` / `git.cmd`), also behind reserved words,
  `VAR=val`, wrappers (`env command exec time nice nohup sudo xargs timeout`),
  `sh|bash|zsh|dash -c`, `eval`, `pwsh|powershell -Command`, `cmd /c` (depth 3, then a substring
  test), inside `$(...)`, backticks and `<(...)`. PowerShell input is rewritten first
  (`lib/shell_payload.py`).
- Not evaluated: mentions in `echo`, comments, `rg`, `git log --grep`. Unparseable text, or a parser
  module that cannot be imported, falls back to the substring test. An operator inside quotes, a
  comment or `$((...))` starts no command.
- Heredoc bodies are data (`lib/shell_heredoc.py`) unless fed to a shell or interpreter
  (`bash sh zsh dash ksh fish pwsh powershell eval source ssh`, `.`, or `-s` given to a shell,
  `sudo`, `su`, `doas`; `git commit -s` feeds nothing); unclosed or odd ones stay visible, as does a
  line holding `$(` or a backtick under an unquoted delimiter. A delimiter must start with a letter
  or `_`.
- Known over-fires: `;`/`&&` in a trailing comment, quoted separators re-joined by `eval`,
  `commit --dry-run`/`-h`. Not covered: git aliases, `merge`, `revert`, `cherry-pick`, `rebase`,
  `am`.

#### `check_rtm_coverage`: which repo and which manifest

- The repo the commit goes to (`lib/git_commit_target.py`): `-C` applied in order from the payload's
  `cwd`, relative `--work-tree` / `--git-dir` resolved against it; a named location wins over
  `SHIPWRIGHT_PROJECT_ROOT`, a non-directory warns and falls back. Plain `-C` resolves through
  `shared/scripts/lib/project_root.py`; if it finds no project while the default root has compliance
  data, a `WARN` says the commit is not evaluated (`lib/rtm_commit_scope.py`). That resolver takes
  the reached directory, its single project subdirectory or the nearest project above it in the
  repo, ignoring the env override. With `--work-tree` the project is resolved from it, and the index
  measured is that of the repo git finds from the reached directory.
- A command committing to several repos is judged on the first below threshold (else the first),
  warns about all, and cannot be overridden when more than one is below.
- A stray `.shipwright/` without an `agent_docs` or `config` marker is not a project. With only
  `--git-dir`, the reached directory is the work tree and `GIT_DIR` is handed to the git reads.
- Not covered: `cd <path> && git commit`, `env -C`, `GIT_DIR=` in the text, and a commit found only
  by a fallback (`env -S`, past the depth cap).
- The manifest is the **staged** copy, else HEAD's; the working copy is read only outside git or
  when git has no such file (other git failures warn; 5 s timeout). An unborn HEAD with nothing
  staged has no manifest, and an unreadable one never falls back to the legacy section line. With
  none readable it warns `committed manifest unreadable` and does not evaluate. Never regenerated
  here.
- **Ordering limit:** PreToolUse runs before the command, so `git add <manifest> && git commit`,
  `-a` or a pathspec commit are judged on the previous copy. Stage the manifest in a separate
  command (the block says so, on stderr and in `details.staging_hint`).

#### `check_rtm_coverage`: what is measured

- Active requirements with an executed-passing bound test (the join of binding and result by commit
  is the collector's and is not re-verified here). AC coverage is reported separately from the
  spec's inventory (an untagged AC counts as uncovered; a deeper sub-heading still belongs to its FR
  section; a `spec_path` outside the project is never read, the manifest's AC inventory is used
  then).
- A requirement whose linked tests are all `not_run` is **not measured**
  (`WARN: N of M requirements not measured`); one with no linked test is uncovered.
- Warns on a manifest older than 14 days or 300 commits, a `source_commit` missing from history
  while HEAD exists, or unknown provenance (epoch `generated_at`, all-zero `source_commit`).
- Unmeasurable (corrupt manifest, `schema_version` not 4, no executed result, no active requirement
  measured, compliance data without a figure, bad threshold config) prints `WARN` and allows. The
  RTM's legacy section-commit line is used only without a manifest.
- Accepted risk: an all-`not_run` manifest swept into a commit switches the gate to warn-and-allow
  until CI regenerates it.
- Optional `enforcement.rtm_coverage_baseline` ratchets the threshold down for a project far below 80%.

#### Git-side checks: `scripts/hooks/pre-commit` and `commit-msg` (this repository)

Enabled per clone by `scripts/install-hooks.sh` (`core.hooksPath`). `pre-commit` runs three steps
(anti-ratchet, coverage, `commit_checks.py staged`); all of them run and any one can block.

- **Anti-ratchet** (`--require-baseline`): blocks when the baseline is missing (read from the index
  with `--staged`; two copies are an error), and when the change newly pushes a file over its limit
  without an entry (`lib/anti_ratchet_diff.py`; debt a parent already carried is exempt,
  `MERGE_HEAD` counts; it looks at the change's files plus the paths whose entry the change drops).
  `bloat-check.yml` does the same with the base commit's baseline (`shipwright_rel_at.py`) and
  `--worktree --base` (the pull-request base, or the previous tip on push); an unresolvable base
  fails.
- **Coverage** (`git_precommit_rtm_coverage.py`): the same measurement, threshold and override log
  on the manifest staged for the real commit, so no shell shape hides it and the ordering limit does
  not apply. Only exit 3 blocks; internal errors warn and allow.
- One override covers both points: the PreToolUse release leaves a 2-minute token
  `.shipwright/locks/git-side-release-check_rtm_coverage` bound to HEAD and the consumed entry; at
  most one git-side run honours it and every git-side run removes it, so the second commit of
  `a && b` needs its own override (the `CONSUMED` line lands in the next commit). A hand-written
  token without a consumed override is refused; one whose commit never reached git stays valid up to
  2 minutes.
- Limits: monorepo contributors only, skipped by `--no-verify`, not run by merges or rebases that
  skip `pre-commit`. The PreToolUse lexer gets no further shell shapes; this check catches them.
- **Commit checks** (`scripts/commit_checks.py`, no consumer copy; both hooks fail closed):
  - `commit-msg` requires `type(scope): summary`
    (`feat fix docs style refactor perf test build ci chore revert`; scope and `!` optional);
    exempt: merge commits, `git revert` subjects, `fixup!`/`squash!`/`amend!`, `Release vX.Y.Z`. CI
    checks only the squash line that lands on `main` (`Conventional commit line on main (gate)`).
  - `pre-commit` refuses staged `.env`, `.env.*`, `*.env` (names with `example`, `sample`,
    `template`, `dist` pass); a new `.sql` migration (stack profile `migrations.dir`, default
    `supabase/migrations`) needs `_rollback/<name>_down.sql` staged too; a `*_down.sql` among
    forward migrations is refused; deletions pass. These have no CI twin.

#### Override mechanics

- One override releases one hook run, i.e. one command (all its commits). It is marked `CONSUMED`
  even if the commit then fails; if that line or the entry's marker cannot be written, the block
  stands. A plain commit is judged on the shell directory persisted in the payload.
- Serialised by an `O_EXCL` lock beside the log (broken after 30 s) and an `O_EXCL` marker per entry
  under `.shipwright/locks/`, so restoring the log does not revive it.
- The model can write the OVERRIDE line itself: the log is attribution, not a human gate. It is
  tracked and can ride along with `git commit -a`. `.shipwright/compliance/compliance_overrides.log`
  (Sec2's input) is a different file.

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| Stop | — | `audit_phase_quality_on_stop.py` (shared) | Phase-quality audit (canon C1-C5 + Cmp1 dashboard-per-phase Tier-2, Cmp2 RTM coverage) |
| Stop | — | `generate_handoff_on_stop.py` (shared) | Session handoff |

### shipwright-adopt

Non-pipeline skill — onboards a **brownfield** repo into the Shipwright SDLC. Runs once per repo, not on every pipeline execution, and does **not** appear in `PIPELINE_STEPS`.

Reads: `package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`, `composer.json`, `Gemfile`, `tsconfig.json`, `.eslintrc*`, `.prettierrc*`, `.editorconfig`, `README.md`, `.github/workflows/`, git log, plus route/page files for AST feature inference; optionally the running dev-server via Playwright BFS crawl.

**Writes:**

- `CLAUDE.md` and `.shipwright/agent_docs/{architecture,conventions,decision_log,build_dashboard}.md`.
- `.shipwright/planning/<split>/spec.md`, and adopt's own ADRs under
  `.shipwright/planning/adr/<NNN>-<slug>.md` + `INDEX.md` (mirrored into `decision_log.md`; see
  below).
- All six `shipwright_*_config.json` (run config LAST) and `shipwright_events.jsonl` (one `adopted`
  event + optional backfill).
- `e2e/flows/adopted-baseline.spec.ts` when a Playwright crawl succeeded.
- `.shipwright/adopt/{snapshot,enrichment,routes}.json` and `.shipwright/adopt/review.md`.
- `.shipwright/planning/intent.md` + `.shipwright/adopt/intent-questions.json`, only when
  `enrichment.json` carries an `intent` block: every element `assumption`, an existing `intent.md`
  never rewritten; the FR table gets its `Capability` column and `spec.md` a `## Scenario paths`
  table.
- The two **honesty artifacts** `.shipwright/adopt/derived-catalogue.json` and
  `shipwright_known_failures.json` (see below).
- Three `.github/workflows/*.yml` (security, profile-specific CI, profile-aware CodeQL; idempotent,
  never overwritten) and the repo-root `AUTOMERGE_SETUP.md` (written LAST, so its Required-Check
  names come from the deployed workflows).
- Seeds the five `.shipwright/compliance/*.md` through the compliance generators.

The `suggest_iterate` hook is plugin-owned; no project-level `.claude/settings.json` install happens.

**ADR folder seeding.** `scripts/lib/adr_seeding.py::_seed_adr_spec_folder` (called from
`write_agent_docs`) seeds `.shipwright/planning/adr/` only with ADRs adopt minted; harvested
third-party ADRs go into `decision_log.md`/`conventions.md` (`prior_art_harvester.py`). `INDEX.md`
is refreshed by a **subprocess** call to `shared/scripts/tools/rebuild_adr_index.py` (an in-process
import would collide with adopt's `lib` package).

**Derived requirements catalogue (Step E).** `.shipwright/adopt/derived-catalogue.json`
(`scripts/lib/derived_catalogue.py`) has one row per derived requirement (`fr_id`, `name`, `basis`,
`confirmed`) plus `total` / `unconfirmed` / `by_basis`; `spec.md` carries the same facts above the
FR table, both from one `spec_table.effective_features` pass
(`scripts/lib/spec_document.write_spec`). `validate_adoption.py` hard-errors when it is missing.

**Inherited baseline (Step E.18).** `record_inherited_baseline.py` writes
`shipwright_known_failures.json`, read by `shared/scripts/known_failures.load_accepted_baseline`
(audit and test phase). `known_failures[]` + `baseline_failure_count` are already-failing tests;
`inherited_coverage_gaps` (requirements without an `@FR` test, switched-off tests) never adds to
that count. `baseline_observed: false` means no run was made.

E.18 is also the only triage filer of adopt: one idempotent card to confirm the derived catalogue
with a person (`adopt-derived-catalogue-confirmation`, per `shared/requirement-elicitation.md`) and
one per non-empty gap class (`adopt-inherited-gaps::<class>`).

**Workflow + automerge scaffolding (Steps E.13–E.15b):** the scaffolders below write dormant GitHub
Actions workflows plus the automerge-readiness doc into adopted target repos. Each is byte-equal
idempotent — pre-existing files are preserved. The CodeQL scaffolder additionally **renders** a
per-profile language matrix, and the automerge-doc scaffolder runs LAST so it derives Required-Check
names from the deployed workflow files.

| Step | Output file | Scaffolder | Template source | Profile-aware? |
|---|---|---|---|---|
| E.13 | `.github/workflows/security.yml` | `plugins/shipwright-adopt/scripts/lib/security_workflow_scaffolder.py` | `shared/templates/github-actions/security.yml.template` | No (single template) |
| E.14 | `.github/workflows/ci.yml` | `plugins/shipwright-adopt/scripts/lib/ci_workflow_scaffolder.py` | profile-mapped via `shared/scripts/lib/ci_workflow.py::TEMPLATE_BY_PROFILE` | **Yes** — picks `ci-supabase-nextjs.yml.template` / `ci-vite-hono.yml.template` / `ci-python-plugin-monorepo.yml.template` based on the EFFECTIVE profile (`--profile`, else `snapshot.profile.matched`), keyed by provenance: only a bundled profile gets a bundled template; a custom or copied one gets none and `results.ci_workflow.message` says so (the same holds for E.14b CodeQL; `AUTOMERGE_SETUP.md` then lists fewer required checks) |
| E.14b | `.github/workflows/codeql.yml` | `plugins/shipwright-adopt/scripts/lib/codeql_workflow_scaffolder.py` | `shared/templates/github-actions/codeql.yml.template` (single template, **rendered**) | **Yes** — `${SHIPWRIGHT_CODEQL_LANGUAGES}` substituted from `shared/scripts/lib/codeql_workflow.py::CODEQL_LANGUAGES_BY_PROFILE` (`python` / `javascript-typescript`) |
| E.15 / E.15a | *(none)* — no `claude-review*.yml` is scaffolded; the independent review runs inside each iterate | — | — | — |
| E.15b | `AUTOMERGE_SETUP.md` (repo root) | `plugins/shipwright-adopt/scripts/lib/automerge_setup_scaffolder.py` | `shared/templates/AUTOMERGE_SETUP.md.template` (**rendered** from deployed workflows) | **Yes** — `{PROFILE}` + Required-Check table derived by parsing `.github/workflows/*.yml` via `shared/scripts/lib/automerge_readiness.py` |

All three CI templates ship the **cross-platform OS matrix** (`ubuntu-latest` + `windows-latest`,
`fail-fast: false`) as the locked default; `shared/tests/test_ci_workflow_convention.py` pins every
template against `shared/scripts/lib/ci_workflow.py`. A new profile needs both a
`TEMPLATE_BY_PROFILE` entry and the template.

CodeQL ships dormant with `continue-on-error` on the analyze step (a green Required Check on a
private repo without GitHub Advanced Security). `AUTOMERGE_SETUP.md` says to activate a dormant
workflow's `pull_request:` trigger BEFORE requiring its check (a never-reporting check blocks every
PR). Drift tests: `test_codeql_workflow_convention.py`, `test_automerge_readiness.py` (both
`shared/tests/`).

**No PR-review workflow is scaffolded.** Repos that already have `claude-review*.yml` keep it.
`automerge_readiness.py::POSTED_STATUS_CONTEXTS` covers posted-status contexts such as the
monorepo's `pr-review-run.yml`; `shared/tests/test_pr_review_fail_closed.py` pins `pr-review.yml` /
`pr-review-run.yml`.

**Phase-Quality integration:** phase `adopt` in `PLUGIN_TO_PHASE`, `C4_PHASES` and
`_WORKFLOW_PHASE_DISPATCH`; `verifiers/adopt_compliance.py` runs A1–A5, A7, A8 on every Stop. A1–A3,
A7 are Tier-1; A4, A5, A8 Tier-2.

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| SessionStart | — | `capture_session_id.py` (shared) | See Shared Hook section above |
| Stop | — | `audit_phase_quality_on_stop.py` (shared) | Runs A1–A8 canon via `adopt_compliance.run()` |
| Stop | — | `generate_handoff_on_stop.py` (shared) | Session handoff |

### shipwright-grade

> **Out-of-band, read-only; not in `PIPELINE_STEPS`; registers no hooks.** It reads nothing of this
> project at startup: it inspects a **target** repository (local path or shallow-cloned URL), prints
> or writes a Control Grade report and writes no Shipwright artifact. It reuses compliance's
> `compute_grade` and `collect_all`/`build_grade_inputs` (`engine_bridge` / `reuse_bridge`), so its
> grade equals the dashboard grade.
>
> **External consumer:** the Command Center WebUI renders `grade.py --format json` (`ReportModel`)
> and adopt's `.shipwright/adopt/snapshot.json`. Both are versioned contracts (`schema_version`
> `major.minor`); a shape change needs a WebUI change. Gates `test_report_model_contract.py` and
> `test_snapshot_contract.py` diff against the fixture on `origin/main`;
> `scripts/verify_contract_surface.py` drives the real command (`ci.yml` step
> `Contract surface (gate)`). See FR-01.15.
>
> **Intent:** the grade never scores intent. The terminal, Markdown and HTML renderers print one
> `Intent:` line (`intent_note.py`): `not applicable` without `.shipwright/planning/intent.md`
> inside the target, `not scored` with it (a directory, or a symlink leaving the repository, does
> not count).

### Plugin-registered (shipwright-iterate)

`shared/scripts/hooks/suggest_iterate.py` is registered in
`plugins/shipwright-iterate/hooks/hooks.json` under `UserPromptSubmit`. It fires for every non-slash
prompt while `shipwright-iterate@shipwright` is enabled and is silent without
`shipwright_run_config.json`. No project-level `.claude/settings.json` entry is installed (a
leftover legacy entry fails; see the cleanup note in the run and project SKILL.md files).

| Event | Matcher | Script | What It Does |
|-------|---------|--------|--------------|
| UserPromptSubmit | — | `suggest_iterate.py` | Multilingual (en/de) phase router: maps free-text prompts to the right Shipwright phase, falls back to `/shipwright-iterate` for post-test code changes |

**Routing logic** (`shared/scripts/hooks/suggest_iterate.py`):

1. **Guards** — exit silently if: no `shipwright_run_config.json` in cwd, config unreadable, prompt starts with `/`, or prompt shorter than 10 characters.
2. **`status == "complete"`** → `handle_completed_pipeline`:
   - Phase-keyword match (test / deploy / compliance / changelog / design / plan) → emit suggestion pointing at the matching slash command.
   - No phase match → delegate to `classify_for_iterate` (wraps `plugins/shipwright-iterate/scripts/lib/classify_intent.py`), which classifies FEATURE / BUGFIX / REFACTOR and emits an `/shipwright-iterate --type` hint.
3. **`status == "in_progress"`** → `handle_in_progress_pipeline`:
   - Phase-keyword match and phase != current phase (`phase_tasks[]`-derived; `"unknown"` when it gives no signal) → intent-mismatch warning (suggests standalone slash command or `/shipwright-run`).
   - **Post-test fallback:** no phase-keyword match and `test` is in the `phase_tasks[]`-derived completed set → delegate to `classify_for_iterate`. This prevents the "stale limbo" where post-test code-change prompts get silently dropped while `changelog`/`deploy`/`compliance` are still pending.
   - Otherwise → silent.
4. **Any other status** → silent.

**Pattern registry** (`PHASE_PATTERNS`): multilingual regex per phase (en/de today, extensible for fr/it). Keys: `test`, `deploy`, `compliance`, `changelog`, `design`, `plan`. Maintenance rule: when adding a new phase or a new language, update both `PHASE_PATTERNS` and `shared/tests/test_suggest_iterate.py`.

---

## Codex Plugin Bundle

M1/M2 of `Spec/codex-runtime-integration-spec.md` §7 (scoped for the first
slice by `Spec/codex-plugin-execution-reliability.md`): a real, installable
Codex plugin bundle built from the same 14 `plugins/*` + `shared/` source
Claude's own marketplace reads — never a hand-edited second copy.

- **Builder:** `shared/scripts/tools/build_codex_plugin.py`
  (`--project-root . --out dist/codex-plugin`, gitignored output). Reads
  every plugin's `.claude-plugin/plugin.json` + `hooks/hooks.json` +
  `skills/` + `scripts/`, plus `shared/`, and emits one
  `.codex-plugin/plugin.json` with an inline, deduplicated hook inventory,
  a flattened `skills/`, per-origin-namespaced `origin/<plugin-name>/scripts/`,
  a single copy of `shared/`, a `BUILD_MANIFEST.json` (bundled-relative-path
  → sha256 map), and a local `.agents/plugins/marketplace.json` for
  `codex plugin marketplace add`/`codex plugin add` during development.
  Excludes `__pycache__`/`.venv`/`tests`/etc. from every copied tree (not
  only `shared/`) — a developer's local bytecode cache must never make the
  rebuild non-deterministic.
- **Hook-merge semantics:** `shared/scripts/tools/codex_hook_inventory.py`
  (dedup/ordering policy) + `codex_hook_merge.py` (rewrite/order-merge
  primitives). Groups by `(event, matcher)`, then by the invoked script's plugin-relative
  path (so a byte-identical own-plugin script registered in every plugin,
  e.g. `run_if_cache_ready.py`, keys the same across origins even though its
  *bundled* path differs per origin). Within a key: the invocation prefix
  (interpreter + flags before the script) must match exactly across
  contributors or it is a genuine collision (`BundleCollisionError`); when it
  matches, trailing arguments are **unioned** (deduped, stable order) rather
  than treated as a conflict — because today, each plugin's own copy of a
  shared dispatcher hook (e.g. `run_if_cache_ready.py`'s trailing
  shared-script arguments) already fires independently per session, so a
  session already receives the union across every installed plugin; merging
  to one Codex hook must preserve that, not silently keep one plugin's
  shorter argument list.
- **Drift/verifier:** `shared/scripts/tools/verify_codex_plugin_bundle.py`
  (`--project-root . --bundle-dir dist/codex-plugin`). Rebuilds fresh into a
  throwaway directory and diffs its file-hash tree against the live bundle —
  never trusts the live bundle's own `BUILD_MANIFEST.json`, since that could
  itself be stale or hand-edited. Reports **stale** (hash differs — source
  changed, bundle not rebuilt), **missing** (fresh rebuild has a file the
  live bundle lacks), and **undeclared** (live bundle has a file a fresh
  rebuild would not produce — hand-edited content or a path escape).
- **Plugin-root resolution:** see "Shared Hook: capture_session_id.py" above
  — `shared/scripts/lib/plugin_root.py` is what lets a hook body run
  unmodified whether invoked from Claude's cache or this bundle.
- **Merge-time ordering (proven statically):** `build_hook_inventory`
  order-preserves BOTH one dispatcher's trailing arguments and, separately,
  the sequence of distinct hook entries within one `(event, matcher)`
  bucket across plugins (`_merge_preserving_order`, applied twice — doubt-
  review round 2, 2026-09-20, found the second level was missing and it was
  fixed). Verified against the real 14-plugin bundle: the merged Stop chain
  matches `shared/tests/test_audit_compliance_on_stop_wiring.py`'s own
  declared invariant (`iterate_stop_finalize.py` < `audit_phase_quality_on_stop.py`
  < `audit_compliance_on_stop.py` < ... < `aggregate_triage_on_stop.py`).
- **Known false, corrected R1b:** the previous version of this section left
  hook *execution* under Codex as "not yet proven." It has since been
  proven **negative**: Codex CLI does not execute a plugin-bundled `hooks`
  key at all — confirmed via 8 live Codex invocations across every
  event/path/trust-bypass combination tried, producing zero fires, and
  corroborated by two open upstream bugs,
  [openai/codex#16430](https://github.com/openai/codex/issues/16430)
  ("Plugin docs/examples imply plugin-local hooks are supported, but the
  runtime only loads hooks from config-layer locations") and
  [openai/codex#39895](https://github.com/openai/codex/issues/39895) (a
  related manifest-precedence bug, same silent-no-op symptom, no error/log/
  `codex doctor` diagnostic). This bundle's merge-time ordering
  (`build_hook_inventory`) remains correct by construction and is still what
  the config-layer shim below reads — only the *execution path* from the
  bundle's own `.codex-plugin/plugin.json` is dead. See "Codex Hooks
  Config-Layer Shim" below for the working alternative.

---

## Codex Hooks Config-Layer Shim

R1b (`codex-plugin-execution-reliability` campaign, sub-iterate R1b) works
around the dead plugin-bundle hook path above. The one confirmed-working
mechanism is a **config-layer** hooks file that Codex reads independently of
plugin installation: `~/.codex/hooks.json` (global) or
`<project>/.codex/hooks.json` (project-local, gated on that project's
`.codex/` layer being trusted).

- **Global, not project-local.** `C-02` (`spec.md` Constraints) forbids
  installing anything into a project's own settings; a per-project
  `.codex/hooks.json` is exactly that, and would additionally need the
  operator to grant Codex's project-trust to every fresh
  `.worktrees/<slug>` directory an iterate creates (trust is keyed by
  literal absolute path) before that iterate's hooks would ever fire.
  Global hooks are documented as trust-independent, so neither problem
  applies. Every Shipwright hook script already no-ops outside a real
  Shipwright project (the `.shipwright/` presence guard used pervasively),
  so registering them globally is not a new safety concern — the same guard
  already relied on elsewhere.
- **Sync command:** `uv run shared/scripts/tools/codex_hooks_sync.py
  [--bundle-root <path>] [--codex-home <path>] [--yes]` (bundle root and
  codex home both default to the resolved plugin root and `~/.codex`
  respectively). Reads the bundle's already-merged `hooks` key (same
  `build_hook_inventory` output the dead plugin path also reads) and merges
  it additively into `~/.codex/hooks.json`. Before writing, prints the
  resolved bundle root and the exact hook events/commands about to be
  merged and requires an interactive `y`/`N` confirmation — a cheap
  mitigation for the fact that bundle-root resolution verifies shape, not
  authenticity (see the ADR's Accepted Risk section). `--yes` skips the
  prompt for scripted/test use; a future automated caller should only pass
  it once it has established equivalent trust some other way. Manually run
  today; R2's terminal helper (paused, blocked on this landing) is the
  intended automatic trigger once it resumes.
- **Launcher scripts, not inline commands.** Codex runs a hook's `command`
  string on Windows via `cmd.exe /C "<command_line>"`, wrapping the WHOLE
  string in one extra, unconditional quote pair. `cmd.exe /C` only parses
  cleanly with exactly one quote pair total, and every real Shipwright hook
  command embeds its own quoted paths (`uv run "${CLAUDE_PLUGIN_ROOT}/..."
  "${CLAUDE_PLUGIN_ROOT}/../../shared/..."`, often several) — so Codex's own
  wrap breaks the whole line silently (traced by reading
  `codex-rs/hooks/src/engine/command_runner.rs` directly; confirmed
  empirically, 8 zero-fire invocations until the bug was found and worked
  around). The sync tool writes one small launcher script per hook handler
  (`.cmd` on Windows, `.sh` + executable bit on POSIX) into
  `~/.codex/shipwright-hooks/`, holding the real invocation, and puts only
  that launcher's bare path — no embedded quotes, no arguments — into
  `hooks.json`. A single quoted token with no arguments is `cmd.exe`'s
  documented "preserve as executable name" special case, so this is safe
  even when the path itself contains spaces.
- **Ownership + idempotency.** A `hooks.json` entry is Shipwright's
  if-and-only-if its command resolves inside `~/.codex/shipwright-hooks/` —
  self-evident from the entry alone, so re-running the sync never needs a
  sidecar to know what to replace (a sidecar,
  `~/.codex/.shipwright-hooks-managed.json`, is still written as a
  human-readable record, but is not load-bearing). Every prior
  Shipwright-owned entry is removed and the launcher directory regenerated
  from scratch on each run; anything an operator or another tool added
  directly to `hooks.json` is left untouched.
- **`env` is empty for config-layer hooks, with one deliberate exception
  (R2).** Unlike plugin-bundled hooks (which Codex documents as receiving
  `PLUGIN_ROOT`/`PLUGIN_DATA` and the `CLAUDE_PLUGIN_ROOT` compatibility
  alias), a global/config-layer hook receives no injection of its own —
  confirmed empirically (captured hook payloads showed `"env": {}`). The
  sync tool therefore rewrites every `${CLAUDE_PLUGIN_ROOT}` token to the
  bundle's literal absolute path at sync time; it never relies on the
  placeholder resolving itself. **As of R2** (`codex-plugin-execution-
  reliability`, M3), `codex_hooks_launcher.py` additionally writes one
  `SHIPWRIGHT_PLUGIN_ROOT=<bundle_root>` assignment into every generated
  launcher body, immediately before the real invocation (`set
  "SHIPWRIGHT_PLUGIN_ROOT=<root>"` on Windows; three separate
  assign/`export`/`exec` lines on POSIX, value `shlex.quote()`-wrapped) — the
  one env var `resolve_plugin_root()` already checks highest-priority, so
  `is_codex_runtime()` (see "Codex Activation Protocol" below) can resolve
  correctly under a real Codex-invoked hook. No other env var is injected;
  `command.env_clear()` on Codex's side means nothing ambient leaks in
  either direction.
- **macOS risk, not yet proven at this writing.** Codex picks the shell via
  `$SHELL` and runs it as `-lc` (login + command) — a login shell sources
  `.zprofile`/`.zlogin` but not `.zshrc`, so a hook relying on PATH entries
  set up only in `.zshrc` (Homebrew shims, pyenv, nvm) could fail with
  "command not found" independent of the quoting fix above. Flagged for the
  first macOS live-proof round to check explicitly.

---

## Codex Activation Protocol (R2/M3)

R2 (`codex-plugin-execution-reliability` campaign, sub-iterate R2, M3) adds
the first hooks that actually *enforce* something through the config-layer
shim above, rather than just running unconditionally like every pre-existing
hook. Two new hooks, registered Codex-only in
`plugins/shipwright-iterate/hooks-codex/hooks.json` (see "Runtime-scoped
hook registration (R2)" above — never read by Claude Code's own loader):
`codex_activation_mint.py` (`UserPromptSubmit`) and
`codex_pretooluse_gate.py` (`PreToolUse`, catch-all matcher within that
Codex-only manifest — see the Hooks Registry rows in the
`### shipwright-iterate` table above for their per-script behavior). This
section is the contract between them.

- **Runtime discriminator — coarse pre-check, not the real gate.** Both new
  hooks no-op immediately unless `shared/scripts/lib/codex_runtime.py`'s
  `is_codex_runtime()` is true: it resolves the plugin root via
  `resolve_plugin_root()` (`SHIPWRIGHT_PLUGIN_ROOT` > `CLAUDE_PLUGIN_ROOT` >
  `PLUGIN_ROOT`, now populated for a real Codex-invoked hook by the launcher
  injection above) and verifies BOTH bundle markers
  (`BUILD_MANIFEST.json`, `.codex-plugin/plugin.json`) are actually present
  at that path — not a bare env-var-presence check, so an ordinary inherited
  `PLUGIN_ROOT` from an unrelated shell/wrapper cannot arm anything.
  **This answers "is my resolved plugin root a real Codex bundle", never "is
  this the live, armed session I care about."** Since `~/.codex/hooks.json`
  is global, every Codex session on the machine shares the same bundle root,
  so this check is permanently true for any real Codex session once the
  launcher injection is working — it was always meant as the coarse
  "are we even under Codex at all" pre-check, not a per-session gate. Do not
  read it as R2's real gate; it never was.
- **The real per-session gate is the activation record**
  (`shared/scripts/lib/codex_activation_record.py`), keyed on
  `session_id`/`turn_id`/`cwd`/`generation`/`expiry`, stored one JSON file
  per `session_id` under `.shipwright/runtime/codex-activation/` (gitignored
  by the existing `/.shipwright/*` wildcard) plus a sibling `.consumed`
  exclusive-consume marker. `mint()` is **exclusive-create only**
  (`os.O_CREAT | O_EXCL`): the session's FIRST `UserPromptSubmit` decides
  `armed: true` (the first prompt matched the envelope grammar below) or
  `armed: false` (it didn't) — every later prompt in the same session finds
  the record already exists and mint is a no-op, by construction, not by an
  extra check. `cwd` is normalized through `shared/scripts/lib/git_base
  .main_repo_root` before storage/comparison, so a worktree-path vs.
  main-repo-path spelling of the same session's `cwd` can never split state
  across two records. `consume()` is a SEPARATE exclusive-create of the
  `.consumed` marker — a one-time claim by `codex_pretooluse_gate.py`, never
  an overwrite. **Fail-open, unconditionally:** absent, expired, corrupt,
  schema-mismatched, or cwd-mismatched all resolve to `None`/"treat as
  unarmed" — never an exception, never a deny. This is R0's Contract,
  restated: the mechanism can only ever fail toward doing nothing.
- **Envelope grammar** (`shared/scripts/lib/codex_envelope_grammar.py`) —
  the closed, ASCII, single-line wire format a terminal helper
  (`shared/scripts/tools/codex_activation_helper.py`) embeds in the first
  prompt of a fresh Codex session: `[SHIPWRIGHT-CODEX-ACTIVATE-v1|skill_id=
  <id>|args_b64=<base64url-json>]`. `parse()` never raises and rejects
  ambiguous input outright (two-or-more matches in one text → `None`, same
  as no match) rather than picking the first — closed-grammar discipline
  over text a pasted log/README could coincidentally contain. `compose()`
  and `parse()` live in one shared module so the helper and the mint hook
  can never drift apart on wire format.
- **Unarmed-launch visibility (R0 named gap 2).** The session's genuinely-
  first eligible `PreToolUse` call, when no envelope was recognized in the
  first prompt (`armed: false`), returns a non-blocking
  `hookSpecificOutput.permissionDecision: "allow"` with a
  `permissionDecisionReason` explaining the session is unarmed and the
  mandatory setup step will not be enforced — the fail-open default is never
  silent. Fires exactly once per session (the same `consume()` exclusivity
  that settles the armed matrix below); every later call in an unarmed
  session allows silently. A `SessionStart` hook could not do this instead —
  mint happens on the session's first `UserPromptSubmit`, which runs after
  `SessionStart`, so at `SessionStart` time the armed/unarmed outcome isn't
  known yet.
- **`PreToolUse` allow/deny matrix.** While armed and unsettled (the
  session's own durable first-call-settled flag, same exclusive-consume
  primitive, still unclaimed): a `Bash`-class call is tokenized (`shlex`)
  and basename-matched against `setup_iterate_worktree.py` — single-segment
  match, or a sequential (`&&`/`;`-only) chain whose every prefix segment is
  a bare `cd <path>` and whose last segment matches; any `|`/`||` anywhere
  denies outright regardless of match position (closes a compound-command-
  smuggling gap a code review found during this run: a segment-level `any()`
  match previously let `rm -rf x && uv run setup_iterate_worktree.py` pass
  in full because one segment matched). Any non-`Bash`/unrecognized local
  tool class **denies by default** while armed-and-unsettled — an
  unrecognized class must reach this hook to be denied, not bypass it via
  an unmatched matcher. A matching call consumes the settle-flag and
  allows; anything else consumes and denies, with the exact runnable setup
  command in the deny reason. Once settled, every later call in the session
  allows unconditionally. Scope: the local function-tool path only —
  Codex's hosted tools bypass `PreToolUse` entirely, a Codex-side fact this
  hook cannot change. Basename-only matching (no path/identity verification
  against the real script location) is an accepted residual risk under the
  threat model below, not a hardened boundary.
- **Threat model: cooperative local-process enforcement, not an adversarial
  boundary.** A model or process with shell access in the same workspace
  could write its own `armed`/`.consumed` state directly — the guarantee
  this protocol provides is "a cooperating-but-forgetful session can't
  silently skip the worktree-setup step," not protection against a session
  actively trying to evade it (external review, openai low-7), consistent
  with how R0 already framed envelope authenticity for the mint side.
- **Scope-broadening under Codex's merged bundle — PROJECT scope, not plugin
  scope:** unrelated to this protocol, but a hook-parity audit surfaced it
  during R2. Claude Code already fires every *enabled* plugin's hooks with no
  active-plugin filter (see "Fan-out consolidation" above) — a hook
  registered in only one plugin already fires regardless of which workflow is
  nominally active, as long as that plugin is installed, which for this
  monorepo's normal all-14-plugins setup it always is. What Codex's merged
  bundle actually broadens is reach across *projects*: its build writes one
  GLOBAL `~/.codex/hooks.json` (R1b), so a hook fires for every matching call
  in every Codex session on the machine, including sessions in unrelated
  repos — a reach Claude's per-project plugin-cache install never had. Full
  classification of every hook's tier under this reality:
  `.shipwright/planning/iterate/iterate-2026-09-20-r2-m3-hook-parity-iterate-only/hook-inventory.md`.
- **Runtime-scoped hook registration (R2):** a plugin can additionally ship
  `hooks-codex/hooks.json` (identical `{"hooks": {...}}` shape to
  `hooks/hooks.json`), read only by the Codex bundle build
  (`codex_hook_inventory.py::_load_hooks`) and merged into the built
  `plugin.json`'s hook inventory — never by Claude Code's own loader, which
  only ever reads `hooks/hooks.json`. Use it for a hook that is useful only
  under the Codex runtime (e.g. `codex_pretooluse_gate.py`, which enforces
  the worktree-activation protocol above): registering it catch-all in the
  shared `hooks/hooks.json` would have cost every Claude Code session one
  process spawn per tool call for a check Claude sessions don't need. A hook
  useful under both runtimes stays in the shared `hooks/hooks.json` as
  before — the split exists to make "zero cost under the runtime that
  doesn't need this hook" actually true, not to become the default for every
  new hook.
- **Deliberately deferred to campaign sub-iterate R2b, not built here:** a
  Stop-gated finalization-enforcement mechanism (both an iterate-only
  version and an all-phase generalization) was designed and reviewed for R2,
  then cut by Architecture Review (both external reviewers `revise`,
  proportionality — it would have been this repo's first-ever turn-blocking
  hook, duplicating `iterate_stop_finalize.py`'s existing repair pass and
  `codex_completion_oracle.py`'s existing detection). Named here so a future
  reader does not assume it was overlooked; the reviewed design, this run's
  payload-capture evidence, and a recommended starting point live in the
  hook-inventory audit above.

---

## Finalization claim checks (F11 extension point)

`shared/scripts/tools/verifiers/iterate_checks.py` holds the historical F11 check list and is at its
size cap (ADR-125), so it cannot take new gates. Every gate that makes finalization enforce a documented
claim registers in `verifiers/_finalization_claims.py` (`CLAIM_CHECKS`, ordered); `run_all_checks`
splices the registry in once (`run_claim_checks`) after the historical list, and a check that raises
reads RED instead of vanishing (a `SystemExit` included; only `KeyboardInterrupt` propagates), reported
under the check module's `CHECK_NAME`. A gate keeps its code in its own `verifiers/<name>.py` and must
**never import `iterate_checks`** - that module imports the registry at load time, so the reverse import
is circular. `shared/tests/test_finalization_claims_registry.py` fails in both directions between this
table and the registry. Adding a gate = write the check, append it to `CLAIM_CHECKS`, add one row here.

<!-- claim-checks:start -->
| Check | Module | What it enforces |
|---|---|---|
| `check_exemption_record` | `verifiers/exemption_record_check.py` | the F5c entry's `exemptions` block (`count` == `len(items)`, every item a path-safe `scope` plus a `reason_code` from an exemption family - today only `test_exemption` - in `lib/reason_codes.py`); absent = legacy, SKIPPED |
| `check_test_tag_binding` | `verifiers/tag_binding_gate.py` | every test the diff adds or edits names the requirement it proves: regenerates base + head manifests through the compliance `test_links` collector (`_layer_coverage_regen`, memoised with the removal gate) and STOPs on an untagged added test, a stripped tag, an edited legacy untagged test (the message names both remedies: tag the test with the requirement it exercises, or mint or extend a requirement in the same run; it stays a hard STOP, no deferral), a new malformed or unresolvable tag, or a per-diff exemption; a move with an unchanged body, a docstring/comment-only edit and a parametrize-case addition pass; per-test `test_exemption` items (`fixture-or-helper`, `mechanical-refactor`) are verified, not trusted; a Python harness test may instead declare `@pytest.mark.covers_none("tooling"|"infra")` (a third class that proves no requirement and never counts toward coverage): honoured only when its file is named EXACTLY in `shared/config/infra_test_paths.json` as it stood at the merge-base (a catalog edited in the same diff licenses nothing; CODEOWNERS-guarded), every same-named test carries the same marker and none carries a `covers` tag, otherwise a hard `bad-infra-class` finding; a test requirement-tagged at base that gains the marker is a stand-in correction accepted only while every requirement and criterion it carried keeps another linked test, and WARNs naming the dropped tag; the summary counts `N infrastructure-classed`; a new tag outside the run's `affected_frs`/`new_frs` WARNs (no `work_completed` event: WARNs the check did not run), as do a `// @covers` comment that reaches no test or describe (`unbound-covers-comment`: reported by the collector, a warning only, never a finding; audit D-orphan words it apart from malformed tags and does not fail on it), an untagged test in a file the diff did not touch (newly collected) and same-named siblings that all carry the same tags. Every complexity; every infra gap STOPs with a remediation, a non-git project included (no SKIP) |
| `check_cascade_trigger` | `verifiers/cascade_trigger.py` | at `small`, when a risk flag is set (session plan, Step 3.4 record, the F5c entry's own durable `risk_flags` list, or `cross_component` / CI paths recomputed from the diff; a run with none of the three recorded has said nothing, which counts as triggered) or the diff has more than 100 changed lines (`lib/review_diff_threshold.py`: added+removed vs the merge-base, finalization records excluded, exactly 100 does not trigger; a rebase-merged PR already on the trunk is measured over all its `Run-ID:`-stamped commits, a squash-merged one by its tip), the `code` row is `completed` with evidence, or `not_run` with `reason_code` `unavailable` / `delegated-to-orchestrator` / `user-opt-out` (an allowlist; `not_applicable` refused); an unmeasurable diff (incl. a trunk tip no remote trunk ref contains) or unreadable flag source counts as triggered; a missing complexity is in scope, the plan's higher complexity wins; medium+ and explicit trivial SKIPPED |
| `check_affected_acs_declared` | `verifiers/affected_acs_check.py` | a feature/change/bug iterate whose diff touches a runtime path (`plugins/**`, `shared/**` except directories named `tests/` and `docs/`; SKILL.md, prompts, glossary and other markdown there count as runtime; `lib/affected_acs_gate.py`) carries `affected_acs` (non-empty list: AC ids changed, implemented, or checked-and-unchanged, each with one line why the promise holds) or `catalog_gap: true` with `catalog_gap_fr` on its `work_completed` event; presence only, the content is never judged; no event, another intent, no runtime path, or a blind branch view SKIPPED; a missing declaration, or a declared `catalog_gap` that is neither closed by `catalog_gap_acs` (the AC written or folded) nor by `catalog_gap_reason: "how-only"` (`gap_closed` in the lib), is an advisory WARNING (strict-exempt), never an error (the recorded event cannot be rewritten, so an error would be an unfixable block). `tools/affected_acs_replay.py` replays the rule over the last N recorded iterates |
| `check_plan_stub_recorded` | `verifiers/plan_stub_check.py` | a feature/change/bug iterate (any project, any paths: the event carries no complexity, so a tiny run writes the one-line stub) leaves a plan stub (`lib/spec_chain.py`: goal = WHAT, reason = WHY, reference; one line when tiny; plus the affected ACs or the gap's FR when it changes an AC or declares `catalog_gap`) and names it on its `work_completed` event as `plan_path`; F5b stamps `plan_path` itself when `.shipwright/planning/iterate/<run_id>/plan.md` exists (write it with `tools/write_plan_stub.py`); structure only (a `Goal:` and a `Reason:` line), the sentences are never judged; no event or another intent SKIPPED; a missing stub is an advisory WARNING (strict-exempt), never an error. `tools/spec_chain_cli.py` answers `lookup --ac` / `--fr` (which runs, plans and PRs shaped an AC), `coverage` and `replay` |
| `check_pre_build_ac_recorded` | `verifiers/pre_build_ac_check.py` | an iterate of ANY intent whose COMMITTED diff changes observable behaviour recorded the AC it promises. Observable is computed (`lib/ac_surface.py`, fail-closed: only docs and test roots at the repo or plugin root, ledgers, and blank-line or full-line-comment hunks (per-hunk ordered compare, own comment syntax, never inside a Python string) are not; unknown extensions and `.shipwright/profiles/` count; a rename across the boundary counts). `tools/ac_decision.py` requires `--base-ref` (resolved to merge-base), reads the catalog there in every shape the product writes (`lib/ac_catalog.py`; no spec.md at all, or ANY spec with text but no readable FR, is SKIPPED (never asked, refused or held)), refuses wording failures and an `add` of an existing id, and asks the operator ONLY for a changed/removed AC, a new AC with no single owner (the question has one fixed shape and no wording of ours or a model's: a fixed intro paragraph, then `Finding:` (why it is asked), `Part:` (`lib/ac_context.py`: the spec's own grouping of the requirement - the table's `Area` column, else the name of its split, the generic `adopted` skipped - else the top-level directory of the changed paths, with a container such as `plugins/` contributing its child as a bare name (`shipwright-build`, never `plugins/shipwright-build`); docs, tests, tooling and `shared` directories are not parts; no line when unknown), the agent's AC wording unchanged, and `Requirement FR-xx.yy: "<name>"` with the requirement's NAME from the spec (`titles`), plus for a model pick an optional `In plain words:` line of at most 12 words that code checked (`lib/ac_suggest.py _clean`: no quotes, brackets, code or ids; dropped if not plain); a requirement that does not exist yet shows `New requirement:` (a drafted name) and `Purpose:`. A `Does this fit?` line leads into the numbered options and `Don't understand, need help` is ALWAYS last (answer `explain`: `ac_decision.py` exits `11` with `status: explain`, the agent explains in everyday words and asks again as a NEW question; an old explain answer settles nothing). `No` (exit `2`) hands the work back to the chat. For a NEW AC with no owner, `lib/ac_suggest.py` has a small model, pinned to `anthropic/claude-haiku-5.5` (a ZDR-namespace model is refused) through the existing OpenRouter transport, propose ONE requirement id or null (= none fits), the plain line, and a draft name and sentence for a new requirement (prompt `shared/prompts/ac_suggest.md`; the AC text is data, not instructions); code checks the id is in the base catalog and fetches its name; any failure falls back to the best match by shared words (`candidates`), else the question says a requirement is needed that does not exist yet. Model egress (`lib/ac_suggest.py`): only when `OPENROUTER_API_KEY` is set and a new AC has no single owner, ONE call to the pinned model carries the AC sentence and each requirement's id and title (no code, diff, paths or requirement text) plus the fixed prompt `shared/prompts/ac_suggest.md`; `ac_decision.model_suggest: false` in `shipwright_iterate_config.json` or `SHIPWRIGHT_AC_MODEL_SUGGEST=0` (also `SHIPWRIGHT_AC_SUGGEST=0`, `external_review.ac_suggest: false`, `feedback_iterations: 0`, an operator gateway) switch it off, and the deterministic best match by shared words is used with no network. "No requirement fits, create a new one" (`again`) asks one more question showing the drafted requirement (one Yes). The call is skipped when the item fails its checks, the catalog has no requirement titles, or the 30 s budget of a decide call is used up. **Opt-outs, all fail-closed:** `SHIPWRIGHT_AC_SUGGEST=0`, the key `external_review.ac_suggest: false` (or `external_review.feedback_iterations: 0`) in `shipwright_iterate_config.json`, an operator gateway (`SHIPWRIGHT_REVIEW_GATEWAY_BASE_URL`), or a config that cannot be read (fail-closed). The record keeps `suggestion_source` model|fallback, the requirement id the model named, the model id and the prompt sha; the frozen AC text is always the agent's. **Data egress:** the promise text and catalog excerpts go to the external provider, as plan reviews do) or a `new_fr` area; the rest is auto/exempt/restore/unchanged, counted separately and listed in the PR body. **Mode** (`lib/ac_mode.py`; `--ac-mode`, else `SHIPWRIGHT_AC_MODE`, else `ac_decision.mode` in `shipwright_iterate_config.json`, else `auto` when unattended and `ask` otherwise; an unknown value is an error): `ask` as above; `auto` asks nothing - `lib/ac_auto.py` takes the model's pick (else the best match, else a drafted new requirement), the decision is `mode: auto-assigned, unconfirmed: true` with a `note`, `counts.unconfirmed` counts them and the tool prints `unconfirmed_assignments` (also on stderr), changed/removed existing ACs first; `off` makes the tool answer `skipped` and F11 skips this check. Wording is still refused in `auto`. Every record item and decision carries `decided_by` and `confirmed`, written by `decide()` only: `operator`/true (asked and answered), `auto`/false (Shipwright assigned or drafted it under `auto`; the end list repeats them and marks a created requirement), `code`/false (decided alone by rule, no question shown). With `--run-id` the tool writes the mode it used to `ac-mode.json` beside the record (`lib/ac_mode.py`), so the F11 check skips visibly (`Q1 off: mode=off (source=flag|env|config)`) for `off`, flag included; without the marker an observable diff with no record still warns. The FIRST marker of a run is kept (a later `--ac-mode off` cannot silence F11), a marker at the head is trusted over the environment and config, and a marker saying `off` next to an AC record warns `mode off contradicts an existing record`. The warning for an asked decision that is not operator-signed uses the run's RECORDED `unattended` flag, not the finalize-time environment. `decided.json` carries `run_id` and `bind_id`, and `write_plan_stub.py` refuses a file made for another run; `--run-id` must be a plain id (`lib/ac_mode.py is_safe_run_id`), and the answers file is replaced atomically. Live: this validation and the per-unit hold. Warning-only at F11 (strict-exempt, never an error or crash): exemption on an observable diff (before the build it is only a claim), restore/unchanged without a base AC, a `restore` without a test in the diff naming it, an `unchanged` without a test naming it in the diff or already at the merge-base (`lib/ac_base_tests.py`, one `git grep`), or `unchanged` files not matching the diff (all observable files of the whole diff), wording against the committed diff's names, frozen text differing from the catalog, a catalog AC edited or removed that no item names, a record that differs from the base in a removing way or whose commit is not earlier than the first code commit (read from the commit; in a one-commit iterate order cannot be proven), an asked decision not operator-signed in an unattended run (attended inline answers are only counted: `counts.answered_inline`, one PR-body line). `answered_via` and unattended (a non-empty `SHIPWRIGHT_LOOP_UNIT_ID`, or the explicit `--autonomous` flag; never the worktree's folder name) are SELF-REPORTED, every `skipped` result carries a machine `skip_reason` (`mode_off` | `base_unresolvable` | `catalog_unparsed`); an environment fault (no merge-base, shallow clone, unusable `--base-ref`) prints `status: skipped` with a note and exits 0 (F11 still warns later), and `--sub-iterate-id` only decides whether an unattended ask carries an escalation (a standalone `--autonomous` ask exits 10 with the questions and none); `answer` signs with a per-user HMAC key and needs `SHIPWRIGHT_AC_OPERATOR_CHANNEL` when unattended: a guard against accident and casual forgery, not authentication. An ask holds ONLY its unit (`running -> held`, `record` exits 0) when `result.json` has non-empty `ac_questions` whose `question_sha256` recomputes from `bind_id` (with a campaign nonce, `--nonce`), item index, kind, original promise and the canonical options map - not the rendered text, the unit has an `attempt_id` and the loop is sub-iterate; otherwise exit 3. No event or unseen branch SKIPPED; a `work_completed` event whose `source` is not `iterate` is skipped visibly (`Q1 did not run: source=<x>`) - a campaign unit's event is always `iterate` (`finalize_iterate.py` owns that field); a stacked unit uses its own fork point. Not a PR check |
| `check_post_build_ac_review` | `verifiers/post_build_ac_check.py` | Q2 phase 1, WARNING only (strict-exempt, never a hold, never a crash): an iterate whose COMMITTED `ac-record.jsonl` froze AC items has them reviewed against the built code. `tools/ac_claims.py build` (`lib/ac_claims.py`, code only, no model) writes `ac-claims.json` beside the record - per item `ac` (`item-N` for an exemption), `kind`, `new_text`, `old_text` (catalog text at the merge-base), `decided_by`, `confirmed`, `files`, `grade` (`reject` for `operator`/`code`, `warn` for an unconfirmed `auto` or an unknown source) - as the OPTIONAL third input of `spec-reviewer` (`plugins/shipwright-build/agents/spec-reviewer.md`; without the file the shared reviewer behaves exactly as before, so `/shipwright-build` is unchanged). EVERY review path passes it when the build printed `claims` above 0: standalone Step 8, the campaign runner's Step 3.7 (`campaign-step-3-7-internal-reviews.md`), the orchestrator's 3f-bis (built in the unit worktree against `origin/{default}`), and the Codex driver (`review_via_codex.py --claims-file`, role `spec` only; `codex_spec_review_schema.json` lists `ac_verdicts` as required-nullable, `null` when no claims were passed, which records as before). Its reply adds `ac_verdicts[]` (`{ac, verdict: matches or diverges, diff_location, reason, weakens}`); `record_review_pass.py` copies the cleaned list onto the completed `spec` row (`lib/ac_verdicts.py`; entries bounded and malformed ones dropped; other review types never carry it). The check recomputes the claims from the committed record and reports each `diverges` with its cited line (marked reject-grade or warning only by `grade`), a claim with no verdict, a changed promise that `weakens`, and - visibly, never as a silent pass - **no AC review ran** (no `spec` row, one that did not run, or none with `ac_verdicts`; at small complexity the cascade may not run). A per-AC `diverges` does not change the Stage-1 `verdict`; phase 2 (refusing a completed `spec` row on reject-grade items) is NOT wired. Mode `off` (Q1), no event, a non-iterate source, an unseen branch, or an unreadable catalog SKIPPED; no record or no item passes. The reviewer is an AI: a `diverges` is evidence for a person, not proof. Not a PR check |
| `check_events_integrity` | `verifiers/events_integrity_check.py` | the branch only ADDS files under `.shipwright/events/drops/`, `.shipwright/events/archive/` and `.shipwright/events/quarantine/` (`lib/events_integrity.py` vs the trunk fork point): a modified or deleted file that exists at the merge-base, a path that is not one legal segment (traversal, hidden or overlong key), a symlink, or a drop stamped with a foreign `run` is an ERROR; a fold (every deleted event in an added archive file) and a quarantine (byte-identical twin of a zero-record file that was non-ok at the base) are recognised; SKIPPED while the change touches no event folder (every legacy repo), outside git, or with no trunk view |
| `check_intent_confirmation` | `verifiers/intent_confirmation_check.py` | every `confirmed` element of the COMMITTED `.shipwright/planning/intent.md` is backed by its latest record in `.shipwright/intent-confirmations.d/*.jsonl` (`lib/intent_confirmation_rule.evaluate`): the record is hook-written (`writer`, intact chain per file), `verified` (or a digest-only record whose digest is the file's), an accept, with an element hash equal to the committed text; an `edit` is resolved by any later verified accept of the final text (linkage to a specific change-flow record arrives with U2a2); an unticked multi-select candidate must be gone from the file, whatever its status; `assumption` needs no record. An unparseable `intent.md` is an ERROR (cannot verify), never clean. SKIPPED unless the branch changes `intent.md` or a record file (no intent, no cost). A record left out of the commit reds even when the branch touches neither file. Tamper-evident, not tamper-proof: a naive hand-written line is visible, a scripted forgery via the library is not detectable by F11; U2c: an element `confirmed` at the merge-base that this branch reworded and set back to `assumption`, or removed, needs a verified record of THIS branch naming it (`evaluate_change`: a confirmed element reworded, demoted or removed needs the latest record of the branch to accept the new text (a demotion: a reject of it), a removal is backed only by an unticked non-goal candidate with the removed text's hash; deleting the file removes every element; an unparseable merge-base `intent.md` is cannot-verify); a record file the working tree has but git ignores is named as gitignored, and a git read failure is never reported as "not in the commit"; see constitution `never-intent-self-confirm` |
| `check_frozen_authority` | `verifiers/frozen_authority.py` | every NEW entry an iterate adds to an `approved_deltas.json` (head against the merge-base, so a rewritten old entry counts as new) carries `authority = {kind, ref}` and it resolves: `iterate` only for prose that moves no trace, promise lock or scenario of the same plugin; `brief_decision` against a `FC-nn` row (outside code fences) of a campaign brief file (`.shipwright/planning/campaigns/<name>-BRIEF.md`) on the BASE commit (names the file, this unit; a unit-specific row fits no unit-less run); `iterate_confirmation` against an operator-confirmed `change`/`remove` item answered by the operator or inline in the last freeze of the run's `ac-record.jsonl` (never in an unattended unit, read from the unit id or the record's own flag; the AC mode there is `auto`); `chat` only with a `reason`. A change of the guard itself (freeze test, lock writer, freeze harness, lock files, deltas file, plugin `pyproject.toml`, conftests) accepts only `chat` with a `reason`, and the gate fires on such a changed file or on entries leaving the deltas file even when no `approved_deltas.json` entry is new (a re-pin writes none); exception entries (`chat`, guard, a confirmation typed in the chat) show in the detail of a pass. ERROR at every complexity, fail closed on an unreadable diff or a deltas file that is not a JSON list; a diff that changes neither an `approved_deltas.json` nor a file the BASE commit's `golden.lock.json` froze passes; a changed frozen file needs an entry whose `after` equals its new sha256, whatever the freeze test does (or the head lock pins exactly that hash; a deleted or renamed frozen file is refused) (a conftest or pyproject of a project that froze nothing is no guard). Rules and the four kinds: `docs/frozen-file-approval.md`; the report command is `tools/check_frozen_authority.py`. Limit: the text of `chat`/`approver` is written by the run; CODEOWNERS and PR review stay the backstop. Not a PR check |
| `check_findings_closed` | `verifiers/findings_closed_check.py` | ADVISORY (WARNING, strict-exempt; the generator's final report, G9, blocks): a campaign `.shipwright/planning/campaigns/*-FINDINGS.md` the branch changed still holds findings (`D<n>` rows or bullets, `F-<nn>`/`W-<nn>`) with no well-formed `Disposition:` line, read from the committed bytes (`lib/findings_disposition.analyse`, the same reader as `checks/check_findings_closed.py`). SKIPPED unless the branch changes such a file. Format: `docs/plugin-conversion-rules.md`, "Findings disposition format" |
<!-- claim-checks:end -->

Closed vocabularies live in `shared/scripts/lib/reason_codes.py` (one frozen set per family:
`untestable`, `review_not_run`, `test_exemption`, `spec_impact_none`). Review-record entries may carry a `reason_code`
(`record_review_pass.py record|close-missing --reason-code ...`; a record without one is legacy and
stays valid). The exemption count is part of the F5c entry and is printed by
`shared/scripts/tools/exemption_summary.py` into the F12 summary and the PR body.

**Where each claim gate is described** (one place per gate; the decision record is in
`.shipwright/planning/adr/`): registry and vocabularies `iterate-2026-10-08-u0-foundation-gate-registry-reviews`;
test-tag binding above, `iterate-2026-10-08-u1-test-tag-gate-reviews`; review record (every complexity,
`trivial-auto`) in *Review-record gate*, `…-u3-review-record-trivial-reviews`; cascade trigger above,
`…-u4-cascade-trigger-100-reviews`; F0.5 surface claim in *Browser Verify + End-to-End Verification Gate Semantics*, `…-u5-surface-check-surface-claim`;
spec-impact reason codes and `change_type` diff check below, `…-u6-requirement-gate-reviews`; unavailable
external review in *Review-record gate*, `…-u10-autonomous-external-review-reviews`; RTM hook override log,
not-measured requirements and commit target under `check_rtm_coverage`, `…-u13-rtm-hook-followups-override-and-target`; the 80% commit hook measuring requirement coverage from the committed manifest in *`check_rtm_coverage` in detail* (Which manifest / What is measured / Fallback and WARNs), decision drop `iterate-2026-10-08-u9-rtm-80-hook` (no ADR file);
the scenario that breaks each gate in isolation, `…-u11-integration-scenario-claims-scenario`. `check_surface_verification`,
`check_review_record` and `check_test_completeness_ledger` are historical F11 checks (still in `run_all_checks`),
not registry entries.

`spec_impact_none` is why an iterate's `spec_impact: none` leaves every requirement untouched
(`behavior-preserving`, `restores-specified-behavior`, `docs-only`, `tests-only`, `tooling-only`,
`infra-only`, `compliance-only`). `lib.fr_gates.run_fr_gates` enforces it on both event-write paths
(the `record_event.py` CLI and F5b `finalize_iterate._record_event`) for feature, change **and bug**
iterates; F5b stamps `intent` from the run's iterate entry when the extras omit it. Refusal codes:
`spec_impact_none_requires_reason_code` (no closed code; also `spec_impact_none_requires_justification`,
`spec_impact_reason_code_contradicts_change_type` for e.g. `docs-only` next to `change_type: tooling`,
`spec_impact_intent_mismatch`), `fr_gate_specs_unparsed` (specs exist but parse to zero requirements,
so a declared FR id cannot be verified), `change_type_not_covered_by_diff` (a no-FR `change_type`
does not cover a changed path; `lib/change_type_paths.py`; a requirement catalog
`.shipwright/planning/<split>/spec.md` is covered by no label) and `change_type_diff_unavailable` (git is
present but the fork-point diff is not: no trunk ref, a trunk with no shared history, git failing, or a
`stack_base_ref` that is not an `iterate/*` ancestor of HEAD). A stacked campaign unit's event carries
`stack_base_ref` (its parent unit branch) so the diff starts there instead of at the trunk. F5b's
idempotent re-run (same `run_id`) returns the recorded event id only after these gates have judged the
re-run's own event.
F11 `check_spec_impact_recorded` WARNs (does not fail) on a justified `none` without a closed code.

## Phase Validators

**File:** `plugins/shipwright-run/scripts/lib/phase_validators.py`

The test / changelog / deploy / compliance validators live in `phase_validators_late.py`, the split-aware design / plan validators in `phase_validators_split.py`, and the canon bridge in `phase_validators_canon.py`; `phase_validators.py` re-exports them into `_VALIDATORS`.

`validate_phase(step, project_root, *, split_id=None, run_id=None)`: `split_id` is the phase task's own split, `run_id` goes to the canon bridge (which falls back to `SHIPWRIGHT_RUN_ID` only when it is None). Split membership comes from `phase_task_planning._resolve_splits_with_fallback` — the same authority `freeze_splits` uses (design config first, then project config). A canon check that did not run is visible as a note (`kind: canon_degraded`), but an inform-level one leaves the result `valid=True`; A4 must treat a degraded result as ask in unattended mode. An absent verifier package (`tools.verifiers` cannot be located), or no run id at all (so `phase_history` was not checked), adds an inform note prefixed `[canon-degraded]` with `kind: canon_degraded`; a locatable verifier package that fails to import, or an explicitly empty `run_id`, is ask-level with the same `kind`. Only `scope=library` counts as a no-UI run for design today; the brief's `ux_shape` / `ui_host` must extend that one rule (mirrored from `design_checks._NO_UI_SCOPES` and pinned equal by a test), not add a second. Until the gate callers pass `run_id` (campaign A4), a v1 `update-step` without `SHIPWRIGHT_RUN_ID` records the inform note on every completion.

Called by `orchestrator.py:update_step()` before marking a phase complete. Returns issues with severity `ask` or `inform`.

| Phase | Severity | Validation Check |
|-------|----------|-----------------|
| project | ASK | Config exists, splits defined, spec.md per split |
| design | ASK | Screens exist in `.shipwright/designs/screens/*.html`; otherwise legacy `.shipwright/planning/<split>/mockups/*.html` for every split (or the task's split). No screens and no splits asks. A run with no UI (`scope=library` in `shipwright_run_config.json`) skips only this screen check, with an inform note — the canon checks still run. A `skipped` design task in `phase_tasks[]` is no exemption (reachable via `recover-phase-task --force-status skipped`) |
| plan | ASK | Sections defined in build config (Build-owned, unseeded at plan time) or, when it lists none, the plan's own `.shipwright/planning/<split>/sections/*.md` files (then only their presence is checked here; completeness against the plan manifest is the `plan_checks` canon's job); section .md files exist under the task's split, which must be one of the resolved splits when there are any (falls back to `current_split`; asks when the build config's `current_split` names another split, unless that split's sections are archived under `split_<prefix>_sections`, which are then used) |
| build | ASK | All current-split sections complete, all have tests_total > 0 |
| test | ASK | `shipwright_test_results.json` exists; all layers have results or a skip reason (`reason` or `skip_reason`, a non-blank string); unit/smoke must pass (outcomes checked); E2E failures logged as inform-level warnings |
| changelog | ASK | `CHANGELOG.md` exists |
| deploy | PASS | Always passes |

> Plan v7 Option Z removed the `compliance` row — compliance is no
> longer a pipeline phase, so it has no `update-step` gate. The
> `_validate_compliance` function is retained only for backwards
> compat with legacy configs recording `"compliance"` as a completed
> phase (pre-v7, and pre-campaign-`p4-04-retire-write-once-steps` in
> whichever field a given config carries it).

**Override mechanism:** `--force` on `update-step` overrides the **verdict**, never the
**check**. The validator runs either way; what `--force` changes is that ask-level
findings no longer pause the run.

A forced **completion** requires `--force-reason "<why>"`: the CLI refuses
`--status complete --force` with a blank or absent reason, and `update_step()`
raises `ValueError` for the same call on a non-standalone run. Two deliberate
narrowings: `--force` on a non-completion status (`in_progress` / `failed`)
overrides nothing and needs no reason; and the library skips the demand for a
**standalone** run, where the gate never runs and nothing is recorded. The CLI is
stricter on that one arm on purpose — a person typing `--force` at a terminal is
making an interactive override whether or not there is anywhere to file it.

Each forced completion of a **non-standalone** step appends one entry to
`shipwright_run_config.json` → `validation_overrides[]` — `{step, at, reason,
waived, gate_result, overridden_issues, inform_count}`, written by
`orchestrator_pkg/validation_record.py` and declared in
`shared/schemas/run_config.v2.schema.json`. A step that completes with a clean gate
and no `--force` writes **no** entry, so the presence of a record is itself the
signal.

`gate_result` has four values: `fail` (ask-level findings were overridden —
`waived: true`), `pass` (a validator ran and found nothing — force was used but
nothing was actually waived), `not_checked` (**no validator exists for this
step**, e.g. `security`, which has no `_VALIDATORS` entry; recording that as `pass`
would mint a claim that a gate had been satisfied where none exists), and `degraded`
(no ask-level finding, but a `kind: canon_degraded` note says the canon checks did not
fully run — the verifiers were not importable or no run id was known — so `pass`
would claim more than was checked).

A **standalone** (bare-phase) invocation is excluded from the record: the gate is
skipped and no entry is written, because the gate never ran and so nothing was
overridden. (The CLI still asks for a reason there; see above.)

Retention is capped (`MAX_VALIDATION_OVERRIDES`); an eviction bumps
`validation_overrides_dropped` so truncation is never silent. `validation_notes`
is REPLACED per step rather than appended, so a pause → `--force` retry (which
re-runs the gate) does not duplicate inform notes into the tracked dashboard.

> Before iterate-2026-07-27-phase-gate-override-evidence, `--force` skipped
> `validate_phase` **entirely**: nothing knew what the gate would have said, nothing
> recorded that an override happened, and inform-level notes were dropped on that
> path too. Afterwards the run config said only "this phase completed" — a phase
> that passed cleanly and one that was waved through left byte-identical state,
> which FR-01.01 requires to be distinguishable.
>
> A validator that *raises* is caught and surfaced as an ask-level `[gate-error]`
> issue rather than propagating: unforced it pauses fail-closed with a readable
> reason; forced it completes with the crash recorded as what was overridden. (Force
> used to be the escape hatch for a broken validator precisely because it skipped it.)

**Flow:** `update-step --status complete` → validator runs → if ASK issues found → returns `status: "needs_validation"` → SKILL.md asks user → user says "continue" → `update-step --status complete --force --force-reason "<why>"` → validator runs again, its findings + the reason land in `validation_overrides[]`, phase completes.

> **`update-step` is INERT in a driven single-session run** (drivability guard,
> iterate-2026-07-14-phase-invocation-mode, `orchestrator_pkg/cli.py`). The flow above is
> the **v1 / standalone / legacy / adopted** path. In a driven run (`mode:
> single_session`) `single-session-apply` owns phase completion — `update-step` makes NO
> run-state write and returns `{driven_run: true, state_mutated: false}`. This is
> mechanical enforcement of the existing canon (`run/SKILL.md`: *"the loop's two
> subcommands are the only way phases advance"*). Without it, a phase skill that resolved
> `pipeline` (see § Invocation mode) would call `update-step` and could write
> `status: "needs_validation"` — the same key `resolve_next_dispatch` reads before the
> phase_tasks frontier — permanently halting a structurally healthy run.

**Driven-run gate and override (`single-session-apply`, campaign
brief-driven-run-a-real-gates A4).** The same validators run inside apply through
`orchestrator_pkg/phase_gate.py`, between the artifact guard and `freeze_splits`, only for
an `ok:true` result on a current (`version` + `sessionUuid`) `in_progress` task — so a
stale apply keeps `stale_version` / `stale_session` and a double apply its idempotent
answer. `run_phase_gate` gets the task's `splitId` and the run id the canon
`phase_history[<phase>] has run_id` check must find (`orchestrator_pkg/gate_run_id.py`, A5
review). Only an entry recorded during THIS task counts: `at` between the claim
(`startedAt`) and now + 5 min, and for a split task a `split` that is absent or names it.
Among those, the config's `runId` if one carries it, else the newest one's id; with none,
a sentinel id (`<runId>:no-phase_history-entry-since-claim`) no entry carries, so the check
fails and names it, even when an earlier split's or claim's entry carries `runId`. Phase skills mint
their own `SHIPWRIGHT_RUN_ID` when none is set, and `phase-runner.md` exports the run's
`runId` before a skill's finalization block (project/design/plan keep a pre-set id since A5);
all four skills pass `--run-id "$SHIPWRIGHT_RUN_ID"`, so the C3 marker and the entry carry
one id. The build check `phase_history[build] has sections` takes the newest entry for the
id, preferring the current split's. An absent `runId` stays None (the canon
bridge falls back to `SHIPWRIGHT_RUN_ID`); an explicitly blank one stays blank and is
ask-level there. `integration-tests/test_phase_gate_real_skill_canon.py` runs the skills'
real finalization blocks against the gate. A `canon_degraded` note counts as an ask-level finding here (a v2
override over it records `fail`, not `degraded`), and a degraded or crashed (`[gate-error]`)
check is `retryable: false`, as is a Phase-Quality critical-gate finding (`kind:
critical_gate`, read from the latest Stop-hook audit file, which a re-dispatch need not
refresh). The promotion reverses `phase_validators_canon._degraded`'s "inform, not ask" on
this path only. Because a missing verifiers package therefore stops EVERY enforced apply,
A5 proved `shared/scripts/tools/verifiers` resolves (and the real gate runs clean) in every
layout the run plugin ships in before turning enforcement on —
`plugins/shipwright-run/tests/test_phase_gate_cache_layouts.py`: the Claude cache
`<cache>/shipwright/shipwright-run/<version>` and its `plugins/shipwright-run` mirror (both
next to `<cache>/shipwright/shared`), the Codex umbrella bundle (`<bundle>/origin/
shipwright-run` + `<bundle>/shared`), and the dev checkout / git worktree. The `shared/`
tree must be present (the SessionStart healer `ensure_shared_cache.py` mirrors it on a fresh
install); where the verifiers are missing the gate fails closed, never open.

- **Enforcement is ON by default** (`ENFORCE_PHASE_GATE_DEFAULT = True` since A5, a function
  parameter — no config key or environment variable can turn it off; a test passes
  `enforce_gate=False`). Off and no override: the gate is not called (the failed-task
  refusal and the attempt realignment below apply regardless). A raw
  `orchestrator.py complete-phase-task` with an `ok:true` result on a `single_session` run is
  refused `use_single_session_apply` (exit 2) — it would skip the gate and the override
  record; an `ok:false` strict-stop still goes through. Nothing in the repo completes a
  driven phase that way: the master completes through `single-session-apply`, and the tests
  that drive a run play an honest phase-runner with real minimal artifacts
  (`shared/testkit/minimal_valid_project.py`, importable from both test roots; a change to a
  phase validator or canon check that the builder no longer satisfies must update the
  builder in the same diff). A run started before A5 and resumed after it is gated from its
  next apply on: its artifacts are checked like any other, and the documented way past a
  phase it cannot satisfy is `--override-reason`. Only this gate changed: the separate
  `SHIPWRIGHT_ENFORCE_CRITICAL_GATES` switch (the W5/W6/W7 critical-gate promotion) stays
  opt-in. **Rollback is a code change:** there is no runtime off switch, so turning the gate
  off again means setting `ENFORCE_PHASE_GATE_DEFAULT = False` in a commit (and a release).
  **Known event loss in driven runs:** a phase skill records its own `phase_completed`
  before apply; `record_event` dedups `phase_completed` by `(phase, splitId)` within a
  session (first wins), so the loop's own end event for that pair (the one carrying
  `phaseTaskId`) is dropped, and the tracked end is the skill's (pinned by
  `test_phase_gate_real_skill_canon.py`). Canon C1's event lookup is not scoped per run or
  split either.
  **Skip escape hatch, with a recorded reason (gate-honesty follow-ups, superseding A5
  decision 4):** `recover-phase-task --force-status skipped --reason "<why>"` (and
  `single-session-recover`) moves an `in_progress` task to terminal `skipped` with no gate
  and no override record. The reason is **always** required, not only after a gate
  rejection: a stuck phase that never reached its gate needs a trace just as much. It is
  stored as `skipReason` and sent as a `phase_skipped` event (see Crash Recovery above).
  `skipped` stays distinct from `done` in `phase_tasks[]`, the design validator refuses to
  treat a skipped task as an exemption, and no successor is planned, so the pipeline does
  not advance past a skipped phase (the next `single-session-next` answers `blocked`). It
  is an operator command; `phase-runner.md` forbids a phase-runner recovering anything.
- **A gated completion leaves a record on the task (gate-honesty follow-ups, superseding
  A5's "a pass leaves nothing"):** every apply that ran the gate and completed (a pass,
  a pass that could not check, `not_checked`, or an `--override-reason`) writes
  `phase_tasks[].gate = {result, checked, phase, splitId, runId, at, issueCount,
  informCount, overridden}` in the **same locked write** as the completion
  (`phase_gate.gate_record` through `complete_phase_task(on_complete=...)`; the override
  record runs first, so its refusal still reads `override_requires_human` and writes
  neither). `runId` is the id the canon `phase_history` check was run against
  (`gate_run_id.canon_run_id`), so a phase skill's minted id is named. The task is the one
  home: `validation_overrides[]` stays "a person waived something" (an override writes
  both), a rejection writes neither, an ungated test apply writes none, and any recover
  drops the record. **Inform notes are still returned, not persisted (A5 decision 5
  kept):** the `gate` block of the apply payload carries them, the record only counts
  them (`informCount`); the full canon re-runs at the phase's own checks and at
  compliance, so storing a second copy adds nothing.
- **Re-dispatch fences the earlier attempt:** `single-session-next` on a task that is
  already `in_progress` (gate retry, crash resume) rotates its `version`, so a phase-runner
  result from an earlier dispatch is refused `stale_version` (exit 2) even when it arrives
  while the newer attempt's gate is running (the completion re-checks under the lock), and
  changes nothing. A stale or double apply of a design result no longer re-freezes splits
  either: apply reads the split authority before the lock and writes `splits_frozen` +
  `splitMode` inside the completion's own locked write (`completion_hook`, after the owner
  + version check), so a stale design apply — also one whose re-dispatch landed while its
  gate ran — freezes nothing.
- **Rejection:** `{ok:false, reason:"phase_gate_failed", issues, inform, checked, attempt,
  gate_rejections, max_gate_retries, retries_exhausted, retryable, terminal,
  override_allowed}`, exit 1 (`override_allowed` is false when the run's autonomy is not
  `guided` / `autonomous`, so "go ahead anyway" is not offered);
  run_config and the task are unchanged and the rejection is counted in loop state
  (`gateRejections`). `terminal` is `null` while a retry is due: neither the dispatch count
  (`attempt`) nor this rejection's number exceeds `MAX_GATE_RETRIES` = 2, so re-applying
  without a new `single-session-next` still reaches the cap. Both counters reset on advance
  / recover, and when `single-session-next` realigns a pointer that drifted to another
  task. With no loop state describing this task of this run (none, another run's, a
  pointer at a different task, or a malformed one) `attempt` and `gate_rejections` are
  `null` and the terminal is taken **at once** (A5 review: an uncounted rejection must not
  be retryable forever) — a driven run that sends every retry through
  `single-session-next` is counted and gets its retries. Then `ask_human` (guided, or an unknown autonomy value — still non-mutating) or
  `failed` (autonomous / unattended): apply calls `mark_phase_failed` with the issues and
  returns the ordinary strict-stop shape (`ok:true`, `run_status:"failed"`) plus a `gate`
  block; recoverable with `single-session-recover`.
- **The cap holds in code, not by the master's cooperation (gate-hardening-leftovers):** an
  `ask_human` terminal records `gateTerminal = {phaseTaskId, version, issues}` in loop state
  (also for a terminal no loop state counted: onto this run's loop state, else a fresh one).
  While it matches the frontier task at its current `version`, `single-session-next` (and the
  read-only resolver behind the resume card) answers `{action:"ask_human", reason:
  "phase_gate_terminal", task, version, issues, override_allowed, recover_useful}`, exit 0,
  and claims,
  rotates and counts nothing. A person then picks one of: `single-session-apply
  --override-reason` with that `version` (completes the task; only when `override_allowed`),
  `single-session-recover` (bumps the version, so the marker goes stale: fresh tries — not
  offered when `recover_useful` is false, i.e. an archived split, whose re-dispatched build
  would work on the next split), or `mark-phase-failed`. The marker needs no reset of its own: any version bump or a move of
  the frontier makes it stale, and an unreadable loop state never blocks the resolver.
  Scope: only the single-session loop writes and honours it (a v1 `update-step` does
  neither), and only the loop's own dispatch command is gated — a raw
  `claim-phase-task` is not refused, the same trust boundary as before, narrowed.
- **An archived split is judged on its own sections:** for a non-final split the build skill
  runs `archive_split` before apply (`sections` becomes `[]`, the split's sections move to
  `split_<prefix>_sections`). The build validator and the canon build checks read the task's
  split through `sections_for_split` (`phase_validators_split`, mirrored by
  `shared/scripts/tools/verifiers/build_split.py` and pinned equal by a test): when the build
  config's `current_split` is another split, they judge that split's archived bucket — only
  when `archive_split` recorded that exact name in `completed_splits`, so a shared or
  leftover prefix bucket is not taken for it. An ask
  on an archived split carries `kind: archived_split` (a finding with its own kind keeps it
  and gains `archived_split: true`) and is `retryable: false` — a
  re-dispatch builds the NEXT split and cannot change it. The canon checks get `split_id`
  only for an archived split; a canon `run_build_checks` too old to take it is then an
  ask-level `canon_degraded` note, not a crash. Not covered: a v1
  `update-step --step build` passes no split, and the plan canon checks get none.
- **Order of a design apply:** gate first, then the split authority is read (outside the lock),
  then `freeze_splits` runs inside the completion's locked write; a rejected apply leaves the
  config byte-identical. The gate's split check and the freeze read the authority separately,
  so an edit to the design / project config between the two is not caught.
- **Override:** `--override-reason "<why>"` runs the gate (enforced or not) and
  writes the `validation_overrides[]` record — plus `phase_task_id`, `split_id`,
  `autonomy`, `entrypoint: "single-session-apply"` — in the **same locked write** as the
  completion (`complete_phase_task(on_complete=...)`; a raising hook writes nothing and
  returns `on_complete_failed`). Refused: a blank reason (`override_reason_required`), an
  `ok:false` result (`override_requires_ok_result`), and any autonomy off the allowlist
  `guided` / `autonomous` (case and spaces ignored; `unattended`, a typo or an absent value
  → `override_requires_human`, re-checked on the locked config inside the hook; the raw
  value is recorded). The refusal is recognised by type (`phase_gate.OverrideRefused`, caught
  in `completion_hook`), not by class name. The refusal stops a cooperative caller only:
  `phase-runner.md` forbids a phase-runner calling apply, `complete-phase-task` or the
  override at all. **Exact limit:** nothing proves a person made a v2 override. Whoever can
  run `single-session-apply` can pass `--override-reason`; the record names the reason,
  autonomy and entrypoint, not who typed it. All
  of this is checked only when the task is still open: a stale apply
  keeps its CAS answer, and a double apply its idempotent one with
  `override_skipped: "task_not_open"` (nothing recorded). The gate itself is read before
  the lock, as on v1.
- **A raw `claim-phase-task` re-claim does not rotate `version`, on purpose:** only
  `single-session-next` dispatches, and it rotates through `redispatch_phase_task`; rotating
  inside the claim too would bump twice there and break the documented idempotent re-claim by
  the same session. No production caller re-claims raw (only the CLI and tests), and a raw
  `ok:true` completion is refused anyway. A version-less task reads as version 1 everywhere
  (`phase_task_core.DEFAULT_TASK_VERSION`).
- **Failed stays failed:** `complete_phase_task` refuses an `ok:true` completion of a
  `failed` / `skipped` task (`invalid_status_for_completion`, exit 2) — only recover
  re-opens one. Previously a re-apply could turn a failed task done.

---

## Subagent Timing & Data Flow

### section-builder (Build Phase)

```
section-builder subagent
  → writes code, runs tests
  → calls update_section_state.py (updates shipwright_build_config.json)
  → returns JSON result to orchestrator
orchestrator autopilot loop
  → checks get-build-progress → split_done?
  → only after ALL sections done: update-step --step build --status complete
  → validate_build() fires (checks current split sections only)
```

### test-runner (Test Phase)

```
test-runner subagent
  → runs unit tests (vitest)
  → runs smoke test (HTTP health check)
  → Step 3.5: checks e2e/ for .spec.ts files
    → if missing: reads .shipwright/planning/*/claude-plan-e2e.md
    → generates e2e/flows/*.spec.ts + e2e/pages/*.page.ts
  → verifier checks every planned journey against spec names/body text; a
    greenfield gap blocks, while an inherited brownfield gap remains a tracked follow-up
  → runs Playwright E2E (against dev server)
  → writes shipwright_test_results.json to project root
  → returns JSON result to orchestrator
orchestrator
  → parses result (unit/smoke/e2e with real counts)
  → if E2E plans exist but E2E skipped: AskUserQuestion
  → calls update-step --step test --status complete
  → validate_test() fires (checks results file exists, all layers have results)
  → update_build_dashboard.py with "X/Y unit, A/B E2E"
  → update_compliance.py --phase test (reads test results for evidence)
```

### opus-plan-reviewer (Plan Phase, Step 5-int)

```
Step 5, before any of Branch A/B/C — no dispatch token, no hook:
  the skill resolves `plan_review` via resolve_model_tier.py, then
  spawns opus-plan-reviewer directly via the Agent tool
opus-plan-reviewer subagent (Read/Grep/Glob only, model: inherit in its own
  frontmatter — the Agent tool's model= parameter carries the resolved tier,
  omitted when "inherit" so the subagent runs on the session's own model)
  → reads {planning_dir}/plan.md + {spec_file}
  → returns findings (JSON) to the skill, does not write files itself
plan SKILL
  → triages each finding fix/disclose/decline, appends
    `## Internal Plan Review` (with `Ran: yes|no`) to plan.md
  → logs non-trivial findings to decision_log.md
  → on spawn/parse failure: records `Ran: no`, continues to Branch A/B/C —
    the Pre-5b Checkpoint (not this pass) decides whether the Self-Review
    Fallback runs before Step 5b's marker write
  → writes NO review-record row and NO marker of its own — this phase has no
    run_id to record against (findings-count/reason on the existing
    Step 5b `mark-review-state.py` call carry its outcome where relevant)
```

### opus-plan-reviewer (Iterate Phase, Internal Plan Review sub-step)

```
Medium+ complexity, before Branch A/B/C — the iterate's own arm (mirrors
Step 5-int above, over the iterate spec + mini-plan instead of plan.md):
  the skill resolves `plan_review` via resolve_model_tier.py (§F), then
  spawns shipwright-plan:opus-plan-reviewer (cross-plugin Agent spawn)
opus-plan-reviewer subagent
  → reads the iterate spec + mini-plan
  → returns findings (JSON) to the iterate skill
iterate SKILL
  → triages each finding fix/disclose/decline, appends
    `## Internal Plan Review` to the iterate spec (never plan.md — this run
    has none), notes `Ran:`/`Status:` in the iterate ADR
  → on spawn/parse failure (incl. shipwright-plan not installed): records
    `Ran: no`, continues to Branch A/B/C — iterate's self-review already runs
    unconditionally at every complexity, so this pass is additive, not a
    fallback trigger
  → when `Ran: yes`: records a `plan_internal` review-record row via
    record_review_pass.py (this phase DOES have a run_id) — the row an
    operator-configured `floors.plan_review` judges
```

### architecture-internal-reviewer (Plan Phase, Step 5-int-arch)

```
Step 5, immediately after Step 5-int, before Branch A/B/C — no dispatch
token, no hook. A SEPARATE fresh-context agent from opus-plan-reviewer, not
an extension of it — the point is escaping the plan's own reasoning frame:
  the skill reuses `plan_review` (already resolved at Step 5-int — SAME role,
  no fifth role minted, no second resolve_model_tier.py call), authors
  {planning_dir}/architecture_brief.md
  from the template FIRST (Step 5a downstream re-reads/refreshes this same
  file, it no longer authors it), then spawns
  architecture-internal-reviewer directly via the Agent tool
architecture-internal-reviewer subagent (Read/Grep/Glob only, model: inherit)
  → reads the architecture brief + {spec_file} — NEVER plan.md, so it cannot
    read the plan's own rejection rationale (the anchoring defense; prose-only,
    same softness as the external architecture-review brief's own defense)
  → returns findings (JSON) to the skill, does not write files itself
plan SKILL
  → triages each finding fix/disclose/decline, appends
    `## Internal Architecture Review` (with `Ran: yes|no`) to plan.md
  → logs every finding to decision_log.md
  → declined/disclosed severity:high STOPs per gate_catalog.json's
    `plan.architecture-internal-review-high-severity-declined` (its own id,
    not Step 5-int's)
  → on spawn/parse failure: records `Ran: no`, continues to Branch A/B/C
  → under a real Codex CLI driver (decided by harness identity — not by
    `--driver codex` or `CODEXTENDER_ACTIVE`, both of which are also true
    under Codextender): does NOT spawn — runs
    `review_via_codex.py --role architecture_internal` (own schema, own
    canonical basename `architecture_internal_reply.json`, inputs brief +
    spec, high reasoning effort; reusing `plan_review` would collide on the
    basename Step 5-int's real pass writes) and records `Ran: yes`. Under
    Codextender the Agent tool works (proxy-mapped to `sol`): it spawns and
    records `Ran: yes`
  → writes NO review-record row and NO marker of its own — same as Step
    5-int, this phase has no run_id to record against; does NOT carry the
    Pre-5b gate (only Step 5-int or a completed Branch A review count there)
```

### architecture-internal-reviewer (Iterate Phase, Internal Architecture Review sub-step)

```
Medium+ complexity, immediately after the Internal Plan Review sub-step,
before Branch A/B/C — the iterate's own arm (mirrors Step 5-int-arch above,
over the iterate spec instead of plan.md; never the mini-plan, same
anchoring defense):
  the skill reuses `plan_review` (already resolved at §F for the Internal
  Plan Review sub-step — SAME role, no second resolve_model_tier.py call),
  authors .shipwright/planning/iterate/{run_id}/architecture_brief.md from the
  template FIRST (step 2a downstream re-reads/refreshes this same file, it
  no longer authors it), then spawns
  shipwright-plan:architecture-internal-reviewer (cross-plugin Agent spawn)
architecture-internal-reviewer subagent
  → reads the architecture brief + the iterate spec — NEVER the plan or
    mini-plan
  → returns findings (JSON) to the iterate skill
iterate SKILL
  → triages each finding fix/disclose/decline, appends
    `## Internal Architecture Review` to the iterate spec, notes
    `Ran:`/`Status:` in the iterate ADR
  → on spawn/parse failure (incl. shipwright-plan not installed): records
    `Ran: no`, continues to Branch A/B/C
  → under a real Codex CLI driver only (NOT Codextender, whose Agent tool
    works): does NOT spawn, dispatches `review_via_codex.py --role
    architecture_internal` over the brief + the sanitized spec copy and records
    `Ran: yes` with a `--transport codex` row (on transport error: `Ran: no
    (capability failure)`, and the Step 7 sweep closes the row)
  → when `Ran: yes`: records an `architecture_internal` review-record row via
    record_review_pass.py (metadata-only, same shape as `plan_internal`) —
    the row `floors.plan_review` also judges
  → campaign sub-iterates: `sub-iterate-runner` carries the `Agent` tool and
    spawns this arm and `opus-plan-reviewer` itself (Step 3.5, `model=opus`),
    recording `architecture_internal` / `plan_internal` `completed`; only when
    the spawn cannot happen does it record them `not_run --reason-code
    no-spawn-site` (never promoted by the orchestrator's `3f-bis`)
  → the EXTERNAL architecture call IS wired in campaigns (runner Step 3.5
    Branch A, body in `campaign-step-3-5-plan-review.md`): the runner authors
    the brief itself, and a `reject` from either reviewer HALTS the unit —
    `escalated` / `architecture_review_rejected`, both verdicts + the
    recommended alternative inline in result.json; `autonomous_loop.py record`
    exits 3 (3f STRICT-STOP) and campaign-mode.md finalize step 5 surfaces it
```

### section-writer (Plan Phase)

```
section-writer subagent (has a Write tool — SS4)
  → generates section spec content
  → WRITES {planning_dir}/sections/{NN-name}.md itself (direct persistence)
  → SubagentStop write-section-on-stop.py fires = non-blocking fallback
       (no-op if the file exists; salvages from transcript only if missing)
design SKILL (Brief mode, no hook; `scripts/checks/record-non-ui-frs.py`, after Step 6 and before the `fr-coverage` gate)
  → autonomous run (brief package, or autonomy autonomous/unattended, only while the run's status is not `complete`): every unmapped FR whose `brief.md` section states `UI: none` on a line of its own
    (the brief format's non-UI marker; a missing mockup reference does not count) is written under `## Non-UI FRs` in design-manifest.md citing ONE decision-log entry the tool appends
    (`write_decision_log.py`); no screen is invented. Exit 1 lists `ask[]` (no `UI: none` marker, or a section that names an unmapped Mockup):
    only those stay a question. Interactive run: untouched (`action: ask`).
plan SKILL Step 9 design check (no hook; `check-plan-gates.py --gate sections` +
  `check-design-contradictions.py --record-decisions`, lib `plan_design_check.py`)
  → autonomous run (brief_package in shipwright_run_config.json, or autonomy
    autonomous/unattended, only while the run's status is not `complete`): section text vs approved screens in .shipwright/designs/screens
    (quoted UI text near-misses, breakpoint widths, kit colors); fails on an unresolved
    mismatch or a `Design contradiction:` line not marked `rule cannot decide`; the rule
    (screen over section text, explicit brief override over screen) is written as
    `Design decision:` and logged as `Plan Design Decision — {split}/{section}`.
    Interactive run: notes only. Build treats a recorded `Design decision:` as resolved
    and stops only on an unresolved `Design contradiction:`.
    Size target vs behaviour (autonomous run): a section's "under ~N lines" is soft; the spec-reviewer's size-target
    carve-out passes a split into further modules and rejects cut behaviour or a raised limit (build SKILL +
    `references/requirement-writeback.md`); ask only when no split is possible.
design SKILL `standalone` gate (`check-design-gates.py`, lib `autonomous_rules.standalone_findings`)
  → autonomous run with an applied brief package: an external `<a href>` the package's own `mockups/` carry is
    kept (`kept_approved_links`) once `verify_package` re-checks the package against the hash run_config records
    (never from the editable `uploads/` copy; a failed check keeps nothing, `package_unverified`, STOP and ask,
    also when the gate is green; the package is read in place after the check, the documented U3 swap window),
    every other external reference still fails; the SKILL logs it once with
    `record_autonomous_decision.py --kind approved-links`. A brief requirement no mockup shows: `--kind brief-wins`
    (screens stay as approved, Build adds it, known difference). Interactive run: unchanged, both are questions.
build SKILL Steps 1/2 + spec-reviewer item 6 (autonomous run, no hook)
  → an explicit brief value (its words occur in brief.md) wins over plan text and screens (`--kind brief-wins`);
    two constraints that cannot both hold keep the hard one over a visible extra, measured (`--kind hard-constraint`);
    installing dev tooling that package.json, pyproject.toml or the stack profile declares runs with an ADR
    (`--kind dev-tooling --scope <section>`): JavaScript installs only with `--ignore-scripts`, and only while
    every install-deciding file is unchanged since the section started (`setup_implementation_session.py`'s
    build baseline). No ranking possible, anything undeclared, or a manifest edited in this section: a question.
plan SKILL Step 9 boundary gate → only changes since `setup-planning-session.py`'s baseline count (table below).
plan SKILL completes
  → update-step --step plan --status complete
  → validate_plan() fires (checks sections exist in config + files on disk)
```

### spec-reviewer / code-reviewer / doubt-reviewer (Build Step 6, Iterate Step 8)

```
orchestrator spawns a review subagent with the run_id stated in plain text
  in the prompt (write-review-payload-on-stop.py can only find it in the
  subagent's own transcript, not via SHIPWRIGHT_RUN_ID — that env var does
  not reliably reach a SubagentStop hook)
review subagent (Read/Grep/Glob only — no Write tool, unlike section-writer)
  → returns findings (JSON) as its final message — this is the ONLY copy
    until the orchestrator acts on it
orchestrator (mandate, not a guarantee): writes the reply to its payload
  file and calls record_review_pass.py BEFORE any other reasoning or
  spawning the next reviewer (iterate-2026-08-09-compaction-state-audit) —
  a compaction landing between subagent-return and this write still loses
  the finding, which is exactly what the hook below exists to catch
  → SubagentStop write-review-payload-on-stop.py fires regardless = salvage
       backstop (no-op if reviews.json already has a terminal record for
       this review_type; otherwise extracts run_id + reply from the
       subagent's transcript and records it itself)
```

---

## The FR table's optional `Capability` column (intent-pyramid U1a)

The FR table may carry a stored `Capability` column (a CAP id, assigned by the AI) directly after `Area`: `| ID | Area | Capability | Name | Priority | Description | Basis | Layers |` (`fr_table_shape.FR_TABLE_COLUMNS_WITH_CAPABILITY`). It is optional and not filled yet (U2b fills it, U1b adds the gate rule); producers (adopt `spec_table`, the greenfield template) still emit the seven-column shape. **Every reader takes a spec with and without it**: the header-driven readers (`fr_table_reader`, `ac_catalog`, `fr_scope_check`, `grill_trace_fr_coverage`, adopt `traceability_layers`, compliance `_requirement_parse`) needed no change; the fixed-shape ones were changed (the full per-reader table is the ADR `iterate-2026-11-28-u1a-capability-column-fr-table-reader-inventory`: `fr_layer_cell_writer`, `_baseline_label_hits`, `_baseline_touch_spec`, `_baseline_b_packs`, the path-a/path-b row prompts and one integration test). `fr_layer_cell_writer` accepts either canonical header (exactly one header line in the document, whatever the mix) and takes its column count from the header it found. `_baseline_label_hits._spec_lines` resolves its bookkeeping columns (`IGNORED_COL_RE`: `Basis`, `Layers`, `Capability`, `Status`, ...) from the table header, kept across headings, instead of keeping the first five cells, and `_baseline_touch_spec` leaves a `Capability` cell out of the normative digest (a capability move by the AI is not a change to what the requirement says). Pinned by `shared/tests/test_fr_table_capability_column.py` and the two plugin tests of the same name suffix. Readers in other repos that index cells by position (shipwright-webui `fold-map.ts`, leadwright `tests/lib/spec-ac-parsing.ts`) need a follow-up before U2b fills the column.

## intent.md parser, Scenario paths parser and audit group P (intent-pyramid U1b)

**The parser (`shared/scripts/lib/intent_parser.py`, stdlib only).** `parse_intent(text)` turns `.shipwright/planning/intent.md` into the shape of `shared/schemas/intent.schema.json`; `read_intent(project_root)` returns that dict, or `None` when the file does not exist (a missing file means no intent declared, never an error). Normative format, one rule per line: YAML-like front matter with exactly `intent_version: 1` and `product`; then up to four `##` sections in the order Intent, Non-goals, Capabilities, Key scenarios; each element is ONE line `- <ID>: <text> [<status>]`, a capability `- CAP-nn <name>: <text> [<status>]`; the status (`confirmed` or `assumption`) is LAST. The parser raises `ValueError` (naming the line) on: no or malformed front matter, an unknown or repeated front-matter key, an unsupported version, an unknown, repeated or out-of-order section, any non-blank line that is not an element (a status in front of the text, a stray heading, text outside every section), an id of the wrong kind for its section, a name on anything but a capability, and a repeated id. Zero-padding is part of the id (`CAP-1` and `CAP-01` are two ids). CRLF and a BOM are accepted. What the schema owns stays with the schema (status vocabulary, two-digit padding, no FR id in a text, a capability needing a name), so a file that breaks those still parses and the schema or gate P names the exact rule. There is no limit on counts or length. `shared/tests/test_intent_schema.py` now reads its fixtures through this parser.

**The Scenario paths parser (`shared/scripts/lib/scenario_paths.py`).** `parse_scenario_paths(spec_text)` reads the AI-owned `## Scenario paths` table of a `spec.md` (`| SCN | FRs it passes |`, one row per scenario; the FR cell is separated by commas, semicolons or spaces) and `collect` merges the rows across specs. It reports tokens verbatim and judges none; whether an id is real is a cross-file question for group P.

**The Capability cell on the FR reader.** `fr_table_reader.FrTableRow` gained `capability_cell` and `capability_from_named_col` (additive, by header name only; a spec without the column has an empty cell and `False`). Group P is the one consumer.

**Audit group P (`plugins/shipwright-compliance/scripts/audit/group_p.py`), ADVISORY.** Registered in `_registry.py`, in `audit_detector`'s default group set and so in `run_audit.py` and the Stop hook's detection. No P finding is ever `fail`: a hit is `pass` with a detail starting `advisory —`, so group P cannot move `any_fail`, the exit code or the dashboard verdict. Checks: P0 `intent.md` parses and follows `intent.schema.json` (the rules the parser hands off: status words, id padding, no ids inside a text; a file that does not parse at all skips P1-P6); P1 each live FR names exactly one existing CAP in its Capability cell; P2 each CAP has at least one FR; P3 each CAP that has FRs has at least one scenario, derived SCN -> path -> FR -> CAP and never stored; P4 each path step names a live FR (a retired or unknown one is a hit); P5 each path row names a scenario that exists in `intent.md`; P6 information only (counts per section, live FR count, elements not yet confirmed, scenarios without a path, the longest sentence in words and its id) with NO size rule. A seeded violation trips exactly one rule: an FR naming zero, several or an unknown CAP (or different CAPs in two specs) counts toward no CAP, a CAP without any FR is P2 alone, and a path row already reported by P4 or P5 still links its CAP, so P3 does not echo it. **While no spec carries a Capability column** (producers write it from U2b on) P1 prints one line and P2/P3 skip as not applicable, instead of one hit per FR. **Without `intent.md` every P check is `skip` with "not applicable"** (a legacy repo is untouched). `ALL_GROUPS` in `compliance_lifecycle.py` is deliberately not widened: backlog convergence expects A-I and a never-failing group has nothing to converge. The exclusion is written in code, `ADVISORY_ONLY_GROUPS = {P}`, and `test_audit_group_registry_stop_gate_integration.py` pins registry == `ALL_GROUPS` plus `ADVISORY_ONLY_GROUPS` (no overlap). `shared/config/gate_catalog.json` is not touched: it catalogs the phase skills' question gates (AskUserQuestion and end-turn stops), not audit groups. Pinned by `plugins/shipwright-compliance/tests/test_audit_group_p.py`, `shared/tests/test_intent_parser.py` and `shared/tests/test_intent_schema.py`.

**Decision: a capability move leaves no change-history or drift entry (U1b, ADR `iterate-2026-11-28-u1b-parser-gate-p-intent-parser-and-gate-p`).** Moving an FR to another capability is AI-owned bookkeeping and says nothing new about what the requirement promises, so it stays out of the baseline digest, the label hits and `fr_change_history`. What a move does change, the coverage of the two capabilities involved, is observed live by P2 and P3 on every audit run. Whether FILLED values deserve a digest stays an open question for U2b.

## Intent question builder, read page and capability map (intent-pyramid U2a2)

Code, never the agent, builds what the person is asked and what they read first. No hook, no phase and no validator changes; all of it is pure functions over `intent.md` plus two small command-line tools.

- **`shared/scripts/tools/intent_confirm_question.py`** prints exactly one AskUserQuestion input (`{"questions": [...]}`, at most four questions) for the group (`all`, `intent`, `non_goals`, `capabilities`, `scenarios`) or for changed elements (`--diff ID --old-file F | --old-ref REF [--info-json F]`; the info file maps an element id to `moves` = a list of FR ids, `included` / `excluded` = at most 8 different element ids, anything else is refused at build time, and a question with such notes, or with an earlier OLD text, is put in a call of its own; the info file accepts no other keys); stderr says `plan <hex6>; call N of M` and `--call N --plan <hex6>` prints the next dialog (`--plan` is required from call 2 on, and refused when intent.md changed since call 1); `--no-pick-list` asks the non-goals as Accept / Reject; a preview over the limit exits 1 unless `--allow-oversize`, and then the header ends in `!` (`Intent: CAP!`, kept by the recorder as the record's group), the question and the preview top say `OVERSIZE`. Logic in `lib/intent_question.py`. **Visible text (U2b):** `--lang de` / `en` (default: `de` when the sidecar exists, else `en`) build questions whose QUESTION TEXT carries the `Stand` line and the verbatim element lines (no previews: a panel may not render them), split at 1980 characters (`lib/intent_question_visible.py`; measured 5 December 2026: the terminal question panel shows the first 2000 characters, then an ellipsis); `de` adds a German reading line above each verbatim line from `.shipwright/planning/intent.de.json` (`--de-json`), which is information, never bound (the record does not store the German text that was shown; the committed sidecar is the reference, not proof of what a dialog displayed); `--lang preview` is the older preview shape. The recorder counts the question text as shown (a question that carries the `Stand` line and `- ` lines stands on its own text: a preview cannot complete it), so only the question text counts as shown, and only an element line at column 0 (an element or `Stand` line seen only in a preview, an indented line and the older `--lang preview` shape never verify; a multi-select offering a candidate the question text does not show is unverified), a question text with a character markup can use to hide or reword text (`\ < > &`, a backtick or a square bracket other than the final `[status]`) or an invisible character (control, format, bidi, zero-width, variation selector, filler, combining overlay; allowlist rule in `lib/intent_markup.py`, also a P0 in `parse_intent`), a lone carriage return or more than 1980 characters is never verified and the tool refuses to emit it, and a forged or edited verbatim line, a wrong digest or a missing text still leaves the record unverified; the German labels (`Annehmen`/`Ablehnen`, `Neue Fassung übernehmen`/`Alte Fassung behalten`, ...) are in the fixed registry `lib/intent_labels.py`. The output satisfies the U2a1 recorder (`lib/intent_confirmation.py`) by construction: element lines verbatim, one `Stand vN <hex6>` line, labels from the fixed registry (`Accept`/`Reject`, `Take the new version`/`Keep the old one`), a reject always offered, NO recommended option, option order fixed by code. Only non-goals are a pick-list (F11 reds an unticked candidate that stays in the file; question-level preview, 2 to 4 candidates per question, chunks balanced so none has one option, every candidate readable in full in its description, else Accept / Reject; the visible-text shape has no such fallback, because the full text of every candidate is in the question itself); a group that does not fit `PREVIEW_MAX_CHARS` (3000, a conservative constant that was NOT measured live: change it in one place once Stop 2 shows the real limit) is split over several questions, never cut. A "Don't understand" label is deliberately not in the registry: a free-text Other answer is an edit, which the recorder already refuses to treat as a confirmation.
- **`shared/scripts/tools/intent_render.py [--detail]`** prints the read page (every element with id, text, status marker, the same `Stand` line, the FR mapping greyed as information) or the capability map (one block per CAP, one line per FR title from the spec tables' `Capability` column, the scenarios whose path crosses it, test counts from `test-traceability.json`; no AC text; FRs without or with an unknown CAP under "Not assigned"). Output is a pure function of the files (LF bytes, no clock), so two runs are byte-identical. Logic in `lib/intent_page.py`.
- **`Stand vN <hex6>`** (`lib/intent_stand.py`): `<hex6>` is the binding (first six hex of `doc_digest`, the only part the recorder checks); `vN` is a reading aid, the rank of the file state among the digests in `.shipwright/intent-confirmations.d/`.
- **`format_intent(doc)`** (`lib/intent_parser.py`) is the canonical writer: `parse(format(d)) == d` and `format(parse(t)) == t` for canonical `t`; it re-parses its own output and refuses a document that would read differently. Every later writer of `intent.md` goes through it.

- **`shared/scripts/tools/intent_change_report.py level|block --base-ref REF [--event-json F] [--page-link URL]`** (intent-pyramid U2c; `lib/intent_change_level.py`, `lib/intent_what_changed.py`): `level` prints JSON, the change LEVEL by code from the diff to the working tree (`none` / `fr_ac` / `cap_scn` / `intent`, highest wins; a status flip with the same text is no change; a project with no `intent.md` on either side says `not applicable (no intent declared)`), the changed elements, `needs_question` (feed each to `intent_confirm_question.py --diff ID --old-ref REF`) and `removed` (nothing to ask: F11 still wants a record). `block` prints the F12 "what changed for you" lines (1 to 3) from the spec-impact record and the FR table titles, never AC text: `none` is one line, FRs get a capability header and one sentence each, a CAP/SCN/intent change ends in the page link and "Needs your confirmation". Procedure: `references/change-level.md` of shipwright-iterate; F12 prints the block. Test cost: two in-process files, no subprocess.

- **Project phase: intent first (intent-pyramid U4).** `/shipwright-project` Step 1b writes `.shipwright/planning/intent.md` BEFORE Steps 2, 3 and 6 (elicitation order intent, non-goals, capabilities, scenarios, FRs, ACs; `shared/requirement-elicitation.md` section 0). The writer is `shared/scripts/tools/intent_write.py` (`lib/intent_draft.py`): `draft --from-json F` assigns the ids in input order, forces every status to `assumption` and writes through `format_intent` (refused while the file holds a `confirmed` element); `confirm` is the only agent-run place a status becomes `confirmed`, and only for an element whose CURRENT text the hook recorded as a verified accept (it applies `intent_confirmation_rule.evaluate` per element; an element changed after its record stays `assumption`) - it also drops a non-goal the person unticked and never writes a record. Step 4 shows `intent_render.py --summary` (writes the page to `.shipwright/runtime/intent-page.md`, prints one line per capability plus the page path as the link; the same path `intent_change_report.py` uses, constant in `lib/intent_summary.py`), then dialog 1 (`intent_confirm_question.py all`, passed through unchanged) and dialog 2 (2 to 4 plain contrast questions the agent asks, never recorded), then `intent_write.py confirm`, then the split structure is approved by path and one line per split. Not interactive (Codex, a driven run on `project.manifest-confirm` `auto-default`): nothing is asked and every element stays `assumption`. The FR table template carries the `Capability` column and a `## Scenario paths` table. Step 8 runs `check_intent_first` (`verifiers/intent_first_check.py`, registered in `project_checks.run_project_checks`, WARNING until gate P turns blocking: Full Application only; `intent.md` present and parseable, every live FR names an existing capability, every capability has an FR and a scenario path - rules P1-P3 of audit group P in short form) and prints the summary in the final banner. **Design:** a flow file carries `<!-- Scenario: SCN-nn -->` (`screen_registry.parse_flow_scenarios`; the flows inventory entry gains `scenarios`); `check-design-gates.py --gate flows` adds a `warnings` list (`design_gate_extras.flow_scenario_warnings`: a flow naming no scenario, or one `intent.md` does not have; nothing without an `intent.md`) and never fails on it.

---

## `test-evidence.md` after the RTM merge (intent-pyramid U6a2)

The file **stays** at `.shipwright/compliance/test-evidence.md` with its provenance header (`Generated:`, `Source-State:`, `Consistency-audit:`, and the `Test-Evidence-Phase:` stamp `update_compliance` adds). Only its body changed: the per-event `## Test Progression` table (it repeated the RTM's Verification Timeline, hundreds of rows) is gone; the report is `## Summary`, `## Per-Requirement Drill-down` (`_test_evidence_drilldown.py`: one row per requirement with the RTM's own status from `build_rows`, tests passing, the skip-aware Result of FR-01.10 AC12, the unit / integration / e2e layer state from the traceability manifest, the event count linking to the requirement's row in the RTM (its folded history sits in the Verification Timeline below that table), and a Last verified link), `## Full Suite Runs` (test_run events, or the synthesis from **real full suites only**: `_latest_suite.full_suite_events`, runs reaching half of the largest run seen) and the code-review evidence. **What "real full suite" means:** an event whose `tests.scope` is `diff` is never one (it does not raise the bar either, and its pass count is shown as `(diff run)`). Events marked `full` or carrying no marker are judged by the shared heuristic (`_latest_suite.FULL_SUITE_FRACTION`): a run counts when it reaches half of the largest run recorded; an unmarked partial run above that line is still listed (pinned as a known limit in `test_test_evidence_full_suites.py::test_a_large_partial_run_is_a_documented_limit`), and a lone recorded run is its own baseline. When only diff runs are recorded, the dashboard row and the report say so instead of showing `0/0`. A requirement whose latest tested event recorded failures (explicit `skipped`, `total - passed - skipped > 0`) reads `Failing: N tests in the latest run` in both documents, which share one legend of the status words. **Staleness inputs:** `audit_staleness.py` compares the file body against a fresh render, and the drill-down status comes from `build_rows`, so the body now also depends on open triage cards, `test-traceability.json`, the specs and `intent.md` (capabilities and scenarios); a change to any of them makes the committed copy stale until the next compliance refresh, exactly as for the RTM. Without recorded work events the report keeps its legacy body and renders no drill-down (the RTM's legacy view reads the sections, which the drill-down rows cannot).

**Reader inventory (all stay green; pinned by `shared/tests/test_test_evidence_readers_inventory.py` and `plugins/shipwright-compliance/tests/test_test_evidence_readers.py`).** None of them reads the body; they use the path or the header.

| Reader | What it uses |
|---|---|
| `phase_validators_late.py` (compliance phase validator) | the file exists |
| `test_evidence_phase_source.py`, `verifiers/test_evidence_phase.py` (I2) | the `Test-Evidence-Phase:` header line |
| `verifiers/iterate_compliance.py` (W3) | the `Source-State: run=` header line |
| `audit_staleness.py` | strips the headers, compares the rest with a fresh render |
| `_control_block.py`, `compliance_report.py` | link text naming the file |
| `pr_review_skip_safety.py` (security) | names the file only in a comment listing generated report names (split over two lines, `test-` / `evidence.md`), not a body reader; the PR-review skip works on the `.shipwright/compliance/` path prefix (`pr_review_generated.py`), so the body never matters |
| adopt `dry_run_reporter.py`, `adr_seeding.py` | proposed write path / prose |
| `churn_merge.COMPLIANCE_MDS`, `derived_snapshots.DERIVED_MDS` | the name in the snapshot and regenerate-on-merge lists (unchanged: the file is still a derived snapshot); `artifact_migrations.py` moves the compliance directory as a whole and never names the file |
| Command Center WebUI (`shipslog-docs-reader.ts`, e2e A16 / A16b) | lists the file by name in the Ship's Log; a missing file is skipped without an error row. It never parses the body (A16 and A16b write their own stub body, `# test-evidence.md`, into the fixture project and never see generated content) (`mission-context/test-evidence.ts` reads the per-run `iterates/<run>.test-results.json` under its agent docs, a different file) |

**Before the file may be dropped (a later step, not this one):** the WebUI e2e A16 and A16b seed `test-evidence.md` in their fixtures and assert the Ship's Log lists five compliance documents, so a WebUI iterate must (1) change both specs to expect the document list without it, (2) remove the row in `COMPLIANCE_DOCS` (the reader already skips a missing file silently), and then Shipwright drops `phase_validators_late`'s requirement, the I2/W3 checks, the three snapshot lists and the adopt seeding in one iterate. Until then the file is a readable, regenerated stub-plus-drilldown and nothing on either side breaks.

## The intent report: page one of `dashboard.md` and `intent-report.json` (intent-pyramid U6b)

`dashboard.md` now opens with **page one**: every line before the marker `<!-- intent-report:page-one-end -->`, at most 40 lines (`intent_report.PAGE_ONE_MAX_LINES`), kept by a line budget the renderer is handed rather than by luck (`_intent_report_render.page_one`; pinned at 1, 3, 9, 25 and 100 capabilities and on this repository by `test_intent_report.py` and `test_intent_report_on_shipwright.py`). Under the title and the provenance lines (`Generated:`, `Source-State:`, `Consistency-audit:`, `Profile:`, `Scope:`, which stay where verifiers read them) it carries, in this order: the **grade line**, one verdict sentence, the **capability table** (`Capability | Scenarios proven | FRs covered | Open gaps`) and `Needs attention` (at most five capabilities, worst first). When the budget is too short the attention list shrinks first, then the table shows as many capabilities as fit, those with the most open gaps first (then the ones without), with a row pointing to the full table, which is folded behind the marker.

Behind the marker, in `<details>` folds: the control block with its seven dimensions, the CI-security section (accepted risks and inline suppressions), the quality indicators with the bloat rows (and the velocity, in events mode), and the external-review table. The consistency-audit section and the artifact table stay visible. The notes on how the report is computed are the footer.

**Everything on page one is computed by code** (`lib/intent_report.py`, no markdown in it; `lib/_intent_report_render.py` for the lines):

| What | Rule |
|---|---|
| FR *covered* / *tested* | the RTM's own status for it is `Tested` (`_rtm_capability_view.build_rows`), never a second opinion |
| scenario *proven* | its `## Scenario paths` row names at least one live FR and every one of them is `Tested` |
| scenario of a capability | its path passes an FR of that capability (the audit P3 derivation; never stored) |
| *open gaps* of a capability | its untested FRs + its unproven scenarios + one when no scenario passes through it |
| requirement outside every declared capability | no `Capability` or one `intent.md` does not declare: counted apart (`unassigned`), never in a capability row, and counted in the verdict sentence when untested |
| key scenario without a path | no `## Scenario paths` row links it to a live requirement: never proven, on no capability's row, counted in `summary.scenarios_without_path` and in the verdict sentence |
| grade line | `Grade <letter> (<floored score>/100)`, then what is not fine under it: a cross-check that never ran, is unreadable, was partial only, failed, or is older than `CROSS_CHECK_STALE_DAYS` (30) days, and dimensions with a gap. Joined by `, but` when the letter is A or B (a contradiction, `grade.contradicts`), by `;` otherwise (consistent). Age never changes the grade, only the sentence. With nothing wrong the line reads `Grade <letter> (<score>/100); the cross-check passed <n> days ago.` (`today` at age 0, no age when it cannot be computed); a project that cannot be graded reads `Not gradeable` instead of the letter |

**`.shipwright/compliance/intent-report.json`** is the same numbers as a published shape (`shared/schemas/intent_report.schema.json`, `report_version` 1). **Write order:** `generate_file` renders both outputs first and checks the report against the published shape (`intent_report.unpublishable`); a report that breaks its own shape raises and replaces neither file. Then it replaces `dashboard.md` and after it `intent-report.json`, each through `durable_atomic_write` (`shared/scripts/lib/atomic_write.py`: temp file, fsync, rename), so a reader sees the old file or the new one, never half of one. Both carry the same `generated` stamp (the dashboard's `Generated:` line, the report's `generated`), so a reader that opens both can tell a pair from a mismatch; there is no cross-file transaction, an OS error while writing the report (a Windows file lock, say) is printed as a warning and the dashboard stays current, while a report that fails its own shape raises before either file is replaced (an unreadable schema file or a missing `jsonschema` cannot check anything and does not block the dashboard). Two compliance runs interleaving in one worktree can leave a dashboard next to the other run's report: compare `generated` with the dashboard's `Generated:` line when that matters. It is written beside the dashboard only when the project has a parseable `.shipwright/planning/intent.md` (otherwise a stale copy is removed and the dashboard shows the grade line without a capability table). The contract is **additive**: a reader ignores unknown keys, and a change of meaning bumps `report_version`. The published shape is the file `shared/schemas/intent_report.schema.json`, shipped in the same tree as `shared/contracts/compliance.py` (`intent_report_schema_path()` returns it) and nothing else defines the shape: the producer and `read_intent_report` both validate against that one file (`test_the_reader_validates_against_the_schema_file_that_ships_with_it`). Readers go through `shared/contracts/compliance.py`: `read_intent_report(project_root)` returns `None` without a report (and reads through `durable_read_text`, which retries a Windows sharing violation) and raises `ValueError` for a damaged one (`validate_intent_report`, `intent_report_schema_path`, `INTENT_REPORT_RELPATH`, `INTENT_REPORT_VERSION`); `integration-tests/test_intent_report_contract.py` pins the surface and a producer to reader round trip. A later WebUI iterate reads this file and nothing in it changes for that.

**Snapshot lists.** `derived_snapshots.INTENT_REPORT` was added by hand to `DERIVED_SNAPSHOTS` and left out of `RESTORABLE_SNAPSHOTS` (the unit's decision; `test_the_intent_report_is_decided_in_both_lists`): no iterate commits it, a mid-run reset must not swap the run's report for an older one, and it is carried across an integrate merge best-effort. It is gitignored (the canon rule in `shared/templates/shipwright-gitignore.template` and the framework block), so it is not a churn artifact, and `compliance_refresh.EXCLUDED` names why a release refresh does not commit it (the seven-file set is the operator's pin).
## The drift reviewer: two readings that must agree, run on every change (intent-pyramid U3b)

The AI half (D4) of the drift check. **It runs in the iterate flow at F1 (Drift Check), on every change, for the requirements the change touches** (`plugins/shipwright-iterate/skills/iterate/references/F1.md`, second command; a skill step, no hook and no phase validator, so nothing here fires by itself and nothing blocks: exit 1 is a warning for the F12 summary). The release sweep stays code only. `uv run shared/scripts/tools/ac_drift_review.py --project-root <p> [--changed-since BASE_REF [--event-json F] [--max-frs N]] [--fr FR-xx ...] [--emit-triage] [--evidence F] [--json] [--dry-run]` reviews, with real model calls, the requirements the change touches, plus the `--fr` ones; with neither flag, the requirements D1 routes (`lib/ac_drift.py`).

| What | Rule |
|---|---|
| Reads | the project's specs and `intent.md` (capabilities, the Capability column, non-goals) through `lib/ac_drift_review_inputs.py`; `--catalog-file` and `--intent-json` read a fixture instead |
| Which requirements | `--changed-since BASE_REF` (`lib/ac_drift_touched.py`): the union of three sources, spec first: criteria added, reworded or removed, or name or description changed, or a new requirement (old catalog at `BASE_REF` against the working tree); the iterate record (`affected_frs`, `new_frs` of the F5b extras, `--event-json`); an FR id in an added or removed line of the diff outside `.shipwright/` (new, still untracked files count as added). Only requirements with criteria; at most 12 (`--max-frs`), the rest named on stderr. After a change the reviewer is not applicable (exit 0, a note) in a project without a usable `intent.md` (capabilities and the Capability column): that setting was never measured. An `intent.md`-only change triggers no review. A requirement the change does not touch is not reached: an old drift in it waits for the next change that touches it (or a manual `--fr` run) |
| A reading, and the agreement rule | a reading is the two calls below. A card needs two independent readings that both say `drift` and name the same theme (`lib/ac_drift_agree.py`; the same capability or non-goal id, or at least half of the shorter theme's content stems shared). The second reading runs only after a first `drift`, so a clean requirement costs two calls and a flagged one four. A theme one reading names alone is dropped (`verdict` `disputed`, evidence kept, no card); a reading that cannot be completed makes the requirement `not_checked`. The summary limits (8 sentences, 2000 characters) are the same numbers in the agent file and in code, held equal by a test |
| The two calls | call 1 `back_translate`: ONLY the criteria of one requirement (no id, name, description or capability), answer `{"summary"}`; call 2 `compare`: the summary next to the requirement, its capability, the other capabilities and the non-goals, answer `{verdict, kind, cap, non_goal, theme, reason}` |
| Isolation | each call is its own `claude -p --model sonnet` process (`lib/ac_drift_review_model.py`) in an empty directory: `--tools ""`, empty MCP file, `--setting-sources ""`, no session record, user CLAUDE.md and memory off; data on stdin, instructions (the body of `plugins/shipwright-compliance/agents/ac-drift-reviewer.md`) in `-p`. The agent file carries `model: inherit` like every shipped agent (the repo pins no model in frontmatter; an Agent-tool spawn passes `model=sonnet`, the CLI route passes `--model sonnet`) and lists `tools: Read` because an empty tool list is undocumented for plugin agents; the CLI route has none |
| Code checks every answer | `lib/ac_drift_review.py`: closed shapes, lengths, ids that exist, the rules between fields (cap only for `other_cap`, non-goal only for `non_goal_violated`, a capability other than the requirement's own). Criterion text is fenced as data and tag lookalikes are stripped |
| Fallback (chosen up front) | one retry per call; then the requirement is `not_checked` with the reason, no card, exit code 1 (also exit 1 when a card could not be written). Cosmetic by design: a wrong answer can only create or miss one information card, nothing is split or edited from it |
| Which criteria are flagged | code (D1), never the model; a requirement D1 did not route has none |
| Writes | with `--emit-triage` one card per requirement with an agreed finding: `source=drift`, `severity=low`, `kind=maintenance`, `dedup_key=drift:<FR>:ac-theme`, no recency window (an operator decision on it is durable), outbox on idle main like the other drift producers, never into a tree that is not a Shipwright project. `--evidence` writes the inputs, answers and per-call cost as JSON |
| Intent status | an element not `confirmed` reaches call 2 labelled `(not confirmed by the operator)` and the agent is told it is only a hint |
| Relation to I11 | the D3 merge (one finding per FR, D1 plus I10 evidence) stays in I11; this card stands alone on purpose and is not merged with it |
| Cost | two calls (about USD 0.03) per clean requirement, four (about USD 0.06) per flagged one, at most 12 requirements per change (about USD 0.75, about 1.4 with every call retried); an overall deadline (`--deadline-seconds`; 480 with `--changed-since`, none for manual runs; every call gets at most the time left) and a circuit breaker after the first transport failure stop further calls and name the requirements left (exit 1); never run by a hook |

The Codex bundle is not extended for it (the bundle is being removed).


## Scenario marker and the per-change scenario selection (intent-pyramid U8a)

**The marker.** `pytest.mark.scenario("SCN-xx")` binds a test to one key scenario of `.shipwright/planning/intent.md`: module-wide (`pytestmark`), on a class or on a function. It is registered next to `covers` in every pytest config that registers `covers` (the repo root and each plugin; `test_scenario_bindings_real.py` guards that both lists stay equal) and is read from source by `shared/scripts/tools/scenario_index.py` (AST, nothing imported). Only the literal form counts; a mark whose argument is not a literal `SCN-nn`, a mark through an alias (`mark.scenario`, `pt.mark.scenario`) and a file that does not parse but names `mark.scenario` are reported, never skipped. Not read and not reported: a mark inside `pytest.param(marks=...)` or under an `if`/`try` block. The F11 test-tag gate treats the mark like `covers`/`covers_none` (`_tag_binding_py._is_tag`): classifying a test is not a body edit, so binding a file does not make every test in it an "edited test" owing an FR tag. Bound today: SCN-03 (release golden S-scenarios, deploy release/health/rollback), SCN-04 (adopt evidence stamp chain), SCN-05 (profile resolution, brief to run config, architecture rules CLI), SCN-06 (security finding to triage, the operator's decision surviving a sweep), SCN-07 (parallel merge cascade, culprit attribution), SCN-08 (grade CLI), SCN-10 (audit run, group I). Every other scenario is listed in `shared/config/scenario_selection.json` under `unbound` with its reason (SCN-14, the unattended overnight run, deliberately so).

**The selection** (`shared/scripts/tools/select_scenarios.py`, pure decision in `scenario_select.py`, reach in `scenario_reach.py`). Reads the working tree's merge-base diff against `--base-ref` (default `origin/main`, via `suite_gating_paths.changed_paths`) and prints, with `--json`, one object (`schema` 1): `reached` (every scenario the change can reach, ranked, with the nearest hop of up to five changed files), `selected` (at most `max_scenarios` = 2 within `budget_minutes` = 5, each with `runs[]`: one pytest invocation per test root, because one root runs per pytest process), `dropped` (every reached scenario left out, with the reason: the cap or the budget), `unbound`, `blind` (changed files the reach cannot see: every name ignored, or a python module whose stem is ignored, because imports name only the stem) and `unreached` (changed files that reach no bound test). Paths under the config's `ignore_paths` (`.shipwright/`, `CHANGELOG-unreleased.d/`: iterate bookkeeping) are counted in `bookkeeping_files_ignored`, not matched; without that, every merged iterate reached 4 to 7 scenarios through its own bookkeeping files. A test's helper closure stops at its own test root. A changed file *reaches* a scenario test when the test (or a helper it imports from its own folder tree, or a conftest above it) names the file; names are followed hop by hop through the code that names a file (`max_hops` 3; generic names are listed in `ignore_names` and not followed), the same reading of "names" as F0's unit selection (`suite_selection_refs.tokens_of`). Ranking: FR overlap with `--frs` first, then the reach score (`sum 1/(1+hop)` over the changed files), then the cheaper run, then the id: a total order, so one change always picks the same scenarios. Minutes come from the config's measured `minutes`. **Exit codes:** `0` a selection was made (possibly empty) or `--check` is clean; `2` bad usage or an unreadable config or `intent.md`; `3` the changed files cannot be worked out (no merge base, git failure): the selection is EMPTY and says why, a guess would pick scenarios by chance; `5` `--check` found a problem.

**The check** (`select_scenarios.py --check [--json]`) fails (exit 5) on: a malformed mark, a bound scenario that is not in `intent.md`, a scenario of `intent.md` that is neither bound nor listed in `unbound` with a reason, a scenario that is both, an `unbound` or `minutes` entry for a scenario that does not fit, and a bound scenario without measured `minutes`. `test_scenario_bindings_real.py` runs it on this repository, so a new scenario in `intent.md` fails the suite until it is bound or has a reason.

**The measurement** (`shared/scripts/tools/measure_scenario_selection.py`). `time` runs every bound scenario (green or it refuses, exit 4) and prints wall minutes per scenario: the numbers for the config. Golden release tests need a POSIX shell, so the figures in the config were taken in WSL (`scripts/f0.py`). `history --count 20` replays the selection on the last 20 squash merges of `--base-ref`, each one's diff against its first parent, using TODAY's bindings and code graph (a file deleted since reaches nothing); it prints, per merge, the scenarios reached, taken and dropped, the minutes and whether the target holds, then a summary line (`reached_more_than_cap` and `none_reached` are the honest numbers: the cap makes "at most 2" true by construction). The result of the unit's own run is in the iterate's ADR and the unit report.

**The release suite (U8c).** `run_release_suite.py` runs every bound scenario in full before a release (gate in `release.py prepare`, see "The release suite gate"). U8c added the two harnesses it needed: SCN-02 (`shared/testkit/pipeline_scenario.py`, test `integration-tests/test_scenario_simple_pipeline.py`, committed golden trace `integration-tests/golden/scn02_simple_pipeline.trace.json`, renew with `uv run shared/testkit/pipeline_scenario.py <path>`): a one-screen, two-requirement product goes through the real orchestrator CLI and phase gates with canned phase output and a real loopback fetch of the built app; and SCN-09 (`shared/testkit/install_scratch.py`, test `shared/tests/test_scenario_install.py`): the real `install.sh` and `verify-setup.sh` on a throw-away machine (empty HOME, a clone with a space in its path, a PATH of wrappers and stand-ins for `claude`, `uv` and `curl`; on Windows Git Bash's `usr/bin/bash.exe`, whose PATH is bare). SCN-10 was already bound in U8a (audit cross-check, group I), so U8c adds no test for it. Unbound on purpose, with the reason in the config: SCN-14 (unattended overnight run), SCN-11 (Codex, being removed), SCN-17 (the update script needs a remote). **Not wired into F0:** nothing calls the per-change selection in F0; wiring is decided after the measurement. The scenario tests are ordinary tests in their own roots and already run in F0's unit selection and in CI.

**SCN-01 is a bound scenario** (U8b). `integration-tests/test_scn01_iterate_golden_trace.py` runs the real iterate tools (`classify_complexity`, `setup_iterate_worktree`, `ac_decision` + `write_plan_stub`, `record_review_pass`, `finalize_bundle`, `verify_iterate_finalization --strict`) on a scratch project with the stubbed `gh` (`shared/testkit/release_scratch.py`, `gh_stub.py`): no network, no real GitHub. The request, the diff and the review replies are canned; the trace it leaves is normalised and compared with `integration-tests/golden/scn01_iterate.trace.json` (regenerate only on purpose: `uv run integration-tests/_scn01_trace.py --regen`). The stub has no checks to wait for, so "all checks green" is a canned step before the pinned squash merge; the scratch project uses the legacy root-file layout and the tools run with the test interpreter, offline (`UV_OFFLINE`, dead proxy).

## `change-history.md`, `sbom.md` and `audit-report.md` after the report cleanup (intent-pyramid U6d)

**`change-history.md` is a pointer.** It stays at `.shipwright/compliance/change-history.md` with its provenance header, `Total commits: N`, a line pointing to the dashboard block and to `CHANGELOG.md`, and the three `## AI Attribution` rows (`Total commits`, `AI-assisted commits`, `Human-authored commits`). What it used to list (a commit pie, every commit by type) is gone. The question it answered is the dashboard block **Change activity** (a fold in `dashboard.md`, `_change_activity.py`): recorded work events per capability, last 30 days and all time, and the AI share. Capabilities are the ones the intent report declares (`report["capabilities"]`; an FR with no or an undeclared capability is *Unassigned*, the intent report's own rule); an event counts under every declared capability its requirements belong to, and under *Unassigned* only when none does; the 30-day window is measured against the pinned `data.timestamp`, never the clock (`n/a` without one); the AI share counts commits whose author or `Co-authored-by` trailer names Claude (`CommitEntry.is_ai_assisted`, R1), and an empty commit list while events exist reads "commit history unavailable", never 0 percent. Released changes are `CHANGELOG.md`, every commit is `git log`; a git history that could not be read while work events exist reads "Commit history unavailable", never "No commits found".

**`sbom.md` is a summary plus the folded table, and the inventory is CycloneDX.** Below its provenance header the body opens with at most 10 lines (`sbom_render.summary_body`, the cap is `BODY_MAX_LINES`, asserted by `test_body_is_at_most_ten_lines_even_with_many_unresolved`): the package count with runtime and dev split, the license counts, then `## Action items` (copyleft first, then declared-none, then not resolved; at most three, then `+N more`; "every license is resolved" only when none is unresolved or copyleft) and a pointer line. The full table (package, version, scope, license) stays in a `<details>` fold, because the release evidence is the committed `sbom.md` and a tagged release must still list every package. `sbom.cdx.json` is written beside it by the same producer (`sbom_cyclonedx.py`, CycloneDX 1.5 JSON; no copy of the official schema ships here, so tests pin the required structure, and the document says so). It is **derived and local**: gitignored like `intent-report.json`, in `DERIVED_SNAPSHOTS`, out of `RESTORABLE_SNAPSHOTS`, best-effort carried, excluded from the seven-file release refresh (`compliance_refresh.EXCLUDED`); publishing it with a release means widening that set, a decision for the operator and a follow-up. Nothing in this repository consumes the file yet.

**Deduplication is one step in the collector** (`collectors/_dep_merge.merge_dependencies`, called at the end of `_collect_dependency_rows`; the markdown, the CycloneDX file and the dashboard counts all read its list). A package is identified by ecosystem, canonical name and version (PEP 503 for pypi; npm names are only case-folded: `lodash.merge` and `lodash-merge` stay two). Scope merges to `runtime` when any use is a runtime use; license evidence merges resolved over `unknown` over `not-installed` (two different resolved licenses keep the alphabetically first, a stated limit). npm versions are the installed version (lockfile entry, else `node_modules/<name>/package.json`) and fall back to the declared range; a python row without a lock entry carries the pyproject floor. Every such row (`DependencyInfo.declared`) is marked `shipwright:version-kind = declared-range` in the CycloneDX file, and two workspaces with the same range but different installed versions stay two rows. Package counts and the Control Grade's dependency-hygiene line can therefore drop once on upgrade because duplicates are gone.

**`audit-report.md` leads with questions.** The header (`# Shipwright Detective Audit`, blank, `Generated:`, `Project:`) keeps its shape, because `audit_freshness.mark_audit_report_stale` inserts its banner after it; `Project:` now shows the directory name, never the machine path. Then one bold result sentence, the table **What this audit asks** (one plain question per group with how it came out), **Failures** as found, why it matters and fix (the why is a code-owned sentence per group, `_audit_report_render.GROUPS`, pinned by a test against the registry; the import-gate error is the first failure), **Advisories** (a pass whose detail starts with `advisory`, shown with its fix), the passes folded, and everything that did not run (skipped checks and skipped groups) as ONE folded line without any fix command. A failed check is never folded.

**Reader inventory (pinned by `shared/tests/test_report_cleanup_readers_inventory.py` and `plugins/shipwright-compliance/tests/test_report_cleanup_readers.py`).** Both files stay, so every reader keeps working; the table says what each actually uses.

| Reader | What it uses |
|---|---|
| `phase_validators_late.py` (compliance phase validator) | both files exist |
| `verifiers/infrastructure_checks.py` (I3, I4) | I3 the mtime of `change-history.md`, I4 the freshness of `sbom.md`; never the body |
| `audit_staleness.py`, `group_e.py` (E3 change-history, E4 SBOM) | the body, compared with a fresh render after the headers are stripped |
| `compliance_report.py` | link text and the artifact table rows; the copyleft warning points to `sbom.md`, whose action items name copyleft packages |
| `shared/tests/_real_producer_fixtures.py` | the body markers `\| Total commits \| 2 \|` and the package name `requests`; both survive (the stub keeps the AI attribution table, the fold lists every package) |
| `compliance_refresh_produce.py` (release refresh) | one whole line in `change-history.md` and `dashboard.md` that says git history could not be read (`shared/scripts/history_marker.py`): the refresh is refused (`history_unavailable`), `--allow-shrink` included. |
| `compliance_refresh.py` (release refresh, `--refresh-pr`) | the body SIZE: `content_floor_violation` refuses a regenerated file under half of the committed one. **The first release after this lands refuses `change-history.md` (a per-commit table shrinks to a pointer); run the release refresh once with `--allow-shrink`.** `sbom.md` keeps its table and does not trip it in this repository (a project with many unlicensed or duplicate rows may need the same one-time `--allow-shrink`; the refresh names the waived paths) |
| `derived_snapshots`, `churn_merge`, `artifact_migrations`, `update_compliance` | the name in the snapshot and regenerate-on-merge lists and the move of the compliance directory |
| adopt `dry_run_reporter.py`, security `pr_review_skip_safety.py` | proposed write path and a comment listing generated report names; never the body |
| Command Center WebUI (`shipslog-docs-reader.ts`, e2e A16 / A16b) | lists both files by name in the Ship's Log, skips a missing one silently, and its fixtures seed both with their own stub body |

**Before the files may be dropped (a later step, not this one):** the WebUI e2e A16 and A16b seed both files, so a WebUI iterate must first expect the document list without them and remove their rows in `COMPLIANCE_DOCS`; then Shipwright drops the phase-validator requirement, the I3/I4 checks, the snapshot lists, the E3 render and the adopt seeding in one iterate. The brief's "dropped as a document" is therefore deferred, as it was for `test-evidence.md` (U6a2).
## Config File Data Flow

Since release 0.38.0 the `shipwright_*` settings, baselines and registers named below live in `.shipwright/config/` (the dev-server record in `.shipwright/runtime/`); only the event log `shipwright_events.jsonl` and the run-config pointer stub stay at the project root. A project that still keeps them at the root stops with `root_after_flip` until it is migrated (`docs/migrations/root-files-into-config.md`).

| Config File | Written By | Read By |
|-------------|-----------|---------|
| `shipwright_run_config.json` | orchestrator.py (`phase_tasks[]` only through `phase_task_lifecycle`: incl. `skipReason`, the gated-completion `gate` record, the re-dispatch `version` rotation) | All phases (resume), dashboard, validators |
| `shipwright_project_config.json` | /shipwright-project | Orchestrator (splits), compliance (requirements), validators |
| `shipwright_build_config.json` | /shipwright-build, update_section_state.py | Orchestrator (progress), dashboard, compliance, validators |
| `shipwright_test_results.json` (`.shipwright/config/`) | test-runner subagent (full record); `record_coverage_total.py` (`coverage` block only); `stamp_test_results.py` (`source_state` block only — invoked as the last step of test Step 5 and iterate F5) | Compliance (test evidence), validators |
| `.shipwright/agent_docs/iterates/<run_id>.test-results.json` | iterate F5c (`append_iterate_entry.py`): validates `iterate_latest.run_id`, then atomically installs the exact bytes of `.shipwright/config/shipwright_test_results.json` once | F11 immutable-evidence gate; future per-run evidence consumers. Tracked and never summary-retention-pruned; `.shipwright/config/shipwright_test_results.json` remains excluded from iterate commits. |
| `shipwright_compliance_config.json` | update_compliance.py, run_audit.py (`last_audit` / `last_full_audit`) | Compliance (phases_covered; the audit record → the `Consistency-audit:` provenance line in every evidence document) |
| `.shipwright/compliance/release-audit.json` (tracked, own file; `.shipwright/runtime/release_audit.json` is the gitignored local record) | `refresh_compliance_docs.py --verify-commit --release-audit` (local record, via `tools/release_audit_flow.py`); `refresh_compliance_docs.py --stage` (release) and `--pr` (documents-only refresh, via `compliance_delivery.deliver_pr(extra=...)`) carry it into the committed slot (agent-docs A1a); `refresh_compliance_docs.py --stage --release` via `tools/release_audit_candidate.py` writes it BEFORE the release commit, with the finding ids in `open_ids` (A1b) | The `Consistency-audit:` line and the dashboard's Consistency Audit section (the audit of the release first, on-demand runs second); `lib/release_audit_record.py` |
| `shipwright_plan_config.json` | /shipwright-plan | Build (section references) |
| `shipwright_model_config.json` (optional; schema `shared/schemas/model_config.schema.json`) | Operator, hand-authored in `.shipwright/config/` of the MAIN repo | `/shipwright-iterate` and `/shipwright-build` at their Planned Run Summary / Session Report step, via `resolve_model_tier.py` (`lib.model_tier_config`) — resolves the per-role (`review`/`finalization`/`execution`/`plan_review`) Claude model tier for that run's Agent-tool spawns. `/shipwright-plan` Step 5-int/Step 5-int-arch and `/shipwright-iterate`'s own Internal Plan Review / Internal Architecture Review sub-steps (medium+, before Branch A/B/C) all resolve `plan_review` before spawning `shipwright-plan:opus-plan-reviewer` or `shipwright-plan:architecture-internal-reviewer` — a cross-plugin `Agent` spawn either way, so a consumer with only `shipwright-iterate` installed degrades to `Ran: no (shipwright-plan not installed)` there. Absent file = today's behavior (`inherit` for every role, bit-identical). An optional `floors` block is read at F11 by `review_record_model_tier`'s advisory (never blocking) `model_tier_note()`, keyed per role (`review` judges `spec`/`code`/`doubt`; `plan_review` judges `plan_internal` AND `architecture_internal` — never the external `plan` row). Two further optional keys, `codex_review`/`codex_plan_review` (a Codex model slug, e.g. `gpt-6.2-sol`) — a separate, non-Claude axis for the Codex-CLI internal-review transport (`lib.codex_review_transport.run_codex_review`), resolved by `lib.codex_review_model_resolution.resolve_codex_review_model` in this precedence: `tools/review_via_codex.py`'s `--codex-model` (per-run) beats that role's `SHIPWRIGHT_CODEX_REVIEW_MODEL` (spec/code/doubt) or `SHIPWRIGHT_CODEX_PLAN_REVIEW_MODEL` (plan_review) session env var beats this config key beats the hardcoded `CODEX_REVIEW_MODEL` (`gpt-6.2-sol`) default. Validated only by an unconditional syntactic allowlist, never a live Codex catalog call — iterate-2026-09-18-codex-review-tier-config, session env var added iterate-2026-09-19-codex-reviewer-session-override. |
| `CODEXTENDER_ACTIVE` (env var, not a config file — listed here alongside `shipwright_model_config.json` because it feeds the same review-driver-selection decision) | Whatever process actually launches the `claude` binary under Codextender mode — a manual operator `export`/`set`, or (once built) the WebUI's Codextender launcher module | Every `--driver claude\|codex` selection site across `/shipwright-plan`, `/shipwright-build` and `/shipwright-iterate` (both the hardcoded-`claude` sites and the sites that resolve a `{driver}` template placeholder, per `iteration-planning.md`'s Resolution rule): `codex` roster (`{glm, opus}`) when set, even though the driving harness is still `claude` — because the diff was actually authored by a Codex-backed model (Codextender routes the session's own `ANTHROPIC_*` env vars at a local Codex-backed proxy), so reviewing it with the `claude`-roster's OpenAI-family leg would not be independent. Any non-empty value counts as active (the shipped launcher only ever emits `1`) — to disable, unset the variable, not set it to `0`. **A separate axis from `shared/scripts/lib/codex_runtime.py`'s `is_codex_runtime()`** (added R1b/#786) — that function answers a different question (is the resolved plugin root a genuine on-disk Codex-bundle shape?) and correctly returns `False` under Codextender, since the plugin root is an ordinary Claude plugin cache and Claude Code genuinely is the driving harness. Do not fold the two together. |
| `shipwright_iterate_config.json` | /shipwright-project or /shipwright-adopt; operator overrides | /shipwright-iterate (`events_context.mode`, external plan/code-review gates). `events_context.mode` defaults to `compact`; `shadow` keeps the compact prompt bundle while measuring full cost; `full` is explicit rollback/forensics only. `external_review.gpt_leg.provider` (`"api"` default \| `"codex"`) picks which transport answers the "openai" reviewer identity — OpenRouter/direct (metered) or the Codex CLI (flat-cost under a ChatGPT/Codex subscription), read via `external_review_config.gpt_leg_provider()`; falls back to `"api"` when codex is unavailable for the operator. `external_review.gpt_leg.routes` (optional ordered list of `codex` / `openrouter` / `direct`, read via `external_review_routes.gpt_leg_routes()`) instead makes the leg fall through to the next route on a runtime failure too, recording every skipped or failed route under the leg's `attempts`; absent, `provider` decides as before. Scope: the `external_review.py` command and the key/availability checks; the `llm_review.run_review` library path (adopt's onboarding review) still follows `provider`. `external_review.require_all_legs` (`false` default) makes a pass with fewer answering reviewers than `reviews_expected` exit 1 with `success: false`; `mark-review-state.py --partial --missing-legs <legs>` records such a pass as `completed` plus a `partial` marker. Same deep-merge as every other field here — shared/config/external_review.json's shipped default, overridable per project. `agent_doc_ceiling.blocking` (`false` when absent) turns the size ceiling of the always-loaded docs from a report into a failing check, read by `lib/agent_doc_ceiling.resolve_blocking()` (iterate context loader step 1a). |
| `panel_authorization.json` (in a conversion campaign's T0 folder) and `SHIPWRIGHT_PANEL_CODEX_HOME` (optional env var) | Operator, on the main branch / in the operator's shell | The conversion panel unit `Tq` (`conversion_panel.py external`): routes are fixed (GPT: `codex`, the locked-down Codex CLI; GLM: `openrouter`). The env var names a logged-in Codex home without a global `AGENTS.md`; unset, `CODEX_HOME` or `~/.codex` is used and refused when it holds one (`docs/plugin-conversion-rules.md`). |
| `shipwright_changelog_config.json` (optional; project-authored) | Operator, hand-authored in `.shipwright/config/` | `/shipwright-changelog` Step 5.4 (`sync_release_manifests.py`) — the `published_manifests` list of project-published package manifests (e.g. `bootstrapper/package.json`) to keep in lock-step with the release version, and `changelog_checks.check_manifest_version_matches_tag` (Step 7 standing check). Absent file or empty `published_manifests` = no-op, exactly today's behavior. Full contract: `plugins/shipwright-changelog/skills/changelog/references/manifest-sync.md`. |
| `shipwright_project_session.json` | /shipwright-project | /shipwright-project (session resume state) |
| `shipwright_plan_session.json` | /shipwright-plan | /shipwright-plan (session resume state) |
| `external_review_state.json` | /shipwright-plan Step 5b, /shipwright-iterate (medium+) — via `mark-review-state.py`, carrying per-reviewer `verdicts` + derived `contradiction`. Current writers emit `marker_schema: 4` with `glm`/`openai` (`--driver claude`), `marker_schema: 5` with `glm`/`opus` (`--driver codex`), or `marker_schema: 6` with `model-1`/`model-2` (the operator gateway route, `SHIPWRIGHT_REVIEW_GATEWAY_*`), all derived from the same `CURRENT_REVIEWER_ROSTERS` via `schema_for_roster()`; readers also accept historical schema-3 `deepseek`/`openai` markers, historical schema-2 `gemini`/`openai` markers (and older markers without a schema) and fail closed on mixed/triple reviewer sets. The external-review CLI likewise emits `review_schema: 2`; its historical schema 1 was implicit and used `gemini`/`openai`. | /shipwright-plan Step 6 gate (`check-plan-gates.py --gate review`), `setup-planning-session.py` resume gate, compliance `W5`, evidence collector — all three via `evaluate_review_state` |
| `shipwright_security_config.json` | /shipwright-security | /shipwright-security, compliance (scan results) |
| `findings.json` / `.shipwright/securityreports/latest.json` (+ `history/scan-*.json`) | /shipwright-security (`scan.py`, `run_scan_and_report.py`) | `generate_security_report.py`, `security.yml` critical-gate (jq), `shared/scripts/security_findings.py` (artifact ingest). **Iterate-2026-07-27 (`security-coverage-manifest`):** all three gained an additive `coverage` array — one row per weakness class with `status ∈ {covered, degraded, not_requested, not_available}`, derived by `scan_coverage.build_coverage()` from `(capabilities, scan_types, scan_errors)`. It is the counterpart to `scan_errors`: a tool that CRASHES already sets `degraded: true` and fails the run, but a tool that was never installed was invisible, so a one-scanner machine produced a report that read clean for every class. An empty/absent array means "coverage not reported" and renders as unknown, never as a clean pass. `schema_version` stays `1` (additive per the sidecar's own contract). A manifest read back from a caller-supplied file is sanitized at the boundary (`coverage_sanitize`), since its labels reach an operator-facing report. Turning incomplete coverage into a CI verdict is deliberately NOT wired here — that belongs to the workflow step. |
| `.shipwright/triage.jsonl` — `security-scan:{repo}` action unit | /shipwright-security (`security_triage_emit.emit_scan_card`, via `run_scan_and_report.py` + `generate_security_report.py`) | Triage Inbox / Command Center. **Iterate-2026-07-27 (`security-scope-and-parity`):** ONE collapsed card per repo carrying the per-severity counts, the unchecked classes, and a launch payload instructing the executing agent to state those counts and ASK the scope before fixing. Emitted ALONGSIDE the per-finding mirrors (`{tool}:{rule}:{file}:{line}`), which are unchanged. Manifest-derived labels and caller-supplied values are rendered as data, never prose — the payload is read back as instructions. |
| generated gitleaks TOML (temp) | the `gitleaks` CLI | **Iterate-2026-07-27 (`security-scope-and-parity`):** `gitleaks_config.render_config` now EXTENDS a project `.gitleaks.toml` (`[extend] path`) instead of replacing it, so the local secret scan and the host workflow honour the same accepted findings. `extend.useDefault` and `extend.path` are mutually exclusive (gitleaks aborts on both), so extending hands the project file responsibility for the built-in ruleset — a config bringing no rules forces the `secrets` coverage row to `degraded`. |

### Where the root file names live: `shared/scripts/lib/shipwright_paths.py` (campaign root-files-into-config, R0b)

No module names a root `shipwright_*` file itself any more: it asks the resolver, which holds one registry row per file (key, name, KIND `config|baseline|register|derived|marker|state|pointer`, lock, whether it moves). R0b changed nothing observable; since R3-4 (release 0.38.0) `FLIPPED = True`: `path()` and `planned_rel()` target `.shipwright/config/`, a root file without a migrated copy raises `root_after_flip` (nothing is written until the project is migrated), the root keeps only the `SHIPWRIGHT-POINTER/1` stub of the run config and the event log. Under pytest the resolver stays in the legacy layout unless `SHIPWRIGHT_TEST_FLIPPED=1` (the flip tests, the migration tool and the hook matrix cover the new layout). Migration: `docs/migrations/root-files-into-config.md`. Locks are unchanged: every lock is the same lock file. The point is that the later steps (dual-read, writer flip, cleanup) become edits to that one module instead of a hunt over ~350 files. API: `rel(key)` / `path(key, root)`; `main_path(...)` for the one file read at the MAIN repo root (`shipwright_model_config.json`); `rel_at(key, commit)` for readers that run `git show <rev>:<path>`, `cat-file`, `ls-tree` or compare `git status --porcelain` output; `lock_for(key, root)` (only `run_config` and `ac_registry` have a data-file lock; `sync_config` is serialised by the events lock) and `lock_beside(path)`; generated lists (`CONFIG_MARKERS`, `CONFIG_FILES`, `DERIVED_SNAPSHOTS` / `RESTORABLE_SNAPSHOTS`).

**Startup effect (hooks).** Every hook or tool that migrated a literal now imports the resolver while it starts. Plugin code reaches it the way it already reaches `file_lock`: it appends `shared/scripts/lib` to `sys.path` for that one import (the plugin's own `lib` package must not be shadowed, ADR-045) and restores `sys.path` straight after. Consequence: a plugin cache newer than its `shared/` cache fails at import, so cache sync (`scripts/update-marketplace.sh`, then `scripts/check_plugin_cache_sync.py --strict`) stays a hard step after a merge.

**Guard.** `shared/tests/test_shipwright_paths_guard.py` fails on a new literal, an f-string/concatenation that builds a `shipwright_<name>`, a `.lock` suffix built by hand, a class-8 reader (git object / porcelain) that uses `rel()` instead of `rel_at()`, and an unlisted rule over the whole `.shipwright/` tree (BRIEF 11.9 6c). The allowlists carry a reason per entry. Bash, YAML, deploy-profile JSON, SKILL/agent/reference markdown and templates cannot call a Python resolver: they are held to a per-file count that may only fall (`shared/tests/fixtures/shipwright_paths_carriers.json`; regenerate with `uv run python shared/tests/_shipwright_paths_scan.py --write`) and flip with the plugin version in R3.

**Where a file is found (R1c).** `path(key, root)` looks in the file's new place first (`.shipwright/config/`, `.shipwright/runtime/` for the dev-server state) and then at the root; two copies stop the caller with `LayoutError`. Since R1c-2 every Python reader and writer of a moving file goes through it, hooks included (`session_start_using_shipwright`, `master_stop_check`, `suggest_iterate`, `required_checks_state`, `generate_handoff_on_stop`, `iterate_worktree_gate`). A hook's stale-cache fallback still names the root file. Until R3 migrates, nothing exists in the new places, so every hook reads exactly what it read before. `test_shipwright_paths_constant_joins.py` forbids joining a root to a name frozen at import.

**What a module does when `LayoutError` reaches it (R1e-2).** Two copies of a moving file (or an unfinished move) are never guessed at; the answer depends on the module's role, and a fail-open module still says why: `LayoutError.say(who)` writes one `[shipwright:<who>] <fix text>` line to stderr. **Gates fail closed** with the fix text and their infra exit, never a bare traceback (Python's exit 1 aliases "blocked"): `check_ac_ratchet_f0`, `check_ac_coverage_ratchet`, `fr_split` (exit 2), `validate_adoption` (a finding, exit 1), the Brief intake and `brief_resume_guard` (a `layout_error` refusal; a run config nobody can read may record a package), `iterate_test_results.read_current_evidence` (`EvidenceError`), A4 of the compliance audit (a FAIL, never a skip; `load_audit_config` hands the fault to A4 instead of aborting the audit). A baseline never widens what it excuses (`known_failures`: present and malformed). **Hooks and readers fail open and say so**: `suggest_iterate`, `session_start_using_shipwright`, `master_stop_check`, `required_checks_state` (env value or default), `check_file_size` (default limit), `iterate_worktree_gate` (does not arm), the RTM gate (default threshold plus a warning), `warning_followups` and `iterate_tests_block` (no result from a guess), `generate_handoff_on_stop` (writes a partial handoff that names the fault, so the next session is told what to fix). **Event appends are refused, not guessed** while the sync config is faulty (`require_writable_layout` raises with the fix text; a guessed `legacy` could split a drops repo's log), and evidence producers refuse too (`refused_layout_error`); readers get `legacy`, `events_sentinel` declares nothing and writes nothing, each says so once per process. **Probes over a foreign root** treat the state as "a Shipwright project is there" (`nested_project_detector`, `setup_adopt`) and `finalize_security_compliance` reads it as pipeline mode. `shared/tests/test_layout_error_handling.py` and one `test_layout_error_handling.py` per plugin root pin each answer; `shared/testkit/layout_states.py` builds the state. **Closing the gaps (R1e-2c):** `shared/tests/test_layout_error_inventory.py` lists every production caller of the resolver: each one names `LayoutError` (or asks `layout_fault`) or is in `PROPAGATES` with the reason a propagating exception is right (an F11 verifier, a library whose caller decides, a CLI tool that is not a gate); a new caller in neither place fails the test. The session-start hook checks every moved file and tells the model each fault, not only the run config. A partial audit run (`--only` without A) refuses while the audit config is in two places instead of running on defaults. The adopt event seeder refuses, the orchestrator says a refused best-effort event, the teardown absorb and the follow-up seal say two sync configs instead of reading them as a legacy log. `shared/scripts/hooks/` is a sensitive path for the PR review, like the plugin hooks.

---

## Context Loading by Phase

Each plugin reads project context at startup to ensure consistency. This table shows what each phase loads before its main work begins.

### Artifact Read Matrix

| Artifact | project | design | plan | build | test | deploy | iterate | compliance |
|----------|---------|--------|------|-------|------|--------|---------|------------|
| constitution.md | read | read | read | read | read | read | read | read |
| CLAUDE.md | ext | C2 | C2 | C2 | — | — | B2 | — |
| conventions.md | ext | — | C2 | C2 | — | — | B2 | — |
| conventions.md architecture-rules block (the marked block `render_architecture_rules.py` writes) | — | — | — | `code-reviewer` subagent (section review) | — | — | `code-reviewer` subagent (review cascade, campaign sub-iterates and 3f-bis) | — |
| decision_log.md | ext | — | C2 | C2 | — | — | B2 | read |
| decision-drops/*.json (pending only, bounded 20 most recent) | — | — | — | — | — | — | B2 | — |
| decision-drops/bullets/*.md (pending only: 20 newest + `N more pending`, warning > 40; `route_bullets.py --summary`) | — | — | — | — | — | — | B2 | — |
| architecture.md | ext | C2 | C2 | C2 | B2 | — | B2 | — |
| sync_config.json | ext | — | — | — | — | — | B2 | — |
| spec.md (all splits) | ext | Step 1 | own | own section | — | — | B2 | read |
| git log | ext | — | C2 | C2 | — | — | B2 | read |
| test_results.json | — | — | — | — | B2 | B3 gate | B2 | read |
| visual-guidelines.md | — | creates | — | build | 3.6 | — | design ref | — |
| events.jsonl | — | — | — | — | — | — | post-Scout bounded query (`full` explicit only) | read |
| area_catalog.json | project seed | — | plan seed | build refresh | — | — | post-Scout match + refresh | — |
| run_config.json | — | — | — | — | — | — | B2 | read |
| stack profile `traceability.test_roots` (project + bundled profiles only, never `~/.shipwright/profiles`) | — | — | — | — | — | — | — | read (`test_links` collector, only when `shipwright_compliance_config.json` sets no `traceability.test_roots`) |
| project_config.json | — | Step 1 | — | — | B | B2 | — | read |
| build_config.json | — | — | — | D (read+write) | — | — | — | read |
| known_failures.json | — | — | — | — | 2.5/5 | — | — | read |
| claude-plan-e2e.md | — | — | creates | — | 2.5 | — | — | read |

**Key:** `read` = loaded at startup, `ext` = Extension scope only, `C2`/`B2`/`B3`/`2.5`/`5` = specific step name,
`own` = only its own spec/section, `gate` = must-pass check before proceeding, `creates` = generated by that phase (consumed by later phases), `read+write` = step reads existing state, mutates it, writes back, `—` = not loaded.

**Iterate event-context order (P1.15):** B2 loads the non-event project
artifacts, intent/classification runs, and Repo Scout establishes changed paths
and likely FRs. Only then does `event_context.py query` select the bounded
untrusted-data bundle. Missing/stale catalog falls through to Scout path
ownership and bounded recent/global events; index failure falls through to a
bounded direct-log read. None of those degradations silently expands to full or
silently produces no readable history. Deterministic consumers in compliance,
verifiers, dashboards and finalization continue to read `events.jsonl`
directly. `full` mode is an explicit operator fallback and is counted.

**Always-loaded doc size ceiling (agent-docs C2).** Iterate's context loader (`references/context-loading.md`
step 1a) runs `shared/scripts/tools/check_agent_doc_ceiling.py` before it reads `conventions.md`, `architecture.md`,
`decision_log_index.md`, the constitution and root `CLAUDE.md`. The constitution is the installation's own (`{shared_root}/constitution.md`: a customer project has no
`shared/` folder); the other four are the project's. It reads only file sizes (`stat`), measures each
against ONE ceiling (80,000 bytes, about 20k tokens) and prints a row per doc; an oversized doc carries
`read about K of N bytes of <path> - not fully read`, so the agent declares the shortfall instead of assuming a whole read.
The ceiling, the doc list and the shipped default live in `shared/config/conventions.json` (section
`agent_doc_ceiling`, which ships to every project): the default is **report only**, exit 0. A project turns on
blocking (exit 1 when a doc is over the ceiling or cannot be measured) with `agent_doc_ceiling.blocking: true` in its own `shipwright_iterate_config.json`,
or the operator forces a mode with `--blocking` / `--report-only`; exit 2 = the section or the project's iterate
config is unreadable, or the project root is not a directory. This repository sets blocking (agent-docs B4) and
`shared/tests/test_agent_docs_this_repo.py` runs the check, so a doc over the ceiling also fails CI here. No hook, no
writer, no new artifact: a reader of sizes only.

**Codextender driver-selection env read.** Distinct from the artifact loads
above: at each external-review `--driver claude|codex` decision point in
plan/build/iterate (see Config File Data Flow's `CODEXTENDER_ACTIVE` row),
the executing agent checks that one environment variable in addition to
resolving which harness is driving the session. It is read at the point of
each `external_review.py` invocation, not cached at phase startup like the
artifacts in the matrix above.

### Artifact Write Matrix

| Artifact | Created By | Updated By |
|----------|-----------|-----------|
| `CLAUDE.md` | project | — |
| `AGENTS.md` | project, adopt | — (adopt re-runs: preserve/append, same policy as `CLAUDE.md`). Codex CLI reads this as its own native convention, not a `CLAUDE.md`-absent fallback. Single-source: both producers render the exact same shared body as `CLAUDE.md` (`host_name="Codex"` swap for the one host-specific sentence) and append `shared/templates/codex-agents-md-appendix.md` verbatim — the only Codex-specific content, so there is one file to keep in sync, not two generators. `scripts/lib/agents_md_renderer.py` (adopt); `project-scaffolding.md` step 2 (project, agent-instruction-driven). iterate-2026-09-23-m5-agents-md-generation-drift. |
| `CONTEXT.md` (target project root, domain glossary) | `/shipwright-project` interview (`shared/scripts/tools/write_context_term.py`, one `Language` entry per sharpened term, `file_lock` + `durable_atomic_write`) | the same producer on every re-sharpen (idempotent upsert; `Relationships` / `Flagged ambiguities` preserved but never written — no producer for either yet, hand-edit only, never interleaved with a running interview's writes). Format SSoT: `shared/context-format.md`. **Read via `shared/scripts/tools/context_md_format.py`'s `read_terms()`** — the sanctioned way to read sharpened terms back (never import the write-side internals or re-derive the parser); matching is exact-case, exact-prose, no folding. **Read by** `shared/scripts/tools/verify_grill_trace_completeness.py` (P4.2's grill-trace completeness gate, see the `grill-traces/<requirement_key>.json` row below) — the consumer this API was built ahead of. |
| `{planning_dir}/grill-traces/<requirement_key>.json` (P4.2, `shared/grill-trace-format.md`) | `/shipwright-project` interview (`shared/scripts/tools/write_grill_trace.py`, one file per elicited requirement, written at confirm-before-acting — `requirement-elicitation.md` §9 — via `--payload-file`, `file_lock` + `durable_atomic_write`, same shell-injection discipline as `write_context_term.py`) | the same producer on every re-sharpen of that requirement (idempotent upsert, keyed by `requirement_key`; never touches another requirement's file). Read by `shared/scripts/tools/verify_grill_trace_completeness.py` — the **completeness gate**, registered as `check_grill_trace_completeness` in `shared/scripts/tools/verifiers/project_checks.py::run_project_checks()` (the SAME code-level dispatcher C1-C5 use) so `plugins/shipwright-run/scripts/lib/phase_validators.py::_validate_project` re-runs it on every `update-step --step project` call and genuinely BLOCKS phase completion on the four closed-vocabulary STOP conditions the design names — not merely the Step 8 prose (`plugins/shipwright-project/skills/project/references/step-8-completion.md` item 7) instructing the agent to run the CLI and decide for itself; that prose now documents the code-enforced gate rather than being its only enforcement (blank dimension, greenfield `assumed`, undefined term, outcome without a fit criterion) plus four separately-named structural/consistency guards (`grill_trace_coverage` — zero traces and no transcript once requirements exist, or a transcript with zero traces; `interview_transcript_present` and `human_signoff`, `shared/scripts/tools/grill_trace_entry_channel.py` — traces without a transcript or brief-mode pointer, or a pointer/`brief:` trace with no recorded `brief_dir`, or a self-attested `confirmed_by`; `fr_trace_coverage` (ERROR), `shared/scripts/tools/grill_trace_fr_coverage.py` — a live FR row with no matching trace, catching a partially-recorded interview; `glossary_source_available` and `glossary_delta_declared`, `shared/scripts/tools/grill_trace_glossary.py`). The undefined-term check reads `shared/glossary.md` (line-anchored bold-bullet parse) union `CONTEXT.md` via `shared/scripts/tools/context_md_format.py`'s `read_terms()` — the same sanctioned reader `CONTEXT.md`'s own row above names as the intended future consumer. Only `/shipwright-project`'s surface is wired as of P4.2; `adopt`/`iterate` are reserved surfaces in the schema, deliberately not wired here (`trg-1aa5a8ab` owns the onboarding-side trigger). Never judges prose quality — structural completeness only (`shared/grill-trace-format.md` §3). |
| `.gitignore` (canonical `.shipwright/` artifact block) | adopt (Step E.6 CLI `shared/scripts/lib/gitignore_canon.py`), project (`write-project-config.py`, `--status complete`, in-code) | adopt/project re-runs (idempotent back-fill via `shared/scripts/lib/gitignore_canon.merge_canonical_block`). SSoT = `shared/templates/shipwright-gitignore.template`; line-level merge adds only missing rules inside a managed BEGIN/END block (never duplicates). Drift between the template and the framework's own `.gitignore` block is guarded by `shared/tests/test_gitignore_template_congruent.py`; a future ADR adding a gitignored `.shipwright/` dir must edit the template (auto-propagates to all projects). Manual self-heal of an existing project: `uv run shared/scripts/lib/gitignore_canon.py --project-root <path>`. (Adopt runs it as a standalone CLI step — not inside the grandfathered `generate_adoption_artifacts.py` — to respect the bloat baseline. iterate-2026-05-30-gitignore-canon-propagation) **Iterate self-heal (campaign 2026-06-08-triage-outbox-delivery / D3):** `setup_iterate_worktree.py` step 4.6 calls `shared/scripts/lib/gitignore_selfheal.self_heal_gitignore(worktree)` — a guarded `chore` commit on the iterate branch that back-fills the canon block into a managed repo whose plugin cache predates a template revision (sibling of the step-4.5 `.gitattributes` self-heal; merge logic single-sourced in `gitignore_canon.plan_merge`). This re-materializes the block that keeps the per-tree `.shipwright/triage.outbox.jsonl` buffer ignored, shipping the fix in the PR. No-op in the monorepo (block already present). **Config folder (root-files campaign, R1d-2):** the block reopens `.shipwright/config/`, ignores everything in it again and re-includes `shipwright_*.json`, `shipwright_*.yaml` and `audit_config.json` by name pattern (locks, `*.tmp`, backups and unknown files stay ignored), so a project's own basename rule placed before the block cannot hide a moved or new config file. Once a repo has the migrated layout, a WILDCARD rule placed AFTER the block is found by `lib/config_gitignore.py`, which asks `git check-ignore --no-index -v` in a throw-away repo (merged rules plus nested ignore files and `info/exclude`, no operator global config) for the post-move path of every moving file and appends exact-name re-includes only when that works. A rule naming the file itself is the project's choice, and an ignored parent cannot be fixed by appending: both are only reported, and `setup_iterate_worktree` warns with the hidden paths. |
| `.shipwright/reminders.jsonl` (reminders-core E1a; git-ignored, local, resolved at the MAIN repo root so a worktree write lands in one store) | `shared/scripts/tools/reminder_cli.py` `add` (via `lib/reminder_store.py`, `FileLock` + tolerant `jsonl_records` reader; secret-shaped text refused by `lib/reminder_secrets.py`) | `reminder_cli.py` `done` / `snooze` only (append-only `status` events, last valid event per id wins). **`reminder_cli.py` is the ONLY writer. The WebUI must call the CLI and never write this file itself:** its TypeScript lockfile does not coordinate with the Python `FileLock`. Created only when the operator asks; no hook or campaign creates one. Triage snooze and reminders are separate on purpose (triage = automated findings, tracked, also written by the WebUI's own lock; reminders = operator-requested, local): a later `due` read merges both, so never put reminder fields into triage items. Loss on `git clean -fdx` / re-clone is accepted. **`reminder_cli.py due` (E1b) only READS:** it folds this store and reads triage through `triage.read_all_items` (never the file directly), returning one versioned list (`contractVersion` 1) of due reminders plus parked triage entries whose `revisitDue` is true; triage text is redacted at output because the WebUI mails it (cross-repo contract, pinned by `shared/tests/test_reminder_due_contract.py`). |
| `conventions.md` | project, adopt | write_decision_log.py (convention impact), reflection protocol (build, test, deploy, iterate), `render_architecture_rules.py` (the marked architecture-rules block: project step 7, adopt's generator, manual run) |
| `decision_log.md` | project (init) | plan, build, deploy (via write_decision_log.py); iterate writes a per-run drop under `.shipwright/agent_docs/decision-drops/` (write_decision_drop.py) → folded into `decision_log.md` at `/shipwright-changelog` via `aggregate_decisions.py`. **Iterate A.3 (2026-05-21)**: per-field length is hard-rejected at write time (500 char budget); overflow goes into `.shipwright/planning/adr/<run_id_sanitized>-<slug>.md` and is linked via `--spec-ref`. Drop schema: [shared/schemas/decision_drop.schema.json](../shared/schemas/decision_drop.schema.json). This repository only (maintainer tool, not shipped): `scripts/repair_decision_log.py --plan <json> [--apply]` turns duplicate entries into stubs, marks pairs already in the log, closes a code block that hid entries and cuts superseded entries and records of finished work to retention stubs (heading, status, date, section, run id, details link, commit hash). A record of finished work is not a decision (`lib/adr_retention.RETENTION_RULE`, printed by both writers' `--help` and stated in iterate F3); no release step cuts new entries to stubs. A drop recorded as `--kind finished-work` is folded with its full text and `Status: deprecated`, so it has no line in the in-force index; a drop without a `kind` key (written before the question) folds as a decision. |
| `.shipwright/planning/adr/<run_id_sanitized>-<slug>.md` | operator (during iterate F3) | manual edits; never overwritten by tooling. Named by `run_id` (via `lib.iterate_entry.sanitize_run_id_for_filename`), never a hand-guessed number — `run_id` is already globally unique, so nothing to coordinate across parallel iterates (iterate-2026-08-08-index-readers-adr-lock; an earlier `<NNN>-<slug>.md` convention let unaided branch-time guesses collide — 15 pre-existing files across 6 numbers, left unrenamed, reported in that run's collision report). The file's first `# ` heading is its `INDEX.md` label (an `ADR-NNN` prefix is stripped if present; the filename is the fallback) — retitle the ADR, never the index. New files should NOT put a numeric `ADR-NNN` token in the heading — the real number is assigned only later, at release. **`/shipwright-adopt` also writes into this folder**, under the older `<NNN>-<slug>.md` convention (`scripts/lib/adr_seeding.py::_seed_adr_spec_folder`, trg-50efc4c8) — safe here because Step E is a one-time onboarding step, not a parallel-iterate write path, so the collision this row's `run_id` convention exists to avoid does not apply; `_next_adr_start_number` reads both decision_log.md and the folder itself before picking a number, so a Step E re-run cannot collide with its own prior seed either. |
| `.shipwright/compliance/layer_promotion_ledger.json` (P3.5) | `shared/scripts/tools/promote_required_layers.py` (per promoted FR, ledger BEFORE the spec.md cell it justifies — never the reverse), `record_layer_promotion_decision.py` (operator-only `demoted`/override entries) | The promoter itself (`latest_decision` gates every re-decision) and the F11 verifier `check_binding_completeness` (P3.3). **First real writer as of 2026-09-11** — the tool existed since P3.5 (#693) but nothing called it (see the B1a step-5.5 paragraph above). **Never lands in the triggering iterate's own PR:** B1a stages + commits this file and the affected `spec.md` together, then delivers that ONE commit as its own `chore(compliance):` PR against `origin/<default>` (`layer_promotion_delivery.deliver_as_own_pr`) and rolls the local commit back out of the iterate's own branch — see the B1a step-5.5 paragraph for why (the F11 hazard a promotion inside any iterate's own diff would create). |
| `.shipwright/planning/adr/INDEX.md` | `shared/scripts/lib/adr_index.py` | Derived view of the ADR spec folder, regenerated by **three** producers: `write_decision_drop.py` (iterate F3, so the index row ships in the same commit as the ADR it points at — F6 must `git add` it explicitly), `aggregate_decisions.py` (every non-dry-run release pass, drops or not), and `/shipwright-adopt` Step E (`adr_seeding._refresh_adr_index`, via a subprocess call to `rebuild_adr_index.py` rather than an in-process import — see the shipwright-adopt section above for the ADR-045 rationale). Before iterate-2026-07-31-adr-index-producer the only refresh was a side-effect of *folding drops*, so an ADR an iterate wrote straight into the folder never reached the index. Refresh by hand with `uv run {shared_root}/scripts/tools/rebuild_adr_index.py --project-root .` — never with `aggregate_decisions.py`, which also folds and deletes pending drops. Staleness is caught by the drift guard in `shared/tests/test_adr_index_producers.py`. Deliberately NOT a `DERIVED_SNAPSHOTS` member: that list is for views that are *wrong* when derived on a branch, and a folder listing is correct on a branch. |
| `.shipwright/agent_docs/decision_log_index.md` | `shared/scripts/lib/decision_log_index.py` | Derived view of `decision_log.md`, regenerated by **two** producers for the same reason `.shipwright/planning/adr/INDEX.md` is: `write_decision_log.py` (the direct-append path plan/build/deploy use) and `aggregate_decisions.py` (every non-dry-run release pass, drops or not) — either can be the last write to `decision_log.md` before a commit. It lists the decisions **in force** only, one `- ADR-NNN date title` row each (title at most 85 UTF-8 bytes, no link; design entries `- DR-NNN (design) …`). An entry is out of force when something replaces it (its `Superseded-by`, a later entry's `Supersedes` field or `(supersedes ADR-NNN)` title marker) or its `Status` is superseded, deprecated or rejected; those are listed in `decision_log_index_superseded.md` (next row). Refresh by hand with `uv run {shared_root}/scripts/tools/rebuild_decision_log_index.py --project-root .`. Staleness is caught by the drift guard in `shared/tests/test_decision_log_index_producers.py`. Deliberately NOT a `DERIVED_SNAPSHOTS` member, same reasoning as the ADR index. |
| `.shipwright/agent_docs/decision_log_index_superseded.md` | `shared/scripts/lib/decision_log_index.py` | The decisions no longer in force, written by the same refresh as the in-force index; created only once there is something to list. Staged by the release commit (`release_commit.py`), re-derived after a merge (`integrate_regenerate.py`), churn-allowlisted. Entries are marked by `--supersedes` on `write_decision_log.py` / `write_decision_drop.py` (applied at release by `aggregate_decisions.py`; a drop whose target is missing or already replaced stays on disk and is reported). Check F3 fails on a `Supersedes` or `Superseded-by` naming no existing ADR. |
| `.shipwright/agent_docs/decision-drops/*.json` (**git-tracked** since iterate-2026-08-08-track-decision-drops) | `write_decision_drop.py` (iterate F3, resolves against `project_root` directly — writes into the calling iterate's OWN worktree, no main-repo redirect). Required, no default (`lib/adr_answers`): `--supersedes ADR-NNN[,…]` or `none` (stored as `supersedes` or `supersedes_none`) and `--kind decision` or `finished-work`; without both nothing is written | `/shipwright-changelog` Step 6 (`aggregate_decisions.py` folds each into `decision_log.md` and deletes it on disk, keeping and reporting one whose stored `supersedes`/`kind` cannot be applied; the release commit's `git add -A` on this dir stages that deletion). Ships in the writing iterate's own PR via F6's explicit `git add` on the directory — durable at merge time, not deferred to the next release. Each drop is a uniquely-named new file per run, so it needs no `CHURN_ALLOWLIST` entry (mirrors `CHANGELOG-unreleased.d/`'s already-proven conflict-free pattern). |
| `.shipwright/agent_docs/decision-drops/bullets/<target>--<key>--<wt8>--<nonce8>.md` (the **doc inbox**, **git-tracked**; `<target>` = `architecture` / `conventions` / `learnings`, one `- ` bullet line each, LF) | `shared/scripts/tools/write_doc_bullet.py` (iterate F2 / F3a; build, test and deploy reflection); `lib/doc_inbox.add_note` for `write_decision_log.py --architecture-impact` and for the release's fallback note (anchor `ADR-NNN`). No layout flag: the subfolder AND the `.md` suffix keep every `*.json`-glob consumer from seeing a note as an ADR | **Routed, never folded** (agent-docs B1): `lib/doc_inbox.route`, called by `aggregate_decisions.py` at release, removes a note only when its record was answered. **Effective text** (doc + waiting notes) for `check_agent_doc_budget`, `check_agent_doc_shape`, `architecture_doc.read_target_texts` (F11 `check_architecture_documented`, Group F5, which also accept a routed note while the run's ADR drop is open); `check_decision_drop_committed` also asserts the run's note files are committed; `check_conventions_reviewed` counts a fresh waiting conventions note as the update; `prompt_injection_scan` scans each file with no allowlist marker and promotes high findings to critical; context load B2. F6 stages `bullets/*--{run_id}--*.md`. Unique new file per run, so two branches never conflict. **WebUI:** lists waiting notes from version 0.31.0. |
| `.shipwright/agent_docs/decision-drops/routing/<note name>.json` (**git-tracked**, one per waiting note) | `lib/doc_inbox.route` at release (proposal, `answer` empty); `tools/judge_doc_notes.py` (agent-docs B1b: `release.py aggregate` runs it on a real run when notes wait, before routing; writes `panel` verdicts and, on unanimity without a constitution flag, `answer` `rule` / `delete` with `answered_by: reviewers`); `tools/route_bullets.py --answer` (the operator's answer; refused inside an unattended campaign unit) | The release applies answered records only: `rule` / `check` / `constitution` add one line under `## Rules` (or the named section) of `conventions.md` / `architecture.md`, `check` and `constitution` also file one `.shipwright/triage.jsonl` card (source `doc-inbox`), `delete` removes the note. An applied record stays only while an ADR drop of that run is open. Nothing here can stop a release: a damaged record or unwritable doc keeps the note and warns. **Reviewers** (`lib/note_panel`, `lib/note_panel_voices`): Claude CLI without tools; GPT over the configured route (`codex` with every tool feature and web search off, an answer whose event stream or log shows a tool call is discarded, no fallback; else the chat legs); GLM over OpenRouter; no outside route (or `feedback_iterations: 0`, `doc_note_panel.external: false`): two Claude calls; one outside route: a second Claude call joins; a review gateway cannot be called, so nothing is decided. Off: `doc_note_panel.enabled: false` or `SHIPWRIGHT_NOTE_PANEL=off`. They read the waiting notes and the rules sections of the documents their batch touches; batches of five, one 330 s budget (the release allows 400 s), the rest waits. A constitution flag on any note holds back every other verdict of its batch; the second Claude call reads its batch in reverse order; when a voice is known to be unable to answer, nobody is asked. Code keeps back links, invisible (`Cf`) characters, wording about reviewers, safeguards, the constitution or the other notes, and a fixed list of destructive and remote-execution commands (`lib/note_panel_screen`). Split, flag or unsendable note: left for the operator (`--list --needs-me`), not asked again for the same text. Missing or off-schema answer: undecided, asked again next release. `release.py` reports what was decided (without it, the count of waiting notes) and `close-phase` ignores `bullets/` and `routing/` when it checks that decision drops were consumed. |
| `.shipwright/agent_docs/decision-drops/routing/decided.jsonl` (**git-tracked**, append-only) | `lib/doc_inbox_ledger.record_applied`, called by `lib/doc_inbox.route` before a note is removed (a note whose line cannot be written stays) | The release commit carries it with the `decision-drops/` folder: one line per applied note (file name, answer, `answered_by`, votes, text SHA-256, never the text). Nothing reads it back; the routing sweep leaves it. The release notice names the note files. A removed note: `git log -1 --diff-filter=D --format=%h -- <path>`, then `git show <hash>^:<path>`. |
| `.shipwright/agent_docs/decision-drops/INDEX.md` | `shared/scripts/lib/decision_drops_index.py` | Local-only convenience index of pending (not yet folded) decision-drops, refreshed by `write_decision_drop.py` (a new drop was added) and `aggregate_decisions.py` (drops were folded and deleted). **Deliberately gitignored, unlike the ADR/decision-log indexes and unlike the directory it lists (tracked, see the row above)** — this render alone stays local-only, so it carries no `CHURN_ALLOWLIST` entry (git can never see a conflict on an ignored path) and has no CI drift guard against a committed copy. Each worktree now has its own decision-drops directory (no shared main-repo resolution to contend on); the file lock guards a refresh racing this run's own concurrent write within the SAME checkout, not cross-worktree contention. Refresh by hand with `uv run {shared_root}/scripts/tools/rebuild_decision_drops_index.py --project-root .`. |
| project-declared published package manifests (e.g. `bootstrapper/package.json`) | `/shipwright-changelog` Step 5.4 (`sync_release_manifests.py`, only for paths declared in `shipwright_changelog_config.json`) | Verified against the COMMITTED blob (`--verify-commit`, Step 6, chained before `git tag`) — never the worktree, so an omitted pathspec still fails the release rather than tagging over a stale manifest. Full contract: `plugins/shipwright-changelog/skills/changelog/references/manifest-sync.md`. No manifests declared = no writes, no reads beyond the config file itself. |
| `.shipwright/runtime/manifest_sync_result.json` (gitignored, disposable) | `/shipwright-changelog` Step 5.4 | Step 6's `--verify-commit --result-file` call — the frozen manifest list Step 5.4 actually wrote/staged, read instead of re-deriving scope from the (by-then mutable) config file. |
| `release_run.json` in the checkout's git directory (`git rev-parse --git-path shipwright/release_run.json`; never in the working tree; `.shipwright/runtime/` only outside a git repository) | `/shipwright-changelog` `release.py prepare` (new, or kept for the SAME version while its tag does not exist yet) and the real `aggregate` call | Every later `release.py` call: the release date (`aggregate --release-date` default, second pass A6) and the run id (finding F14: `SHIPWRIGHT_RUN_ID` does not survive separate shell calls). Version, date, run id, `created_at`, the project root it belongs to (a state of another root in the same git directory reads as absent), and what `prepare` decided (mode, autonomy, commit count), `sync` kept (the evidence and manifest pathspecs `commit-and-tag` commits), `commit-and-tag` (the release commit) and `record-event` (branch kind, PR URL, the PR's base; U9: `prepare_branch` (the branch `prepare` ran on; never `branch`, which the release guard reads as record-event's), `release_ended` (`closed` / `cancelled`) set by `close-phase` / `cancel`, `took_over` by `prepare --take-over-release`; `prepare` also stores the remote's default branch `trunk` with its `trunk_source`, and the bytes of every pending changelog drop, `drops_before`, which `cancel` writes back and then removes) and `close-phase` reads; a damaged file reads as absent. |
| `.shipwright/runtime/release_state.json` (untracked, in the project) | `/shipwright-changelog` `release.py commit-and-tag` (unit P4, second pass B1), after the tag exists and the tag/CHANGELOG check (F7) passed | The closing `verify` of `close-phase` (tag local and on origin name this commit), and the release-in-progress guard of unit P4b. Version, tag, release commit, the checks that passed, time. Optional since unit U2 (FINDINGS D110; written by `release.py push-tag` after a proven squash or rebase merge, unit U3): `published_commit` (the PR's merge commit after a squash or rebase merge), `merged_via` (`merge`, `squash`, `rebase`) and `proof` (`pr_head`, `tree`, `base_before`), read by both through `scripts/hooks/release_merge_proof.py`. |
| `session_handoff.md`, `shipwright_run_config.json` `phase_history[changelog]` (F10, operator 2026-11-23; `build_dashboard.md` left this row with agent-docs C1) | `release.py close-phase`, **in a dispatched (pipeline) run only**: C3 (`generate_session_handoff.py --canon-marker --phase changelog`) and the `phase_history` entry the master's phase gate reads (`orchestrator_pkg/gate_run_id.py`). C2 is met by the dashboard the release wrote before its commit; `update_build_dashboard.py --phase changelog` leaves a release dashboard alone. A hand-invoked release writes neither and ends with every derived snapshot restored to `HEAD` (`derived_snapshots.restore_derived_to_head`), so the tree is clean. `single-session-apply` completes the phase task and runs that gate but never writes `phase_history` itself, so the entry stays with `close-phase`. | The master's gate (`_validate_changelog` canon C1-C3, `phase_history[changelog]` with the run id). `orchestrator.py update-step` is never called by the release: the tag/CHANGELOG check it provided (`check_git_tag_exists`, `check_changelog_version_matches_tag`) runs in `commit-and-tag` through `checks/verify_release_tag.py` (F7). |
| `CHANGELOG-unreleased.d/Changed/upgrade-notes-<page>_NNN.md` (a changelog drop) | `/shipwright-changelog` `release.py prepare` (upgrade-notes check, A3, through `write_changelog_drop.py`), once per `docs/migrations` page whose "Do you have to do anything?" answer is not a plain no, never after the version's section is in `CHANGELOG.md` | The release aggregation (`aggregate_changelog.py`) renders it like any drop; the model reviews it. |
| `release_pr_body.md` in the checkout's git directory (next to `release_run.json`; never in the working tree) | `/shipwright-changelog` `release.py pr-body` (Step 7, changelog P8b Q10) | `gh pr create --body-file` in the same step: `## Changelog` and this version's section of `CHANGELOG.md`, with real line breaks. Overwritten by the next release; never committed. |
| `CHANGELOG-unreleased.d/<Category>/release-fallback_NNN.md` (a changelog drop) | `/shipwright-changelog` `release.py aggregate` (real run only, changelog P8b F9), once per cherry-picked bullet, through `write_changelog_drop.py`, before the aggregation | The same aggregation renders it into the release and consumes it. |
| `.shipwright/runtime/release_notes_v{version}.md` (gitignored, disposable) | `/shipwright-changelog` Step 7 (`publish_release_notes.py`, after the tag is pushed) — extracts the just-tagged `CHANGELOG.md` section from the tagged git blob (`extract_changelog_section.py`), condenses it via a single tool-less LLM completion (`condense_release_notes.py`, no function/tool definitions passed, so injected CHANGELOG content can influence only the returned text, never take an action), then runs the result through the deterministic `validate_release_notes.py` gate (fixed heading vocabulary, size cap, no raw HTML/bare URLs/off-repo links) before writing the sanitized body here | `create_github_release.py` (`gh release create --verify-tag --notes-file`) publishes a GitHub Release from this file's exact bytes. Best-effort, never blocking: every stage reports a distinct status (`ok`/`exists`/`skipped: <reason>`/`failed: <reason>`) into the Step 7 summary line, and a failure at any stage never fails the changelog phase. `publish_release_notes.py` and `condense_release_notes.py` carry a PEP 723 `# /// script` header (openai), so a plain `uv run <script>` works from any folder without `--with`; so does `verify_iterate_finalization.py` (jsonschema, pyyaml). The compliance `update_compliance.py` launched by `finalize_iterate.py` keeps `uv run --project` (its lock and `.venv`). Forward-only (pre-existing tags are not backfilled). Rationale: `plugins/shipwright-changelog/skills/changelog/references/release-workflow.md`. |
| `architecture.md` | project | release routing of answered doc-inbox notes. |
| `.shipwright/agent_docs/area_catalog.json` | shared `area_catalog.py` producer, triggered by project (greenfield) or adopt (brownfield) | the same producer, triggered by plan (planned paths), build (realised paths), and iterate (unmapped provisional paths). One schema/writer; `.shipwright/adopt/derived-catalogue.json` remains a separate requirements-honesty artifact. |
| `build_dashboard.md` | update_build_dashboard.py | build, test, deploy, iterate, **Stop hook** (all plugins). In an iterate-driven project the committed copy comes from the release (`tools/release_dashboard.py`); pipeline phases still commit theirs |
| `session_handoff.md` | generate_handoff_on_stop.py | all plugins (Stop hook), **finalize_iterate.py** (iterate). Section renderers live in `shared/scripts/lib/`: `handoff_iterate.render_iterate_progress` (in-flight ITERATE state — reads `.shipwright/planning/iterate/{run_id}/reviews.json` via `lib.review_record_core`, iterate-2026-08-09-compaction-state-audit, and reports `not started`/`not due yet`/`interrupted`/`complete`/`unreadable`; this is a secondary, best-effort convenience — B1's own resume check reads `reviews.json` directly, not via this file) and `handoff_pipeline.render_pipeline_phases` (**`## Pipeline Phases`** — FR-01.01: which phases are finished, which one was interrupted, which failed, and the loop's dispatch pointer). The finished tally denominates against `run_config.pipeline` (falling back to the task count, and taking whichever is larger so splits are not undercounted) — NOT against `len(phase_tasks)`, which is materialised one task at a time and made a run one phase into seven read as "1 of 2". The pointer is only called *dispatched* when the attempt counter is >= 1 or the pointed task is `in_progress`; `advance_pointer` parks the pointer on an undispatched successor with attempt 0 after every completed phase, so pointer-set alone is the normal between-phases state and is rendered as **Next up**. The pipeline block is rendered from state the run already holds — `run_config.phase_tasks[]` (authoritative, mutated only via `phase_task_lifecycle`) plus `.shipwright/run_loop_state.json` — and is **absent entirely** for any config without `phase_tasks[]`, so legacy / standalone / adopted handoffs are unchanged. It sits ABOVE the event-derived `## Recovery` tally (which counts distinct `phase_completed` events) and the legacy checkpoint block, because it is the authoritative view of the two. `shared/` must not import from a plugin, so the loop-state path literal is duplicated; `integration-tests/test_handoff_reads_real_loop_state.py` reads the owner's constant in a subprocess and fails if the two drift. |
| `events.jsonl` | record_event.py | build, iterate, test, deploy, changelog, orchestrator (append-only). Campaign sub-iterates (autonomous runner Step 4 + manual `--campaign`/`--sub-iterate-id`) stamp `campaign` + `sub_iterate_id` into the `work_completed` event via F5b `--event-extras-json` (S1, 2026-06-10) |
| `.shipwright/runtime/events-context-index.json` | `shared/scripts/tools/event_context.py` | the same tool; disposable, gitignored, fully rebuildable from the raw event log + area catalog + git history (`shared/scripts/lib/commit_trailers.py` backfills `commit`/`changed_files` from each commit's `Run-ID:` trailer when the event itself declares neither — see `## Architecture Review` on `iterate-2026-08-07-events-context-backfill-keys`). Cache validity checks the event-log fingerprint AND a re-resolved git base-ref sha against `coverage.commit_map.resolved_sha` — a new commit landing with no event appended (F5b writes `work_completed` before F6 commits) invalidates the cache on its own. `coverage.fields.<key>` splits its `unavailable` population into `not_applicable` (the entry has no run_id/commit linkage at all — an observation-type event, e.g. `grade_snapshot`, structurally cannot carry the key) and `missing` (the entry IS a linked change record but the key is still empty — actionable). `supersedes_event_id` is deliberately excluded from that split and stays `not_applicable`-only: not superseding a prior event is the normal state for nearly every entry, so there is no data-derivable "should have had this" signal for it (iterate-2026-08-08-coverage-envelope-split). `coverage.missing_work_completed` lists the (capped, `truncated`-flagged) `work_completed` event ids with at least one genuinely-missing field, for direct follow-up. Never an audit source. |
| `.shipwright/compliance/context-cost/events-context-{metrics.jsonl,report.md}` | `event_context.py query` (temporary P1.15 observation) | query replaces the current run's one metrics line and regenerates the latest/rolling operator report. Neither artifact is loaded into agent context; removal waits for a separate operator-decided cleanup after 5–10 normal compact iterates. |
| `test_results.json` | test, iterate | test, iterate |
| `.shipwright/compliance/*` | compliance plugin | update_compliance.py (all phases trigger), **Stop hook** (all plugins, best-effort), **finalize_iterate.py** (iterate). **AR-10 (2026-06-28, ci-security-dashboard)**: when a phase regenerates the dashboard, `update_compliance.py` first runs the fail-soft network producer `plugins/shipwright-compliance/scripts/tools/refresh_ci_security.py`, which pulls the latest `security.yml` run's `findings.json` (via the shared `github_api` artifact helpers) and rewrites the tracked, public-safe `.shipwright/compliance/ci-security.json` (scan date, findings-by-severity, critical-gate verdict, prompt-injection count). The dashboard reads only that committed summary (deterministic, offline), and `_control_block.build_grade_inputs` lights the Control-Grade Security dimension from it (`open_high_critical` → `security_open_high_critical`; n/a — never a false CRITICAL — when un-ingested). gh-unavailable / no-fresh-run / fetch-failed → the existing summary is left untouched (never blocks a regen, never fabricates a green scan). |
| `shipwright_accepted_risks.yaml` (repo root, **git-tracked, human-authored**) | operator | Manual edits; never overwritten by tooling. The scanner-agnostic accepted-risk **record**: `target` + scanner-native `rule` + `expires` re-review date + `rationale_ref` (must NAME a recorded decision) + `statement`. It records an acceptance; the wiring that *applies* one stays where it is (`.trivyignore{.yaml,.yml,}` for Trivy, the `SHIPWRIGHT_SEMGREP_*` env vars in `security.yml`). **Read by** `plugins/shipwright-compliance/scripts/lib/accepted_risk_view.py` — the dashboard renders one correlated row per acceptance with its expiry and authority, and renders a suppression that has **no** register entry as drift rather than as an accepted risk. **Enforced in CI by** `shared/tests/test_accepted_risks_register.py` over `shared/scripts/tools/accepted_risks_cli.py`: `check` fails both directions (an unrecorded suppression *and* a stale record), `expire` fails once an acceptance is past due — an expiry nobody enforces is a comment. Since `iterate-2026-07-31-accepted-risk-gate-holes` an **absent** register no longer bypasses `check`: it reconciles as an empty record, so a fresh repo still passes (it suppresses nothing) while deleting the file in a repo that *has* suppressions reports every one as `UNRECORDED`. `check` also mirrors Trivy's own per-entry expiry (`expired_at:` in the YAML form, an `exp:YYYY-MM-DD` field in the flat form; lapsed **from** that date, per `pkg/result/ignore.go`), so a lapsed ignore entry counts as absent and a register entry renewed alone reports `STALE`. The dashboard is the deliberate exception — it keeps listing a lapsed entry, flagged `EXPIRED — re-review`, because that is the row an operator must act on. `github-dismissal` targets are reported UNCHECKED by the offline `check` rather than silently skipped, because their counterpart is live GitHub alert state, not a file; they are resolved by `accepted_risks_cli.py converge` (`shared/scripts/tools/accepted_risks_converge.py` over the pure `alert_convergence` / `alert_match` leaf modules), which matches on `(tool, rule, path)`, stamps `[shipwright-accepted-risk: <id>]` provenance on every dismissal it writes, reopens ONLY its own marked alerts when an acceptance expires or is removed, and never touches a human dismissal. `converge` is **operator-invoked and read-only unless `--apply`**, and is deliberately NOT wired into any workflow — no scheduled job may hold the authority to mass-dismiss security alerts. Hand-written and never regenerated, so it is **not** a churn artifact and needs no `CHURN_ALLOWLIST` entry. Introduced by `iterate-2026-07-18-accepted-risk-register`. |
| `shipwright_inline_suppressions.json` (repo root, **git-tracked, human-authored**) | operator | Manual edits; never overwritten by tooling. The anti-ratchet **baseline** for inline `# nosemgrep` suppressions — the one silencing channel `shipwright_accepted_risks.yaml` deliberately has no `target` for. Per rule: `max_sites` + `rationale_ref` (must NAME a recorded decision, validated by the register's own `DECISION_REF_RE`, **imported** not copied) + a rule-specific `statement`. **Why a ratchet and not a register target** (decided in `iterate-2026-08-05-inline-suppression-ratchet`, previously an open question on `trg-095cd2bf`): an offline reconciler would have to mirror Semgrep's own suppression semantics and would drift, and in the register's *both-directions* gate a discovery error produces a false `STALE` — which advises deleting an entry that is doing its job. A **count** has the opposite bias: over-counting is absorbed by the baseline and never advises a deletion. `expires`, the field the register exists for, also does not fit a permanent false positive at a fixed source site. **Read by** `shared/scripts/inline_suppressions.py` (rule + baseline) over the discovery leaf `shared/scripts/inline_suppression_scan.py`, and rendered by `plugins/shipwright-compliance/scripts/lib/inline_suppression_view.py` as a dashboard block that states plainly it is *visibility, not per-site review*. **Enforced in CI by** `shared/tests/test_inline_suppressions_repo_guard.py`, which calls `inline_suppressions.reconcile` directly — NOT through the CLI. (The register's equivalent sentence names its CLI because `reconcile()` is *defined in* `accepted_risks_cli.py`; here the rule lives in the library and `shared/scripts/tools/inline_suppressions_cli.py` is an operator front-end with its own exit-code tests in `shared/tests/test_inline_suppressions_cli.py`. Same rule, one code path, two entry points.) A rule ABOVE its `max_sites` blocks, a rule with NO entry blocks, any unreadable file blocks (a partial count in a security gate is a bypass, not a warning), and a **dead** entry blocks — one whose rule is suppressed NOWHERE, so nothing in the tree corresponds to it any more (the register's own `STALE`, under another name). A count that merely SHRINKS is advisory — blocking on a reduction would penalise the outcome the gate exists to encourage. An **absent** baseline does not bypass the gate: it reconciles as empty, so a fresh repo passes (it suppresses nothing) while deleting the file in a repo that *has* suppressions reports every rule as `UNRECORDED`. The file set comes from `git ls-files` (minus formats where a suppression cannot be in effect: prose, plus JSON/JSONL, which have no comment syntax — Shipwright's own tracked record artifacts quote code, so counting them would let filing a triage card about a suppression turn the repo red), NOT an extension allowlist, so a suppression in an unanticipated file type cannot slip past; a non-git tree falls back to a filesystem walk and says so rather than presenting the narrower scope as clean. Two disclosed limits: a rule id inside a **string literal** is counted (safe direction — a spurious block naming the exact `path:line`, never a hidden suppression), and the **bare `nosemgrep`** form is not counted (on this repo all nine bare-token occurrences are prose in docstrings, so counting it would be 100% false-positive). Hand-written and never regenerated, so it is **not** a churn artifact and needs no `CHURN_ALLOWLIST` entry. |
| `.shipwright/planning/requirement-impact/<run_id>__<phase>__<scope>.json` (**git-tracked**; covered by the canon `!/.shipwright/planning/` re-include, so no gitignore change was needed) | `shared/scripts/tools/record_requirement_impact.py` | **design** (one per feedback round, review-loop.md Option B step 7) and **build** (one per section, SKILL.md Step 10b / section-builder Step 15a). Closes the requirement write-back loop (trg-e9e5188e, FR-01.04 + FR-01.05): the declaration the change workflow already runs — *declare a requirement impact, and refuse to finish unless a requirements file was touched or a one-line reason was given for touching none* — given to the two phases that lacked it. Design previously wrote back **pointers only** (which screen stands for which requirement), never substance, so a round that added an option or reordered a path left the FR describing the older intent. Build had two criteria that made the mockup-vs-section contradiction unsatisfiable either way, so whichever the builder followed won **silently**. **One file per declaration, not a shared append-log** — distinct filenames cannot interleave or conflict, so this artifact needs NO `merge=union` entry and NO `CHURN_ALLOWLIST` entry, identity `(run_id, phase, scope)` lives in the filename so a stale round from an earlier run can never satisfy a later run's gate, and a damaged file is isolated and nameable (`requirement_impact_store.read_declarations` returns records **plus structured problems**, incl. unresolved conflict markers). **Evidence is never the caller's to supply.** A build section uses its OWN commit (`--base-ref HEAD^ --head-ref HEAD`, git-derived via `requirement_impact_git.changed_paths`); passing the branch base instead puts every earlier section in range, and a degenerate range (`base == head`) is refused outright because an empty diff would pass any declaration. A design round has no commit, so it captures a **baseline** (`record_requirement_impact.py --snapshot-baseline`, stored under `requirement-impact/_baselines/`) before it revises anything and is judged against that. This is load-bearing: nothing in the pipeline commits before the build phase, so a plain worktree diff lists every untracked `spec.md` the project phase wrote and **any** `--impact modify` passed on a spec nobody had edited. The baselines double as the round registry the Option-A gate reads — deliberately not the gitignored `design-feedback-round*.md` scratch, whose absence resolved to PASS. The three git outcomes stay apart — `git` (authoritative), `skipped` (no binary/repo → warn + proceed, and `touch_check.source` records that the check did not run), `error` (bad ref → reject). **Read by** `shared/scripts/tools/check_design_round_declarations.py` (design's Option-A *Requirement Write-Back Gate*: every round that snapshotted a baseline under this run must have a declaration — a prose instruction cannot refuse anything, so this exits non-zero) and `shared/scripts/tools/check_section_file_attribution.py`, which verifies every file a section changed — **including deletions** — is either in its `## Files to Create/Modify` block or a recorded `--extra`, and fails a section that recorded no declaration at all. Artifacts the phase itself must write are excluded as a named category (`section_file_list.FRAMEWORK_BOOKKEEPING`), because `git add -A` sweeps the previous section's bookkeeping into the next commit. |
| `.shipwright/adopt/derived-catalogue.json` | adopt Step E (`scripts/lib/derived_catalogue.py`, written by `spec_document.write_spec` alongside the spec) | adopt re-runs (idempotent overwrite). Records which requirements were DERIVED from reading code and how many nobody has confirmed, so traceability / coverage / drift consumers can tell an unconfirmed catalogue from a confirmed one without parsing prose. Read by the Step H handover (`unconfirmed` → the commit body's required `unconfirmed_fr_count` + the banner). Reading it back FAILS CLOSED: `confirmed` must be a real boolean AND must equal `basis in CONFIRMED_BASES`, so a hand-edited document cannot claim a confirmation nobody gave. `trg-1aa5a8ab` |
| `.shipwright/planning/intent.md` (adopt, intent-pyramid U5) | adopt Step E (`scripts/lib/intent_artifacts.py`: `plan_intent` before the spec, `finish_intent` after; the shared `intent_parser.format_intent` writes it) | adopt writes it ONLY when absent and only from the enrichment's optional `intent` block, every element `assumption` (derived from code = what exists, not what is wanted); never `confirmed`, never `.shipwright/intent-confirmations.d/`. An existing file (it may hold confirmed elements) is never rewritten: a re-adopt reuses its ids for the Capability column and Scenario paths, matched by capability name and scenario text. `.shipwright/adopt/intent-questions.json` holds one "is it meant to be like this?" question per element not yet confirmed (registry labels), and `derived-catalogue.json` gains an `intent` count block (`elements` / `confirmed` / `assumption` / `caveat`) that its fail-closed reader ignores. Gate P reads the result (status never changes a rule). |
| `shipwright_known_failures.json` | adopt Step E.18 (`scripts/tools/record_inherited_baseline.py`) | adopt re-runs (idempotent overwrite); hand-edited thereafter. **Read by** the shared SSoT `shared/scripts/known_failures.load_accepted_baseline` — the one reader the audit and the test phase share (#453) — which had no producer until `trg-1aa5a8ab`. `known_failures[]` + `baseline_failure_count` are already-failing tests; the additive `inherited_coverage_gaps` block (untested requirements, disabled tests) NEVER feeds that count, because the count excuses a red run. `baseline_observed: false` is the honest default: onboarding does not run an arbitrary repo's suite, and that is a different fact from the reader's `present`. |
| `.shipwright/agent_docs/compliance_overrides.log` (**git-tracked**) | the operator or agent, appending the line a soft-blocked `check_rtm_coverage` / `check_security_scan` hook names; the hook appends `CONSUMED` (+ an untracked `O_EXCL` marker under `.shipwright/locks/`) | the same two hooks (`check_rtm_coverage`, `check_security_scan` via `plugins/shipwright-compliance/scripts/lib/compliance_override.py`; one-shot, 30 min window). Not `.shipwright/compliance/compliance_overrides.log` (Sec2's input) |
| `sync_config.json` | project | iterate (FR mappings) |
| `{migrations.dir}` (profile) | build, iterate (create + apply DEV, serialized) | deploy (PROD apply only) |
| `.shipwright/triage.jsonl` (**git-tracked SSoT** since campaign `2026-06-05-track-triage-jsonl`; producers append **per-tree**, finalize **F6** stages it so deltas ship in the iterate PR, churn resolver `resolve_churn_conflicts._reconcile_triage` unions concurrent worktree appends — only the `.lock` / `.bak` siblings stay ignored) | `shared/scripts/triage.py` (auto-creates header on first append) | **Iterate 1a producers:** `audit_phase_quality_on_stop.py` (Stop hook), `plugins/shipwright-compliance/scripts/audit/audit_detector.py::mirror_findings_to_triage`. **Iterate 2 producers:** `plugins/shipwright-security/scripts/tools/generate_security_report.py::_emit_findings_to_triage`, `plugins/shipwright-test/scripts/lib/performance_check.py::_emit_failures_to_triage`, `shared/scripts/hooks/check_drift.py::_emit_drift_to_triage` (SessionStart hook), `shared/scripts/artifact_sync.py::_emit_drift_to_triage` (F1 drift check). **Iterate B0 (2026-05-21)**: wire format codified at [shared/schemas/triage_item.schema.json](../shared/schemas/triage_item.schema.json); new optional cross-link fields `frId` / `suiteId` / `eventId` let the compliance RTM emit `FAIL → [trg-XXX](triage_inbox.md#trg-XXX)` deep-links (the aggregator stamps an HTML anchor over each card so the link resolves in plain-markdown viewers). See guide.md § 4.11.2. **Iterate B.2 (2026-05-21)**: new producer `plugins/shipwright-compliance/scripts/lib/sbom_generator.py::emit_undeclared_triage` — emits one `source="sbom"`, `severity="low"`, `kind="compliance"` item per workspace whose manifest has packages with unresolved licenses (dedupKey `sbom:undeclared:<manifest-rel-path>`). Body lists top-20 offenders, `launchPayload` carries the `cd <workspace> && npm install / uv sync && regenerate-SBOM` block, and a re-run with a clean workspace auto-dismisses the item with `reason="sbomResolved"`. Invoked by `update_compliance.py` whenever the phase regenerates `sbom.md`. **Iterate B.3 (2026-05-21)**: new producer `plugins/shipwright-compliance/scripts/lib/test_evidence.py::emit_test_failure_triage` — emits one `source="test-evidence"` item per failing layer in the latest test_run event (dedupKey `test-fail:<layer>`; severity `high` for e2e/integration/pgtap, `low` for unit; `eventId` set to the originating test_run id; `launchPayload` opens `/shipwright-iterate --type bug` scoped to the layer). Auto-dismiss when the layer goes green (`reason="testEvidenceResolved"`). Plus `record_event.py` now accepts `--integration-passed/total` and `--pgtap-passed/total`, extending the `test_run` event's `layers` dict so the Test Evidence Full Suite Runs table renders a 4-layer breakdown. **Iterate B.4 (2026-05-21)**: first consumer of `frId` cross-link — `plugins/shipwright-compliance/scripts/lib/rtm_generator.py::_open_triage_by_fr` reads open triage items by FR, and the requirements-coverage Status cell renders `FAIL → [trg-XXX](../agent_docs/triage_inbox.md#trg-XXX)` deep-links per matching FR (overrides COVERED/COVERED-baseline; **superseded by U6a1:** the lookup now lives in `_rtm_status.py` and an open finding is the one status `Open finding → [trg-…]` of the capability table). Coverage Summary gains three operator-actionable subsections (FRs without tests / FRs with stale verification > 14 days / FRs with open triage items). **Iterate C.1 (2026-05-21)**: new hard-enforce gate in `record_event.py::_fr_or_change_type_gate_error` — every `work_completed` event with `source=iterate` must carry either `--affected-frs/--new-frs` OR `--change-type` ∈ `{docs,tooling,compliance,infra}` together with `--none-reason '<one-line>'`. Hard-rejects otherwise (exit 1, nothing written). Applies to ALL iterates incl. BUG (so does the spec-impact gate since campaign `2026-10-07-finalization-claims-hardening` U6; it used to exempt BUG); runs BEFORE spec-impact so the broader requirement surfaces first. **Iterate C.2 (2026-05-21)**: four new detective-only documentation-hygiene checks added to `plugins/shipwright-compliance/scripts/audit/group_f.py` — F4 (ADR-bloat: >60 lines without `spec_ref`), F5 (architecture-drift: `architecture.md` marker vs new `architecture_impact ∈ {component, data-flow}` decision-drops), F6 (CLAUDE.md > 200 lines), F7 (CLAUDE.md inline `Iterate X.Y (ADR-NN)` annotations > 5). Fail findings mirror into `.shipwright/triage.jsonl` as `source="compliance"` items via the existing `audit_detector.mirror_findings_to_triage` path. **Iterate C.3 (2026-05-21)**: new standalone script `scripts/check_plugin_cache_sync.py` detects drift between the local plugin-cache (`~/.claude/plugins/cache/shipwright/<plugin>/<version>/`) and repo HEAD via per-file SHA-256 comparison. Fail-soft WARN by default (exit 0); `--strict` flips to exit 1 for CI use; `--json` emits structured output for programmatic consumers. No-ops cleanly when `~/.claude/` is absent (typical CI). Detective-only — does not emit triage items (a future iterate will wire SessionStart hook integration). **Iterate 2026-05-30 (compliance-audit-on-stop) — superseded 2026-08-09 (P2.59, branch-feedback authority):** `audit_compliance_on_stop.py` used to run the full audit and call `audit_detector.mirror_findings_to_triage` directly every Stop, gated by a full-coverage safety check. It no longer does — the Stop hook now only resolves the active worktree, runs full A-I detection (plus the advisory group P), and prints local failures; it never calls the mirror or touches this file. `audit_compliance_lifecycle.py` is the sole writer now, and only after a delivered merge (A-D/F-I, E `not_applicable`) or a verified release (full A-I). **Iterate-2026-07-14 (`sweep-drift-dismiss-loss`) — NEW WRITER:** the D2 outbox sweep (`setup_iterate_worktree.py` step 5 → `shared/scripts/lib/sweep_drift.py`) now WRITES this file in the MAIN tree. Any append that lands here uncommitted (a producer bypassing `should_route_to_outbox`) reaches no branch and no origin; the sweep ADOPTS such append-only drift into the gitignored outbox and restores the tracked log to HEAD, so it ships in the iterate PR. **The restore does not let git overwrite the live file** (audit 2026-07-28 finding 23, fixed iterate-2026-08-06-triage-store-write-path): `lib.sweep_drift_restore` `os.replace`s it aside into a gitignored `.shipwright/triage.jsonl.salvage-<pid>-<n>` sibling first, then runs `git checkout -- `; a well-formed append that landed in the residual window is adopted into the outbox rather than destroyed, and anything it cannot classify as an append-only suffix is left in the salvage file and named in the sweep's reason. A failed rename ABORTS the restore (the drift stays buffered) rather than falling back to the overwrite it exists to prevent. Guarded: it plans before it mutates (a blocked sweep leaves both files untouched) and REFUSES to touch anything it does not understand — `main_tracked_diverged` (not an append-only prefix of HEAD), `main_tracked_index_diverged` (staged delta), `main_tracked_unparseable`, `main_tracked_glued_line` (a producer event glued to other content on one line, distinct from genuine corruption — both name `triage_repair.py`), `main_tracked_changed_during_adopt` — each surfacing as `sweep-outbox skipped: <reason>`. Why it exists: such drift made a `status` for it look like an ORPHAN, and the #303 quarantine then DELETED the operator's dismiss while reporting success, so the item resurrected on the board forever (shipwright-webui, 2026-07-14). **Iterate-2026-07-27 (`f0-race-triage`) — NEW PRODUCER:** `shared/scripts/tools/suite_race_triage.py::emit_race_followups`, invoked by the F0 suite runner's CLI path. Emits one `source="f0-suite"`, `severity="high"`, `kind="bug"` item per test unit that was red while the units ran side by side and GREEN on its authoritative alone re-run (`dedupKey="f0-race:<unit-id>"`, `match_commit=False`, `window_seconds=None`, `suiteId=<unit-id>`; `launchPayload` carries `/shipwright-iterate --type bug` plus the actual re-run commands). It exists because that gate deliberately does NOT stop — the alone-run verdict is authoritative and stopping would false-block — so before this the observation lived only in a console warning and died with the session. **It has no auto-dismiss pass, deliberately:** unlike `test-evidence` (a layer's red/green is deterministic per run) a race is intermittent, so the common case is a clean parallel run, and auto-resolving would close the card one run later — recreating the disappearance it exists to prevent. Only an operator closes it; a dismissed card does not suppress a later re-observation. The card is composed by `suite_report.py` from an allowlist of scalars and never carries captured test output (this log is tracked → public). If an observed race cannot be recorded, the runner exits `3` rather than reporting a green gate. **Iterate-2026-07-27 (`test-phase-record-honesty`) — TWO NEW TEST-PHASE PRODUCERS.** `plugins/shipwright-test/scripts/lib/warning_followups.py::emit_warning_followups` (`source="test-warning"`) closes the gap that only the performance budget did not have: of the four non-blocking layers, browser tests / cross-page consistency / screen-vs-mockup fidelity left nothing behind once the session ended. It reads the finished `shipwright_test_results.json` at Step 5.0 and emits one item per failing spec file (`test-warning:e2e:{file}`), inconsistent category (`test-warning:consistency:{category}`), diverging screen (`test-warning:fidelity:{screen}`), and retry-pass (`test-warning:flaky:{file}::{title}`, severity `low` — still a pass, never blocking); a layer that reports a failure it cannot itemize gets one aggregate `test-warning:{layer}:layer` item that says so rather than claiming a match. `plugins/shipwright-test/scripts/lib/journey_coverage.py` (`source="journey-coverage"`) emits one item per planned user journey with no browser test, on BROWNFIELD projects only (`launchPayload` routes to `/shipwright-adopt`); greenfield gaps block the phase instead of becoming backlog. **Both use `match_commit=False` + `window_seconds=None`** — unlike the per-commit performance producer, a persistently broken suite is ONE issue until somebody fixes it, so commit matching would file a fresh item every commit. Failures declared in `shipwright_known_failures.json` are excluded by identity: they are reported as known-and-accepted, not filed as new work, and a skipped test is never counted as a failure. Both are best-effort — a failed append never changes an exit code, because a warning layer must not become blocking through its own bookkeeping. **Dismissal writer (not a producer):** `shared/scripts/tools/accepted_risks_converge.py` marks OPEN `source="security"` per-finding items dismissed with `statusBy="acceptedRiskConverger"` / `statusReason="acceptedRiskResolved"` when a `github-dismissal` register acceptance covers them — both tokens are registered in `triage_gc.MACHINE_DISMISSERS` / `MACHINE_REASONS` in the same diff, or the new reason escapes the dismissed-pile GC. It appends nothing, and deliberately never touches the repo-wide `gh-security:{owner}/{repo}` action-unit — dismissing an aggregate because one alert was accepted would silence every security finding in the repo. Operator-invoked only (`converge --apply`); no scheduled job holds this authority. **Iterate-2026-08-06 (`P2.43`) — NEW WRITER:** `shared/scripts/tools/ensure_current.py::_absorb_dirty_triage_log`, called immediately before F11's pre-merge integrate (see the F11 contract bullet above). A background producer refreshing this file for an iterate run's whole duration can leave it uncommitted at the exact moment the merge starts; this commits it (path-scoped, never `-A`) rather than letting `git merge` refuse outright. |
| `.shipwright/runtime/codex-activation/<session_id>.json` (**per-tree, GITIGNORED** — covered by the existing `/.shipwright/*` wildcard) | `codex_activation_mint.py` (`UserPromptSubmit` hook, R2/M3) — exclusive-create only, one write per session ever | `codex_pretooluse_gate.py` (`PreToolUse` hook) — exclusive-creates a sibling `.consumed` marker on the session's first eligible gated call, never overwrites the record itself. See "Codex Activation Protocol (R2/M3)" above for the full mint/consume/fail-open contract. |
| `.shipwright/triage.outbox.jsonl` (**per-tree, GITIGNORED** background-triage buffer — campaign `2026-06-08-triage-outbox-delivery`; covered by the canon `/.shipwright/*` whitelist wildcard, pinned explicit by the `/.shipwright/triage.outbox.jsonl` ignore line, NO `!`-re-include) | `shared/scripts/triage.py` (auto-creates header-less buffer on first idle-main append; outbox path SSoT `triage._outbox_path`) | **The same background producers that append to `.shipwright/triage.jsonl` route HERE instead whenever HEAD is on the default branch with an `origin` remote (idle main):** `audit_phase_quality_on_stop.py` (phase-quality Stop hook), `check_drift.py` (SessionStart drift), `import_github_findings.py` / `github_triage.import_findings` (SessionStart GitHub-findings importer — all `gh-*` action-units; iterate-2026-07-03-github-triage-outbox-routing), and direct `triage_add` on idle main. **P2.59 (2026-08-09):** `audit_compliance_lifecycle.py --scope merge` and `--scope release` also route here — both target the main tree's backlog (`resolve_main_repo_root`), which stays checked out on the default branch through delivery and release tagging alike, so the same idle-main `should_route_to_outbox` rule as every other producer applies to both. The operator-invoked `shared/scripts/tools/check_required_checks.py` (required-check drift — see "Merge gates in this repo's own CI") also routes here unconditionally (`to_outbox=True`): it needs admin-scoped `gh` auth, so it is run by hand from whatever tree the operator is in, and a `source="required-checks"` item that landed in the tracked log on idle main would strand as main-tree drift. (`plugin_sync_reminder_on_stop.py` no longer appends a triage item at all — iterate-2026-06-13-triage-not-current-work — so it routes nothing here.) Idle main therefore accrues NO tracked-log drift. **The phase-invoked emitters `generate_security_report.py` / `performance_check.py` / `warning_followups.py` / `journey_coverage.py` / `artifact_sync.py` / `suite_race_triage.py` (security / perf / test-warning / journey-coverage / F1 / F0) do NOT route here** — they call `append_triage_item_idempotent(..., to_outbox=False)` and append to the tracked `triage.jsonl`. By design: each fires during an active `/shipwright-security`, `/shipwright-test`, or iterate-finalize phase (F0 and F1 run inside the iterate worktree), so their appends ship in that phase's PR branch rather than as idle-main drift; any stray main-resident append is folded by `reconcile_main_triage` before fast-forward. **Swept into the iterate PR branch** by `setup_iterate_worktree.py` (D2 → `shared/scripts/lib/sweep_outbox.sweep_outbox_to_branch`, whole-section triage lock, commit on `iterate/<slug>`), then **GC'd** once the line is origin-delivered (matched by CANONICAL FORM, with raw text for any line that has none — an id-only match for appends was audit finding 14, since it dropped a refreshed record while only the old version was in origin; the sole exception is a line `churn_merge.dedup_triage_lines` already superseded, which can never reach a branch at all). **Union-read** for immediacy: `triage.read_all_items` resolves tracked ∪ outbox so consumers see background findings before the sweep. `triage_gc` and `_reconcile_triage` operate on the tracked log ONLY. |

---

## Between-Phase Actions

Executed by the orchestrator between each skill invocation (orchestrate SKILL.md):

1. **Phase Validation & Completion** — `update-step --status complete` triggers `phase_validators.py`. If ASK issues found, asks user before proceeding.
2. **Record Phase Event** — `record_event.py --type phase_completed --phase {phase}` appends to `shipwright_events.jsonl`.
3. **Upstream Success Check** — Reads `shipwright_run_config.json`, verifies previous phase is in the `phase_tasks[]`-derived completed set. Prevents cascading failures.
4. **Incremental Compliance Update** — `update_compliance.py --phase {phase}` (non-blocking subprocess, errors swallowed).
5. **Dashboard Update** — `update_build_dashboard.py --phase {phase}` refreshes `.shipwright/agent_docs/build_dashboard.md`.
6. **Tool Counter Reset** — `reset_tool_counter.py` prevents stale counts from triggering false context pressure.
7. **Context Pressure Check** — `estimate_context_pressure.py --threshold 120`. If `recommend_checkpoint` is true, generates handoff and stops.

### Split-Loop (Build Phase)

After build completes for a split:
- `update_step()` calls `get_build_progress()`
- If `all_done == false`: resets `plan` and `build`'s `phase_tasks[]` entries back to `awaiting_launch`
- Records `split_completed` event via `record_event.py --type split_completed --split {name}`
- Test/changelog/deploy only run after `all_done == true` (compliance
  docs are updated as a side effect after every completed phase)

---

## Event Emission Points

The unified event log (`shipwright_events.jsonl`) is written to by these components:

| Emitter | Event Type | When | Detail |
|---------|-----------|------|--------|
| WebUI / Iterate SKILL.md | `task_created` | User creates task or iterate starts | description, intent?, priority? |
| Project SKILL.md (Step 8) | `phase_completed` (phase=project) | Scaffolding + specs validated | Split count via `--detail` |
| Design review-loop.md (finalize) | `phase_completed` (phase=design) | Design finalized | Screen/flow count via `--detail` |
| Plan SKILL.md (Step 9) | `phase_completed` (phase=plan) | Sections validated | Section count via `--detail` |
| Orchestrator (between phases) | `phase_started` | Phase begins | `splitId` (top-level) per split |
| Orchestrator (between phases) | `phase_completed` | Phase validated + complete | `splitId` (top-level); **deduplicated by record_event.py on `(phase, splitId)`, scoped to the writing session** (`SHIPWRIGHT_SESSION_ID`) since iterate-2026-09-16-codex-light-phase-dedup-session — a multi-split phase records one end per split; the per-phase span derives as min(`phase_started`)..max(`phase_completed`). Single-split phases carry `splitId=null` and dedup by phase alone, as before. A genuinely later completion of the SAME `(phase, splitId)` under a DIFFERENT session id (e.g. a second real run of an already-completed phase) now appends its own event instead of being silently swallowed, as long as the WRITER carries a session id — a matching prior event's own session, if any, is compared exactly; a matching prior event with NO session of its own (a legacy pre-session-stamping event, `convert_configs_to_events.py`'s migration output, or a write from an environment where `SHIPWRIGHT_SESSION_ID` was unset or lost) does not block a session-carrying writer either, since it can't be proven to be the same completion — one such event would otherwise permanently re-arm the swallowing bug for that pair. A writer with NO session id (e.g. `SHIPWRIGHT_SESSION_ID` unset, as on CI) keeps the exact historical, session-blind dedup — any matching prior event blocks it, regardless of that event's own session. A same-session resume still dedups exactly as before. (iterate-2026-07-11-phase-completed-per-split; iterate-2026-09-16-codex-light-phase-dedup-session) |
| Orchestrator (`single-session-apply`) | `phase_failed` | The applied phase task ends `failed` (strict-stop) | `splitId` (top-level); `detail` JSON with `phaseTaskId`, `splitId`, `runId` |
| Orchestrator (`recover-phase-task` / `single-session-recover --force-status skipped`) | `phase_skipped` | An operator forces a phase to `skipped` (needs `--reason`) | `splitId` (top-level); `detail` JSON with `phaseTaskId`, `splitId`, `runId`, `reason` (the stored `skipReason`), `recoveredFrom`; not deduplicated |
| Orchestrator (split loop) | `split_completed` | All sections of a split done | — |
| Build SKILL.md (Step 10) | `work_completed` (source=build) | Section committed | — |
| Iterate SKILL.md (F3.5) | `work_completed` (source=iterate) | Iterate change committed | — |
| Test SKILL.md (Step 5) | `test_run` | Full test suite executed | unit/e2e/smoke layer counts |
| Deploy SKILL.md (Step 5) | `phase_completed` (phase=deploy) | Deploy smoke test passed | Deploy URL via `--detail` |
| Changelog SKILL.md (Step 7) | `phase_completed` (phase=changelog) | PR created or tag pushed | Version + PR URL via `--detail` |
| Compliance `_grade_snapshot.py` | `grade_snapshot` | A Control-Grade dashboard regen that MOVES the grade (M-Pre-3) | `grade` + `score`, plus the tree attribution below (incl. `dirty`, captured before any producer in the run wrote — at `update_compliance` entry, or earlier still at `finalize_iterate` entry, whichever came first). One per regen **that changes the grade** — see the dedup note below |

All events share common fields: `v` (schema version), `id` (UUID-based), `ts` (ISO timestamp), `type`, and optional `session`.

**`grade_snapshot` dedup — a snapshot records a change, not a heartbeat (iterate-2026-08-01-grade-snapshot-dedup).**

The emitter originally appended one snapshot per regen unconditionally, on the documented premise that "a regen is an explicit act (a run finished)", leaving dedup to the WebUI sparkline. Measurement falsified the premise: 234 of 695 events in this repo's log were grade snapshots (34%), and 2026-07-27 alone produced 47 identical `('F', 49.0)` records from 20 different sessions. A regen fires in every worktree, in every session, whether or not anything moved.

A regen now appends only when the grade or score differs from **the most recent snapshot of the same `lineage` class** (`main` / `branch`) — a per-class reverse scan, not the absolute last snapshot, because an alternating `main`/`branch` sequence would otherwise dedup nothing. The scan compares the effective history after `event_amended` overlays, so a corrected predecessor cannot hide a real transition; malformed amendments and unrecoverable JSONL fragments fail open and append. Sameness of tree must be *established*: a `lineage` outside `{main, branch}` (absent on every pre-attribution record, or `"unknown"` when resolution degraded) is non-comparable, so such records always append rather than being treated as one pseudo-tree. The comparison never raises — it runs while holding the append lock over durable, union-merged, amendable data, and a raise there would reach `update_compliance`'s best-effort wrapper and *lose* the snapshot, which is worse than the duplicate it removes.

Dedup is **opt-in** (`append_event_idempotent(..., deduplicate_grade_snapshot=True)`), and only the compliance emitter opts in. The manual/replay `record_event.py --type grade_snapshot` route keeps its unconditional append: the falsified premise is false for an automatic regen and *true* for a hand-run replay.

Two limits, stated rather than implied. `resolve_events_path` is a literal per-tree join, so the lock covers one checkout — a **stale** worktree (whose log predates a snapshot merged elsewhere) or a concurrent one can still append a value already recorded, and union merge keeps both; removing that would need one authoritative log and a shared lock. And the historical lines are **not** compacted: "never destroy an appended line" (`compliance_input_state.py`) outranks a tidier chart.

**`grade_snapshot` attribution — which tree was measured (iterate-2026-07-28-grade-snapshot-lineage).**
A Control Grade is a property of a **tree state**, not of the repository in the abstract. The regen that emits a snapshot runs inside an iterate worktree, on `iterate/<slug>`, *before* its own F6 commit; the event is then committed into the PR and union-merges onto `main` alongside every other branch's snapshots. Without attribution one file holds many subjects, and a consumer ordering them by `ts` plots a mixture as if it were one project's trend (observed on `main`: `A 92.5 → F 49.0 → A 91.5 → B 87.4 → C 79.9` inside five days). Every snapshot therefore carries:

| Field | Meaning |
|---|---|
| `lineage` | `"main"` — the checked-out branch **is** the default branch (or, for a *detached* HEAD only, HEAD is an ancestor of it). `"branch"` — any named non-default branch, **regardless of ancestry**. `"unknown"` — the producer ran and could not tell (no git, not a repo, no commits, no resolvable default branch, or a detached HEAD whose ancestry is unobtainable). |
| `branch` | Short branch name; **absent** when HEAD is detached, unresolvable, longer than 255 chars, or carrying control characters. |
| `base` | Merge-base of HEAD with the default branch. Lowercase hex, **7–64 chars** (not fixed at 40: a SHA-256 repository must keep its attribution, so do not validate for SHA-1 width). **Absent** when unobtainable (shallow clone, unrelated histories). Read rule 3 before using it. |
| `dirty` | Boolean. Whether the tree held **uncommitted tracked changes when the producer that measured it started, before it wrote anything**. Not "when the run began": an iterate is clean at run start and legitimately holds uncommitted source by the time it finalizes, and `dirty` describes the latter. `false` = tracked content did not deviate from the checked-out commit; it does **not** say that `base` is that commit on branch lineage. `true` = tracked content differed from the checked-out commit — the normal, correct value for an iterate's own pre-F6 regen. **Absent** = the event predates the field (everything before `iterate-2026-08-01-grade-snapshot-dirty-capture`) *or* git could not answer; both mean "do not conclude anything". Read rule 5. |

Six rules a consumer must honour:

1. **Absent `lineage` ≠ `lineage: "unknown"`.** *Absent* means the event predates attribution (the ~185 snapshots emitted before it existed); treat it as unknown provenance and exclude it from any lineage-filtered series. An explicit `"unknown"` means the producer tried and failed — a degrading producer stays visible instead of looking like an old event. Legacy events are **not** backfilled: the emitter cannot know retroactively which tree measured what, and a guess wearing a data field's clothes is worse than a gap.
2. **`base` is a common ancestor *reachable from* the default branch — nothing stronger.** It is not promised to sit on the default branch's **first-parent** chain (merge commits and criss-cross history break that). Use general ancestry / topological position, never a first-parent index.
3. **A `lineage: "branch"` snapshot is NOT a point on the default branch's trend — do not plot it there.** It measures `base` *plus an unmerged change set*, so placing it at `base`'s coordinate asserts that its grade describes `base`, which is false; and N concurrent iterates branched from one tip all carry the **same** `base`, so "keep the latest per base" silently discards the rest. Branch snapshots answer a different question — *did this branch move the grade relative to what it forked from* — which is a per-branch delta (`base` vs. this measurement), not a timeline point. Only `lineage: "main"` snapshots belong on the trend.
   **Absence of a branch snapshot is now meaningful, and does not mean "not measured" (iterate-2026-08-01-grade-snapshot-dedup).** The dedup key is the `lineage` *class*, so a branch's snapshot is suppressed when its value equals the most recent **branch-class** measurement already in that tree's log — which may have come from an unrelated branch. Read an absent branch snapshot as *"this tree measured the same grade as the last branch-class measurement it could see"*, not as *"no regen ran"*. The audit question "did a regen run for branch X" is answered by that run's `work_completed` event, never by the presence of a grade snapshot. A consumer that counts branch snapshots to count runs will undercount, and should count `work_completed` instead.
4. **The dedup compares in APPEND order; you must plot in `base` order — they can disagree.** The producer suppresses a snapshot whose value matches the most recent same-class snapshot *in the file*, which is not necessarily the one with the newest `base`. A detached-HEAD regen on an older commit still resolves `lineage: "main"` (`tree_lineage` returns `base = merge-base(HEAD, default) = HEAD` there), so a historical measurement can be appended after a newer one; a later regen at the tip is then compared against that historical tail and may be suppressed even though nothing at the tip's own coordinate was recorded. Consequence for a trend consumer: **an absent point is not a gap in measurement**, and the newest `base` may legitimately have no snapshot of its own — carry the last recorded value forward rather than rendering a hole. Reachable only through manual/backfill regens on detached checkouts, not the automatic pipeline (which is monotone in `base`), but the trend is precisely the series this matters for (iterate-2026-08-01-grade-snapshot-dedup).
5. **Do not order the trend by `ts`.** `ts` is when the measurement was *taken*. For a `"main"` snapshot on a detached checkout of an older commit, `ts` is now while the subject is historical; `base` places it correctly.
6. **`dirty` qualifies the working tree against HEAD, not against `base`.** `grade`/`score` are computed from the **working tree**; `lineage`/`base` can only be derived from **committed** state. `dirty: false` says there were no tracked deviations from the checked-out commit at capture time. Only where `base == HEAD` — for example, HEAD is an ancestor of the default ref — does that also let `base` describe the tracked graded content. For `lineage: "branch"`, `base` is the merge-base and may predate committed branch changes even when `dirty` is false; rule 3 still applies. `dirty: true` says the working tree differed from HEAD, so treat `base` only as the nearby common-ancestor coordinate. **Absent `dirty` is not `false`**; it carries no assurance at all. Untracked files are outside this field by definition.

   **How it is obtained, and why it could not be measured.** The value is **captured at the producer's entry, before it writes anything**, and passed through (`shared/scripts/source_state_capture.py`). Measuring it when the snapshot is emitted is the implementation that was built and **withdrawn before shipping**: every automatic producer writes *tracked* files first — `update_compliance` rewrites six documents, and `finalize_iterate` appends `work_completed` to the tracked event log just before calling it — so the flag read `true` on pristine trees (evidenced on four producers; reproduced with zero uncommitted source) and would have marked every main-lineage point provisional. An exclusion list was rejected too: hanging it off `DERIVED_SNAPSHOTS` is structurally wrong, since that register deliberately keeps the event log and `triage.jsonl` *out* and the two answer different questions. The distinction that fixes it: **a producer's own writes are the output of the measurement, not its input.**

   `capture_dirty` is first-call-wins and bound to a run id **and a tree**, with a readable current-capture mirror in `SHIPWRIGHT_SOURCE_DIRTY` / `SHIPWRIGHT_SOURCE_DIRTY_RUN` / `SHIPWRIGHT_SOURCE_DIRTY_ROOT` and a hashed per-run/per-tree environment slot that preserves earlier roots when one process serves several. Subprocesses inherit both, so `update_compliance` (spawned by `finalize_iterate` with `--run-id`) reads the parent's pre-write answer rather than measuring a tree the parent has since dirtied. An explicit `--run-id` beats the ambient `SHIPWRIGHT_RUN_ID`. **A producer that writes tracked files before spawning the regen owes a `capture_dirty` call at its own entry** — without one, its snapshot reverts to the withdrawn behaviour. Wired today: `finalize_iterate`, `resolve_churn_conflicts.regenerate_tracked_snapshots`, and `update_compliance` itself.

   **Two limits worth knowing before you compare snapshots.** (a) *How far back the value reaches is not recorded.* It describes the tree when the **earliest** capturer in that process tree started — `finalize_iterate` Step 0, `regenerate_tracked_snapshots` entry, or `update_compliance` entry — and the event does not say which, so two snapshots' `dirty` values are not strictly comparable instants. A `converge()` refresh runs several regens off one pass-1 capture, all stamped with it. (b) *It counts any tracked modification, not only source* — a derived artifact written by a **sibling** process counts, which is the known residual `trg-709828ad`: in a pipeline run the phase's own `record_event.py` is a sibling of the later regen, not an ancestor, so its single tracked append can still read as tree dirt. Both limits bias toward `true`, the conservative direction.

`lineage`/`branch`/`base` are **derived** from the tree on disk, and no route can assert them: neither producer takes them as input, and `record_event.py --type event_amended --fields` refuses all four attribution keys (that generic mutator was the door the first producer audit missed — `apply_amendments` overlays fields with a blind merge, so without the refusal an amendment could overlay `lineage`).

**`dirty` is weaker, and the difference matters.** It is the one attribution field a *producer* supplies rather than the shape module resolving it, and that is forced — it is the only one whose honest value cannot be observed at emit time. Closing the amendment door does **not** make it unassertable: exporting `SHIPWRIGHT_SOURCE_DIRTY=0` with a matching `SHIPWRIGHT_SOURCE_DIRTY_RUN` (and `SHIPWRIGHT_SOURCE_DIRTY_ROOT`) stamps `dirty: false` onto the durable log from a filthy tree in one command, with no amendment involved. So `dirty` carries the same "not tamper-evidence" caveat as `grade`/`score` themselves: it is protected against *accidental* laundering by a later mutator, not against a caller who sets out to assert it. Treat it as a producer's honest report, not a proof. Two honest limits: this is not tamper-evidence — arbitrary Python may call `apply_grade_snapshot` and `append_event` with different roots — and **the *measurement* is still caller-supplied**: `--grade`/`--score` are free-text, so a hand-run `record_event.py` on the default branch mints a correctly-attributed point around a grade nobody computed. Resolution is best-effort and never fails a compliance regen: shape + attribution live in the shared SSOT `shared/scripts/grade_snapshot_shape.py` (with `shared/scripts/tree_lineage.py` doing the git work), used by both the compliance emitter and `record_event.py --type grade_snapshot`.

> **Where `main`-lineage snapshots come from.** Every `PHASE_REPORTS` entry in `update_compliance.py` includes `dashboard`, and that branch emits — so **any** compliance regen can produce a snapshot, not only an iterate's (subject to the dedup above: a regen that does not move the grade produces none). In a `/shipwright-run` or adopted project the orchestrator regenerates after each completed phase **on the default branch**, so `lineage: "main"` is the normal case there. In *this* monorepo it is not: every regen happens inside an iterate worktree, and a main-tree append is never committed, so `main`-lineage snapshots are rare-to-absent on `main`. Do not read either situation as universal — filter on the field, do not assume its distribution.

**Where the log is written (per-tree, PR-committed — iterate-2026-05-29-events-jsonl-worktree-commit).**
`shipwright_events.jsonl` is a per-tree, version-controlled artifact. `lib/events_log.py::resolve_events_path` (and the parity-pinned compliance copy `collectors/change_history.py::_resolve_events_path`) return `project_root / shipwright_events.jsonl` **literally** — no `git --git-common-dir` redirect. Under a `/shipwright-iterate` worktree run the event is therefore written to the **worktree's own** copy, and **F6 stages it** so it ships in the iterate PR and merges to `main` (the main tree is never written; AC2). The F11 verifier `check_events_has_commit` fails closed if a *tracked* log's `work_completed` event is not in the commit (AC4). `resolve_main_repo_root` (git-common-dir) no longer locates the event log; as of `iterate-2026-06-12-repo-root-resolver-relocate` its implementation lives in its thematic home `lib/repo_root.py` (beside `main_repo_root_or`) and `lib/events_log.py` re-exports it via a lazy back-compat shim. It serves the decision-drop resolvers (`write_decision_drop.py`, `aggregate_decisions.py` — gitignored staging that `/shipwright-changelog` consumes on `main`), the F11 verifier, the plugin-sync Stop hook, and the compliance Group-F detective. The legacy out-of-band F7 (`record_event.py`) + F7b seal (`commit_event_followup.py`) still target the main tree and are used only for replay / non-worktree phases.

*Operational notes for the per-tree model:* (1) Because the log is an append-only file committed per-branch, two concurrent iterate PRs can conflict at EOF on `shipwright_events.jsonl`; resolve the conflict like any other (keep both event lines). The event readers are corrupt-line-tolerant, so a mishandled merge drops events rather than crashing parsers — recover/validate with `uv run shared/scripts/tools/validate_event_log.py --project-root .`. (2) An **abandoned** iterate's events live only in its (discarded) worktree and never reach `main` — acceptable because `work_completed` denotes completed work.

---

## Architecture Impact Tracking

When writing decision log entries, the `--architecture-impact` flag on `write_decision_log.py` automatically appends update notes:

| Impact Type | Target File | Section Added |
|-------------|-------------|---------------|
| `component` | `.shipwright/agent_docs/architecture.md` | `## Architecture Updates` |
| `data-flow` | `.shipwright/agent_docs/architecture.md` | `## Architecture Updates` |
| `convention` | `.shipwright/agent_docs/conventions.md` | `## Convention Updates` |
| `none` | — | No update |

Routing is the single SSoT `lib.architecture_doc.IMPACT_TARGETS`, consumed by the
producers (`write_decision_log.py`, the release fallback), the iterate skill (`references/F2.md`), AND
the verifier — the F11 gate `check_architecture_documented` + the compliance
Group-F **F5** detective check each arch-impact drop's `run_id` against the doc
its impact routes to (so a `convention` run_id is verified in
`conventions.md ## Convention Updates`, not architecture.md). A transitional
fallback still accepts a `convention` run_id in `## Architecture Updates` for the
pre-routing-fix backlog (iterate-2026-06-12-agent-doc-entry-rules).

The F11 gate scopes to the iterate's own `run_id` (`records_for_run`); the two
*whole-set* checkers — the Group-F **F5** detective and
`shared/tests/test_architecture_md_reflects_arch_impact.py` — instead scope to
drops **owned by this tree's lineage**, i.e. whose `run_id` appears in this
tree's committed `shipwright_events.jsonl` (`events_log.finalized_run_ids`, a new
read for F5). Since iterate-2026-08-08-track-decision-drops tracked the
directory, each worktree has its own decision-drops (no more shared-disk
cross-contamination between sibling worktrees), but a campaign's sub-iterates
share ONE worktree and branch-hop inside it, so a prior sub-iterate's
uncommitted drop can still be sitting on disk when a later branch is checked
out — scoping stops that leftover drop from false-flagging drift on a branch
whose own target-doc entry never named it. Fail-open when no event log
exists, so a clean CI checkout (drops dir absent anyway) keeps whole-set
behavior (iterate-2026-06-12-arch-drift-test-scope).

Format: `- **<run_id|ADR-NNN>** (YYYY-MM-DD): <Impact> — <sentence>. → decision_log (Run-ID/ADR)`
— a one-line "what + pointer", written as a doc-inbox note. An iterate note is anchored by the
iterate's **run_id** (the F2 form); `ADR-NNN` is the anchor only for the direct
build/plan/… `write_decision_log.py` path. These docs are always-loaded Layer-1
context, so a new note is capped at 600 chars, by `write_doc_bullet.py` when it is written and
by the F11 verifier `check_agent_doc_budget` for a note written any other way (mirrors the
`decision_log.md` per-field budget); the detail lives in the ADR /
`.shipwright/planning/adr/` spec folder, not the note.

**Bullet SHAPE is gated too (iterate-2026-07-17-arch-doc-refresh-harden).** The
release aggregator (`aggregate_decisions.py`) used to blind-append a *second*
`ADR-NNN` bullet for a change whose F2 run_id bullet already existed, so the same
change appeared twice (run_id + ADR-NNN), which a human then compacted by hand. It
now writes no document at all: when the run has no note yet, it leaves one in the doc
inbox (`architecture_doc.run_id_documented_for_impact` counts waiting and routed notes), and so does
the direct `write_decision_log.py` path. The forward-only F11 verifier
`check_agent_doc_shape` (via `tools/check_agent_doc_shape.py::find_violations`,
SSoT `lib/agent_doc_shape.py`) enforces that every NEW waiting architecture / convention note is
`- **<run_id|ADR-NNN>** (date): <Impact> — <sentence>. → <pointer>`. Since agent-docs B1 it also
refuses any dated bullet ADDED to `## Architecture Updates`, `## Convention Updates` or `## Learnings`
of the document itself (vs the merge-base; the full-corpus mode from 2026-12-14): those lists are
closed. Since agent-docs B4 neither check judges what those lists already hold: a project that still has
them is never failed for an old entry, and nothing in the lists is removed or rewritten. Both read the
waiting notes and, for the closed lists, only the dated lines a change adds; an undated line added by hand
is not judged. This repository removed its own lists;
`shared/tests/test_agent_docs_this_repo.py` keeps them away.

**CLAUDE.md is budget-gated too (iterate-2026-07-10-claude-md-invariant-index).**
CLAUDE.md is the most-loaded context file of all, but it has no stable entry
grammar to parse, so the F11 verifier `check_agent_doc_budget` (via
`tools/check_agent_doc_budget.py::find_violations`, SSoT
`lib/agent_doc_budget.py`) enforces a **net-growth cap** instead: an iterate
that grows CLAUDE.md by more than `CLAUDE_MD_MAX_NEW_LINES` (30) lines vs the
git base fails the gate. Forward-only and accretion-scoped — checked only when
CLAUDE.md exists both at base and in the worktree (creation/deletion never
blocks); legacy bloat never blocks an iterate that doesn't touch it. Deliberate
exception: `SHIPWRIGHT_CLAUDE_MD_GROWTH_OK=1` skips only the growth rule and is
surfaced as a note on the check's SUCCESS message. Both CLAUDE.md producers
(`shared/templates/claude-md-template.md` greenfield,
`claude_md_renderer.py` brownfield) carry the matching writing rule: one line
per invariant + ADR pointer; rationale lives in the ADR.

### Reflection Protocol

In addition to ADR-driven architecture impact, the **reflection protocol** (`references/reflection.md` in each plugin) writes doc-inbox notes at the end of build (Step 10a), test, deploy, and iterate (F3a) phases. Two mechanisms:

| Learning Type | Mechanism | Target |
|---------------|-----------|--------|
| Decisions (pattern chosen, convention corrected) | `write_decision_log.py --architecture-impact convention` (iterate: decision drop + F2 note) | doc inbox, `conventions` note (with ADR ref) |
| Observations (gotchas, framework quirks) | `write_doc_bullet.py --target learnings` | doc inbox, `learnings` note (no ADR) |
| Cross-project insights | Claude Code Memory (main conversation only) | `.claude/` memory system |

---

## GitHub Repo Hygiene

During `/shipwright-project` Step 7 (Scaffolding), if the project has a GitHub remote:

| Setting | Value | Why |
|---------|-------|-----|
| `delete_branch_on_merge` | `true` | Prevents stale feature branches after PR merges (CLI or UI) |

This complements `gh pr merge --merge --delete-branch` in `/shipwright-changelog` Step 7, which only fires on CLI merges.

---

## Merge gates in this repo's own CI

`ci.yml`'s `Python (lint + test)` job is a Required Check, so every step in it
blocks the merge.

**Job topology (iterate-2026-11-29-ci-parallel-groups, before that
iterate-2026-11-06-ci-parallel-jobs).** Every test runs in a matrix job, `test-groups`
(`Test group (<group>[ K-of-N])`), whose legs start together right after `test-plan`
(`Plan test groups`) prints the matrix. Each leg stays internally serial (no xdist, one pytest
root per process) and hands its `.ci-junit/` and `.cov-data/` to `python-checks` as the
artifact `ci-tests-<group>-<shard>` (both dirs are hidden, hence `include-hidden-files`).
`Tests (shared)` and `Tests (plugins + integration + replay)` (job ids `tests-shared` /
`tests-main`) keep their old names as fail-closed aggregators over the plan and the matrix;
they run no test. None of these is a Required Check (all are declared in
`required_checks_advisory`). `python-checks` holds no tests on purpose: a job with
`needs` starts only after they finish, so a test left in it would run after the parallel
legs instead of beside them. It lints, collects and gates, `needs: [test-plan, test-groups]`
and runs **`if: always()`**: a job whose `needs` failed is *skipped*,
and GitHub counts a skipped required check as passing, so the step
`Test jobs finished green (fail-closed on needs)` turns every `needs` result other than
`success` (failure, cancelled, skipped) into a failure. `always()` rather than
`!cancelled()` is deliberate: a manually cancelled or superseded run still ends with a red
`Python (lint + test)` instead of a skipped one, at the price of a short red gather job on
runs nobody will read. Besides lint, it runs ten guards — seven
tabulated here in full (five of those seven mirrored locally, the other two not),
plus three more (also deliberately unmirrored) described just below the table:

| Step | Script | What it proves |
|---|---|---|
| `Run CI-gate guard` | `shared/scripts/tools/check_ci_gate_coverage.py` | no test dir is unreferenced by CI, no quality gate has gone loose (`\|\| true` / `continue-on-error`) outside the documented `LOOSE_GATE_ALLOWLIST`, and `security.yml`'s critical gate still fails closed |
| `Contract surface (gate)` | `scripts/verify_contract_surface.py` | the bytes `grade.py --format json` and `analyze_codebase.py` actually emit still match the cross-repo contract this repo publishes |
| `Sweep delivery surface (gate)` | `scripts/verify_sweep_delivery_surface.py` | an operator's triage dismiss survives the outbox sweep to origin instead of being quarantined away |
| `Converted-skill prompt mechanics (gate)` | `shared/scripts/tools/check_prompt_mechanics.py` | a skill registered in `shared/config/converted_skills.json` has not taken mechanics back into its `SKILL.md`: no chained or multi-command fenced shell block (beyond the registry's capped `escapes`) and no shell command the registry does not list (second-pass C5) |
| `Conventional commit line on main (gate)` | `scripts/commit_checks.py landed` | the one line the squash merge puts on `main` (repository setting `COMMIT_OR_PR_TITLE`) is a Conventional Commit: the PR title when the PR has more than one commit (merge commits counted), else that commit's first line. Title, author and number come from the event payload as env values, no API read. `Revert "`, `Release vX.Y.Z` and `dependabot[bot]` pass; `fixup!`/`squash!`/`amend!` and merge subjects do not. Repair: `gh pr edit <n> --title`, then close and reopen (a re-run replays the old payload); for a one-commit PR set the title and push a second commit. Locally the title is read with `gh pr view`; with no open PR or no `gh` the title is not checked and the gate passes with a note. A title edited after the run is not re-checked |
| `Coverage data set (gate)` | `shared/scripts/tools/check_ci_coverage_data_set.py` | every `.cov-data/.coverage.*` file the matrix legs produce (one per root, `.shard-K-of-N` per shard of a sharded root; a plugin without `scripts/` is not measured) arrived in the gather job, derived from the same `suite.ci_groups` map the matrix runs from, and every plugin label still resolves onto its plugin's `scripts/` in `combine_coverage` — without this step a lost file would leave that root's changed lines unmeasured while `Diff coverage (gate)` is skipped or passes |
| `Verify test-root JUnit coverage (gate)` | `shared/scripts/tools/ci_junit_plan.py verify` | every one of the 18 test roots the earlier `Plan test-root JUnit outputs` step discovered actually produced its planned `--junit-xml` — a silently-dropped root would otherwise read as false structural drift (or a masked platform-selection difference) in the manifest-drift step that follows it |

The first five are mirrored locally by `scripts/verify_local.py`, so a push
does not have to learn about them from a red CI run:

```bash
uv run scripts/verify_local.py     # runs the five above, before you push
```

It drives each gate as a **subprocess**, with the command `ci.yml` uses verbatim
— never by importing the checker. `check_ci_gate_coverage.py` mutates `sys.path`
and does an eager `from lib.ci_gate_allowlist import …` at module scope, so
importing it would bind `lib` for the whole interpreter and resolve differently
under the plugin-vs-shared root split (ADR-045): green locally, red in CI. A
lazy import only defers *which* `lib` binds; it does not make it safe.

Five of `ci.yml`'s ten guards are deliberately **not** mirrored, each recorded
with its reason in `CI_ONLY_GATES`: `Coverage data set (gate)` checks the artifacts
the parallel test jobs handed over, which only exist in CI, `Repair-PR safety (gate)` materialises its
checker from the PR's *base* revision precisely so a branch cannot vouch for
itself, `Diff coverage (gate)` belongs in the F0 suite runner that already
produces coverage (tracked as `trg-392dc923`), `Verify test-root JUnit
coverage (gate)` checks the files ci.yml's own `.ci-junit/plan.json` scheme
produced this run — there is no local equivalent of the layout to mirror,
only CI's own per-root file placement — and `Keystone AC gate (gate)` reads a
manifest an *earlier ci.yml step* regenerated from this run's own JUnit, so a
local invocation would grade the PR against execution claims nobody re-verified
(below).
`shared/tests/test_verify_local_ci_drift.py` pins both drift directions across
every workflow and job — a bespoke guard that lands in neither registry fails
there, and a local command that stops matching CI's fails per-gate.

**A fifth, deliberately non-blocking, step follows it: `Check traceability
manifest against a fresh regeneration`** (`shared/scripts/tools/
ci_manifest_drift_check.py`, SPEC D8's second half). It regenerates
`.shipwright/compliance/test-traceability.json` from this run's real, staged
JUnit reports and compares it against the committed one
(`compare_traceability_manifest.py`'s two-tier diff — structural fields gate,
execution-derived fields never do). Its own exit code is 0 (no drift) / 1
(structural drift) / 2 (a step itself failed — `git show`, staging, or
regeneration crashed); the ci.yml step only fails on exit 2, reporting exit 1
via `::warning::` instead. It is deliberately named without `(gate)` and
carries no `LOOSE_GATE_ALLOWLIST` entry: its `run:` body matches no
`GATE_COMMAND` and its name carries no `GATE_NAME_KEYWORD`, so
`check_ci_gate_coverage.py` does not classify it as a gate step at all — an
allowlist entry for it would itself fail `stale_allowlist_entries()`, since
the guard would find nothing loose to match it against. Advisory until proven
reliable over several consecutive green PRs.

**A sixth step closes the job — `Keystone AC gate (gate)`**
(`shared/scripts/tools/check_keystone_ac_gate.py`, campaign REQ3.04c P3.6). It
enforces one sentence: *a behaviour-changing PR must not merge without naming
its changed acceptance criteria and re-running the tests bound to them, green,
in this run.* It derives the changed ACs from `spec.md` itself — per-`[ACnn]`
digests via `lib.ac_identity.read_all`, diffed between the merge base and the
head commit — then requires **every** link bound to each changed AC to be
`status: enabled` and `executed: pass` in the manifest. That is a **∀, not the
∃** `_test_links_requirements._cov_status` applies, so one green sibling test
does not satisfy it. Exit `0` clean (advisory findings and report-only
`unbound` ACs included) / `1` a hard finding / `2` a genuine infrastructure
fault; a JSON verdict goes to stdout on every path.

Three properties are load-bearing and each is pinned by
`shared/tests/test_ci_yml_keystone_step_shape.py`. **Ordering:** it must follow
the regeneration step above, whose in-place rewrite of
`test-traceability.json` is what makes the execution claims this gate reads
non-forgeable — a hand-edited committed manifest is inert. **Trigger:**
`pull_request` only, because it is a merge condition and a push run has neither
a PR to block nor a base to diff. **Name:** ending in `(gate)` enrols it in
`check_ci_gate_coverage.GATE_NAME_KEYWORDS`, so a future `continue-on-error`
on it is caught as a loose gate. It adds **no** new Required Check — it sits
inside `python-checks`, which is already one.

It deliberately does **not** call `resolve_execution_evidence`. That resolver
answers "can I trust evidence I did not produce, for a commit that is not
mine?" — a post-merge question, and `ci_provenance._qualifying_runs` accepts
only `push` runs on the default branch, so on a `pull_request` event it would
resolve `unavailable` on 100 % of PRs and the gate would be permanently inert.
This gate asks the *other* question — "did test T run green in this run?" —
and reads the producer directly. The gate is therefore exactly as strong as
`ci.yml`, which is disclosed rather than hidden. Its reach is likewise narrow
and stated: it protects the ACs that are *bound*, prevents a bound AC from
being quietly unbound, and grows automatically as binding does.

**Two more steps close the job — P3.7's feeder checks, ASYMMETRIC BY
DESIGN (SPEC §8 E2).** Both read the same regenerated traceability manifest
the Keystone gate does, so both share its ordering requirement (after the
regeneration step). Their **trigger** is no longer identical, and that split
is itself deliberate: `Orphan AC binding` stays `pull_request`-only, same as
the Keystone gate, because it is a genuine merge condition — its base-vs-head
arm has no base to diff on a push. `AC coverage ratchet` is the one feeder
that needs no merge base at all (it only ever reads HEAD's own manifest +
baseline), so it ALSO runs on `push` to `main` (trg-e69bf1ba /
iterate-2026-09-11-ac-ratchet-push-observe) — see that step's own comment in
`ci.yml`, and the paragraph below, for exactly what this does and does not
close.

`AC coverage ratchet (gate)` (`shared/scripts/tools/check_ac_coverage_ratchet.py`)
answers *"AC without a test"* — **anti-ratcheted**, because a real legacy
backlog exists (259 of 268 minted ACs have no binding today, per the
Keystone gate's own §2.1 measurement). It compares the currently-unbound AC
population against `shipwright_ac_coverage_baseline.json` (regenerate via
`--write`) and blocks only on a NEW unbound AC outside that grandfathered
set — never on the existing backlog. **Before iterate-2026-09-11-ac-ratchet-
push-observe**, this comparison ran only inside the introducing PR, so a
same-PR `--write` that self-grandfathered a newly-unbound AC, or an AC that
regressed (bound, then unbound again) in a *later* PR against a baseline that
still listed it from the original snapshot, was invisible to any automated
route once merged — the same gap already disclosed in
`.shipwright/planning/iterate/2026-09-10-p3-7-feeder-checks.md` §7 and tracked
at `trg-91532c29`/`trg-e69bf1ba`.

**What the push trigger actually closes, precisely — three rounds of review
(two external, one internal doubt review) corrected an overclaim each
time.** Simply re-running the
identical `unbound - baselined` comparison against the identical committed
baseline on every push detects **nothing new** (openai, HIGH, round 1): by
the time a commit reaches `main`, the baseline already contains whatever a
same-PR `--write` put there, so `new_unbound` reads exactly as empty on push
as it did inside the introducing PR. The actual fix is a second, push-only
flag, `--check-baseline-growth --parent-sha <sha>`
(`shared/scripts/tools/verifiers/_ac_baseline_growth.py`): it diffs the
baseline **file's own committed bytes** against `--parent-sha` and blocks if
it grew. `ci.yml` passes the push event's own `before` SHA there — **not a
bare `HEAD~1`** (openai, HIGH, round 2): a push can carry more than one
commit (a non-squash merge, a rebase-merge, a direct multi-commit push — all
real paths a solo-maintainer `--admin` override can take), and if growth
happened in an earlier commit of that push while the pushed tip left the
baseline untouched, `HEAD~1` (the tip's own immediate parent) already
contains the grown entry and would silently miss it; `before` is main's tip
immediately before the WHOLE push landed, so it covers every commit the push
introduced regardless of count. `HEAD~1` is resolved only as a fallback for
local/manual invocation outside CI, where there is no push range to speak
of. A same-PR self-grandfathering `--write` is, by construction, a commit
that changes the baseline file's bytes somewhere within the pushed range, so
this surfaces that escape directly — the entry shows up as
`baseline_grew_since_parent` and reddens `main` the very next push. That
surfacing is detective, not durably preventive (Stage-3 doubt review,
medium): the push run is not a required PR check, and it self-clears on the
following push once the grown entry is already inside every later `before`,
with no persisted record if a maintainer misses that one red run. **What
it still does not close, disclosed rather than dropped:**
an AC already listed in the baseline that regresses (bound, then unbound
again) in a commit that never touches the baseline file changes none of its
bytes, so the growth diff cannot see it either — real closure needs a
periodic full `--write` refresh or a persisted resolution ledger with
cross-run memory, real design work named but not built in that same §7, and
not built here either. The job stays read-only throughout (`permissions:
contents: read`); nothing here writes the baseline back, it only reads two
commits' worth of it.

`Orphan AC binding (gate)` (`shared/scripts/tools/check_orphan_ac_binding.py`)
answers the opposite case — *"a test whose AC vanished"* — **hard from day
one, no baseline**: nothing has ever validated that a `@covers` tag's AC id
still exists, so there is no backlog to grandfather. It runs two arms: (1) a
current-state scan for a manifest binding recorded under an AC id the spec
no longer mints (catches outright deletion and id rotation directly); (2) a
base-vs-head comparison catching a binding dropped on an AC whose criterion
TEXT this PR never touched — detecting the "two-PR unbind sequence" (drop a
`@covers` tag's `/ACnn` suffix in one PR, edit the now-unbound criterion in
a later one) at its origin, the first PR, whenever the base manifest's own
record of the binding is trustworthy, not unconditionally, since arm 2's only
evidence is that stale-by-construction base artifact. Both arms are
documented in the script's own module docstring, including why arm 1 alone
does not close the two-PR sequence.

Neither feeder check is mirrored by `scripts/verify_local.py`, for the same
structural reason as the Keystone gate (`CI_ONLY_GATES` in that script). The
**AC coverage ratchet is mirrored by F0 instead**, after the suite
(`shared/scripts/tools/check_ac_ratchet_f0.py`, `iterate-2026-10-02-f0-ac-ratchet-mirror`):
the manifest is regenerated into a **scratch copy** of the working tree
(`.scratch/`) from the working tree's `@covers` tags, staged with F0's retained
JUnit so it has CI's shape, and the real `check_ac_coverage_ratchet.py` is
pointed at it. The committed manifest never vouches for itself and the
manifest/evidence are never written in the real tree. The
orphan-binding and keystone arms stay CI-only (they need a PR merge base), as
does `Repair-PR safety (gate)` (its checker comes from the base revision).

**A third step closes the job — advisory-only, never a hard gate.**
`Check-body suspects (advisory, non-blocking)`
(`shared/scripts/tools/check_test_body_suspects.py`) is the third, lower-priority
item P3.7's own sub-iterate spec named and explicitly deferred, delivered
bundled with P3.8 (provenance: `trg-33a474e2`, filed by P3.7's own runner and
amended by an operator to bundle in `trg-c2329759`, p3.8's own tracker card,
which was then dismissed into it — see the iterate design doc's Section 12
for the full provenance trail). Same class of check P3.6's own
design doc names in §7 and P3.8's own sub-iterate spec restates: "mechanics
raise a flag, a human decides." It flags an acceptance criterion whose own
text is UNCHANGED between base and head, that has a test bound to it whose
BODY was edited in this diff — a signal a human should judge (a refactor vs. a
quiet weakening), never a verdict this check renders itself. Reuses the same
base/head criterion-digest reader the Orphan AC binding gate's arm 2 already
built (`_ac_binding_regression.head_and_base_minted`), plus an AST walk to
locate and digest the bound test's own function source at each commit.

Deliberately not named `...(gate)` and carries no `check_ci_gate_coverage
.GATE_NAME_KEYWORDS` word other than what any prose step might incidentally
share — its own CLI returns exit `0` **unconditionally**: a clean run, an
advisory finding, and an infrastructure fault are all reported through the
JSON payload's `status` field (`clean` / `advisory` / `not_evaluated`), never
through the process exit code. That guarantee lives in the script itself, not
in a `continue-on-error` the YAML could later lose. Same ordering + trigger
reasoning as the two feeder checks above.

Two limits to keep in view. **A local pass is never a substitute for the host's
re-check** (FR-01.17): CI runs a clean checkout on a pinned interpreter, which
is a different question, and it vets the commit you *push* where this vets your
*working tree* (it prints which, and warns when the tree is dirty). And it is
scoped to the run it can see: **F0 invokes it** (iterate-2026-08-05-wire-local-guard-scripts,
closing `trg-486cb11c`) right after the leak-guard and before the suite. The
step greps the file for the marker `SHIPWRIGHT_MIRRORED_MERGE_GATES` rather than
merely testing that a path exists, because `scripts/verify_local.py` is not a
distinctive name and a consumer project carrying one must not have it executed
under STOP semantics.

**Two residues, both real.** A push made outside an iterate passes nowhere near
F0, so typing it yourself remains the only cover there. And F0 is not the moment
the tree becomes the commit: eight phases write tracked artifacts after it
(F0.5/F3/F3a/F4/F5/F5a/F5b/F5c) and F11's `ensure_current` merges
`origin/<default>` before the push — which matters here specifically, because
`check_ci_gate_coverage.py` reads `.github/workflows` and the gate allowlist, and
a concurrent PR landing a gate step arrives in exactly that merge. F0 is the
cheap early catch, not a proof; F11 now performs the second invocation after every
`ensure_current` integration and before the associated push. That is an accepted
**late STOP** after F6 committed, which blocks delivery rather than leaving CI to
discover the changed tree. A blocking pre-push hook was the
rejected alternative — it would refuse legitimate and repair pushes while the
constitution forbids `--no-verify`.

The two surface verifiers existed, were correct, and were referenced by no
workflow until iterate-2026-07-27-checks-that-gate-nothing — they ran nowhere
and gated nothing. Two rules follow from wiring them:

- **Confirm a check passes locally before you make it block.** Wiring a red gate
  blocks every PR, starting with the one that wires it.
- **Suffix a blocking step's name with `(gate)`.** `check_ci_gate_coverage.py`
  polices only the steps it recognises as gates, and it recognises them by
  command or by name. A step running a bespoke script matches no known command,
  so without the suffix the guard is blind to it and a later `continue-on-error`
  would loosen the merge gate unnoticed. Both directions are pinned by
  `shared/tests/test_checks_that_gate.py`, whose reverse-drift test fails on the
  next `scripts/verify_*_surface.py` born unwired.

`security.yml`'s `shipwright-critical-gate` step blocks on **critical findings
only** — the deliberate posture, unchanged. What changed is the report: it used
to print a bare `Critical findings: 0` and exit 0 while high findings sat
unmentioned, which reads as a clean bill of health. It now prints
`critical-gate PASS|FAIL — N critical (blocking), N high, N medium, N low`,
writes a severity table to the job summary, and emits a `::warning::` when it
passes with open highs. Nothing is computed that the scan did not already
produce. `test_checks_that_gate.py` pins the honest report AND that the blocking
rule did not move — turning highs into merge blockers is a posture change and
belongs in an ADR, not in a reporting fix.

### Required-check drift (`check_required_checks.py`)

Which checks must be green before merging is configured **outside** the
repository, in a GitHub ruleset or branch-protection rule. Nothing in the repo
can see that, so the two drift silently and in both directions:

- **unenforced** — a workflow declares a check, it runs on every PR, it reports
  a result, and nobody ever added it to the configured set. It gates nothing
  while reading as protection.
- **phantom** — the configured set names a check no workflow produces (renamed
  job, deleted workflow), so the context stays `pending` and every PR blocks
  forever on a result that cannot arrive.

```bash
uv run shared/scripts/tools/check_required_checks.py --project-root .
```

**Deliberately advisory checks.** A check that runs on PRs but is intentionally
not required is declared in the consumer repo's `shipwright_run_config.json` as
`"required_checks_advisory": ["<check name>", ...]`
(`lib.required_checks_drift.load_advisory_checks`; a missing or malformed value
declares nothing). It silences `unenforced` only — never `phantom`, because a
stale in-repo list must not hide a check that blocks every PR. The producer does
not close a card it already filed: dismiss it after declaring.

**A producer, not a CI gate:** the Actions token cannot read a repo's protection
configuration, so it runs out-of-band with the operator's own `gh` auth. On
divergence it files ONE triage action-unit (`source="required-checks"`, routed to
the outbox), deduped on `repo@branch` plus the exact divergence so the same drift
does not re-file every run. The comparison itself is pure
(`shared/scripts/lib/required_checks_drift.py`); tests in
`shared/tests/test_required_checks_drift.py` (comparison) and
`shared/tests/test_check_required_checks_cli.py` (host I/O + exit codes).

**Readability is tracked separately from content**, because the two look alike
and mean opposite things:

- A repo that requires **nothing** is read successfully and compared against an
  empty set, so every check expected on every PR is reported `unenforced`.
  That is the loudest finding this tool can produce, and the first draft raised an error on it —
  blind exactly where it mattered most.
- Only a branch on which **neither** mechanism (ruleset or classic branch
  protection) could be consulted exits **2**. "I could not look" must never read
  as "in sync", and it must never read as "protects nothing" either.
- A `404` counts as an answer ("no such policy") **only after** the repo itself
  has been proven readable — `resolve_default_branch` does that first. A typo'd
  slug 404s on every endpoint too, and reading that as "protects nothing" would
  report every check as unenforced.
- `gh` missing or hanging exits 2 with a diagnostic, not a traceback (neither
  raises `CalledProcessError`, so neither was caught in the first draft).

Rulesets are read through `repos/{repo}/rules/branches/{branch}` — the projection
GitHub has already evaluated for that ref — rather than by walking `/rulesets`.
That scopes the answer to one branch (a ruleset restricted to `release/*` cannot
leak its contexts onto `main` and be reported as a phantom) and needs no admin
scope. `--branch` overrides the default branch.

Two derivation landmines it is built around:

- Check names are enumerated from **every** workflow in `.github/workflows/`
  (`all_workflow_check_names`), NOT from `automerge_readiness.KNOWN_WORKFLOWS`.
  That constant is deliberately the three workflows `/shipwright-adopt` scaffolds
  into a target repo — the right scope for the `AUTOMERGE_SETUP.md` table and the
  wrong one for policing a repo's own configuration. Derived from it, the
  producer missed this repo's `bloat-check.yml` and `pr-review-run.yml` and
  reported both correctly-configured contexts as phantoms. A drift producer that
  cries wolf gets muted.
- `workflow_check_sets` derives two sets in one pass. **possible** = every job
  of a non-dormant workflow, including job-`if:`-gated ones: a skipped **job**
  still reports a successful check ([GitHub docs](https://docs.github.com/en/actions/using-jobs/using-conditions-to-control-job-execution)),
  so it disproves `phantom`. **candidates** (the only names that can be
  `unenforced`) = checks provably run on every PR into the target branch: no
  job `if:` or one of `github.event_name ==/!= '<literal>'` / `true`, and a
  `pull_request` trigger with no `paths`, no partial `types`, and only literal
  `branches` (must list the target) or `branches-ignore` (must not).
  Everything else (globs, other expressions) is possible-only. Dormant
  workflows are in neither set. The classifier is deliberately small: it can
  miss a phantom but never invents one.
- **Not provable:** posted statuses (`POSTED_STATUS_CONTEXTS`) stay candidates
  as before, without inspecting the stage-2 script — whether it really posts
  the status is not analysed, nor is stage 1's branch filter (so `--branch <non-main>`
  can report a posted status as unenforced). Filters that do fire on every PR
  but cannot be proved (globs such as `**`, `types` missing a default) stay
  silent. Name parity is not policy effectiveness: a
  required `if: false` job reports Success without running, and a path-filtered
  workflow may leave a required context pending. Audit those separately.
- `ADVISORY_CONTEXTS` is deliberately **empty**. Pre-silencing a check on day one
  is precisely how a gate becomes decorative.

### CI test groups

**Where they are defined.** `suite.ci_groups` in `shipwright_test_config.json` is the ONE map
from test root to CI job (`shared/scripts/lib/ci_groups.py` parses it; the CLI
`shared/scripts/tools/ci_test_groups.py` prints the matrix, runs a leg, gathers, and checks
the lanes against the PR base). ci.yml never names a root itself. Each group lists its `roots`; a
group with one long root may split it into `shards` (whole test files, balanced by test count,
deterministic); `scanners: true` marks the one leg that installs Semgrep/Trivy/Gitleaks; `tasks`
adds the events replay gate (`events-replay-gate`) or the slow lane (`slow-lane`). The map's
`_comment` carries the measured per-root durations it was balanced with; they are advisory,
nothing checks them.

**Every test runs.** Each root's normal run uses the same selection F0 uses. The slow lane
(in the `integration` leg) runs the complement per root from `slow_lane`: the shared
`slow`/`cross_plugin` tests and the integration `slow` tests, so CI runs every test, not only the
quick ones. Which roots need a lane is derived, not trusted: a root whose normal run deselects
anything (an explicit `-m`, or one in its own pytest `addopts`, read as pytest reads it) must have
a `slow_lane` entry that is the exact complement of that selection (checked as a truth table at
every plan, `shared/scripts/lib/ci_markers.py`), or a `lane_exempt` entry naming exactly that `-m`
and where those tests run instead (today only shipwright-grade's `empirical` tests, in
`grade-empirical.yml`); a config the planner cannot read (`pytest.ini`, `-k`/`--ignore` in
addopts) fails the plan. Otherwise `Plan test groups` refuses. `CI test lanes only shrink (gate)`
stops a change from dropping a `slow_lane` root, changing its expression, or adding a
`lane_exempt` root, measured against the PR base. A failing test is fixed, never listed: the
former `known_broken` list (and its report-only job) went with its last fix
(iterate-2026-11-30-known-broken-tests-fix), and the map refuses that key now. A gate whose tests span markers needs them in one pytest session:
`lane_whole_files` names files a root's slow lane runs WHOLE (today the two D2V gate files in
`shared/tests`, whose session hook fails a run of the slow METHOD 1 without the fast METHODs 2-4);
their fast tests then run twice, by design.

**Fail-closed hand-off.** Every leg leaves a sentinel in `.ci-junit/legs/`; `Gather test-group
reports (every leg, every shard)` in `python-checks` fails when a leg left none or lost a slow-lane
report, and folds a sharded root's shard reports into its ONE planned report only after proving
the shards partitioned one identical collection exactly once. Everything downstream (JUnit verify,
manifest, coverage) still sees one report per root.

**How to add a test root.** Add its path to one group's `roots` (pick the group whose measured
total is lowest, or add a group if one exceeds the target). Until you do, `Plan test groups`
refuses to plan and `test_every_discovered_test_root_is_in_exactly_one_group`
(`shared/scripts/tools/tests/test_ci_test_groups.py`) fails — a root in no group, or in two,
can never pass silently. A root under `shared/` also goes into one group of the `windows` block
(below).

**The Windows job.** `windows-tests.yml` (not a required check; it runs on PRs touching `shared/**`,
`scripts/**` and the root environment files, and on every push to main) runs the shared roots on a
real Windows runner, where their Windows-only tests run. Its matrix comes from the `windows` block of
the same map (`shared/scripts/lib/ci_groups_windows.py` checks it; the CLI
`shared/scripts/tools/ci_test_groups_windows.py` prints the matrix and runs a leg): every discovered
root under `shared/` in exactly one Windows group, roots and shards only. Each leg runs a root's normal
selection; a root in the suite's `xdist` allowlist keeps its in-process workers there, capped at the
runner's 4 cores (ci.yml stays serial and never runs a Windows leg). `Plan Windows test legs` refuses
an unmapped or doubled shared root, and `Shared tests (Windows)` is the fail-closed verdict over all
legs: every leg green, and (`check-shards`) the shard records of every sharded root, each leg having
partitioned its own collection on its own runner, prove one identical collection covered exactly
once. Its `paths` filter does not list `shipwright_test_config.json`, so a PR that only reshapes the
`windows` block is first run on Windows on main (a missing or doubled root is still caught before merge
by `test_ci_test_groups_windows.py` in ci.yml). The block's `_comment` records the leg count against GitHub's concurrent-job limit and the
measured before/after (iterate-2026-11-30-shared-tests-duration).

---

## Self-Healing Artifacts

When a phase detects missing prerequisite artifacts, it should attempt to derive them from available project context before skipping. This is a **constitution rule** (ALWAYS section).

### Derivation Chain

| Missing Artifact | Derived From | Used By |
|---|---|---|
| `.shipwright/designs/visual-guidelines.md` | CSS `:root` variables in `.shipwright/designs/screens/*.html` | Build (Browser Verify), Iterate (Browser Verify), Test (Consistency) |
| `.shipwright/designs/screen-routes.json` | Mockup filenames + router config (`src/router.tsx`) | Test (Design Fidelity), Build (Design Fidelity) |
| `.shipwright/planning/claude-plan-e2e.md` | `screen-routes.json` + `architecture.md` | Test (E2E Spec Generation) |
| `dev_url` in build config | `CLAUDE.md` (`PORT=`), `package.json` scripts (`--port`) | Test (Smoke, E2E), Build (Browser Verify), Iterate (Browser Verify — sub-iterate-runner) |
| `playwright.config.ts` | Template + `dev_url` port substitution | Test (E2E), Build (Browser Verify), Iterate (Browser Verify) |

### Which Phases Auto-Generate

| Phase | Can Auto-Generate |
|---|---|
| **Build** (Step 4.5) | `visual-guidelines.md`, `dev_url` detection |
| **Iterate** (sub-iterate-runner Browser Verify) | `dev_url` detection (shared fallback chain with Build Step 4.5) |
| **Test** (Step B3) | `visual-guidelines.md`, `screen-routes.json`, `claude-plan-e2e.md`, `dev_url`, `playwright.config.ts` |
| **Plan** (Step 8) | `claude-plan-e2e.md` (if UI project, default enabled) |

### F0 Fresh Verification Gate — the suite runner (iterate-2026-07-14-f0-parallel-suite)

F0 re-runs the suite (every unit the change can reach, see "Diff-driven unit selection"; CI runs everything) before every iterate commit. It now has a canonical
runner instead of an improvised, serial command:

```bash
uv run "{shared_root}/scripts/tools/run_test_suite.py" \
  --project-root "{project_root}" --run-id "{run_id}"
```

| Aspect | Rule |
|---|---|
| **Unit selection** | **Discovered**, never hardcoded — the same rule as `ci.yml` (`plugins/*/` with `pyproject.toml` + `tests/`, the three `shared/` test dirs, `integration-tests/`). A new plugin is included automatically. Drift guard: `shared/scripts/tools/tests/test_f0_ci_parity.py` fails if `ci.yml` stops using that rule. |
| **Interpreter** | Every `uv run` the runner makes carries `--python`, pinned once as `suite_units.PYTHON_VERSION` (spread via `UV_RUN` at all three call sites) and mirrored by a tracked `.python-version` at the repo root **and** in each plugin dir — a plugin dir is its own uv project, so the root file never reaches it. Without the pin `uv` resolves per DIRECTORY from ambient state: measured on `main` @ `6d2b2013`, F0 ran the 14 plugin units on 3.13.13/3.12.13 while every workflow ran 3.11.15 — F0 green, CI red, and the parity guard silent because it pinned unit *selection*, never the interpreter. Drift guard: `test_f0_ci_parity.py` fails if the argv pin, any version file, or any workflow's `uv python install` disagrees; `test_suite_units.py` fails if a new `uv`/`uvx` call site bypasses `UV_RUN`. The patch level floats on both sides on purpose. |
| **Parallelism** | Units run as parallel processes (ADR-044: one pytest root per process). In scoped Linux F0, a selected, xdist-enabled `shared/tests` uses the shard count and whole-file partitioner from `suite.ci_groups`. Collection writes a structured inventory of selected pytest items using F0's effective markers; terminal output is not partition evidence. Each part is one serial pytest process, as in CI. Up to three can run at once, bounded by the configured and available slots; their current JUnit reports and coverage must all be present before the logical root can pass. An infrastructure retry repeats the split at its original width; after a genuine test failure (including one found on the infra retry), F0 requires a new whole-root serial pytest verdict. That fresh report, not the failed parts, is the verdict evidence. Split results are not reused across invocations. If filtering leaves too few files to fill the configured parts, F0 runs the selection in one serial process and reports that it did not split; an empty or invalid collection does not pass. CI's normal and complementary lanes do not change. |
| **xdist** | **Per-unit OPT-IN** via `suite.xdist` in `shipwright_test_config.json`. A global `-n auto` is FORBIDDEN. **`shipwright-compliance` must stay off the allowlist** — it is not xdist-safe (shared-state races in `test_test_evidence.py`). **`integration-tests` is also deliberately serial inside its outer unit**: cache-fanout tests already spawn up to twelve subprocesses, and nested xdist under outer fleet load reproduced 17 cache-ready failures although the root passed alone with xdist. |
| **"pytest ran?"** | PROVEN by the JUnit report file, never guessed from output prose (`uv run` also exits 1 when it fails to build the env; pytest pluralises `error`→`errors`, so a fixture-level race would be misread). rc 1 + report = test failure; rc 1 + no report = infra fault. |
| **Safety net** | A unit reporting a genuine pytest *test failure* is re-run **serially, without xdist, alone, after the pool drains, in a clean temp dir**; that verdict is authoritative. Red-in-parallel + green-alone → gate does NOT stop (no false STOP), but warns — it is a race **or** a flake, and the runner does not claim to know which. |
| **The warning is recorded, not just printed** (iterate-2026-07-27-f0-race-triage) | The runner files the follow-up ITSELF via `shared/scripts/tools/suite_race_triage.py` — a console line saying "triage it" dies with the session. One entry per unit in the **tracked** `.shipwright/triage.jsonl` under `--project-root` (`source="f0-suite"`, `dedupKey="f0-race:<unit-id>"`, `severity=high`, `to_outbox=False` like the other phase-invoked emitters), so F6's existing `git add` ships it in the iterate PR. **Never auto-closed** — a race is intermittent, so one clean parallel run is not evidence it is gone; a card an operator already dismissed does not suppress a fresh one. The card carries the real re-run commands and states the cause is undetermined; it never carries captured test output (the log is committed and published). Only the test-failure→green-alone class is filed: a non-reproducing *infra* fault keeps its own note and is deliberately not tracked. Card text is composed in `suite_report.py`, which also renders the console block — one module, so the sentence and the card cannot drift. |
| **Exit codes** | `0` green · `1` a unit is red · `2` the `suite` config or host-resource coordination is unusable · **`3` a race was observed and could NOT be recorded** — an otherwise-green run STOPs rather than passing with nothing written down · **`4` the diff-coverage gate did not pass** (below threshold, or the measurement failed). A run that is already red keeps `1` (it STOPs either way; `3`/`4` would misdescribe it), and an unrecorded race outranks `4` for the same reason — `suite_coverage.final_exit_code` owns that precedence. The append is the authority on whether the record exists; a read-back failure alone never reddens the gate. |
| **Diff coverage** (iterate-2026-08-01-f0-diff-coverage-gate) | F0 now runs the gate CI runs, because `Diff coverage (gate)` existed ONLY in CI and could therefore only fail AFTER a push — 5 of 22 sampled CI failures, each one a PR left hanging plus a next-day re-entry. Each unit is measured into its OWN `.cov-data/.coverage.<label>` (`instrument_for_coverage`; ci.yml can `--cov-append` onto one file because it runs the shared dirs serially, F0 cannot because it runs them concurrently), `combine_coverage.py` folds them into one repo-relative `coverage.xml` — the SAME combiner ci.yml uses, so the plugin `scripts/…` → `plugins/<name>/scripts/…` remap has one owner — and `uvx diff-cover@<pin>` gates the merge-base diff (`--diff-range-notation` defaults to `...`). **One flag diverges from the action on purpose — `--diff-file=<run-owned patch>` — and it makes the line set coherent:** F0 runs BEFORE F6, so its final snapshot spans committed, staged, unstaged and untracked state. diff-cover's default union numbers those hunks against different file revisions; a private temporary index instead starts at the merge base and `git add -A`s the final working tree into one patch, including untracked and excluding ignored files without touching the real index or HEAD. CI needs no patch because its snapshot is already one commit. Disposable local files belong under the repository's ignored `/.scratch/` directory; every other untracked source intentionally participates. **The local gate can be stricter than CI** where a test skips locally (missing `bash`/`npm`/`docker`/`gh`, a platform guard) but runs in CI; the exit-4 message names that as a possible cause, and rc `1` is treated as below threshold only when diff-cover 10.3.0 also emits its pinned failure signature; a launcher rc `1` remains an infrastructure failure (coverage unknown, so "add tests" would be wrong). **`.github/` is untouched:** the gate already lives in `.github/actions/diff-coverage-gate/action.yml`, whose description puts coverage *production* on the caller, and the CI step stays as the backstop for the three things a local run cannot provide (clean checkout, pinned environment, a checker materialised from the PR's base). Drift guards in `test_f0_diff_coverage_parity.py`: the local pin, threshold, compare ref and command shape are asserted against that action's declared defaults, and ci.yml must keep running it. Fails CLOSED on everything except one case — `eligible == 0` (no unit had a measurable source root) is `n/a`; a measurement that was attempted and did not arrive is `4`, which is deliberately stricter than ci.yml's `if: hashFiles('coverage.xml') != ''` guard, since that cannot tell the two apart. The compare branch is the action's declared `origin/main`, refreshed with the same `git fetch --no-tags origin main` shape and verified locally before diff-cover starts; a stale ref or differing/dangling `origin/HEAD` cannot make F0 measure a line set CI will not. A failed fetch or unresolved `origin/main` is `4`, never a silent pass; a shallow checkout with no merge base names `git fetch --deepen=100 origin main` as remediation. Green fetches disable terminal prompts and time out after 120 s, while a red suite performs no fetch or diff build. Every gate-owned Git call uses `git -C <absolute-root>` and removes inherited `GIT_DIR`, `GIT_WORK_TREE`, `GIT_COMMON_DIR` and `GIT_INDEX_FILE`; `origin` must be the canonical remote CI uses. An OS-backed lock spans reset → suite → combine → gate so two F0 invocations cannot delete each other's repository-global state; its stable root rendezvous is outside resettable coverage state. Combine and diff-cover use a unique invocation-owned XML until the verdict is known, then atomically publish root `coverage.xml`; a fresh report from another producer is never trusted as this run's evidence. Before an authoritative retry, the failed attempt's base coverage file and exact pytest-cov/xdist suffix family are removed, so only accepted-attempt coverage is combined. Normalized path plus bytes/symlink target of tracked and untracked, non-ignored `.py`/`.pyi` sources and test/coverage/interpreter/dependency config files are SHA-256 fingerprinted before the suite, after suite/fetch/patch, and after diff-cover; a change exits `4`, so coverage and the final diff describe one snapshot. F0 executes the checkout's tests and normal Git filters and therefore belongs only in a trusted repository. All artefacts are gitignored (`.cov-data/`, `.coverage*`, `coverage.xml`), so F0 does not dirty the tree. The measured conservative cost is 6.7 min against a 1.9 min baseline; it was explicitly accepted after a warm diagnostic confirmed the existing 8-worker/C-tracer path is already the faster semantics-preserving option, traded against the 1.18 extra CI cycles per branch measured at a 29 % failure rate. |
| **Faults and process trees** | An infra fault is retried ONCE with the **identical command shape** (xdist still on). A deterministic fault (rc 5 nothing-collected, usage error, unprovisionable xdist) reproduces and still FAILS — nothing is laundered. A transient one recovers. **The retry must never strip xdist.** A hang is capped by `suite.timeout_seconds` (default 1800) and becomes a fault. A dedicated reader continuously drains combined bytes into a fixed 64-KiB tail and publishes only that tail to the owned attempt file, bounding pipe pressure, memory, and disk; JUnit existence, not output, classifies whether pytest ran. On Windows a handshake-blocked launcher enters a kill-on-close Job Object before it may spawn uv; POSIX uses a process group. Timeout, cancellation, and normal completion terminate/reap remaining descendants before owned temp state and leases unwind. |
| **Failure evidence** | Every failed attempt atomically publishes a byte-capped, UTF-8-replacement-decoded, credential-redacted JSON record labelled `untrusted` under the canonical main repository's gitignored `.shipwright/runs/<safe-run-id>/f0-diagnostics/`. Linked worktrees resolve that stable root before writing, so F11 worktree cleanup cannot orphan the path. A race card carries only that repository-relative `evidencePath`, never the output itself in tracked triage. Evidence-publication failure cannot hide an already-red verdict and stops an otherwise-recovered run. |
| **Host resources** | In local Linux with a systemd user manager and cgroup v2, F0 takes a weighted slot per test attempt from a pool shared by upgraded runners under the same OS account. It releases the slot after the attempt's scope drains, not at suite completion. While there is room, fitting requests from invocations with fewer CPUs already granted go first; after 30 seconds the oldest waiter reserves capacity until it fits. An abandoned scope that cannot be proved drained keeps only its own share reserved. After a drain grace period, a request larger than the remaining budget fails with a diagnostic rather than blocking fitting requests. The per-run budget still caps concurrent pytest/xdist workers (`suite.max_workers`; host capacity `cpu_count - 2`). Other platforms retain the repository-keyed, whole-run FIFO lease. The repository-keyed uv warm-up and per-worktree coverage locks keep their existing boundaries. Drain older runners before switching versions; the two lease formats do not coordinate. Windows and WSL also do not share a pool. |
| **Long-run visibility** | The canonical parent emits locked, ASCII-safe, length-capped queued/start/completion records per unit plus periodic run-id/completed/total/elapsed heartbeats. During an authoritative serial retry, completed means final unit verdicts and `initial_completed` separately reports returned first attempts. After a proven interruption, exhaustive disjoint file shards of only the affected pytest root are permitted for diagnosis, with one root per process and explicit JUnit/exit evidence. They are never an F0 verdict: the complete canonical runner must still exit zero before F1. |
| **Failed-only retry** (iterate-2026-10-02-failed-only-retry) | A unit red in its parallel attempt is retried on the **red tests only** (`--lf --lfnf=none --cov-append`, the first attempt's own per-unit pytest cache, no xdist) when pytest's `lastfailed` count equals the failed testcases in the attempt's JUnit report (0 < n <= 10); otherwise, on rc 5, an unmergeable report a re-run that ran other than exactly the red tests, any `<error>` testcase, a collection error, `-x`/`--maxfail`, a crashed xdist worker or a truncated first-attempt output, the whole-unit serial retry runs as before. INFRA faults never take this path. Retained report = first attempt's with red testcases replaced; coverage is appended, not cleared; a green result is still filed as a race (`retry_kind=failed-only`). Limit: order-dependent failures pass alone, so CI stays the authoritative full gate. Code: `suite_retry.py`, `suite_failed_only.py`. |
| **Cross-invocation resume** (iterate-2026-10-02-f0-cross-invocation-resume) | After a RED run, the next F0 (the fix round) re-runs only each red unit's previously red tests (`--lf` against saved `lastfailed`, merged into the saved JUnit, coverage appended) and does not re-run units that were green - **but every unit the files changed since the saved run can reach runs in FULL, red or green** (iterate-2026-11-30-f0-diff-selection, superseding the 2026-10-02 decision that reused a result whatever the fix touched: in PR #1143 a late fix broke two guards in `shared/tests`, the resume reused its green result and only CI caught it). "Can reach" is the same rule set the diff-driven unit selection below applies, fed with the saved-tree -> working-tree file list (`suite_resume._reached_units`; a repository without `suite.selection` uses the default rules: own tree + every unit that names the file). State (`.shipwright/runs/f0-evidence/resume/<checkout-hash>/`, gitignored) is a resume token: written atomically with per-file SHA-256 only while a unit is red, deleted by a fully green run, bound to the `origin/main` merge base, <= 24 h, <= 3 reuses; the tree is hashed over ALL tracked + untracked files. Full unit run on: no/torn state, test files added/removed/renamed/EDITED (any file under the test target, and conftest.py above it), pytest/dependency config (`pyproject.toml`, `uv.lock`, ...) changed, another run's token, > 10 red ids, `<error>`, rc 5, short/long re-run, unmergeable report, no saved coverage. Restored coverage drops every edited file (unknown path = dropped); a diff-coverage refusal triggers ONE whole-suite re-run with the reason recorded. Evidence: console `RESUMED F0 RUN - NOT a full run`, manifest `resumed` / `resume_fallback`, staged provenance `resumed_local` (resumed-local, never a full green run). Consumers: the staged `resumed_local` carries each unit's report `base`; the evidence index (`refresh_index`, F11 `fresh_evidence`) tags carried-over testcases `reused: true` (descriptive - they still count as passes), and the F11 verifier adds a warning-only `F0 evidence is resumed-local` check (`strict_exempt`, never blocks). `SHIPWRIGHT_F0_RESUME=0` opts out. Code: `suite_resume.py`, `suite_resume_state.py`, `suite_resume_cov.py`, `suite_resume_report.py`. |
| **Diff-gated slow tests** (iterate-2026-11-29-f0-changelog-slow-git) | **Principle (operator, 2026-11-29): tests run when they make sense for the change, not blindly** — a balance between "what did we change, and could it have caused a regression" and running everything by brute force. Mechanism, config-driven and reusable: `suite.diff_gated_markers` in `shipwright_test_config.json` maps a pytest marker to the `units` it applies to, the `trigger_paths` whose change could break the marked tests, and optionally `mark_files` (the test files the runner marks itself, for a unit whose pytest config is frozen). Once per F0 invocation `suite_selection.resolve` (since iterate-2026-11-30-f0-diff-selection: one diff for the gates and the unit selection) computes the changed files (merge-base with `origin/main` → working tree: committed, staged, unstaged, deleted, both sides of a rename, untracked). No trigger path touched → the unit runs with `-m "not <marker>"` (composed with an existing `-m`, never replacing it; a unit whose `addopts` carries `-m` is refused, exit 2) and, with `mark_files`, `-p shipwright_f0_marks` (`shared/scripts/pytest_plugins/`, a one-module directory prepended to `PYTHONPATH`; the runner hands it the expanded file list in `SHIPWRIGHT_F0_MARKS`; `tryfirst` so the marks exist before pytest's own `-m` deselection; a missing/malformed map is a usage error, never "nothing marked"). A touched trigger path (the gate's own config always counts as one, resolved in code), or a diff that cannot be computed (no `origin/main`, no merge base, git failure, a path that is not UTF-8, a project root that is not the git top level) → everything runs (fail safe); a stale `origin/main` moves the merge base earlier, which in practice only adds files. The decision is baked into the unit, so retries, the failed-only retry, the cross-invocation resume (its signature hashes the marked-file set) and the printed repro command (an `env` prefix) all see it. F0 prints one line per marker (`SKIPPED locally` / `ran` + why + merge base) at the start and in the final report, and records it as `diff_gated_markers` in the retained run manifest; `stage_f0_evidence.py` carries the skipped ones into the staged provenance as `diff_gated_local` (like `resumed_local`), so gated evidence is never mistaken for a full run. A ledger row must not cite a deselected test as `tested`. F0 timing records do not label gated runs: throughput trends mix gated and full runs. **CI loads none of this** — `ci.yml` is unchanged and runs every test on every PR, so a regression in a skipped test is a red PR, never a red `main`. **First and only entry: `slow_git`** on `shipwright-changelog` (its real-git and golden end-to-end test files; triggers = the plugin, `shared/testkit/**`, the gate itself, and every repo file the changelog code names directly — a module, a script, a data file such as `shared/config/gate_catalog.json`, or a file its tests read through `REPO_ROOT`/`SHARED` such as the adopted `spec.md` and `docs/guide.md`, or list in `golden.lock.json`/`promise_list.json`). **Accepted residual risk:** a change deep in the transitive closure — a module the named files import (490 of 860 shared files, measured) or a data file only such a module reads — skips `slow_git` locally; CI catches it. Guards: `test_slow_git_marker_coverage.py` (every real-git/e2e changelog test file is marked; every entry names a file; every directly named dependency, module or data file, is a trigger) and `test_suite_gating*.py`. Measured numbers: the `slow_git._comment` in `shipwright_test_config.json`. |
| **Diff-driven unit selection** (iterate-2026-11-30-f0-diff-selection) | **What runs locally vs in CI: CI (`ci.yml`, `suite.ci_groups`) runs EVERY test root on every PR and is the full net; local F0 runs only the units (test roots) the merge-base diff can reach.** One merge-base diff per invocation (`suite_gating_paths.changed_paths`: committed, staged, unstaged, deleted, both sides of a rename, untracked) feeds both this selection and the diff-gated markers. Rules (`suite.selection` in `shipwright_test_config.json`, the one source of truth), per changed file: a `run_all_paths` match (root `pyproject.toml`/`uv.lock`/`conftest.py`/`.python-version`, root `shipwright_*.json`, `.github/**`, `shared/testkit/**`, `shared/scripts/pytest_plugins/**`, `.gitignore`, `.gitattributes`), the test config itself or a file of the selector (resolved in code) -> every unit; a file in a unit's own tree -> that unit (`plugins/<p>/**` with no unit -> every unit); `plugins/<p>/**` -> also `plugin_dependents` (`integration-tests`), and a non-Python plugin file (prompt, reference, `hooks.json`) also `plugin_doc_units` (`shared/tests`, whose repo-wide guards walk `plugins/**`); `shared/**` outside the test roots -> also `shared_units` (the three shared roots + `integration-tests`); every unit with a file that NAMES the changed file (a Python module by its import name, anything else by its file name; Python counts imports and whitespace-free string literals, not prose) -> that unit, and for code under `plugins/` or `shared/` the name is followed through the shared code that imports or names it, transitively (`suite_selection_refs`); a unit with a file that globs a file type (`'*.py'`, `'**/*.md'`) AND names `plugins` is a reader of every plugin file of that type (the repo-wide guards in `shared/tests`); a plugin file reaches another unit's file by its own name only when that file, or a file in its folder or a parent folder of it, also names the plugin (the file itself may also name `plugins`); names reached through shared code need no such companion; only Python code is followed through its importers (`shared/`, top-level `scripts/`, plugins); a document or artifact reaches only the units that name it, plus `shared_units` when shared code names it; a file nothing claims -> `unclaimed_units`, unless it is a per-run artifact under `inert_paths` (`.shipwright/planning/iterate/**`, `CHANGELOG-unreleased.d/**`, `.shipwright/agent_docs/iterates/**`); a change that would select no unit runs `unclaimed_units` (never an empty green suite). **Per run (iterate-2026-11-30-f0-followups):** every unit holding a `test_*.py` tagged with one of the run's frozen acceptance criteria (`.shipwright/planning/iterate/<run_id>/ac-record.jsonl`; tag `covers("FR-xx.yy/ACnn")` or the dotted id) runs too (`suite_selection_ac`), because the F11 cross-layer gate needs those tests executed; no record adds nothing, a record that cannot be read runs every unit, only the current (last) freeze counts, and a tag is matched whole (two tags in one file never pair up). Limits: Python `test_*.py` only (Playwright/Vitest evidence is not followed) and the resume's own re-selection does not apply this rule. When the diff-coverage gate still fails while units were skipped, F0 prints a NOTE naming them and `SHIPWRIGHT_F0_FULL=1`, and the F11 cross-layer gate appends the same note (read from the staged `selection_local`). The selection is resolved BEFORE the `f0-cpu` lease, and the lease asks only for the selected units' width (`selection_cpu_weight`: one CPU per unit, an xdist unit its workers, capped at `max_workers`). Every `SHIPWRIGHT_F0_*` variable is stripped from a unit process (`_exec`); the unit's own lease marker and diff-gated marks env are then set, so no test root needs a conftest workaround (the tools root keeps one only for hand-typed runs). Splitting the repo-wide walker guards out of `shared/tests` was measured and declined: replaying the selection over 86 recent `main` commits, `shared/tests` is selected for 86 with the walker rule and 84 without it (other files name the changed file, or the change is shared or repo-wide), so a split would spare `shared/tests` in about 2% of changes. Unknown diff, git or read failure, an empty diff -> every unit (fail open). `SHIPWRIGHT_F0_FULL=1` or `run_test_suite.py --full` forces the full run, diff-gated markers included, and turns the resume off. Skipped units are printed with the reason at the start and in the final report (`N skipped locally, NOT passed`), recorded in the retained manifest with `outcome: "skipped"` plus a `unit_selection` block, staged by `stage_f0_evidence.py` as `selection_local` (only the units that ran are staged; a `skipped` outcome the `unit_selection` does not name is refused), and named by the F11 warning-only check `F0 evidence is resumed-local ... or diff-selected`. A ledger row must not cite a skipped unit's test as `tested`. Measured: a single plugin module selects its plugin + `integration-tests`; a widely imported shared module reaches every unit (the shared code is tightly coupled). **Accepted residual risk:** a test that walks a directory without naming the file it reads or the file type it globs is not seen; a data file read only through a shared helper reaches the shared roots, not the plugin units that call the helper; plugin-internal importers are not followed (the plugin's own unit runs). CI catches all of these - **on Linux only** (`ci.yml` runs `ubuntu-latest`): a Windows-only regression in a skipped unit surfaces at the next full local run (`--full`, or a change that reaches it). A repository without `suite.selection` runs every unit as before; its resume uses the default rules (own tree + direct namers, no fan-outs). Guards: `test_suite_selection.py` (rules, fallbacks), `test_suite_selection_real_map.py` (every real unit reachable, a run-all path reaches all) and `test_suite_selection_wiring.py`. |
| **Heavy local test runs take a host slot** | Replay, full-suite evidence and behavior snapshots use the same `f0-cpu` pool as F0. On scoped Linux each test command holds its own scope and slot, released before consuming its output or writing the final report. Replay bounds concurrent commands by `--jobs` and the host limit. Legacy platforms retain batch admission and its warn-and-run fallback; scoped Linux refuses failed coordination. On CI the auxiliary slot is a no-op. A nested runner inherits its parent's slot size through `SHIPWRIGHT_F0_LEASE_HELD` instead of queueing on its own holder. **Test process timeouts never count the wait.** |
| **Host health** (iterate-2026-11-30-f0-diff-selection) | Before the suite lock, F0 times five `git --version` and five `python -c pass` starts (`suite_host_health.py`). A median above 0.25 s for `git` or 1.0 s for `python` (interpreter start is load-sensitive: 0.02 s idle, up to 0.3 s under six xdist workers; healthy git 0.008 s; sick 2026-11-29: git 0.7 s, F0 timed out, a reboot fixed it) prints a loud block with the measured numbers and "consider a reboot". It never fails F0 and never changes what runs; `SHIPWRIGHT_F0_HOST_CHECK=0` skips it. |
| **Opt-in** | No `suite` block → the runner refuses with an actionable message and F0 keeps the project's own test command. Adopted projects are unaffected. |

**A sibling, different-purpose tool: `scripts/run_full_suite_evidence.py` (R1a,
E-D/E-E).** F0 above runs the whole suite too, but its JUnit reports are never staged
for the cross-layer compliance gate — it exists to verify THIS iterate's diff, not to
produce requirement→test execution evidence. Before this iterate, only ONE test-root's
report was ever staged via `evidence_drop.py stage` (SPEC §4 P0a: 149 enabled, passing
unit tests on FR-01.06 alone, and the FR still read `unit: MISSING`), because `stage`
took exactly one `--junit`. `evidence_drop.py stage` now accepts **repeated**
`--junit <base>=<path>` (`references/F5.md` in shipwright-iterate has the exact form),
storing each pytest-root's report byte-identical as `junit-01.xml` .. `junit-NN.xml`
with its `base` recorded per-report in `_provenance.json` for cross-root id-rebase.
`scripts/run_full_suite_evidence.py` is the **repo tool** (not a plugin tool — it drives
the whole repo, not one phase) that exercises that repeatable form for a genuine
full-repo evidence pass: it derives BOTH the root list AND each root's id-rebase base
from `conftest.py::discover_test_roots` — the SAME function the ADR-044 pytest guard
uses — so there is no second hand-maintained root table to drift, and a new
`plugins/<name>/tests` is picked up with zero code changes. It drives each root as its
own pytest process (ADR-044: one root per process), mirroring `ci.yml`'s own per-root
invocation shape (`cd` into a plugin dir vs. run from the repo root with `-m "not slow
and not cross_plugin"` for the `shared/` family), then stages every produced report
together via the same `evidence_drop.stage_reports` E-B form. Root list and staging are
therefore driven by real discovery + the real emit-side contract, not duplicated logic.

**F0 is an accelerated PRE-gate.** The retries remove false STOPs, but they cannot
prove serial equivalence for units that *passed* — a test passing only *because* of
parallelism would not be caught. **`ci.yml` therefore stays SERIAL by design** and is
the authoritative serial gate before merge; this is enforced, not merely documented
(`test_f0_ci_parity.py::test_ci_stays_SERIAL` fails if CI gains `-n auto` /
`--numprocesses` / `pytest-xdist`). Do not parallelise CI, and do not claim F0's
verdict is provably identical to a serial run. Known limit: retries get a clean temp
dir, but the repo working tree is shared and not reset.
(Measured 2026-07-14: F0 ~9.8 min serial → ~1.9 min; `shared/tests` 297s → 79s and
`integration-tests` 83s → 18s under xdist, both with an identical pass/fail set.)

### Browser Verify + End-to-End Verification Gate Semantics (Build Step 8 / 4.5, Iterate Step 9 + F0.5)

Browser Verify is **mandatory** whenever the section/iterate diff touches any
frontend file, regardless of whether the run is a formal section build or a
remediation task. Missing `dev_server` in the profile is a resolution concern
(fall back to `shipwright_build_config.json#dev_url` → `package.json` autodetect
→ escalate), not a skip trigger. Frontend detection is performed by
`shared/scripts/lib/detect_frontend_changes.py` and is the single source of
truth across build and iterate **at trivial / small complexity**.

**At medium+ in iterate, the authoritative gate is F0.5
(End-to-End Verification Gate).** F0.5 is **file-path-agnostic** — the
Phase Matrix marks E2E Verification as `always` at medium+, which subsumes
file-path detection. A backend-only diff that affects user-visible behavior
triggers `surface = web` even when no `client/**` file changed. Step 9
(Browser Verify) at iterate-time is now **early signal** at medium+; the
production-time chokepoint is `shared/scripts/surface_verification.py`,
and the post-commit audit is `check_surface_verification` in
`shared/scripts/tools/verifiers/surface_check.py` (re-exported by `iterate_checks.py`).
Both layers fail-closed on the same four conditions: missing block, `tests_run == 0`,
`exit_code != 0` after retry cap, `surface == "none"` without justification. The
audit adds two at medium+: `none` needs a closed `surface_none` reason code and is
refused when the branch diff touches a UI / API-route / SSE-WS / message-contract
file (`_surface_detect.py`); a real surface's numbers must be backed by this run's
staged evidence at the verified revision (`_surface_evidence.py`; absent or stale fails;
a trunk merge's hunks never make it stale, a later fix, an amend or a conflict resolved by hand
inside a trunk merge does). Staging itself
(`evidence_drop.stage`, `stage_f0_evidence.py`) refuses reports older than a
branch-changed file, deleted files included (dated by the removing commit, or for an
uncommitted removal by the surviving parent directory's mtime; `lib/_evidence_drop_guard.py`),
so the repair is always "re-run the tests, then stage".

**`surface = native` — a UI change in a native (Expo / React Native) package.** A UI diff is
driven in a browser (`web`, Playwright report) unless EVERY touched UI file lies in a native
package; then `--surface native` takes Jest results instead (`_surface_native.py`). A package is
native when its nearest `package.json` — at the verified commit AND at the merge-base, unless the
package is new in the diff — depends on `react-native` or `expo` and on no web framework
(`react-dom` only counts as one without `react-native-web`, the stock `create-expo-app` pair);
`*.web.tsx`, `.html`, `.vue` files are refused, so a web app cannot use `native` to skip its
browser run. Evidence is staged as Jest JSON (`evidence_drop.py stage --vitest`) or as JUnit
that carries the `file` attribute (jest-junit `addFileAttribute`; `--junit <package dir>=<xml>`
names the directory its relative paths start from); only JS/TS results under a touched native
package count, every touched package needs a passing one, and `tests_run` (Jest's `Tests:` line)
is checked against the per-assertion count. A backend `src/**/*.ts` file in the same diff still
counts as UI (the `src/` rule is shared with Browser Verify and is narrowed separately).

**Every `iterate_latest` reader must say whose run it is.** Since an iterate no
longer commits `shipwright_test_results.json`, whatever sits at `HEAD` is
`main`'s copy — the PREVIOUS run's evidence, in this run's worktree, shaped
exactly like this run's, and distinguishable from it by nothing but `run_id`.
That is the whole hazard, and it does not depend on how the file got there: a
fresh worktree is checked out at `HEAD` and already holds it before this run
writes a byte, and `restore_derived_to_head` still restores a DELETED ledger.
(It no longer resets a MODIFIED one — see the write-matrix note above — so the
one route that used to *replace* this run's block with main's is closed. The
readers below are unchanged: closing one route is not the same as the file being
trustworthy, and none of these checks were ever safe to derive from it.) Three
F11 checks read that block and none of them used to compare `run_id`: the ledger
gate, the F0.5 audit, and the silent-revert `declared_removals` (the worst
direction — another run's declarations EXCUSING this run's removals). All three
now go through `verifiers/_iterate_latest.read_iterate_latest`, which returns one
of `current` / `foreign` / `unattributed` / `malformed` / `missing` and hands the
block back only in the first. The durable home is the per-run **F5c entry**,
which is not a derived snapshot; the ledger and F0.5 audits read it first
(`trg-81fbf8ed`).

**Test-completeness gate (iterate).** At every complexity (trivial records the one trivial-auto row)
every `/shipwright-iterate` run writes a `test_completeness` ledger into
`shipwright_test_results.json.iterate_latest` at F5 (producer) — every
behavior the diff introduces is `tested` (with evidence) or `untestable`
(closed-vocabulary `reason_code`); the "could-test-but-didn't" disposition
is abolished. The post-commit audit `check_test_completeness_ledger` in
`shared/scripts/tools/verifiers/_ledger_completeness.py` (re-exported by
`iterate_checks.py`) fails closed (ERROR) when
any behavior is testable-but-untested, an `untestable` row lacks a valid
`reason_code`, or the enumeration is short of the AC count. This is the gate
that makes the operator's pre-merge "did you empirically test everything?"
question structurally self-answering (`iterate-2026-05-30-test-completeness-gate`).
Trivial iterates are not skipped: they record the one default row
`{"status": "n/a", "reason_code": "trivial-auto"}` and fail without it.

**Review-driver gate (iterate).** Under Codextender (`CODEXTENDER_ACTIVE`) a
GPT-family model authors the diff, so `external_review.py` and
`llm_review.run_review` coerce a typed `--driver claude` to `codex` (glm + opus)
and record `driver`, `driver_requested`, `codextender_active` and, when coerced,
`driver_enforced_reason` in every envelope. `check_review_driver`
(`verifiers/review_driver_check.py`) STOPs F11 when an
`external-{plan,code}-review-raw.json` says `driver=claude` with
`codextender_active: true`, or while the F11 process itself runs under Codextender
(any non-empty `CODEXTENDER_ACTIVE` counts, `0` included — unset it to turn it off).

**Review refresh (campaign, after a squash or a merge of main).** `review_attested.py` answers one yes/no and the rule is unchanged (a squash or a `docs/` change reads stale). `tools/review_refresh.py refresh` reports the state of each of `spec`, `code` and `doubt` (`current | stale | missing`, same evaluator as `lib/review_attestation.py`) with the files that made it stale, an evidence line when the head carries the reviewed code, and, only where the reviewed code is unchanged and the working-tree record and reply files equal the committed ones, the `record_review_pass.py` line (`record_command`) that re-binds the pass; where only `docs/*.md` moved the line sits under `conditional_record_command` (docs count as code to the rule); changed code or a missing row prints `next_step` (re-run the reviewer) and no line. Lines are POSIX-shell for Bash. `review_refresh.py commit` prints the attestation result against a temporary commit object (temporary index, no ref moves); `--write` commits only `reviews.json` (`git commit --only`, hooks run). The tool decides nothing: whether to re-record is the orchestrator's call.

**Review-record gate (iterate).** Every review pass closes its own row in
`.shipwright/planning/iterate/<run_id>/reviews.json`; `check_review_record`
(`verifiers/review_record_check.py`, substance predicates in
`verifiers/review_record_floor.py`, closure rules in
`verifiers/review_record_closure.py`) STOPs the run at EVERY complexity while
any is `pending`, while `self` is not `completed` with evidence, or while a
`not_run` / `not_applicable` row lacks a closed-vocabulary `reason_code`
(`trivial-auto` at trivial only; a per-type code from small up). Four
properties beyond "no pending row":

- **`unavailable` on an external pass needs the adapter's captured error.**
  `plan` / `external_code` closed `reason_code: unavailable` need, in the run
  dir, the adapter's failure envelope (its `review_schema`, `success: false` or
  `degraded: true`, a non-empty `error` / `degraded_reason`, the pass's `mode`, and
  the `capture` stamp `external_review.py --run-id` writes naming THIS run — an
  envelope copied from another run or typed by hand has none) or — raw file
  present, no JSON — a non-empty `<raw stem>.stderr.txt` (best-effort masking of URLs and
  key shapes in it and in the raw envelope by `lib/review_capture_redact.py` when
  `record` / `close-missing` lands the row; the stamp binds a run, it is not provenance); symlinks,
  successful and all-legs-`skipped` replies refuse it. Read from the commit when
  the record is committed (`lib/review_unavailable.py`,
  `verifiers/review_record_unavailable.py`; `record_review_pass.py record` too).
  A passing line names every `unavailable` pass; `shared/scripts/tools/review_unavailable_note.py`
  prints the PR-body / F12 line (WARNs on a stray `.stderr.txt`) and, with
  `--file-triage`, files one `iterate`-source re-run card per run. At medium+ a
  CAMPAIGN entry (branch `iterate/campaign-*--U<n>` or a `sub-iterates/` spec)
  passes the floor below with `external_code` `unavailable` + `code` `not_run`
  `delegated-to-orchestrator` (3f-bis promotes `code` before any merge).

- **The floor demands evidence, not a status** (medium+). A `code` /
  `external_code` row recorded `completed` must carry a non-empty `findings`
  list, a non-blank `provider`, a non-blank `raw_excerpt`, or a non-blank
  `recorded_by` naming an adapter other than `none`. `--status completed` with
  `--from` omitted produces a row with none of them (`trg-51a57370`). Measured
  before shipping: 45 of 45 real records already carry evidence.
- **Stage 1 has its own row and the cascade's order is enforced.** `spec` is an
  ordinary sixth `reviews` key. It lived in a sibling `gates` object while the
  webui consumer rejected an unknown key *and* a bumped `schema_version`,
  rendering an invalid record as a data-integrity fault rather than degrading to
  the markers; that reader now treats the version as a floor and renders review
  types it does not recognise (`shipwright-webui` `ce21323e`), so `spec` was
  promoted. `schema_version` deliberately stays `1`. Records written before the
  promotion keep `spec` under `gates` and are still read from there — they are
  immutable, so the fallback is permanent, not a migration window. A `code` row
  recorded `completed` while `spec` is not `completed` FAILS: Stage 2 cannot
  legitimately have run without its HARD-GATE (`trg-64372769`). The ordering
  check exempts only a record that carries no `spec` row in *either* section —
  keying it on "no `gates` key", as it once did, would have silently stopped
  firing for every record written after the promotion. `external_code` is
  outside the rule by design.
- **A missing F5c entry fails, it does not skip.** The complexity comes from
  that entry, so without it the gate cannot know what to enforce, and "I could
  not tell" must not be reported as "not applicable".
- **A row optionally names which harness answered it.** `transport` (`agent` |
  `codex`) plus a free-text `transport_note` record whether a driving harness
  with no Agent tool (Codex CLI itself — never Claude Code, including Codextender,
  whose subagents are proxy-mapped to `sol`) ran the pass via
  `review_via_codex.py` instead of an Agent-tool spawn — see `shared/prompts/codex_review_dispatch.md` for
  the dispatch procedure and its four call sites. `record_review_pass.py
  record --transport` writes it; the model-tier floor verifier
  (`review_record_model_tier.py`) exempts a `codex` row, which carries no
  legal Claude `model_tier`. A codex-attempted-then-agent-fallback pass is
  recorded `--transport agent --transport-note "codex transport failed:
  ..."`, never `--transport codex`, so it stays distinguishable from a clean
  codex-answered pass.

**Spec-impact gate (iterate).** Every FEATURE/CHANGE/BUG `/shipwright-iterate`
run classifies its spec impact at Step 2 as ADD / MODIFY / REMOVE / NONE.
Two layers enforce it: both event-write paths (`record_event.py`, F5b) fail closed when a
feature/change/bug iterate `work_completed` event names no FR
(`--affected-frs` / `--new-frs` both empty) and records no
`--spec-impact none --spec-impact-justification --spec-impact-reason-code`; and the post-commit audit
`check_spec_impact_recorded` in `iterate_checks.py` FAILS the F11 verifier
when **the iterate's own work** touched no `.shipwright/planning/**/spec.md` and
no `spec_impact=none` was recorded. It resolves that path set with
`git_helpers._iterate_changed_paths`, per the commit-scoped-gate rule above —
the merge-base range where a trunk base can be corroborated, the single commit
otherwise. Until `iterate-2026-08-01-spec-impact-range-resolver` it always read
the single commit, so a run that recorded `add`/`modify`/`remove` and whose HEAD
was an integration merge FAILed even though its own commit had touched a
spec.md. Note the range is anchored on the trunk, so under the `stacked`
campaign strategy a predecessor unit's spec.md counts — see the gate's docstring
and `test_spec_impact_range_limits.py`. The compliance detective audit adds
Group D check **D5** — feature/change events that landed with no FR linkage.
Origin: iterate-2026-05-16-spec-impact-gate.

**Architecture-documentation gate (iterate, F11 canon).**
`check_architecture_documented` in `iterate_checks.py` FAILS the F11 verifier
(ERROR/blocking) when this run's decision-drop declares
`architecture_impact ∈ {component, data-flow, convention}` but its `run_id`
is absent from the doc its impact routes to (the F2 contract / `IMPACT_TARGETS`:
`convention` → `conventions.md ## Convention Updates`; `component` / `data-flow`
→ `architecture.md ## Architecture Updates`; convention keeps a transitional
fallback to architecture.md for the pre-routing-fix backlog). It SKIPs when the
run has no drop yet or `architecture_impact=none`, and FAILs on a
corrupt/unrecognized-impact drop or an undocumented run_id. It shares the
impact-aware reconciliation oracle (`shared/scripts/lib/architecture_doc.py`,
`IMPACT_TARGETS` + `missing_entries`) with the compliance Group F **F5**
detective, so the live gate (prevents new drift) and the detective (surfaces
existing drift) cannot diverge. Decision-drops are tracked (since
iterate-2026-08-08-track-decision-drops) but per-checkout — F5 `skip`s
whenever the calling checkout has nothing pending (a fresh clone, or a
post-release dev tree with the backlog already folded) — the F11 gate is the
authoritative prevention layer regardless. Replaced the dead, mtime-only
`check_architecture_reviewed` + the unreachable `run_cross_artifact_checks`
wrapper. Origin: iterate-2026-06-06-arch-drift-detector.

**No-direct-`decision_log.md` gate (iterate, F11).**
`check_iterate_no_direct_decision_log` in `iterate_checks.py` FAILS the F11
verifier (ERROR) when an iterate's own changes (recomputed from
`merge-base..HEAD`, the same diff view as the `cross_component` gate) modified
`.shipwright/agent_docs/decision_log.md`. An iterate records its ADR as a
decision-DROP (`write_decision_drop.py`, F3); the sequential `ADR-NNN` is
assigned only at `/shipwright-changelog` release time by
`aggregate_decisions.py`. Two parallel iterates each appending to
`decision_log.md` would compute `max(ADR)+1` in their own worktree and silently
collide on the number — the race the drop pattern exists to prevent. The
release-time aggregation write is a changelog commit, not an iterate commit, so
this iterate verifier never runs against it. Paired with a tightened
`check_adr_in_iterate_history`: a run-id ADR identity is now accepted **only**
when the decision-drop actually CARRIES the ADR (parses + `run_id` match +
non-empty `decision`) or a `**Run-ID:**` line for the run is present in
`decision_log.md` — an empty/placeholder drop (a silently-lost ADR) no longer
passes. The `sub-iterate-runner` contract executes F3 + F5c as mandatory steps
and self-runs this verifier before push (F6-verify). Origin:
iterate-2026-07-20-runner-finalization-integrity.

**Non-FR change classification (Phase 0a prep, Iterate C.1 enforce).**
`record_event.py` accepts two additional optional fields on `work_completed`:
`--change-type {docs|tooling|compliance|infra}` and `--none-reason "..."`.
Use them when an iterate touches no FR (test infra, scanner cleanup,
build-pipeline fix, doc-only). The `build_dashboard.md` FR column renders
the `change_type` tag as a fallback when `affected_frs` is empty, so
non-FR iterates show their classification instead of a blank cell. Today
these fields are read-side only — Iterate C.1 will gate finalize on
"`affected_frs` non-empty OR `change_type+none_reason` set".
Origin: Phase 0a of the artifact-polish plan.

**F5b records the run's test totals on `work_completed`
(iterate-2026-07-28-hygiene-sweep).** `finalize_iterate._record_event` folds a
`tests` block in via `lib/iterate_tests_block.fold_into_event`, derived from the
`iterate_latest` block F5 wrote moments earlier — summing the layers that
reported counts (`unit`, `integration`, `e2e`, `smoke`, `pgtap`) and setting
`e2e_run` from the e2e layer. Before this, test totals reached an event ONLY
through `record_event.py --tests-*`, the legacy/out-of-band F7 path the worktree
flow skips, so the log stopped carrying test evidence as worktrees became the
norm (2026-05: 57 events with totals / 27 without → 2026-07: 66 / 96). Group D's
D1 requires `tests.total > 0` to count an FR covered, so the recorder's silence
was being reported as the project's coverage gap.

**`tests.scope` (`full` | `diff`) is read from the F0 runner's own record**
(`tools/f0_run_scope.stamp_scope`, newest retained run of this run id):
`diff` on a skipped unit, a resume or a gated marker; `full` only when none of
those and every unit passed; otherwise the key is left out and F5b says so on
stderr (only the five newest runs are retained, shared by all sessions). A typed
value is overwritten, an `event_amended` may not set it, and the overlay keeps it.

Three properties matter to callers: an explicit `tests` in F5b's
`--event-extras-json` **wins** and is validated (a corrupt one raises rather
than being written to an append-only log); a `shipwright_test_results.json`
whose `iterate_latest.run_id` is **not** the run being finalized is treated as
absent, because that file is a DERIVED SNAPSHOT a restore can reset to the
previous run (trg-81fbf8ed) and laundering foreign totals would fabricate a
coverage claim; and every other failure mode (absent, unreadable, malformed,
non-int counts, `total == 0`) leaves the event without the key — never aborting
**this fold step** itself. Shape validated by
`shared/scripts/tests_block.validate_tests_block` — the same contract
`record_event.py` enforces, so the two writers cannot drift.
**Since iterate-2026-08-16-fr-gate-test-evidence, the fold's degradation can
still surface as an abort one step later**: if the resulting event is
behavior-affecting and FR-declaring, the test-evidence gate (below) requires
either the folded block or an explicit `no_tests_reason` — a stale/foreign-run
ledger that makes the fold degrade to "no key" now means the caller must state
why, not that finalize silently ships unverified.

**BP-1 — behavior-affecting changes must be FR-linked.**
`record_event._fr_or_change_type_gate_error` (the gate that runs at the CLI
boundary AND inside `finalize_iterate._record_event`) adds one rule: a
**behavior-affecting** change (`spec_impact` ∈ `add`/`modify`/`remove`) with no
`affected_frs`/`new_frs` is rejected (`fr_gate_behavior_affecting_requires_fr`)
**regardless** of `change_type`/`none_reason` — the no-FR branch is reserved for
behavior-preserving work. Like every arm of `lib.fr_gates.run_fr_gates` (incl.
the spec-impact gate `lib/spec_impact_gate.py`, now on both paths) it runs at F5b
too and is intent-independent (covers BUG + intent-less events). The classification SSOT
(`shared/scripts/lib/fr_classification.py`) is shared by the gate and the
compliance Control-Grade adapter, so "classified" (gate) and "traced" (grade)
cannot drift. The Control-Grade requirement-traceability dimension's
`events_fr_tagged` input now counts **traced** changes (FR-linked OR satisfied
no-FR), and the dashboard adds an **informational** `Recent changes traced to an
FR` indicator (INFO, never WARN — the feature-vs-maintenance mix is grade-neutral,
not a control signal). The
Group-D **D1** coverage check dropped its spec-update watermark: an FR is covered
when **any** event has ever named it ("a requirement untouched for months is
under control" — re-verification under change is D4/reconciliation, not a D1 gap).

**BP-1 follow-on — behavior-affecting, FR-linked changes must be evidenced
(iterate-2026-08-16-fr-gate-test-evidence).**
`lib.fr_test_evidence_gate.missing_test_evidence_error` (wired into
`lib.fr_gates.run_fr_gates`, so both the CLI and F5b enforce it identically)
closes the hole BP-1 left open: a behavior-affecting event that DOES link an
FR could still carry zero test evidence, because `record_event.build_event`
only writes a `tests` block when the caller passes `--tests-*` flags — 48 of
119 recorded events (40%) did neither. The gate requires `tests.total > 0`
(matching every read-side consumer's own "zero tests is not evidence" rule,
including `iterate_tests_block.derive_tests_block` above) OR a valid
`--no-tests-reason` (`fr_gate_missing_test_evidence` otherwise). Mirrors
BP-1's `change_type`+`none_reason` shape rather than inventing a second
vocabulary. Scope is deliberately narrow: a docs-only / behavior-preserving
iterate (`spec_impact` absent or `none`) is never gated by this rule when it
only *references* existing FRs via `affected_frs` and no tests — that stays
the legitimate no-test case it always was, and is in fact how this exact
iterate's own `work_completed` event reconciles the FRs it lists in
`affected_frs` without claiming to have changed their behavior. **A non-empty
`new_frs` is always gated regardless of `spec_impact`** — minting a
requirement is inherently an "add", so pairing it with `spec_impact: none`
would be self-contradictory and is not exempted.
`_reconciliation.compute_reconciliation` (the SSOT
shared with the RTM's "Needs re-verification" status and the Control-Grade
`change_reconciliation` dimension) is the read-side consumer this write-time
gate exists to keep honest: it marks an FR "needs re-verification" the moment
some event names it with a behavior-affecting impact and no tested event
references it since — a state that, absent this gate, could persist forever
purely because the recorder stayed silent, not because the FR was untested.

**Iterate-Rail per-phase durations (M-Pre-1 iterate half, trg-8efeb3d7).**
`work_completed` events carry an optional `phase_timings` array
(`[{phase, started, duration_ms}]`, groups `scope build review test finalize` —
the SSoT in `shared/scripts/lib/iterate_phase_groups.py`, pinned to
`session_plan._PHASE_CATALOG`). Producer chain: the iterate SKILL (§6a) calls
`shared/scripts/tools/iterate_phase_timing.py mark <group>` at each of the 5
Iterate-Rail group boundaries, appending a first-wins mark to the **gitignored**
per-run sidecar `.shipwright/agent_docs/iterates/<run_id>.phase_timings.jsonl`
(sibling of `<run_id>.plan.json`). At F5b, `finalize_iterate._record_event`
reads the sidecar, computes per-group durations, and folds `phase_timings`
into the `work_completed` event (via `lib.iterate_phase_groups.fold_into_event`,
validated by the shared `normalize_phase_timings`) — **additive + best-effort**:
no sidecar (or an empty one) leaves the event unchanged, so pre-M-Pre-1 and
partial-mark runs are fine and the WebUI reads the field only when present. This
is the iterate counterpart of the pipeline's paired
`phase_started`/`phase_completed` (B1): the framework produces the timing, the
WebUI Iterate-Rail renders it. Origin: iterate-2026-07-11-iterate-phase-timing.

**Iterate timings — hierarchical lifecycle spans (measurement only).** A
separate, richer sibling of the per-phase durations above — `phase_timings`
is 5 flat groups; this is a **tree** of 7 top-level groups
(`discovery_diagnosis planning implementation verification review
finalization delivery`) plus 15 nested spans, spanning the full lifecycle
through finalization/review/CI/delivery, not just Build. Catalog + SSoT:
`shared/scripts/lib/iterate_timings.py::SPAN_PARENTS`. Full producer/agent
split and per-span table: `plugins/shipwright-iterate/skills/iterate/references/iterate-timings.md`.

- **Producer boundaries (self-instrumented, no agent action).**
  `shared/scripts/checks/check_iterate_isolation.py` (F0 leak-guard, `--stage
  f0` only) records `pre_f0_validation`. `shared/scripts/tools/run_test_suite.py`
  records `f0_queue` (persists `host_resource_lease.LeaseGrant.waited_seconds`,
  previously computed and discarded, tagged `extra.stage` `warmup`/`cpu` so a
  process killed mid-wait can still be attempt-counted) and
  `canonical_f0_active` (`SuiteResult.duration`), which itself folds in one
  `f0_unit_result` child per pytest unit on the normal-return path
  (`extra.unit`/`extra.conclusion`/`extra.retry_shape`) — origin:
  iterate-2026-08-07-test-phase-attribution. `shared/scripts/tools/external_review.py` records
  `external_review` when invoked with `--run-id` (additive; the flag is
  optional so every existing non-iterate caller is unaffected).
  `shared/scripts/tools/deliver_pr.py::deliver()` records `delivery_wait`
  (the whole call) and `ci_wait` (the `watch()`/`self_merge()` sub-call) when
  `record_timing=True` — **opt-in, defaulting False**: the fake-host test
  suite calls `deliver()` with a non-existent `project_root` (`Path("/tmp/wt")`),
  and unconditional instrumentation would have written real sidecar files to
  that path on every test run. Only `deliver_pr.main()` (the real CLI
  invocation) sets `record_timing=True`.
- **Agent-emitted marks (no process owns the boundary).** The top-level group
  boundaries, `self_review`/`spec_review`/`code_review`/`doubt_review`
  (Task-tool subagent spawns — not a `uv run` subprocess this repo's scripts
  can hook into), `reviewer_wait`, `remediation`, `focused_tests`, and
  `post_ci_remediation` stay agent-emitted via
  `shared/scripts/tools/iterate_timing.py start|end` — same best-effort
  `|| true` contract as `iterate_phase_timing.py mark`. Their absence is
  reported as `unattributed` with a reason at report time, never silently
  omitted or shown as zero.
- **Sidecar:** `.shipwright/agent_docs/iterates/<run_id>.iterate_timings.jsonl`
  — gitignored, resumable (append-only), sibling of `*.phase_timings.jsonl`.
  Two line shapes: agent `start`/`end` pairs (correlated across separate CLI
  invocations by `(name, parent)` in arrival order) and producer `span`
  records (one atomic line per real process boundary).
- **Durable field:** `finalize_iterate.py` (F5b) calls
  `lib.iterate_timings_normalize.fold_into_event` directly beside the
  `phase_timings` fold, setting `work_completed.iterate_timings` — a flat
  list of `{name, parent, source, outcome, start_utc, end_utc, duration_ms,
  exclusive_ms, attempt, extra}`. Validation is **per-entry**, not
  all-or-nothing (unlike `phase_timings`' `normalize_phase_timings`, which
  rejects the whole block on one bad entry) — a malformed span (unknown
  name, invalid parent, negative duration, impossible ordering vs. its
  claimed parent, an unbounded/unknown `extra` key) is dropped with a reason
  logged to stderr, and every other valid span in the run still persists.
  This is the deliberate fix for the failure mode that produced
  `phase_timings`' near-empty history: one skipped or malformed mark used to
  zero an entire run's data.
- **Failure behavior:** additive + best-effort throughout — a missing
  sidecar, a fold exception, or a `record_timing`-disabled `deliver()` call
  leaves `work_completed.iterate_timings` absent, never present-but-zero.
  Existing `work_completed` events without the field remain valid. No verdict,
  gate, retry decision, review cascade, CI requirement, or delivery outcome
  is ever altered by this instrumentation.
- **Known scope boundary:** F6 stages the F5b-recorded event and F11 pushes
  that commit before CI/delivery wait time is even knowable. This reaches
  further than the 3 nested spans: the entire top-level `delivery` group
  (self-recorded only from the real F11 CLI invocation) and `finalization`'s
  own duration (its `end` mark sits at F11 entry) are BOTH structurally
  unreachable at fold time too, in every run (doubt review traced this
  precisely against the actual F5b/F6/F11 ordering). `ci_wait`/`delivery_wait`/
  `post_ci_remediation` reach the sidecar (useful for diagnosing a stuck F11
  in the current run) but not `work_completed.iterate_timings` or the rolling
  report. `lib.iterate_timings.FOLD_TIME_CAPTURABLE_SPANS` names the 5
  top-level groups that genuinely CAN close by fold time
  (`discovery_diagnosis`/`planning`/`implementation`/`verification`/`review`);
  coverage/`degraded` and the report's "Total wall-clock" are measured
  against that 5, not all 7, so a cleanly-closed pre-fold run reads as
  complete rather than permanently DEGRADED — measuring against all 7 would
  have pinned every real run to DEGRADED with zero discriminating power.
  Embedding the delivery-phase tail durably would require either racing an
  async host auto-merge with a follow-up commit (unsafe) or a new post-merge
  write path (out of scope: no new CI jobs, no policy decisions); named
  explicitly rather than silently shipped as solved. Durable delivery-phase
  attribution is the natural next-card scope once the operator has reviewed
  a few instrumented runs.
- **Report consumer:** `shared/scripts/tools/iterate_throughput_report.py`
  (called best-effort, in-process, from `finalize_iterate.py`'s F5b step)
  reads `shipwright_events.jsonl` — no second metrics store — and writes
  `.shipwright/compliance/performance/iterate-throughput.md`: latest-run
  breakdown (inclusive/exclusive/% per top-level phase, nested spans),
  rolling median/P90 over the last 10 instrumented runs, and per-run coverage
  (`N/7` top-level groups captured) so a degraded run reads as degraded, not
  fast. Deterministic from the event log alone; never loaded as agent
  startup context (same rule as `events-context-report.md`).
- **Retention:** the sidecar has no retention policy of its own (one file
  per run, gitignored, harmless if it accumulates locally). The report's
  rolling window is the last 10 instrumented `work_completed` events, the
  same window as the `event_context_metrics` precedent.

Origin: iterate-2026-08-04-iterate-timing-attribution.

### Scripts Supporting Self-Healing

| Script | Self-Healing | Details |
|---|---|---|
| `dev_server.py` | Reads `shipwright_build_config.json` for `dev_url` only when no profile is named, the profile is a reserved sentinel (`generic`, `detecting`), or the resolved profile declares neither `services` nor `dev_server` | An unknown, corrupt or too-new profile is an error (non-zero exit, `kind` in the JSON), never this fallback |
| `playwright_setup.py` | Substitutes port from build config into template | Prevents hardcoded port 3000 |

**Stack-profile reads (campaign `stack-profile-resolver`, S2).** These Python loaders no
longer open `shared/profiles/<name>.json` themselves; each resolves the profile NAME
through `shared/scripts/profile_resolver.py` (project `.shipwright/profiles/` > user
`~/.shipwright/profiles/` > bundled, first file wins, no fall-through) via the loader glue
`shared/scripts/profile_consumer.py`. Every resolution writes a `source=` line (and the
shadow warning when a project/user profile reuses a bundled name) to stderr, and the JSON
result carries `profile_source`. Skill prose resolves through `resolve_profile.py` (or hands the NAME to a loader), never a hand-built path. Two guards keep it that way: `shared/tests/test_stack_profile_prose_guard.py` (markdown and `hooks.json`) and `shared/tests/test_stack_profile_py_guard.py` (no `*.py` builds a profile path outside the resolver; no resolver call swallows its error). User-facing explanation: `docs/stack-profiles.md`.

| Loader | Reads | Profile named but unknown / corrupt / too new | Sentinel (`generic`, `detecting`) / no profile |
|---|---|---|---|
| `dev_server` (`profile_config`) | `services` / `dev_server` | error JSON with `kind` | `dev_url` fallback from `shipwright_build_config.json` |
| `validate_env.py` (`--init`, adopt `_scaffold_env_local`) | `required_env_vars`; run-config `profile` | `success:false` / `action:"error"`, exit 2 or 3 | skipped (no framework-only scaffold); no profile: skipped |
| `shipwright-test` `test_runner.py` | `testing.*`; run-config `profile` | JSON `{success:false, kind}`, exit 2 or 3 | sentinel: built-in default commands; run config names nothing: legacy `supabase-nextjs` |
| `shipwright-test` `performance_check.py` (`--profile` / `--profile-path`) | `testing.performance` | JSON error, exit 2 or 3 | skip "no budgets (no profile)", exit 0 |
| `shipwright-design` `setup-design-session.py` | `design_system`; project-config `profile` | JSON error, exit 2 or 3 | sentinel: built-in defaults; absent: `supabase-nextjs` |

Project interview (`/shipwright-project` step 7): candidates come from `resolve_profile.py list --json` (project, user and bundled; invalid ones are rows with `valid: false` plus `error`/`kind`, shown to the user but never offered; `warnings` carries directory problems only); the user may pick a custom profile by name, and an explicit pick that is invalid or unlisted stops with the resolver's message instead of falling back to `generic`; no match keeps `generic`; `write-project-config.py` is called with `--profile-root` (profile lookup only; the config is written to the project above `<project>/.shipwright/planning`, where every reader looks) so a project profile is found even for a requirements file outside the project, and validates the name (exit 4 when the name does not resolve to a usable profile: unknown, malformed, invalid or too new; exit 1 when the shared tree is missing on a complete scaffold; the early `in_progress` call with `generic`/`detecting` skips the check).

Command-running loaders (`test_runner` runs `shell=True`, `dev_server` spawns `services[].command`)
execute only inside a phase the user invoked (`/shipwright-test`, `/shipwright-preview`,
`/shipwright-build` browser verify); nothing resolves a profile and runs its commands from a hook.

---

## Minimum Phase Completion Canon (C1–C5)

Iterate 12.0 introduces the **Minimum Phase Completion Canon** —
a five-step finalization checklist that every decision-taking Shipwright
phase should satisfy so cross-artifact sync invariants stay aligned.

The canon is enforced by `shared/scripts/tools/verifiers/*_checks.py`
(one module per phase) and dispatched through
`shared/scripts/tools/verify_phase.py`. Iterate 12.0 shipped the
infrastructure (verifier package, helper scripts, canon definition) and
the **iterate** module (migrated from `verify_iterate_finalization.py`
with identical behaviour). Iterate 12.1 added project + stop-hook conditional
skip; 12.2 added design + plan; 12.3 added build (canon hybrid per section / phase);
12.4 added test, changelog and deploy. Iterate 12.6 closed the campaign
with the Canon Coverage matrix below. **Iterate 12.5 (compliance) was
struck** — compliance is future detective-only via shipwright-check,
not a canon target.

### Canon Steps

| Step | Requirement | Tool | Severity |
|---|---|---|---|
| **C1** | `phase_completed` event recorded in `shipwright_events.jsonl` | `shared/scripts/tools/record_event.py --type phase_completed --source <phase>` | **ERROR** |
| **C2** | `.shipwright/agent_docs/build_dashboard.md` reflects the phase | `shared/scripts/tools/update_build_dashboard.py --phase <phase>` | **WARNING** |
| **C3** | `.shipwright/agent_docs/session_handoff.md` carries a canon marker naming THIS phase and its latest recorded completion | `generate_session_handoff.py --canon-marker --phase <phase>` + that phase's completion producer (`append_phase_history.py` for pipeline phases, `append_iterate_entry.py` for `iterate`) | **WARNING** |
| **C4** | `.shipwright/agent_docs/decision_log.md` has a new ADR referencing the phase | `shared/scripts/tools/write_decision_log.py --title …` | **ERROR** (only for decision-taking phases) |
| **C5** | `CHANGELOG.md [Unreleased]` has a bullet under the right Keep-a-Changelog category | `shared/scripts/tools/append_changelog_entry.py --category <Added\|Changed\|Fixed\|…> --entry "…"` | **ERROR** (only for user-facing phases) |

### C1 Evidence Sources — Events, Drops, and `phase_history`

A `phase_completed` event is the canonical C1 signal, but two phases
record completion differently, and `check_c1_phase_event_recorded`
accepts their conventions before failing:

- **`iterate`** emits `work_completed` (per-change), never
  `phase_completed`. A `work_completed` event with `source: iterate`
  satisfies C1. An iterate's ADR also lands as a JSON decision-drop under
  `.shipwright/agent_docs/decision-drops/` until `/shipwright-changelog`
  aggregation — a pending drop equally satisfies C1 (mirrors the C4
  decision-drop special-case).
- **`adopt`** records the phases it onboards in
  `shipwright_run_config.json::phase_history[<phase>]` with a terminal
  `outcome`, not as an event. The `phase_history` fallback is not
  phase-gated — a `phase_history` entry whose `outcome` is terminal
  (`adopted`, `adopted-skipped`, or `tagged`) satisfies C1 for any phase
  — but in practice it only changes the result for adopt-onboarded
  phases and `changelog`: orchestrated phases write a `phase_completed`
  event and pass via the primary path. (`completed` is also accepted, as
  a forward-compatible generic terminal outcome; no phase emits it
  today.) The fallback is reachable even when `shipwright_events.jsonl`
  is empty or absent — the normal state of a freshly-adopted project
  that has run no iterates yet.

### C3 Freshness — Did THIS Phase Leave the Note?

Until iterate-2026-07-27-c3-phase-content-key, C3 compared the handoff's
filesystem mtime against a 600-second budget. That fired on any run that
waited more than ten minutes on CI — on the schedule, not on a defect —
and filesystem mtime is not a content-staleness signal in a git repo
anyway (checkout, branch-switch and worktree creation all reset it; see
`shared/scripts/hooks/check_drift.py:10-16`).

That change replaced the clock with a run id supplied by the caller, and
iterate-2026-07-27-c3-phase-history-join replaced *that*, because a
caller-supplied run id turned out to be unusable in both directions:

- **It passed a phase that wrote nothing.** `SHIPWRIGHT_RUN_ID` is set with
  `: "${SHIPWRIGHT_RUN_ID:=…}"` — assign-only-if-unset — in build, test,
  changelog and the release-target phase, so those inherit an earlier
  phase's id. A run-id comparison therefore matched even when the phase
  skipped its C3 step entirely. Silently weaker than the mtime rule it
  replaced.
- **It warned on every phase of every Stop.** The two callers resolve the
  id differently by construction: `phase_quality.resolve_run_id` walks
  iterate run pointer → run-config → `run_started` event → loop vars →
  **session UUID** (the pointer names an *iterate* run, never one of the
  pipeline phases C3 audits), while
  `phase_validators_canon._run_canon_checks` (when its caller passes no run id) reads `SHIPWRIGHT_RUN_ID` from a
  hook-launched subprocess that never inherits the skill's shell export.
  Neither is the id the writer stamped.

**C3 now takes no run id at all.** It joins the canon marker against the
phase's own completion record — both on disk. A check that never consults
the caller's run id cannot be broken by the caller resolving it.

**Which record.** `lib/phase_history.py::COMPLETION_PRODUCER` names one per
phase, because the pipeline keeps two. The seven pipeline phases append to
`shipwright_run_config.json::phase_history[<phase>]`. `iterate` does not and
never has: F5c writes the file-per-run ledger under
`.shipwright/agent_docs/iterates/` (a shared array made two parallel iterates
a guaranteed merge conflict), so reading `phase_history` for it produced a
permanent WARNING whose remediation named a tool iterate had abandoned. A
drift test asserts every phase in `C3_CANON_PHASES` has a producer here, and
that every producer named resolves to a tool that runs.

| Case | Verdict |
|------|---------|
| marker names this phase and its latest recorded run | **PASS** |
| marker names this phase and its latest run, the completion carries an event anchor, and the note's anchor is older than it | WARNING — a later step completed without re-writing it |
| marker names this phase, run id is an older entry | WARNING |
| marker names this phase, run id absent from the record | WARNING (own reason) |
| marker names another phase, **this phase completed after that phase did** | WARNING — it left no note |
| marker names another phase, **this phase completed before that phase did** | SKIP, naming the owner |
| either side's time missing, unparseable, or too coarse to settle the order | WARNING (stated, never inferred) |
| no marker / no completion record / unreadable / missing | WARNING (each its own reason) |

**The marker's `timestamp` is not the time the note was written.**
`generate_session_handoff.py` stamps `latest_event_dt` — the newest `ts` in
`shipwright_events.jsonl` — because wall clock there re-dirtied the tracked
handoff on every regeneration (iterate-2026-05-22-deterministic-render-timestamps).
Everything below follows from that, and getting it wrong is what broke the first
version of this rule.

**So the completion must be read on the same clock.**
`append_phase_history.py` stamps `event_at` from that same function alongside
the wall-clock `at`, and C3 compares against `event_at`. A correct canon block
therefore leaves the two **equal** — the marker and the completion read one clock
moments apart. Comparing the marker against `at` instead made it unconditionally
"older" (the block records the event, writes the marker, *then* appends), so
every same-session phase re-run — where `record_event`'s first-wins dedup meant
no fresh event landed — was accused of skipping its own C3 step — in the same words as the true
positive, with a remedy that could not clear it, because re-running the C3 step
re-derives the same event time. Ties are therefore **not** "later".

**A matching run id is not by itself evidence of a note.** `build` appends one
completion per split under the sticky id, so split 1 can write the marker and
split 2 pass on the id alone; `iterate`'s F5c can rewrite its single ledger entry
in place. So where the completion carries an anchor, the note must also not
predate it. The gate is the anchor's EXISTENCE, not a count of entries — a count
of one is not evidence a phase completed once (the iterate ledger is one file per
run id, so its count is pinned at one forever), whereas a missing anchor really
does mean the two sides sit on different clocks and must not be compared.

**Ownership is decided by time, not by pipeline order** — and, when another
phase owns the note, by ordering the two phases against **each other** rather
than against the note. A static order cannot separate "a later phase legitimately
superseded this one" from "a stale later-phase marker plus a re-run of this phase
that wrote nothing". Nor can the note's anchor: within one session, `record_event`
still dedups `phase_completed` on `(phase, splitId)` (a same-session resume writes
nothing new since iterate-2026-09-16-codex-light-phase-dedup-session — cross-session
completions now each append their own event), so a same-session re-run inherits
whatever anchor was newest — routinely the note owner's.
Ordered by that the two read as simultaneous, and the phase that ran LATER was
reported as superseded by the EARLIER one. Both completions come from one
producer calling `datetime.now()`, so their wall clocks ARE mutually comparable,
and that is what decides this branch.

**Time is read to the precision the record carries.** Entries written before
iterate-2026-07-27-c3-phase-history-join carry no `event_at`, and some carry only
`date`. A bare `YYYY-MM-DD` pins a DAY, and `lib/phase_history.py` represents it
as one — reading it as midnight UTC, as an earlier draft did, made every same-day
comparison answer confidently and wrongly, which is how a phase that skipped its
C3 step read as legitimately superseded. Across days a bare date still settles
the order; within one, **wherever the clock is consulted at all**, it is a stated
WARNING and never a guess. Where it is not consulted — an anchorless completion
in the same-phase branch — the run id answers alone.

**Known bounds.** Two, both in the same-phase branch — the cross-phase branch
deliberately stops using anchors, which is what closes them there:

1. A completion that records no new event AND does not re-write the marker leaves
   its anchor equal to the note's, and reads as a pass. Nothing on disk
   distinguishes it from a step that legitimately did nothing new.
2. **The strengthening is inert until each phase completes once after the anchor
   ships for it.** `event_at` is what opens the clock check, and only completions
   recorded from then on carry it; an entry without one answers on the run id
   alone rather than across two clocks. On a repo whose latest entry for a phase
   predates the change, that phase falls back exactly as before. It decays
   per-phase, not all at once, and `adopt`'s `config_writer.py` REPLACES the
   whole run config with anchorless entries, so a re-adopt resets it. That is a
   deliberate no-op-until-used design, not an assumption that the gate is already
   active. `--preserve-canon-marker` on F11 widens the window while a phase is
   still anchorless: run A's marker survives into run B until B's own F5b, where
   it used to be deleted (which is the point — see AC-(E) — but it is a longer
   window than before).

`iterate` was a **third** bound until it0-followup-anchor-prose: F5c stamped no
anchor at all, so its clock check could never run and an in-place F5c re-run
without a matching F5b escaped the run-id branch permanently. F5c stamps one now,
so that bound decays with the ledger like every other phase's rather than
standing forever.

**Ordering.** The canon block runs `record_event.py`, then the marker, then the
completion producer, then `orchestrator update-step` (which runs the validators),
so the record is current when C3 reads it and C1 is what gives the marker an
anchor at all. Two exceptions, both real:

- **`build`'s split-level closure contains no `record_event`** — C1 runs per
  SECTION (`section-state.md`), not in the closure. The split's anchor is
  therefore whatever its sections last recorded.
- **`iterate` inverts the order**: `finalize_bundle.py` runs F5c (the ledger)
  BEFORE F5b (the marker). Not observable in the bundled path since both run in
  one call, but F5c and F5b in separate turns — or an F5b abort — leaves the
  ledger a run ahead of the marker, and C3 then correctly reports the note as
  being from an earlier iterate run. The inversion is also why the anchor cannot
  produce a false positive on a correct run: F5c reads the event log before F5b
  records the run's own `work_completed`, so the marker is stamped from a log
  that has moved on and is never OLDER than the ledger entry. An F5c re-run
  *after* F5b is the case that now fails — which is the point.

`test_canon_marker_write_contract.py` guards the FLAGS on every invocation, not
this ordering.

**Applicability.** `security`, `compliance` and `adopt` write no canon
marker, so C3 reports an explicit SKIP for them rather than a permanent
warning — the Stop-hook canon runner invokes C3 for every phase in
`PLUGIN_TO_PHASE`. The producing set is `C3_CANON_PHASES`
(`tools/verifiers/handoff_phase_canon.py`), kept aligned with
`PLUGIN_TO_PHASE` by a two-direction drift test.

**Mid-phase handoffs must not erase the marker.** `build` Step 11 writes a
mid-split handoff to the same tracked path without `--canon-marker`; it
passes `--preserve-canon-marker` so the split-level marker survives.
Preservation fires only for a write that never *asked* for a marker — not
for a degraded `--canon-marker` write whose `SHIPWRIGHT_RUN_ID` was unset,
which would come back carrying the previous run's marker. The preserved
marker also keeps the Stop hook's regeneration skip in force for the rest
of the split; that is intended, since Step 11 rewrote the body itself and
the skip is protecting the fresher of the two files.

### C4 Skip Criteria — Who Gets an ADR

ADRs are for **actual architectural decisions**, not routine phase
events. C4 applies to:

- `iterate` — the canonical source of architectural decisions
- `project` — initial architecture choices and constraint capture
- `plan` — planning decisions that constrain build
- `build` — per-section decisions (existing behaviour)

C4 is **skipped** for:

- `design` — transformation of an existing spec, not a new decision
- `test` — execution, not a decision
- `changelog` — a release event, not a decision
- `deploy` — an operational event, not a decision
- `compliance` — derived from other phases (detective, not productive)

### C5 Skip Criteria — User-Facing vs. Operational

C5 applies to phases whose output is visible in a product release:

- `iterate` (existing behaviour)
- `project` — category **Added**: "Project initialized: …"
- `design` — category **Added**: "UI mockups: N screens, M flows"
- `build` — category **Added**/**Changed**/**Fixed** per section,
  appended at phase-completion (not per-section)
- `deploy` — category **Changed**: "Deployed to <env>" (user visible)

C5 is **skipped** for:

- `plan` — internal, not user-visible
- `test` — execution status lives in `shipwright_test_results.json`
- `changelog` — this phase *owns* CHANGELOG prepends; writing to
  [Unreleased] would collide with the release tagging flow
- `compliance` — derived artifact, not a user-facing change

### C5 Drop-Directory Model

`check_c5_changelog_unreleased_has_phase_entry` first inspects the inline
`## [Unreleased]` → `### <category>` bullets. Projects on the
drop-directory model (`write_changelog_drop.py` / `aggregate_changelog.py`)
keep `[Unreleased]` empty between releases and stage each entry as a
`CHANGELOG-unreleased.d/<category>/<run_id>_NNN.md` file. When the inline
category sub-section is missing or carries no bullets, C5 falls back to
counting staged drop files. The count is **category-agnostic** — any
`*.md` under `CHANGELOG-unreleased.d/` (recursively, `.gitkeep` excluded):
a bug-only iterate stages only a `Fixed/` drop, so requiring a drop in the
caller's nominal category (`Added` for the iterate phase) would
re-introduce the false-negative the fallback exists to remove. `≥ 1` drop
file → PASS.

### Helper Scripts

Shipwright writes iterate-finalization artifacts through deterministic,
lock-serialised tools so every Canon caller lands in a consistent shape:

- **`shared/scripts/tools/append_iterate_entry.py`** (file-per-iterate
  refactor) — writes one `.shipwright/agent_docs/iterates/<run_id>.json` entry atomically,
  runs legacy-array → dir migration on first touch under a state-machine
  sentinel, applies 200-entry retention, quarantines invalid or duplicate
  legacy rows. Holds `shipwright_run_config.json.lock` for the full
  transaction so same-worktree concurrent finalize calls serialize.
- **`shared/scripts/tools/write_changelog_drop.py`** — writes one
  `CHANGELOG-unreleased.d/<category>/<run_id>_NNN.md` bullet per F4 call.
  **Breaking marker (Q9, unit U10):** `--breaking` (finalize-bundle:
  `changelog[].breaking: true`) names the drop `<run_id>_NNN.breaking.md`; the
  marker is in the NAME, so nothing is guessed from the text and a drop without
  it is "not breaking" exactly as before. `lib/changelog_drop_marker.py` is the
  one definition: the writer, `aggregate_changelog.py` (marked bullets lead the
  section under `### Breaking Changes`, once, not again under their category) and
  `setup-changelog.py` (which loads it by path, the plugin and `shared/scripts`
  each having a `lib`) read it; a pending marked drop raises the suggested
  version like a breaking commit (`1.2.3` to `2.0.0`, `0.x` to the next minor;
  reason `breaking change (marked drop)`, or `breaking change (pre-1.0) (marked drop)`). A re-run of `prepare` after an interrupted
  release keeps that release's version: the real `aggregate` consumed the marked drop the suggestion was counted from, so
  `release_prepare` reuses the stored version when its consumed drops include a marked one, its section is in `CHANGELOG.md`
  and its tag does not exist yet. Boundary test:
  `plugins/shipwright-changelog/tests/test_breaking_marker_boundary.py`.
  Exclusive-create via `O_EXCL` so concurrent calls can't collide on the
  same counter. **Idempotent per `(run_id, category, bullet)`**
  (iterate-2026-07-15-finalize-bundle): a re-run with identical bullet content
  returns the existing drop instead of a duplicate `_NNN` — a DIFFERENT bullet
  still gets its own counter, so multi-bullet-per-run is preserved. Same guard
  in `write_decision_drop.py` (keyed on the ADR's semantic fields, ignoring
  volatile date/commit). First-run output is byte-identical; this makes a
  whole-bundle finalize retry safe. Replaces the legacy
  `append_changelog_entry.py` for the iterate-F4 path.
- **`shared/scripts/tools/aggregate_changelog.py`** — release-time
  aggregator. Reads the drop directory, renders a Keep-a-Changelog
  versioned section, inserts it at the structural point in `CHANGELOG.md`
  (above the first existing `## [version]` heading, not above the title),
  deletes only the drop files that were actually included in the snapshot.
  Warns loudly if legacy `## [Unreleased]` bullets remain so the operator
  notices split-brain state; with `--move-unreleased` (passed only by
  `release.py aggregate`, changelog P8b Q5) a bullet under one of the six
  category headings of `[Unreleased]` moves into that category of the new
  section instead, and only the unheaded ones are warned about. **Re-runnable** (iterate-2026-07-27-changelog-
  aggregator-idempotency): the write lands before the drops are consumed, so
  an interruption in that window leaves the section written AND the drops
  pending. A re-run whose recorded section says what the drops still say
  **replaces** it (one version, exactly once) and consumes them; one that
  disagrees — a partially consumed drop set, a hand edit, or two sections
  already claiming the version — **refuses** with a non-zero exit, touching
  neither the changelog nor the drops. Structure comes from the shared
  `shared/scripts/changelog_sections.py` (top level per ADR-045), the same
  module the plugin-side writer uses.
- **`shared/scripts/tools/append_changelog_entry.py`** — still present for
  non-iterate flows that need the legacy `[Unreleased]` append path. Will
  be deprecated once all callers migrate.
- **`shared/scripts/tools/append_phase_history.py`** — atomic
  read-modify-write on `shipwright_run_config.json::phase_history[<phase>]`,
  with 50-entry retention per phase. Handles generic pipeline phases —
  `iterate` no longer flows through this file since F5c was swapped to
  `append_iterate_entry.py`.
- **`shared/scripts/tools/finalize_bundle.py`** (iterate-2026-07-15) — a
  **pure orchestrator** that drives the LLM-turn-heavy finalize steps
  F1 (`artifact_sync`), F3 (`write_decision_drop`), F4 (`write_changelog_drop`),
  F5c (`append_iterate_entry`), F5b (`finalize_iterate`) in **one** call from a
  single `--payload-file` JSON, in dependency order (F1 first → F5b last),
  aborting with the failed step's name. It writes **no** artifact itself — every
  file is produced by the same unchanged tool — so it only collapses the
  turn-taking, not what gets written. F5 (test-results), F2/F3a (agent-doc
  bullets) and F6 (commit) stay manual. Because the five tools are idempotent
  per `run_id`, a whole-bundle re-run after a fix never duplicates an artifact.
  The payload's `decision.supersedes` and `decision.kind` are required and checked
  with the rest of the payload, before any tool runs.
  Full contract: iterate skill `references/F-finalize-bundle.md`.

All helpers use `shared/scripts/lib/file_lock.py`, which wraps
`fcntl.flock` on POSIX and `msvcrt.locking` on Windows with a hard
timeout (5-second default, 10 seconds for iterate append to cover the
migration path).

### `phase_history` Schema

A new top-level field in `shipwright_run_config.json` parallel to
`iterate_history`:

```json
{
  "phase_history": {
    "project": [{"run_id": "…", "at": "…", "event_at": "…", "date": "…", "outcome": "…", "splits": N}],
    "design":  [{"run_id": "…", "at": "…", "event_at": "…", "date": "…", "screens": N, "flows": M}],
    "build":   [{"run_id": "…", "at": "…", "event_at": "…", "date": "…", "split": "…", "sections": N}]
  }
}
```

- Retention: last 50 entries per phase.
- `at` is the completion INSTANT (wall clock, ISO-8601 UTC) and `date` the same
  moment truncated to a day. `event_at` is the newest EVENT time at completion,
  stamped from `latest_event_dt` — the same function that stamps the canon
  marker's `timestamp`, and therefore **the only one of the three that Canon C3
  may compare against the marker** (see "C3 Freshness" above). All three are
  canonical and `--entry-json` may set none of them; `event_at` is omitted, not
  nulled, on a project with no events yet. Entries written before
  iterate-2026-07-27-c3-phase-history-join carry `date` alone; readers must treat
  a bare `YYYY-MM-DD` as a day, not as midnight — the fabricated instant is what
  killed the original time comparison.
- `iterate` writes to `.shipwright/agent_docs/iterates/<run_id>.json` (file-per-iterate
  refactor — richer schema: branch, spec path, tests_passed, adr). It stamps **no**
  `event_at`: the key is reserved so a caller cannot inject a fake anchor, but the
  tool does not produce one, so C3's clock check never runs for `iterate` (known
  bound 2 above). Its `date` is a full instant, unlike `phase_history`'s
  day-precision one, so it still orders correctly against another phase. The
  legacy `iterate_history` key is left empty on new projects for backward-compat
  with external readers. Not mirrored into `phase_history`, so a reader after
  "when did `iterate` last complete" must go through `lib/phase_history.py`,
  which routes each phase to its own producer.
- Phase modules fill `phase_history` starting in iterate 12.1.

#### Why two histories

Shipwright intentionally keeps `iterate_history` and `phase_history`
as separate top-level arrays in `shipwright_run_config.json`. They
track different classes of work: iterate entries are user-invoked
change sessions with a feature branch, PR, iterate spec file, and
test results; phase entries are pipeline-internal execution units
with a `phase_completed` event, canon-marker handoff, and dashboard
update. Unifying the two schemas would either drop iterate-specific
fields (branch, spec path, tests_passed) or force every phase entry
to carry null columns for iterate-only attributes. Consumers that
need a merged view should read both arrays and sort by date — the
asymmetry is the schema, not tech-debt waiting for a migration.

A consumer asking the narrower question "when did phase X last complete"
should NOT hand-roll that merge: `lib/phase_history.py::latest_completion`
routes each phase to its own record via `COMPLETION_PRODUCER` and returns one
shape. Canon C3 hard-coded the `phase_history` bucket instead, which is how
`iterate` came to be checked against a record nothing has ever written for it.

### Verifier Package Layout

```
shared/scripts/tools/
  verify_phase.py                  # Unified CLI: --phase <phase>|all
  verify_iterate_finalization.py   # Thin wrapper, same CLI as before (backwards compat)
  codex_completion_oracle.py       # Read-only run-scoped completion verdict: --project-root --phase --session [--since]
  append_changelog_entry.py        # Canon C5 write path
  append_phase_history.py          # phase_history write path
  verifiers/
    __init__.py
    common.py                      # CheckResult, readers, generic C1/C2/C4/C5, ADR F1/F2/F3
    handoff_marker.py              # Reads session_handoff.md + its canon marker. Judges nothing.
    handoff_freshness.py           # The F11 check: does the note name the run finishing NOW
    handoff_phase_canon.py         # Canon C3: did THIS phase leave the note. Takes no run id;
                                   #   joins the marker against the phase's completion record
    iterate_checks.py              # iterate finalization checks (5 @12.0 + F0.5 surface + spec-impact + no-direct-decision_log gates)
    project_checks.py              # Project phase-own + canon + phase_history   — 12.1
    design_checks.py               # Design phase-own + canon (skip C4)          — 12.2
    plan_checks.py                 # Plan phase-own + canon (skip C5) + check-plan C2/C3/C4 imports — 12.2
    plan_gate_checks.py            # The four Step-9 gates: dependency order, FR coverage,
                                   #   section->requirement trace, section quality — appended to run_plan_checks
    build_checks.py                # Build phase-own + canon hybrid + check-plan B3/B6 imports      — 12.3
    eslint_rules_check.py          # Build: the profile's architecture-rule ESLint blocks survived the
                                   #   app creation (`eslint_architecture_rules_present`; no hook change)
    test_checks.py                 # Test phase-own + canon (skip C4+C5)         — 12.4
    changelog_checks.py            # Changelog canon + git-tag/version Sonder-Checks — 12.4
    deploy_checks.py               # Deploy phase-own + canon (skip C4+C5)       — 12.4

shared/scripts/lib/
  drift_parsers.py                 # Structure/dev-block/FR/ADR pure parsers
  file_lock.py                     # Cross-platform advisory lock
  plan_manifest.py                 # SECTION_MANIFEST parser (names + declared dependencies + order rule)
  plan_section_quality.py          # Section shape + section<->requirement linkage (both directions)
  review_verdict.py                # Reviewer verdict sentinel + deterministic contradiction compare
  review_marker.py                 # external_*review_state.json shape + evaluate_review_state (one authority)
```

### Canon Coverage — Iterate 12 Final State

Matrix is **code-level coverage**, not runtime status on any given project.
Every cell is derived from a grep audit of `plugins/shipwright-<phase>/skills/<phase>/SKILL.md`
(tool call present in finalization step), `shared/scripts/tools/verifiers/<phase>_checks.py`
(check function present), and `plugins/shipwright-run/scripts/lib/phase_validators.py`'s `_VALIDATORS[<phase>]` (defined there or in `phase_validators_split.py` / `phase_validators_late.py`)
(wired through `_run_canon_checks`).

Legend: ✅ present · ⏭ skip by policy · n/a not applicable

| Phase | C1 event | C2 dashboard | C3 handoff | C4 ADR | C5 CHANGELOG | phase_history | Verifier module | Phase validator |
|---|---|---|---|---|---|---|---|---|
| **iterate** | ✅ F7 | ✅ F5 (`check_build_dashboard_has_run_id`, implemented 14.8) | ✅ F5/F11 | ✅ F3 | ✅ F4 | ✅ the F5c ledger, NOT `phase_history` — C3 reads it via `COMPLETION_PRODUCER` | `iterate_checks.py` + cross-artifact warnings (compliance, architecture, conventions) | `verify_iterate_finalization.py` |
| **project** | ✅ | ✅ | ✅ (canon-marker) | ✅ (Step 7) | ✅ | ✅ | `project_checks.py` | `_validate_project` |
| **design** | ✅ | ✅ | ✅ (canon-marker) | ⏭ transformation | ✅ | ✅ | `design_checks.py` + FR coverage (check-plan C1 import) | `_validate_design` |
| **plan** | ✅ | ✅ | ✅ (canon-marker) | ✅ (Step 2/5) | ⏭ internal | ✅ | `plan_checks.py` + section-manifest/FR-orphan/section-id (check-plan C2/C3/C4 imports) + `plan_gate_checks.py` (dependency order, FR coverage, section trace, section quality) | `_validate_plan` |
| **build** | ✅ per section | ✅ per section | ✅ phase-level | ✅ per section | ✅ phase-level (one bullet per section) | ✅ with `sections[]` sub-array | `build_checks.py` + B3 test-files + B6 commit-sha (check-plan imports) + `eslint_architecture_rules_present` (skipped unless the profile has an ESLint rule; error: a missing, unpaired or out-of-array block once `package.json` exists; warning: stale block, legacy `.eslintrc*` only, config code after the blocks; repair: `check_eslint_architecture_rules.py --apply`, also named in build Step 12) | `_validate_build` |
| **test** | ✅ (`phase_completed` alongside `test_run`) | ✅ | ✅ (canon-marker) | ⏭ events, not decisions | ⏭ results in `shipwright_test_results.json` | ✅ | `test_checks.py` + `check_test_results_file_fresh` | `_validate_test` |
| **changelog** | ✅ | ✅ | ✅ (canon-marker) | ⏭ process management | n/a (plugin owns prepend) | ✅ | `changelog_checks.py` + `check_git_tag_exists` + `check_changelog_version_matches_tag` Sonder-Checks | `_validate_changelog` |
| **deploy** | ✅ | ✅ | ✅ (canon-marker) | ⏭ execution | ⏭ operational history | ✅ | `deploy_checks.py` + `check_test_gate_passed` phase-own | `_validate_deploy` |
| **compliance** | n/a | n/a | n/a | n/a | n/a | n/a | (not wired — detective audit on demand) | (not a pipeline phase since v7) |

**Compliance is intentionally NOT canon-wired** (canon-level enforcement).
Plan v7 Option Z (2026-04-19) removed compliance from `PIPELINE_STEPS`
and shipped `/shipwright-compliance` as a **detective** cross-artifact
audit (`scripts/audit/run_audit.py`) — on-demand only, never blocks.
Iterate 12.5 (earlier campaign plan) was struck for the same reason.
Compliance **docs** are updated **best-effort** by:
1. The shared Stop hook (`generate_handoff_on_stop.py`) for all plugins
2. `finalize_iterate.py` (primary path for iterate)
3. `orchestrator.run_compliance_update()` (between-phase action for `/shipwright-run`)

Non-canon advisory checks (`check_compliance_reflects_run_id`,
`check_conventions_reviewed`) detect stale cross-artifacts at WARNING level.
(The dead `run_cross_artifact_checks` wrapper and the mtime-only
`check_architecture_reviewed` were removed in
iterate-2026-06-06-arch-drift-detector; architecture-doc enforcement moved to
the **canon F11 gate** `check_architecture_documented` + the **F5** content
detective.)
The `/shipwright-compliance` SKILL is **active** (v7 content replacement).
`skills/compliance/SKILL.md` now invokes `scripts/audit/run_audit.py`
for a detective audit with `--fix` / `--only` / `--format` flags. See
the `project_compliance_rebuild.md` memory entry for the ship state
and follow-up iterates (Groups A/B/D/E/G novel checks).

**F-block ADR integrity (F1/F2/F3)** runs out of `common.py` for every
phase verifier automatically. F1 (sequential ids), F2 (valid status),
F3 (supersession targets exist) are shared preventive checks ported
from the shipwright-check plan.

### Stop-Hook Conditional Skip (iterate 12.1)

The `generate_handoff_on_stop.py` PostStop hook previously regenerated
`session_handoff.md` at every turn end, overwriting any canon-marker
handoff that a phase finalization step had just written. Iterate 12.1
fixes this with a pure run-id match:

1. `generate_session_handoff.py --canon-marker --phase <phase>` writes
   YAML frontmatter containing `canon_generated: true` and
   `run_id: <SHIPWRIGHT_RUN_ID>` at the top of `session_handoff.md`.
2. `generate_handoff_on_stop.py` parses that frontmatter. If it exists
   **and** the `run_id` matches the current `SHIPWRIGHT_RUN_ID` env var,
   it skips regeneration entirely — no mtime heuristic, no clock skew
   risk, no restart race.
3. Non-canon handoffs regenerate as before. Handoffs with stale canon
   frontmatter (different run_id) also regenerate.
4. **Safe degrade:** `--canon-marker` without `SHIPWRIGHT_RUN_ID` logs
   a warning to stderr and writes the handoff WITHOUT frontmatter, so
   the Stop hook falls through to normal regeneration.

### Audit Targets for the Verifier

The canon verifier runs against **Shipwright-managed consumer projects**
(those with `shipwright_run_config.json` in `.shipwright/config/`), not against
the Shipwright monorepo itself. The monorepo root is plugin development
and intentionally has no `shipwright_*_config.json`, `.shipwright/agent_docs/`, or
`build_dashboard.md`; running `verify_phase.py --project-root . --phase all`
against it will report many phase-own failures by design. The authoritative
audit is code-level (the Coverage Matrix above), plus a runtime smoke
test on `webui/` (which **is** a Shipwright-managed child project) —
ERRORs there reflect historical drift from before the canon rollout and
are not in scope for 12.6.

### Writer Audit (iterate 12.0 gate)

Every writer of `shipwright_run_config.json` uses the read-modify-write
pattern (`load_run_config` → mutate → `save_run_config`), so unknown
top-level fields like `phase_history` are preserved automatically.
Authoritative writers:

- `plugins/shipwright-run/scripts/lib/orchestrator_pkg/config_io.py` —
  `save_run_config`, called by `create_config`
  (`orchestrator_pkg/config_factory.py`, initialises `phase_history: {}`
  on fresh creation) and `update_step` (`orchestrator_pkg/step_planning.py`).
  Re-exported through `orchestrator.py` (post Campaign B5 split, 2026-05-26).

No other plugin writes this file directly.

## Branch integration (Run-ID-bearing branches)

When integrating `main` into a long-lived `iterate/<slug>` branch — or any
branch whose commit history contains a `Run-ID:` trailer — the framework
requires `git merge`, NOT `git rebase`.

```
GOOD:  git merge main          # preserves Run-ID trailer SHAs reachable
BAD:   git rebase main         # re-parents commits, drops trailer SHAs
```

Why this matters: `plugins/shipwright-compliance/scripts/audit/audit_staleness.py`
locates the last single-producer snapshot commit via
`git log --grep=Run-ID: --diff-filter=AM -- .shipwright/compliance/
.shipwright/agent_docs/` against the current branch's history. A rebase
rewrites every Run-ID commit's SHA AND, depending on the rebase strategy,
may drop merge-commit-bearing trailers entirely. The Group E audit then
reports `snapshot_unavailable` (greenfield-shaped) on a branch that had
dozens of legitimate Run-ID commits before the rebase, breaking the
single-producer guarantee from PR #78 and iterate-2026-05-27.

Operational guidance for contributors:

* Pull main into the iterate branch with `git merge --no-ff main` (or a
  plain `git merge main`). The merge commit itself does not need a
  `Run-ID:` trailer — the Run-ID-bearing commits stay reachable through
  it.
* When `gh pr merge` against the iterate branch's PR, prefer `--merge`
  or `--squash` over `--rebase`. `--rebase` on the GitHub side has the
  same trailer-drop semantics as a local rebase.
* Force-pushing a rebased history to a branch with merged Run-ID commits
  is a destructive action; restore the pre-rebase ref via
  `git reflog show iterate/<slug>` if recovery is needed.

The convention is doc-only (codified here + drift-protected by
`shared/tests/test_branch_integration_doc.py`); operators self-discipline.
A future iterate may add a programmatic `pre-rebase` guard if the doc
proves insufficient (deferred from iterate-2026-05-27 per external review
finding OpenAI #12).

## Brief package intake and Project brief mode

`/shipwright-run --brief <dir>` reads a Brief package (campaign brief-driven-run B2; layout and hash: `shared/scripts/lib/brief_package.py`). **Who reads and writes what:**

| Step | Code | Reads | Writes |
|---|---|---|---|
| Intake | `brief_intake.py` routes a directory to `brief_dir_intake.intake_dir` (sibling module, loaded by file path, ADR-045); `intake_dir` then calls `brief_intake_checks.py` | the package (`brief.md`, `visual-guidelines.md`) | nothing; the result carries `profile`/`deploy_target`/`autonomy` from `brief.json` (brief fields override derived values). **Content check (F6):** `brief.md` gets the Project phase's own check (`brief_project_mode.py check`, the same `check_capabilities` as `apply`, run in its own interpreter); issues refuse the intake as `invalid_content` (exit 3 / `write_run_config.py` exit 5), so a thin brief fails before the run starts instead of in the Project phase. **Token warning:** `warnings` lists what `visual-guidelines.md` lacks of the design kit's tokens (`--color-*` and `--font-size-*` declarations, as `--color-bg: #f6f7f9`) and every declared pair that misses a contrast rule of `tokens-contract.md`, using the design plugin's `check_brand_tokens.py` (found next to `shared`; skipped with a warning when absent). Advisory only: it never blocks |
| Intake (file / wizard brief) | `brief_intake.py` loads `brief_profile.py` (file path, ADR-045) only for a brief that can name a profile; it asks `profile_resolver.py` (project > user > bundled) | the brief; the named profile through the resolver | nothing; `profile` beats inference, an unusable name is `profile_error` + exit 3 (`profile_unusable`), a brief naming none never touches the resolver |
| `write-config` (project plugin) | `write_run_config.py --brief-dir` | the package | refuses (exit 5) before writing; then `brief_dir` + `brief_package {package_sha256, approved_by, approved_at, fixture_approval_accepted}` in `shipwright_run_config.json` |
| `write-config` (run plugin) | `brief_dir_intake.py record` right after `orchestrator.py write-config` | the package | the same two run_config keys |
| Every resume, next and apply | `single-session-resume` / `-next` / `-apply` call `orchestrator_pkg/brief_resume_guard.py` first (code-enforced; the Project-phase gate also runs `brief_package_hash`) | `brief_dir` + the recorded hash from run_config | nothing; exit 3 = hash mismatch, changed approval, or missing record |
| Every recorded gate answer | `brief_dir_intake.py verify` (agent-instructed; code enforcement deferred to U1/U2, no answer code exists yet) | the same | nothing; exit 3 as above |
| Project phase | `tools/brief_project_mode.py apply` (+ early `verify-traces` / `check-fr-names`) | `brief.md` | transcript pointer, `requirements.md`, grill-traces, `CONTEXT.md` terms |
| Project phase gate | `verifiers/brief_mode_checks.py` via `run_project_checks` (apply-path phase gate, `update-step`) | run_config `brief_dir`, `brief.md`, grill-traces, `spec.md` | `brief_evidence_anchors`, `brief_fr_names` results (no result when run_config has no `brief_dir`) |
| Design phase (B3a) | `shipwright-design` `scripts/checks/apply-brief-package.py` (run when run_config records `brief_dir`; re-verifies the hash first, exit 3 if refused) | the package (`screen-map.json`, `mockups/`, `design_system` file) and the FR rows Project minted in `spec.md` | `.shipwright/designs/uploads/` (byte-identical), `screens/NN-id.html` (Linked-FR comment injected), `visual-guidelines.md`, `design-manifest.md`, and LAST `brief-package-applied.json` (holds the verified package hash); nothing is written when any check fails, an existing upload that differs from the package (hash rule: CRLF equals LF) is never overwritten (`exists_differs`, exit 1), an existing screen is kept only when it links its minted FR ids and at least one upload of the package exists (a reset), otherwise it is refused (`pre_existing_screen`, exit 1: move that screen away); the tool also lists `foreign_existing` and `kept_existing_differs`, which the agent reports, and the tool only places the screens (mockup plus Linked-FR comment); after exit 0 the agent recomposes each screen that is still the plain mockup copy from the kit and the package tokens, as instructions only, with no tool check (`references/brief-compose.md`); a foreign screen carrying exactly the minted ids in a reset is an accepted hole, and an existing `visual-guidelines.md` is kept. Re-entry: the same hash answers `already_applied`, exit 0, writes nothing (review-loop edits to screens survive) after checking every upload is still byte-identical and every screen exists (else `applied_files_missing`, exit 1; delete the marker: the re-apply writes only the missing targets, restores a missing upload byte-identical and keeps edited screens; an upload edited by hand is restored by copying it from the package, then re-run; a missing `design-manifest.md` is rebuilt only by the marker-deleted re-apply); `design-manifest.md` is regenerated on every non-no-op apply (not on `already_applied`); any non-zero exit means STOP for the agent; a marker with a different hash is refused (exit 1, `package_changed_since_apply`); a changed package is refused by the hash check (exit 3) |
| Design phase gate (B3a) | `verifiers/brief_design_checks.py` via `run_design_checks` (`design_checks.py`; plan shared with the writer in `tools/brief_design_plan.py`) | run_config `brief_dir` or `brief_package` (either key makes it a brief run), the package (`screen-map.json`, `mockups/`), `spec.md` FR rows, `.shipwright/designs/` | `brief_design_applied` (brief runs only; no result otherwise): red unless the package still verifies (`verify_run_config`, checked BEFORE the screen-map or mockups are read), `brief-package-applied.json` holds the recorded package hash, every upload is byte-identical to the package (CRLF equals LF for text) and every mapped screen links at least the FR ids minted for its screen-map entry (the FIRST `Requirements` comment, the manifest's reading; extra ids are fine). It does NOT prove the screens came from the tool. Lifetime: the approved package stays the contract for the life of the project so a later FR or screen rename turns it red by design. It re-runs only at a later design phase gate (`phase_gate` -> `_validate_design`) or by hand (`verify_phase --phase design|all`), not in build/iterate/adopt/compliance. A package changed after the apply is refused by the tool (`package_changed_since_apply`, exit 1, nothing written); redoing an applied Design phase for a changed package is an operator-led decision deferred to a follow-up (remove `.shipwright/designs/`, re-approve, restart the run, run the tool again; nothing is copied back automatically). It does NOT prove the screens came from the tool or that the design set equals the package: foreign material in `screens/`, `uploads/` or `flows/` (the tool's `foreign_existing` list) can satisfy fr-coverage/flows |
| Design phase gate, chat-first (B3b) | `verifiers/brief_chat_checks.py` via `run_design_checks` (plan shared with the writer in `tools/brief_chat_plan.py`) | the verified package (`brief.json` `ux_shape`, `chat-map.json`, `screen-map.json`), `spec.md` FR rows, `.shipwright/designs/` | `brief_chat_first_applied` (only when `ux_shape` is `chat-first`; no result otherwise): red unless `chat-map.json` still agrees with `screen-map.json` (every chat-only capability names a screen whose requirements list its own), each such pane-state screen links the FR ids minted for them (first `Requirements` comment, extras fine) and every golden path has its flow mockup `flows/NN-<id>.html` (written by `apply-brief-package.py`, generated and standalone). The chrome gate also refuses a chat chip (`chip` / `chip-*` class) that carries `nav-item` / `topnav-link` (`design_gate_html.chip_nav_class_violations`). Prose for the agent, incl. every STOP outcome: `shipwright-design` `references/chat-first.md`. Not covered (follow-up): a chat-only capability missing from `chat-map.json` is not detectable |
| Design phase boundary baseline (FR-01.04 #11) | `shipwright-design` SKILL step B runs `lib/boundary_baseline.py --project-root` first (and `setup-design-session.py` calls the same function); `check-design-gates.py --gate boundary` reads it | `git status` of the project (the dirty set when the session starts) | `.shipwright/design-boundary-baseline.json` (commit, run = `SHIPWRIGHT_SESSION_ID`, salt, path -> salted sha256 of each already-dirty file). The boundary gate then reports only paths that are new or whose content moved since (including a baseline-dirty file restored or deleted), so output the project phase left uncommitted no longer trips it and the agent never asks to commit it. A second setup at the same commit and run keeps the original baseline (a resume cannot launder the session's own writes); when HEAD moves within the run the old entries are carried forward under the old salt; a baseline of another run (run identity is only enforced when `SHIPWRIGHT_SESSION_ID` is set), a missing or corrupt file, or a `--project-root` that is not the git top level (`not_written`, gate strict) means the old whole-tree judgment; a failed write is reported as `boundary_baseline: not_written` and the gate stays strict. The file is gitignored (the `.shipwright/*` whitelist) and sits outside `.shipwright/designs`, so wiping that directory keeps it. A dirty submodule or untracked nested repo cannot be hashed and is always reported; a subdirectory `--project-root` is never trusted (strict). Residual: the run key is the Claude session id, so a restarted session at the same HEAD records a fresh baseline (accepted, same self-attested trust level). The logic lives in `shared/scripts/lib/phase_boundary_baseline.py`; the design module binds it to its own file |
| Plan phase boundary baseline (FR-01.03 #7) | `shipwright-plan` `setup-planning-session.py` (First Actions D2, every session) records it; `check-plan-gates.py --gate boundary` reads it | the project's dirty set when the plan session starts | `.shipwright/plan-boundary-baseline-<split>.json` (one file per split), same format and rules as the design baseline (`phase_boundary_baseline.py`) plus a `scope` = the split: plan runs once per split under one run id (plan/01, build/01, plan/02), so a baseline of another split is never carried forward or trusted and each split's plan session snapshots afresh, reported as `boundary_baseline`. Files the Project, Design or an earlier split's Build phase left uncommitted no longer trip the plan gate, in every mode, so no run asks to commit them (e2e run 22: 63 such files). Without a baseline (`not_written`) the gate judges the whole dirty tree as before. Residual: a plan session resumed in a new Claude session (new session id) snapshots afresh, so its own earlier writes count as pre-existing -- the same accepted residual as the design baseline |
| Build section baseline (dev-tooling manifest check) | `shipwright-build` `setup_implementation_session.py` (every section, `boundary_baseline` in its output) records it; `record_autonomous_decision.py --kind dev-tooling --phase Build --scope <section>` reads it via `phase_boundary_baseline.path_unchanged` | the dirty set and HEAD when the section starts | `.shipwright/build-boundary-baseline-<section>.json`, same format as the plan baseline plus `manifests` (`manifest_salt`): a raw-byte fingerprint of every file that decides what an install fetches or runs (`phase_boundary_baseline.WATCHED_MANIFESTS`: `package.json`, the npm/pnpm/yarn lockfiles, `.npmrc`, `.pnpmfile.cjs`, `pnpm-workspace.yaml`, `.yarnrc(.yml)`; `pyproject.toml`, `uv.lock`, `uv.toml`, `setup.py`, `setup.cfg`), taken at the section start whether dirty or not. No git filter is involved (CRLF checkouts compare as bytes), a committed edit still differs, and the fingerprints are carried over when setup runs again for the same section, also in a new session (a resume cannot re-baseline an edited manifest; a stale carry only makes the run ask). Changed, or no baseline of this run and section (`not_written`, setup not re-run in this session, missing): the install is a question, so a manifest edited in this section cannot authorise its own install. Residual: the baseline is per section, so a manifest edited and committed in section 01 is the start state of section 02 |
| Autonomous rule decisions (e2e run 22) | `shared/scripts/tools/record_autonomous_decision.py --kind approved-links\|brief-wins\|hard-constraint\|dev-tooling` (agent-instructed: design `upload-mode.md`, build SKILL Steps 1/2, `requirement-writeback.md`; rules in `lib/autonomous_rules.py`) | run_config (`brief_package`/`autonomy`, `brief_dir`, `profile`), the package `brief.md` and `mockups/` (approved links: only after `verify_package` against the recorded hash), `.shipwright/designs/screens`/`flows`, `package.json`/`pyproject.toml` and the phase baseline (dev tooling: `--ignore-scripts`, manifest unchanged since the phase started) | one decision-log ADR per decision (approved links: once, by title); `brief-wins` and `hard-constraint` also append `KD-NN` to `.shipwright/designs/known-differences.md` (waives no screenshot-check result). Interactive run: writes nothing, exit 1 (`action: ask`) |
| Autonomous rule choices (e2e run 23) | `shared/scripts/tools/record_autonomous_choice.py --kind precedence --winner/--loser hard-requirement\|brief\|approved-screen\|plan` and `--kind routine --topic changelog-entry\|tag-uncommitted\|test-screenshots\|decision-log-entry` (agent-instructed: `phase-runner.md`) | run_config (`brief_package`/`autonomy`, `brief_dir`), the package `brief.md` (a `brief`/`hard-requirement` winner needs a quote that occurs there) | one decision-log ADR per choice (once, by title); a losing approved screen also appends a `KD-NN` known difference. A winner that does not outrank the loser, or an interactive run: nothing written, exit 1 (`action: ask`) |

The expected hash is first taken from `brief.json`, then held in run_config (outside the package). `approved_by: "fixture:<id>"` is accepted only with `SHIPWRIGHT_ACCEPT_FIXTURE_APPROVAL=1`. `update-step` is inert in a driven run; the Project checks run there through the apply-path phase gate (`single-session-apply`, enforcing by default). Brief mode adds the content checks the shape-only grill gate cannot make: empty sections and dimensions are refused when the artifacts are written, unresolved anchors and FR Names that differ from the brief fail the gate. The package hash is not re-verified by that gate; resume re-verifies in code and answers by instruction (trust on first use: the first hash comes from `brief.json` itself). Residual risk deferred to U3: the package is verified and read in place (no run-scoped snapshot, `evidence/` outside the hash), so a swap between check and read is not caught.
