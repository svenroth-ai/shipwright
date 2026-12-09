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
  source `shared/scripts/lib/gitattributes_union.py`): `merge=union` for the append logs,
  `merge=text` for the two curated agent docs (below) and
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
- One format exception (`shared/scripts/lib/fr_test_pointer.py`): a `(T)` pointer line (marker plus exactly one backticked `path::name` token) whose text equals a base line that is gone at HEAD, once the token is masked, passes I7 when the new token names a module-level test function (Python) or `it`/`test` title (TS/JS) in an eligible test file at HEAD, outside the collector's pruned directories (each lost line explains one new line, pooled over all touched specs; a token path that is absolute or climbs out with `..` never resolves, even on a Given/When/Then line). A token that does not resolve is its own finding, and a test file that could not be read at HEAD is reported as such (`could not read <path> at HEAD`); any other wording change needs Given/When/Then. Only the format is excepted: whether the test covers the requirement stays with the binding gate. Accepted limits (module docstring): any backticked `x::y` span is the token; file-only pointers without `::name` still need Given/When/Then; data-fixture directories the collector excludes by configuration are not filtered.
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

### Curated agent docs use `merge=text` in managed repos

- `.shipwright/agent_docs/architecture.md` and `conventions.md` are curated prose: not in
  `CHURN_ALLOWLIST`, never regenerated. Since agent-docs B4 nothing appends dated lines to them
  (notes go to the doc inbox; the `## …Updates` / `## Learnings` lists are closed).
- `gitattributes_union.CURATED_DOC_TEXT_PATHS` declares them `merge=text` (git's normal three-way
  merge) in the shipped template, so two branches editing one sentence **conflict**. The earlier
  `merge=union` kept both versions silently, and it only works in local merges anyway (ADR-645).
  `UNION_PATHS` stays the two JSONL logs, which keep `merge=union`.
- **Existing projects:** the self-heal (`lib.gitattributes_selfheal`, run by `setup_iterate_worktree`)
  appends a later `merge=text` line for a doc whose effective driver is absent or `union`; a later
  line wins, so the old `merge=union` line stays and is harmless. It never touches a doc the
  project set to another driver. An old dated list in such a project needs nothing more: no
  Shipwright step appends to it, so nothing can collide there.
- The heal reads the root `.gitattributes` (exact or `/`-anchored path; `-merge`, `binary` and any other driver count as the project's own choice) and asks `git check-attr merge`, so a glob rule or nested file that already gives a doc another driver is left alone. A rule in `.git/info/attributes` or a nested file that still resolves `union` after the heal can win; the heal does not fight it. A merge made from a checkout that still resolves `union` is not covered, and neither is a project that relies on `merge.default` for these two files (the explicit line overrides it). Until the plugin cache is synced, an old-cache session can re-add `union` for a project that holds only `merge=text` lines; the next new-cache heal appends `text` again (one extra commit per direction), so sync the cache right after the merge. A long-lived branch that still appends to an old dated list now gets a visible conflict, which is intended.
- This repository's `.gitattributes` holds the same two `merge=text` lines.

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
| No filter | Omit `matcher` field entirely | SessionStart, Stop |

Tool names use short form: `Bash`, `Write`, `Edit`, `Read`, `Glob`, `Grep`.

A plugin may also ship a sibling `hooks-codex/hooks.json` (same shape) for a
hook that only the Codex bundle build should register — see "Runtime-scoped
hook registration" below. Claude Code's own loader never reads it.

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
`${CLAUDE_PLUGIN_ROOT}/../../shared/scripts/hooks/capture_session_id.py`. A session therefore
receives one `SHIPWRIGHT_PLUGIN_ROOT=` line per plugin, each marked
`(install folder of shipwright-<name>)` (unmarked for a root that is no plugin folder).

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
injects up to **5 Tier-1 FAILs** as `additionalContext` (worded as information: it orders no stop
and names no override), unless `SHIPWRIGHT_PHASE_QUALITY_MODE=audit_only`. Tier-2 ids are filtered out. It emits once per event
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
  JSON file. `track_tool_calls.py` is registered nowhere; the file is a no-op kept for sessions whose
  loaded manifest still names it.
- Session id: stdin payload first, env var second (`context_cost_core.resolve_session_id`).
  Bash-invoked readers (`estimate_context_pressure.py`, on demand, measured exchange count only;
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
  `record_review_pass.py record --review-type self --status completed` or, at medium+,
  `--status not_applicable --reason-code independent-review-follows`. First wins; never blocks;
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
> project at startup: it inspects a **target** repository (the commit of a local path, or a cloned URL), prints
> or writes a Control Grade report and writes no Shipwright artifact. It reuses compliance's
> `compute_grade` and `collect_all`/`build_grade_inputs` (`engine_bridge` / `reuse_bridge`), so its
> grade equals the dashboard grade of the committed state (files git ignores count only on the dashboard).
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
| UserPromptSubmit | — | `suggest_iterate.py` | Hints at `/shipwright-iterate --type` for a code-change request; names no phase skill |

**Routing logic** (`shared/scripts/hooks/suggest_iterate.py`):

1. **Guards** — exit silently if: no `shipwright_run_config.json` in cwd, config unreadable, prompt starts with `/`, or prompt shorter than 10 characters.
2. **`status == "complete"`** → `classify_for_iterate` (wraps
   `plugins/shipwright-iterate/scripts/lib/classify_intent.py`), which classifies FEATURE / BUGFIX /
   REFACTOR and emits an `/shipwright-iterate --type` hint, or nothing.
3. **`status == "in_progress"`** → `handle_in_progress_pipeline`: the same hint once `test` is in
   the `phase_tasks[]`-derived completed set, so post-test code-change prompts are not dropped while
   `changelog`/`deploy`/`compliance` are pending. Otherwise silent.
4. **Any other status** → silent.

The hook names no phase skill.

---

## Codex Plugin Bundle

An installable Codex plugin bundle built from the same 14 `plugins/*` + `shared/` source that Claude's marketplace reads, never a hand-edited second copy (`Spec/codex-runtime-integration-spec.md` §7, `Spec/codex-plugin-execution-reliability.md`).

- **Builder:** `shared/scripts/tools/build_codex_plugin.py` (`--project-root . --out dist/codex-plugin`, gitignored output). Reads every plugin's `.claude-plugin/plugin.json`, `hooks/hooks.json`, `skills/` and `scripts/`, plus `shared/`. Emits:
  - one `.codex-plugin/plugin.json` with an inline, deduplicated hook inventory;
  - a flattened `skills/`, per-origin `origin/<plugin-name>/scripts/`, one copy of `shared/`;
  - `BUILD_MANIFEST.json` (bundled relative path → sha256);
  - a local `.agents/plugins/marketplace.json` for `codex plugin marketplace add` / `codex plugin add` during development.

  Every copied tree excludes `__pycache__`, `.venv`, `tests` and the like, so a local bytecode cache cannot make a rebuild non-deterministic.
- **Skill command paths:** `shared/scripts/tools/codex_skill_paths.py` applies the hook-command rewrite (`codex_hook_merge._rewrite_command`) to every markdown file of a bundled skill (`SKILL.md`, `references/`): `${CLAUDE_PLUGIN_ROOT}/x` becomes `${CLAUDE_PLUGIN_ROOT}/origin/<plugin-name>/x` and `${CLAUDE_PLUGIN_ROOT}/../../shared/x` becomes `${CLAUDE_PLUGIN_ROOT}/shared/x`. It also copies each plugin's `pyproject.toml` and `uv.lock` to `origin/<plugin-name>/`, so `uv run --project "${CLAUDE_PLUGIN_ROOT}/origin/<plugin-name>"` finds its project. Guard: `shared/scripts/tools/tests/test_build_codex_skill_paths.py` (every concrete path in a bundled skill resolves inside the bundle; the grade skill's own line runs from the bundle). Running a skill command from an installed bundle makes `uv` create a `.venv` under `origin/<plugin-name>/`, which `verify_codex_plugin_bundle.py` reports as undeclared on that tree, so verify only a bundle nobody has run a skill from. Open assumption: the rewritten lines keep the variable `${CLAUDE_PLUGIN_ROOT}`; that Codex exports it to the shell that runs a skill command (as it does for plugin hooks) is not verified by a live Codex run, and only skill lines that use that variable are covered (the `{plugin_root}` and `SHIPWRIGHT_PLUGIN_ROOT` shapes are not).
- **Hook merge:** `shared/scripts/tools/codex_hook_inventory.py` (dedup and ordering policy) + `codex_hook_merge.py` (rewrite and order-merge primitives). Hooks group by `(event, matcher)`, then by the invoked script's plugin-relative path (so `run_if_cache_ready.py`, registered in every plugin, keys the same across origins). Within a key the invocation prefix (interpreter + flags before the script) must match across contributors, else `BundleCollisionError`; when it matches, trailing arguments are **unioned** (deduped, stable order), because under Claude a session already receives every installed plugin's list.
- **Ordering:** `build_hook_inventory` preserves the order of one dispatcher's trailing arguments and, separately, of the distinct hook entries within one `(event, matcher)` bucket across plugins (`_merge_preserving_order`, applied twice). The merged Stop chain matches the invariant in `shared/tests/test_audit_compliance_on_stop_wiring.py` (`iterate_stop_finalize.py` < `audit_phase_quality_on_stop.py` < `audit_compliance_on_stop.py` < ... < `aggregate_triage_on_stop.py`).
- **Drift verifier:** `shared/scripts/tools/verify_codex_plugin_bundle.py` (`--project-root . --bundle-dir dist/codex-plugin`) rebuilds into a throwaway directory and diffs file hashes against the live bundle; it never trusts the live `BUILD_MANIFEST.json`. Reports **stale** (hash differs), **missing** (rebuild has a file the live bundle lacks) and **undeclared** (live bundle has a file a rebuild would not produce: hand-edit or path escape).
- **Plugin-root resolution:** `shared/scripts/lib/plugin_root.py` lets a hook body run unmodified from Claude's cache or this bundle (see "Shared Hook: capture_session_id.py").
- **Plugin-bundled hooks do not execute.** Codex CLI does not run a plugin bundle's `hooks` key, silently: no error, log or `codex doctor` diagnostic ([openai/codex#16430](https://github.com/openai/codex/issues/16430), [openai/codex#39895](https://github.com/openai/codex/issues/39895)). The merged inventory is what the config-layer shim below reads.

---

## Codex Hooks Config-Layer Shim

Codex runs hooks only from a config-layer file: `~/.codex/hooks.json` (global) or `<project>/.codex/hooks.json` (project-local, only when that `.codex/` layer is trusted).

- **Global, not project-local.** Constraint `C-02` forbids installing anything into a project's own settings, and Codex project trust is keyed by absolute path, so every fresh `.worktrees/<slug>` would need a new grant. Global hooks need no trust. Every Shipwright hook script no-ops outside a Shipwright project (`.shipwright/` presence guard).
- **Sync command:** `uv run shared/scripts/tools/codex_hooks_sync.py [--bundle-root <path>] [--codex-home <path>] [--yes]` (defaults: the resolved plugin root and `~/.codex`). Merges the bundle's `hooks` key additively into `~/.codex/hooks.json`. Before writing it prints the bundle root and the exact events and commands and asks for `y`/`N`, because bundle-root resolution verifies shape, not authenticity. `--yes` skips the prompt (scripted and test use; an automated caller may pass it only after establishing that trust another way). Run manually.
- **Launcher scripts, not inline commands.** On Windows Codex runs a hook `command` via `cmd.exe /C` with one extra quote pair around the whole string, so a command with its own quoted paths fails silently. The sync tool writes one launcher per hook handler (`.cmd` on Windows, executable `.sh` on POSIX) into `~/.codex/shipwright-hooks/` and puts only that launcher's path, with no arguments, into `hooks.json`: bare, with no quotes of its own, on Windows (Codex's wrap supplies the one pair, safe with spaces), `shlex`-quoted on POSIX.
- **Ownership and idempotency.** A `hooks.json` entry is Shipwright's exactly when its command resolves inside `~/.codex/shipwright-hooks/`. Each run removes all such entries and regenerates the launcher directory; entries added by the operator or another tool stay. The sidecar `~/.codex/.shipwright-hooks-managed.json` is a readable record only.
- **Environment.** A config-layer hook receives no environment injection (no `PLUGIN_ROOT`, `PLUGIN_DATA` or `CLAUDE_PLUGIN_ROOT`), so the sync tool rewrites every `${CLAUDE_PLUGIN_ROOT}` to the bundle's absolute path. The one variable `codex_hooks_launcher.py` sets, before the real invocation, is `SHIPWRIGHT_PLUGIN_ROOT=<bundle_root>` (`set "..."` on Windows; assign, `export`, `exec` lines on POSIX, value `shlex.quote()`d), which `resolve_plugin_root()` checks first. Codex clears the hook's environment, so nothing ambient leaks either way.
- **macOS, not proven:** Codex runs `$SHELL -lc`, a login shell that sources `.zprofile`/`.zlogin` but not `.zshrc`; a hook relying on `PATH` entries set only in `.zshrc` (Homebrew, pyenv, nvm) could fail with "command not found".

---

## Codex Activation Protocol

The contract between two Codex-only hooks registered in `plugins/shipwright-iterate/hooks-codex/hooks.json` (never read by Claude Code): `codex_activation_mint.py` (`UserPromptSubmit`) and `codex_pretooluse_gate.py` (`PreToolUse`, catch-all matcher). Per-script behavior: Hooks Registry, `### shipwright-iterate`.

- **Coarse runtime pre-check.** Both hooks no-op unless `is_codex_runtime()` (`shared/scripts/lib/codex_runtime.py`) is true: it resolves the plugin root (`SHIPWRIGHT_PLUGIN_ROOT` > `CLAUDE_PLUGIN_ROOT` > `PLUGIN_ROOT`) and requires both bundle markers (`BUILD_MANIFEST.json`, `.codex-plugin/plugin.json`) there, so an inherited `PLUGIN_ROOT` cannot arm anything. It answers "is this a Codex bundle", not "is this the armed session": every Codex session on the machine passes it.
- **Per-session gate: the activation record** (`shared/scripts/lib/codex_activation_record.py`): keyed on `session_id`/`turn_id`/`cwd`/`generation`/`expiry`, one JSON file per `session_id` under `.shipwright/runtime/codex-activation/` (gitignored) plus a sibling `.consumed` marker.
  - `mint()` is exclusive-create (`os.O_CREAT | O_EXCL`): the session's FIRST `UserPromptSubmit` decides `armed: true` (the prompt matched the envelope grammar) or `armed: false`; later prompts are no-ops.
  - `cwd` is normalised through `shared/scripts/lib/git_base.main_repo_root`, so worktree and main-repo spellings cannot split state.
  - `consume()` is a separate exclusive-create of `.consumed`: a one-time claim by `codex_pretooluse_gate.py`.
  - **Fail-open:** absent, expired, corrupt, schema-mismatched or cwd-mismatched all mean unarmed; never an exception or a deny.
- **Envelope grammar** (`shared/scripts/lib/codex_envelope_grammar.py`): a closed, ASCII, single-line format that `shared/scripts/tools/codex_activation_helper.py` puts into the first prompt: `[SHIPWRIGHT-CODEX-ACTIVATE-v1|skill_id=<id>|args_b64=<base64url-json>]`. `parse()` never raises and rejects two or more matches (same as no match). `compose()` and `parse()` share one module.
- **Unarmed launch is visible.** In an unarmed session the first eligible `PreToolUse` call returns `permissionDecision: "allow"` with a `permissionDecisionReason` saying the mandatory setup step will not be enforced; once per session, then silent. (`SessionStart` runs before the mint, so it cannot do this.)
- **Allow/deny matrix** (armed and not yet settled):
  - a `Bash`-class call is tokenised (`shlex`) and basename-matched against `setup_iterate_worktree.py`: one segment, or an `&&`/`;` chain whose every earlier segment is a bare `cd <path>` and whose last matches; any `|` or `||` denies;
  - any other or unknown local tool class **denies**;
  - a matching call consumes the settle flag and allows; anything else consumes and denies, with the runnable setup command in the reason;
  - once settled, every later call allows.

  Scope: local function tools only (Codex's hosted tools bypass `PreToolUse`). Basename-only matching, with no check of the script's location, is an accepted residual risk.
- **Threat model: cooperative enforcement, not a security boundary.** A process with shell access in the workspace can write the state files itself. The guarantee is that a forgetful session cannot silently skip the worktree setup.
- **Reach under Codex is wider:** the bundle writes one global `~/.codex/hooks.json`, so a hook fires for every matching call in every Codex session on the machine, including unrelated repos.
- **Runtime-scoped hook registration:** a plugin may ship `hooks-codex/hooks.json` (same `{"hooks": {...}}` shape), read only by the Codex bundle build (`codex_hook_inventory.py::_load_hooks`), never by Claude Code. Use it only for a hook that is useful under Codex alone (such as `codex_pretooluse_gate.py`); a hook useful under both stays in `hooks/hooks.json`.
- **Not built:** a Stop-gated finalization-enforcement hook for Codex. `iterate_stop_finalize.py` repairs and `codex_completion_oracle.py` detects; no hook blocks a turn for it.

---

## Finalization claim checks (F11 extension point)

Gates that make finalization enforce a documented claim register in `shared/scripts/tools/verifiers/_finalization_claims.py` (`CLAIM_CHECKS`, ordered); `shared/scripts/tools/verifiers/iterate_checks.py` (historical F11 list, at its size cap) splices them in once in `run_all_checks` via `run_claim_checks`.

- A check that raises reads RED under its module's `CHECK_NAME` (`SystemExit` included; only `KeyboardInterrupt` propagates).
- Each gate keeps its code in its own `verifiers/<name>.py` and must **never import `iterate_checks`** (circular).
- Adding a gate: write the check, append it to `CLAIM_CHECKS`, add one table row here. `shared/tests/test_finalization_claims_registry.py` fails in both directions between table and registry.

<!-- claim-checks:start -->
| Check | Module (`verifiers/`) | Enforces | Severity |
|---|---|---|---|
| `check_exemption_record` | `exemption_record_check.py` | shape of the F5c `exemptions` block | error |
| `check_test_tag_binding` | `tag_binding_gate.py` | every added or edited test names its requirement | STOP |
| `check_classed_set_ratchet` | `classed_set_ratchet.py` | the set of declared-class tests changes only with a recorded reason per test | STOP |
| `check_cascade_trigger` | `cascade_trigger.py` | the code review ran when a small run triggers it | error |
| `check_affected_acs_declared` | `affected_acs_check.py` | runtime changes declare their ACs | warning |
| `check_plan_stub_recorded` | `plan_stub_check.py` | the run left a plan stub | warning |
| `check_pre_build_ac_recorded` | `pre_build_ac_check.py` | observable changes recorded their AC promise | warning |
| `check_post_build_ac_review` | `post_build_ac_check.py` | frozen ACs were reviewed against the code | warning |
| `check_events_integrity` | `events_integrity_check.py` | event folders are add-only | error |
| `check_intent_confirmation` | `intent_confirmation_check.py` | confirmed intent is backed by a record | error |
| `check_findings_closed` | `findings_closed_check.py` | campaign findings carry a disposition | warning |
| `check_frozen_authority` | `frozen_authority.py` | frozen-file changes carry a resolving authority | error |
<!-- claim-checks:end -->

"Warning" rows are advisory (strict-exempt): never an error, a hold or a crash.

### `check_exemption_record`

The F5c entry's `exemptions` block: `count` == `len(items)`, every item a path-safe `scope` plus a `reason_code` from an exemption family in `shared/scripts/lib/reason_codes.py` (today only `test_exemption`). Absent block = legacy, SKIPPED.

### `check_test_tag_binding`

Regenerates base and head manifests through the compliance `test_links` collector (`_layer_coverage_regen`, memoised with the removal gate). Runs at every complexity; every infrastructure gap STOPs with a remediation, a non-git project included (no SKIP).

- **STOPs on:** an untagged added test, a stripped tag, an edited legacy untagged test (hard, no deferral: tag it with the requirement it exercises, or mint or extend a requirement in the same run), a new malformed or unresolvable tag, a per-diff exemption.
- **Passes:** a move with an unchanged body, a docstring or comment-only edit, an added parametrize case.
- **Exemptions:** per-test `test_exemption` items (`fixture-or-helper`, `mechanical-refactor`) are verified, not trusted.
- **Lost links (`_tag_binding_lost_links.py`):** every (test, requirement) link present at the merge-base and absent at head is listed as a `<file>::<test>::FR-xx.yy` line in the result detail ("lost links:"), which is what F11 prints, every one and never cut (`data["lost_links"]` carries the same list for programmatic callers; nothing in F11 reads it), whether the test became untagged, swapped FR-A for FR-B, dropped one of two tags or was deleted. A lost link passes only as a **move** (a test new at head with the same normalised body, the same requirement and at least the same criteria; one head link pays for one lost link) or with BOTH records for its exact line: the author's `tag-misfit` exemption in the F5c entry and the code-reviewer's `accept` in `reviews.json` (`reviews.code.misfit_verdicts`, kind `verdict`, written by `shared/scripts/tools/record_misfit_pass.py verdict`; re-recording the code row replaces its `misfit_verdicts`, so take them from the reviewer's new reply). A `refuse`, a missing verdict, two conflicting entries, a row not recorded from `code-reviewer`, or a `reviewed_commit` that is not the head or an ancestor with only non-code changes since: hard finding (`lost-link`, `bad-misfit-record`). An accepted `tag-misfit` lifts `tag-removed` for that test. Coverage is checked at requirement and criterion level: a unit the loss leaves without another linked test at head fails (`lost-link-uncovered`) unless the operator recorded it (`record_misfit_pass.py operator --decision deliberately-uncovered=<FR[/ACnn]>`, stored as `operator_records`, bound to a commit like a verdict). A change that loses more than `tag_binding.lost_link_share_max` of `shared/config/conventions.json` (0.10; one counting rule: numerator = every lost (test, requirement) link counted as 1 plus the live criterion tags it carried (deleted, swapped and reclassified infrastructure tests included), plus 1 for each criterion tag dropped from a kept link; denominator = all merge-base (test, requirement) links of real tests PLUS every criterion tag those links carry, per change; equal passes; there is no minimum count, so 2 lost of 4 links is above the share and needs the record) needs `--decision lost-link-share=change`. A criterion tag dropped while the requirement tag stays is a lost link of its own (`<file>::<test>::FR-xx.yy/ACnn`) with the same two records. A criterion is alive when a head test carries it or the head spec still writes it, so one whose last test went is seen. Links of a test reclassified by the infrastructure pass are listed and counted but judged by that pass; links of a file the diff did not touch and of a requirement retired at head (node `status: removed`; the removal gate owns it) are not counted; a change to the collector's own scope (test roots, excluded folders, fold-map) is not seen by this pass. A deleted tagged test therefore needs a `tag-misfit` record. Residual risk (operator decision of 9 December 2026, option A): a verdict is as trustworthy as the existing 3f-bis attestation of the code review row it is bound to (`recorded_by` + commit binding) and carries no separate source check; a real source check (signature or operator-only confirmation) is a separate unit; an operator record carries only the commit binding (no code can tell an operator from the iterating agent), which is why every honoured one is printed in the F11 result as a warning.
- **Declared classes (`_tag_binding_infra.py`, `_tag_binding_infra_pass.py`, `lib/test_class_marks.py`):** a test that proves no requirement declares ONE shipped class - Python `@pytest.mark.covers_none("<class>")`, TS/JS `// @covers-none <class>`; it never counts toward coverage. Three inputs, three different trust levels:
  - **Vocabulary** `shared/config/test_classes.json` (`tooling`, `infra`): read from the installed plugin root, never from the project; a missing or malformed file is a hard `cannot enforce` failure, never an empty vocabulary. A class is declarable only while its rule is implemented in code for Python, TypeScript and JavaScript (`lib.test_class_marks.RULES`; both classes use `no-requirement-link`: no requirement tag in reach, no manifest link); an unknown class or one whose rule cannot be evaluated is refused. `browser` and `module` are not classes (no rule checkable in all three languages exists).
  - **Repo catalog** `.shipwright/config/shipwright_test_classes.json` (`{"version": 1, "files": {"<exact repo-relative test file>": ["<class>", ...]}}`; CODEOWNERS-guarded): read at the merge-base only. Exact paths, no globs, `..`, backslash or absolute path; a catalog can only name shipped classes (anything else is `cannot enforce`) and cannot redefine a rule. A repo with no catalog at its merge-base counts as empty. An entry added in the same change grants nothing: the marker is ignored, the test keeps its `untagged-added` finding, and the result adds a warning that says the entry is new in this change (a warning alone never satisfies the gate). A head catalog that names a refused class fails the gate (`cannot enforce`) so that entry never reaches main (a malformed head catalog only WARNs and grants nothing); a refused class already in the merge-base catalog is dropped with a WARNING instead, so the repair change can pass; an entry added in this change for a file that does not exist at head WARNs. Migration: ONLY on the one change that introduces this path (the merge-base has no new catalog, head has one and no longer holds the pre-S1b list `shared/config/infra_test_paths.json`) that list at the merge-base is the base, each entry allowing `tooling` and `infra`; in every other case the old path grants nothing, and once the new path exists at the merge-base it is not consulted.
  - **Marker grammar** (per test, never inherited): Python - exactly `pytest.mark.covers_none("<class>")`, one string literal, on the function or its class, or in a literal module/class `pytestmark` (a test added beside a module-level or class-level `pytestmark` needs its own; a `covers_none` DECORATOR on a class counts as the test's own, so a test added to that class needs none); TS (`.ts .tsx .mts .cts`) and JS (`.js .jsx .mjs .cjs`) - a line comment `// @covers-none <class>` (one `[a-z][a-z0-9-]*` word, nothing after it) on the line directly above one `test(`/`it(` declaration or on its own line, never from a `describe` (known limits: a one-line `describe(..., () => { test(...) })` under a marker attaches to its inner test, and a marker line inside a multi-line template literal is read as a marker); text inside a string literal is no marker. A block-comment form, a missing or extra word, two markers for one declaration, a blank line between marker and test are invalid (`bad-infra-class` when the test carries the marker in a listed file); a marker next to no declaration classes nothing and WARNs.
  - **Verdict:** in a catalog file every same-named test carries the same marker and none carries a requirement tag or manifest link (`bad-infra-class`, also outside the catalog); a class the catalog does not allow for that file, an unknown or unevaluable class, or an invalid marker is `bad-infra-class`. A test tagged at base that gains the marker is accepted only while every requirement and criterion it carried keeps another linked test, and WARNs with the dropped tag. The summary counts `N infrastructure-classed`. `_tag_binding_infra.class_marks` returns the one `ClassMarks` object for a test of any language (what a marker SAYS); what is HONOURED is the pass's `InfraResult.classed`, which comes out of the one rule `_tag_binding_infra_pass.classify` (the gate runs it over the tests of the changed files; `_tag_binding_class_set.class_set` runs the same function over every test of a marker-bearing file for the ratchet below and the traceability output), never raw `ClassMarks`. The catalog-change warnings are listed first, never cut. Accepted residuals, disclosed: the merge-base is the one `_layer_coverage_regen._merge_base` finds (a fix round after a push can resolve it to the PR's own pushed tip when `origin/HEAD` is unset - true of every diff gate); the legacy-list migration is generic (any repo with a list at the old path that migrates gets those paths granted both classes once); in the monorepo the vocabulary is read from the running tree (CODEOWNERS guards `shared/config/test_classes.json`); a marker on a line that starts several tests is refused.
- **WARNs on:** a new tag outside the run's `affected_frs`/`new_frs` (with no `work_completed` event, that the check did not run); a `// @covers` comment that reaches no test or describe (`unbound-covers-comment`, never a finding; audit D-orphan words it apart from malformed tags and does not fail on it); an untagged test newly collected in an untouched file; same-named siblings that all carry the same tags.

### `check_classed_set_ratchet`

S1c half of the declared classes (a repo adopts the S1b markers only together with this check): the SET of classed tests may change only with a written reason per test. ERROR-level STOP at every complexity; every infrastructure gap (no git, no merge-base, an unreadable or corrupt baseline, a missing vocabulary) is a failure, never a SKIP. A repo with no classed test and no baseline passes silently.

- **Reads:** the honoured set (`_tag_binding_class_set.class_set`, the gate's own `classify` over every test of a file that carries a marker, the merge-base manifest, the changed paths and the body digests, so a stand-in correction is judged exactly as `check_test_tag_binding` judges it), and `.shipwright/config/shipwright_classed_tests_baseline.json` at the merge-base and at the commit (CODEOWNERS-guarded). The baseline is `{"version": 1, "classed": {"<file>::<test name>": {"class", "reason"}}, "moves": [{"from", "to", "reason"}], "retired": {"<id>": {"reason"}}}`; ids carry the path, so a test that changes file or name is a rename, never a quiet survivor. A blank reason, a wrong shape or an unreadable file is refused (it never reads as empty).
- **Rule (`_classed_baseline.judge`):** the head baseline lists exactly the honoured set with the honoured class (a classed test that is not listed, or a listed one that is no longer classed, fails); a pure addition needs its entry with a reason (shown as a warning); a pure removal needs a `retired` record; a rename is a `move` from the old id to the new one (same class); one change that retires an id AND adds a non-move id is a swap and fails (retire in one change, class in another); a class change for an id needs a rewritten reason. Only what differs between the two baselines is judged; earlier `moves` and `retired` records stay as history and may be pruned. Every problem is listed, none cut (`data["problems"]`, `data["classed"]` carry the same lists).
- **Trust level (operator decision 9 December 2026):** the baseline and its reasons are as trustworthy as the 3f-bis attestation of the review that accepted the change; there is no signature scheme.
- **Traceability output:** `.shipwright/compliance/test-traceability.json` gains an optional top-level `classed_tests` (`{"<class>": ["<test id>", ...]}`, in `traceability_schema.json`), omitted when no test is classed. `generate_file` fills it from `tools/verifiers/_tag_binding_class_report.tree_class_report` (loaded by `collectors/_classed_report.py` with the plugin's own `lib`/`scripts` set aside, so the plugin imports the shared contract surface and no other plugin): the SAME pass as the gate, catalog at the merge-base (HEAD itself on a tree at rest), merge-base manifest regenerated on a branch. A honoured test is listed under its class, under no requirement and no longer among `untagged_tests`; a test the gate refuses stays untagged. The manifests F11 regenerates are built without it. A requirement whose last tagged test is removed shows no test and coverage `MISSING` per layer (the manifest's word for uncovered). A missing shipped vocabulary, an unresolvable merge-base (no default-branch ref) or an unreadable catalog report nothing classed (stderr line) instead of stopping the regeneration. The head side is the working tree, so an uncommitted marker edit is judged without its diff and a warning says so; F11 judges the commit. A repo whose tests declare no class pays nothing (no git call, no vocabulary read). Stated limits: the ratchet judges every marker-bearing file against the merge-base catalog, so a catalog entry removed in one change shows in the ratchet of the NEXT change (which must record the retirement); and a baseline file that is malformed at the merge-base fails closed for later changes until a human repairs it on the default branch (the file is CODEOWNERS-guarded).

### `check_cascade_trigger`

Applies at `small` (a missing complexity is in scope; the plan's higher complexity wins; medium+ and explicit trivial are SKIPPED).

- **Triggered by** a risk flag (session plan, Step 3.4 record, the F5c entry's `risk_flags`, or `cross_component` / CI paths recomputed from the diff; a run with none of the three recordings counts as triggered), or by more than 100 changed lines (`shared/scripts/lib/review_diff_threshold.py`: added+removed against the merge-base, finalization records excluded, exactly 100 does not trigger; a rebase-merged PR already on the trunk is measured over all its `Run-ID:` commits, a squash-merged one by its tip). An unmeasurable diff (including a trunk tip no remote trunk ref contains) or an unreadable flag source counts as triggered.
- **Then the `code` review row** must be `completed` with evidence, or `not_run` with `reason_code` `unavailable` / `delegated-to-orchestrator` / `user-opt-out` (allowlist; `not_applicable` refused).

### `check_affected_acs_declared`

A feature/change/bug iterate whose diff touches a runtime path (`plugins/**`, `shared/**` except directories named `tests/` and `docs/`; SKILL.md, prompts, glossary and other markdown there count; `shared/scripts/lib/affected_acs_gate.py`) carries on its `work_completed` event either `affected_acs` (non-empty list of AC ids changed, implemented or checked unchanged, each with one line why the promise holds) or `catalog_gap: true` with `catalog_gap_fr`. Presence only. A missing declaration, or a `catalog_gap` closed by neither `catalog_gap_acs` (the AC was written or folded) nor `catalog_gap_reason: "how-only"` (`gap_closed`), WARNs (the recorded event cannot be rewritten). SKIPPED: no event, another intent, no runtime path, blind branch view. `shared/scripts/tools/affected_acs_replay.py` replays the rule over the last N iterates.

### `check_plan_stub_recorded`

A feature/change/bug iterate (any project, any paths) leaves a plan stub (`shared/scripts/lib/spec_chain.py`: goal = WHAT, reason = WHY, reference; one line when tiny; plus the affected ACs or the gap's FR when it changes an AC or declares `catalog_gap`) named on its `work_completed` event as `plan_path`. Write it with `shared/scripts/tools/write_plan_stub.py`; F5b stamps `plan_path` when `.shipwright/planning/iterate/<run_id>/plan.md` exists. Structure only (a `Goal:` and a `Reason:` line). SKIPPED: no event or another intent. `shared/scripts/tools/spec_chain_cli.py` answers `lookup --ac` / `--fr` (which runs, plans and PRs shaped an AC), `coverage` and `replay`.

### `check_pre_build_ac_recorded`

An iterate of ANY intent whose COMMITTED diff changes observable behaviour recorded the AC it promises. Procedure: iterate `references/path-a-feature.md` Step 2a. Not a PR check.

**Observable** is computed by `shared/scripts/lib/ac_surface.py`, fail-closed: only docs and test roots at the repo or plugin root, ledgers, and blank-line or full-line-comment hunks (per-hunk ordered compare, the file's own comment syntax, never inside a Python string) are not observable; unknown extensions and `.shipwright/profiles/` are; a rename across the boundary counts.

**The decision tool** `shared/scripts/tools/ac_decision.py`:

- requires `--base-ref` (resolved to merge-base) and reads the catalog there in every shape the product writes (`shared/scripts/lib/ac_catalog.py`). No spec.md, or any spec with text but no readable FR, is SKIPPED (never asked, refused or held);
- refuses wording failures and an `add` of an existing id;
- asks the operator ONLY for a changed or removed AC, a new AC with no single owner, or a `new_fr` area; the rest is auto/exempt/restore/unchanged, counted separately and listed in the PR body;
- `--run-id` must be a plain id (`is_safe_run_id` in `shared/scripts/lib/ac_mode.py`); `decided.json` carries `run_id` and `bind_id`, and `write_plan_stub.py` refuses a file made for another run; the answers file is replaced atomically.

**Question shape** (fixed; no model rewording): intro paragraph, `Finding:` (why asked), `Part:`, the agent's AC wording unchanged, `Requirement FR-xx.yy: "<name>"` (name from the spec), `Does this fit?`, numbered options with `Don't understand, need help` ALWAYS last.

- `Part:` (`shared/scripts/lib/ac_context.py`): the spec's grouping (the table's `Area` column, else the split name, the generic `adopted` skipped), else the top-level directory of the changed paths (a container such as `plugins/` contributes its child's bare name; docs, tests, tooling and `shared` are not parts); no line when unknown.
- A model pick may add `In plain words:` (at most 12 words, code-checked by `_clean` in `shared/scripts/lib/ac_suggest.py`: no quotes, brackets, code or ids). A requirement that does not exist yet shows `New requirement:` (drafted name) and `Purpose:`.
- `explain`: exit `11`, `status: explain`; the agent explains in everyday words and asks again as a NEW question (an old explain answer settles nothing). `No` (exit `2`) hands the work back to the chat. "No requirement fits, create a new one" (`again`) asks one more question showing the drafted requirement.

**Model suggestion and data egress** (`shared/scripts/lib/ac_suggest.py`): only when `OPENROUTER_API_KEY` is set and a new AC has no single owner, ONE call to `anthropic/claude-haiku-5.5` (a ZDR-namespace model is refused) through the OpenRouter transport sends the AC sentence and each requirement's id and title (no code, diff, paths or requirement text) with the fixed prompt `shared/prompts/ac_suggest.md` (the AC text is data, not instructions). The model proposes one requirement id or null, the plain line and a new-requirement draft; code checks the id exists in the base catalog. Any failure falls back to the best match by shared words, else the question says a new requirement is needed. The call is skipped when the item fails its checks, the catalog has no titles, or the 30 s budget of a decide call is spent. **Opt-outs, all fail-closed** (best match by shared words, no network): `ac_decision.model_suggest: false` or `external_review.ac_suggest: false` or `external_review.feedback_iterations: 0` in `shipwright_iterate_config.json`, `SHIPWRIGHT_AC_MODEL_SUGGEST=0`, `SHIPWRIGHT_AC_SUGGEST=0`, an operator gateway (`SHIPWRIGHT_REVIEW_GATEWAY_BASE_URL`), or an unreadable config. The record keeps `suggestion_source` (model|fallback), the id the model named, the model id and the prompt sha; the frozen AC text is always the agent's.

**Mode** (`shared/scripts/lib/ac_mode.py`): `--ac-mode`, else `SHIPWRIGHT_AC_MODE`, else `ac_decision.mode` in `shipwright_iterate_config.json`, else `auto` when unattended and `ask` otherwise; an unknown value is an error.

- `ask`: as above.
- `auto`: asks nothing; `shared/scripts/lib/ac_auto.py` takes the model's pick (else the best match, else a drafted requirement), records `mode: auto-assigned, unconfirmed: true` with a `note`, counts `counts.unconfirmed` and prints `unconfirmed_assignments` (also stderr), changed or removed ACs first. Wording is still refused.
- `off`: the tool answers `skipped` and F11 skips this check.
- Every record item carries `decided_by` and `confirmed`, written by `decide()` only: `operator`/true (asked and answered), `auto`/false (assigned or drafted under `auto`; the end list repeats them and marks a created requirement), `code`/false (decided by rule, no question).
- With `--run-id` the mode used is written to `ac-mode.json` beside the record, so F11 skips visibly (`Q1 off: mode=off (source=flag|env|config)`). The FIRST marker of a run is kept (a later `--ac-mode off` cannot silence F11), a marker at the head is trusted over environment and config, and `off` next to an AC record warns `mode off contradicts an existing record`. Without a marker an observable diff with no record still warns.

**Unattended runs** (a non-empty `SHIPWRIGHT_LOOP_UNIT_ID`, or `--autonomous`; never the worktree folder name). `answered_via` and unattended are SELF-REPORTED. `answer` signs with a per-user HMAC key and needs `SHIPWRIGHT_AC_OPERATOR_CHANNEL` when unattended: a guard against accident and casual forgery, not authentication. An ask holds ONLY its unit (`running -> held`, `record` exits 0) when `result.json` has non-empty `ac_questions` whose `question_sha256` recomputes from `bind_id` (with the campaign `--nonce`), item index, kind, original promise and the canonical options map (not the rendered text), the unit has an `attempt_id` and the loop is a sub-iterate loop; otherwise exit 3. `--sub-iterate-id` only decides whether an unattended ask carries an escalation (a standalone `--autonomous` ask exits 10 with the questions and none).

**Skips:** every `skipped` result carries `skip_reason` (`mode_off` | `base_unresolvable` | `catalog_unparsed`); an environment fault (no merge-base, shallow clone, unusable `--base-ref`) prints `status: skipped` and exits 0 (F11 still warns later). F11 also SKIPs with no event or an unseen branch, and a `work_completed` event whose `source` is not `iterate` (`Q1 did not run: source=<x>`; a campaign unit's event is always `iterate`). A stacked unit uses its own fork point.

**F11 warns on:** an exemption on an observable diff (before the build it is only a claim); restore/unchanged without a base AC; a `restore` with no test in the diff naming it; an `unchanged` with no test naming it in the diff or at the merge-base (`shared/scripts/lib/ac_base_tests.py`), or whose files do not match all observable files of the diff; wording that uses names from the committed diff; frozen text differing from the catalog; a catalog AC edited or removed that no item names; a record that differs from the base in a removing way, or whose commit is not earlier than the first code commit (in a one-commit iterate order cannot be proven); an asked decision not operator-signed in a run RECORDED unattended (attended inline answers are only counted: `counts.answered_inline`, one PR-body line).

### `check_post_build_ac_review`

An iterate whose COMMITTED `ac-record.jsonl` froze AC items has them reviewed against the built code. Not a PR check.

- **Claims:** `shared/scripts/tools/ac_claims.py build` (`shared/scripts/lib/ac_claims.py`, no model) writes `ac-claims.json` beside the record: per item `ac` (`item-N` for an exemption), `kind`, `new_text`, `old_text` (catalog at the merge-base), `decided_by`, `confirmed`, `files`, `grade` (`reject` for `operator`/`code`, `warn` for unconfirmed `auto` or unknown).
- **Reviewer input:** the claims are the OPTIONAL third input of `plugins/shipwright-build/agents/spec-reviewer.md` (without the file it behaves as before, so `/shipwright-build` is unchanged). Every review path passes it when the build printed `claims` above 0: standalone Step 8, campaign runner Step 3.7 (`campaign-step-3-7-internal-reviews.md`), the orchestrator's 3f-bis (built in the unit worktree against `origin/{default}`), and the Codex driver (`review_via_codex.py --claims-file`, role `spec` only; `codex_spec_review_schema.json` has `ac_verdicts` required-nullable, `null` without claims).
- **Record:** the reply adds `ac_verdicts[]` (`{ac, verdict: matches|diverges, diff_location, reason, weakens}`); `record_review_pass.py` copies the cleaned, bounded list onto the completed `spec` row (`shared/scripts/lib/ac_verdicts.py`; malformed entries dropped; no other review type carries it).
- **Check:** recomputes the claims from the committed record and reports each `diverges` with its cited line (reject-grade or warning), a claim with no verdict, a changed promise that `weakens`, and visibly **no AC review ran** (no `spec` row, not run, or no `ac_verdicts`; at small the cascade may not run). A `diverges` does not change the Stage-1 `verdict`; refusing a `spec` row on reject-grade items is NOT wired. A `diverges` is evidence for a person, not proof.
- **SKIPPED:** mode `off`, no event, non-iterate source, unseen branch, unreadable catalog. No record or no item passes.

### `check_events_integrity`

The branch only ADDS files under `.shipwright/events/drops/`, `.shipwright/events/archive/` and `.shipwright/events/quarantine/` (`shared/scripts/lib/events_integrity.py`, against the trunk fork point). ERROR: a modified or deleted file that exists at the merge-base, a path that is not one legal segment (traversal, hidden or overlong key), a symlink, a drop stamped with a foreign `run`. Recognised: a fold (every deleted event is in an added archive file) and a quarantine (byte-identical twin of a zero-record file that was non-ok at the base). SKIPPED when the change touches no event folder (every legacy repo), outside git, or with no trunk view.

### `check_intent_confirmation`

Every `confirmed` element of the COMMITTED `.shipwright/planning/intent.md` is backed by its latest record in `.shipwright/intent-confirmations.d/*.jsonl` (`evaluate` in `shared/scripts/lib/intent_confirmation_rule.py`): hook-written (`writer`, intact chain per file), `verified` (or digest-only with the file's digest), an accept, with an element hash equal to the committed text. `assumption` needs no record. See constitution `never-intent-self-confirm`.

- An `edit` is resolved by any later verified accept of the final text. An unticked multi-select candidate must be gone from the file, whatever its status.
- **Changing confirmed text** (`evaluate_change`): an element `confirmed` at the merge-base that the branch reworded or demoted needs the branch's latest record to accept the new text (a demotion: a reject of it); a removal is backed only by an unticked non-goal candidate with the removed text's hash; deleting the file removes every element; an unparseable merge-base `intent.md` is cannot-verify.
- An unparseable `intent.md` is an ERROR, never clean. A record left out of the commit reds even when the branch touches neither file; a record git ignores is named as gitignored; a git read failure is never reported as "not in the commit".
- SKIPPED unless the branch changes `intent.md` or a record file. Tamper-evident, not tamper-proof: a hand-written line is visible, a scripted forgery through the library is not detectable.

### `check_findings_closed`

A campaign `.shipwright/planning/campaigns/*-FINDINGS.md` the branch changed still holds findings (`D<n>` rows or bullets, `F-<nn>`/`W-<nn>`) with no well-formed `Disposition:` line, read from the committed bytes (`analyse` in `shared/scripts/lib/findings_disposition.py`, the same reader as `shared/scripts/checks/check_findings_closed.py`). SKIPPED unless the branch changes such a file. The conversion generator's final report blocks on the same. Format: `docs/plugin-conversion-rules.md`, "Findings disposition format".

### `check_frozen_authority`

Rules and the four kinds: `docs/frozen-file-approval.md`; report command `shared/scripts/tools/check_frozen_authority.py`. ERROR at every complexity; fails closed on an unreadable diff or a deltas file that is not a JSON list. Not a PR check.

- Every NEW entry in an `approved_deltas.json` (head against merge-base, so a rewritten old entry is new) carries `authority = {kind, ref}` that resolves:
  - `iterate`: only for prose that moves no trace, promise lock or scenario of the same plugin;
  - `brief_decision`: a `FC-nn` row (outside code fences) of a campaign brief `.shipwright/planning/campaigns/<name>-BRIEF.md` on the BASE commit, naming the file and this unit (a unit-specific row fits no unit-less run);
  - `iterate_confirmation`: an operator-confirmed `change`/`remove` item, answered by the operator or inline, in the last freeze of the run's `ac-record.jsonl` (never in an unattended unit, read from the unit id or the record's flag);
  - `chat`: only with a `reason`.
- A change of the guard itself (freeze test, lock writer, freeze harness, lock files, deltas file, plugin `pyproject.toml`, conftests) accepts only `chat` with a `reason`; the gate fires on such a file, or on entries leaving the deltas file, even with no new entry. A conftest or pyproject of a project that froze nothing is no guard.
- A diff that changes neither an `approved_deltas.json` nor a file the BASE commit's `golden.lock.json` froze passes. A changed frozen file needs an entry whose `after` equals its new sha256 (or the head lock pins exactly that hash), whatever the freeze test does; a deleted or renamed frozen file is refused.
- Exception entries (`chat`, guard, a confirmation typed in the chat) show in the detail of a pass.
- Limit: the `chat`/`approver` text is written by the run; CODEOWNERS and PR review are the backstop.

### Closed vocabularies and `spec_impact: none`

`shared/scripts/lib/reason_codes.py` holds one frozen set per family: `untestable`, `review_not_run`, `test_exemption`, `spec_impact_none`. Review-record entries may carry a `reason_code` (`record_review_pass.py record|close-missing --reason-code ...`; a record without one stays valid). The exemption count is part of the F5c entry; `shared/scripts/tools/exemption_summary.py` prints it into the F12 summary and the PR body.

`check_surface_verification`, `check_review_record` and `check_test_completeness_ledger` are historical F11 checks in `run_all_checks`, not registry entries. The review-record gate is described under *Review-record gate*, the F0.5 surface claim under *Browser Verify + End-to-End Verification Gate Semantics*.

`spec_impact_none` says why an iterate leaves every requirement untouched: `behavior-preserving`, `restores-specified-behavior`, `docs-only`, `tests-only`, `tooling-only`, `infra-only`, `compliance-only`. `run_fr_gates` (`shared/scripts/lib/fr_gates.py`) enforces it on both event-write paths (`record_event.py` CLI and F5b `finalize_iterate._record_event`) for feature, change **and bug** iterates; F5b stamps `intent` from the run's iterate entry when the extras omit it. F5b's re-run with the same `run_id` returns the recorded event id only after the gates judged the re-run's own event.

| Refusal code | When |
|---|---|
| `spec_impact_none_requires_reason_code` | no closed code |
| `spec_impact_none_requires_justification` | no justification |
| `spec_impact_reason_code_contradicts_change_type` | e.g. `docs-only` next to `change_type: tooling` |
| `spec_impact_intent_mismatch` | the event's `intent` contradicts the run's iterate entry type |
| `spec_impact_unclassified` | a feature/change/bug iterate records neither `affected_frs`/`new_frs` nor `spec_impact: none` |
| `fr_gate_specs_unparsed` | specs exist but parse to zero requirements, so a declared FR id cannot be verified |
| `change_type_not_covered_by_diff` | a no-FR `change_type` does not cover a changed path (`shared/scripts/lib/change_type_paths.py`; no label covers `.shipwright/planning/<split>/spec.md`) |
| `change_type_diff_unavailable` | git present but no fork-point diff: no trunk ref, no shared history, git failing, or a `stack_base_ref` that is not an `iterate/*` ancestor of HEAD |

A stacked campaign unit's event carries `stack_base_ref` (its parent unit branch) so the diff starts there. F11 `check_spec_impact_recorded` errors on a recorded `none` with no one-line justification and WARNs on a justified one without a closed code.

## Phase Validators

**File:** `plugins/shipwright-run/scripts/lib/phase_validators.py`. The test, changelog, deploy and compliance validators live in `phase_validators_late.py`, the split-aware design and plan validators in `phase_validators_split.py`, the canon bridge in `phase_validators_canon.py`; `phase_validators.py` re-exports them into `_VALIDATORS`.

`validate_phase(step, project_root, *, split_id=None, run_id=None)`: `split_id` is the phase task's split; `run_id` goes to the canon bridge (which falls back to `SHIPWRIGHT_RUN_ID` only when it is None). Split membership comes from `phase_task_planning._resolve_splits_with_fallback`, the authority `freeze_splits` also uses (design config first, then project config). Called by `orchestrator.py:update_step()` before a phase is marked complete; issues have severity `ask` or `inform`.

| Phase | Severity | Validation check |
|---|---|---|
| project | ASK | Config exists, splits defined, spec.md per split |
| design | ASK | Screens in `.shipwright/designs/screens/*.html`, else legacy `.shipwright/planning/<split>/mockups/*.html` for every split (or the task's split); no screens and no splits asks. A run with no UI (`scope=library` in `shipwright_run_config.json`) skips only the screen check, with an inform note; canon checks still run. A `skipped` design task in `phase_tasks[]` is no exemption |
| plan | ASK | Sections from the build config, or when it lists none the plan's `.shipwright/planning/<split>/sections/*.md` (then only presence is checked; completeness against the manifest is `plan_checks` canon). Section files exist under the task's split, which must be a resolved split when any exist (falls back to `current_split`; asks when the build config's `current_split` names another split, unless that split's sections are archived under `split_<prefix>_sections`, which are then used) |
| build | ASK | All current-split sections complete, all with `tests_total` > 0 |
| test | ASK | `shipwright_test_results.json` exists; every layer has results or a non-blank `reason`/`skip_reason`; unit and smoke must pass; E2E failures are inform |
| changelog | ASK | `CHANGELOG.md` exists |
| deploy | PASS | Always passes |

Compliance is not a pipeline phase and has no `update-step` gate; `_validate_compliance` stays for legacy configs that record it as completed. `security` has no validator.

**Canon degradation.** A canon check that did not run is visible as a note with `kind: canon_degraded`. An absent verifier package (`tools.verifiers` cannot be located), or no run id at all (`phase_history` unchecked), is an inform note prefixed `[canon-degraded]` (result stays `valid=True`; unattended callers must treat it as ask). A locatable verifier package that fails to import, or an explicitly empty `run_id`, is ask-level. The v1 `update-step` passes no `run_id`, so without `SHIPWRIGHT_RUN_ID` every completion records the inform note. Only `scope=library` counts as a no-UI run (mirrored from `design_checks._NO_UI_SCOPES`, pinned equal by a test); the brief's `ux_shape`/`ui_host` must extend that rule, not add a second.

### `--force` and the override record (v1 / standalone path)

`--force` on `update-step` overrides the **verdict**, never the **check**: the validator always runs; ask-level findings no longer pause.

**Flow:** `update-step --status complete` → validator → ASK issues return `status: "needs_validation"` → SKILL.md asks the user → `update-step --status complete --force --force-reason "<why>"` → validator runs again, findings and reason go to `validation_overrides[]`, the phase completes.

- A forced **completion** needs `--force-reason`: the CLI refuses a blank one, and `update_step()` raises `ValueError` on a non-standalone run. `--force` on `in_progress`/`failed` needs none. The library asks nothing of a **standalone** run (the gate never runs, nothing is recorded); the CLI still does.
- Each forced completion of a non-standalone step appends `{step, at, reason, waived, gate_result, overridden_issues, inform_count}` to `validation_overrides[]` in `shipwright_run_config.json` (writer `orchestrator_pkg/validation_record.py`, schema `shared/schemas/run_config.v2.schema.json`). A clean unforced completion writes none.
- `gate_result`: `fail` (ask findings overridden, `waived: true`), `pass` (validator ran, found nothing), `not_checked` (no validator for the step), `degraded` (no ask finding, but canon checks did not fully run).
- Retention is capped (`MAX_VALIDATION_OVERRIDES` = 200); an eviction bumps `validation_overrides_dropped`. `validation_notes` is REPLACED per step, so a retry does not duplicate notes into the dashboard.
- A validator that raises becomes an ask-level `[gate-error]` issue: unforced it pauses; forced it completes with the crash recorded as overridden.

> **`update-step` is INERT in a driven single-session run** (`orchestrator_pkg/cli.py`, `mode: single_session`): `single-session-apply` owns phase completion, and `update-step` writes nothing and returns `{driven_run: true, state_mutated: false}`. Otherwise a phase skill could write `status: "needs_validation"`, which `resolve_next_dispatch` reads first, and halt a healthy run.

### The driven-run gate (`single-session-apply`)

The same validators run inside apply through `orchestrator_pkg/phase_gate.py`, between the artifact guard and `freeze_splits`, only for an `ok:true` result on a current (`version` + `sessionUuid`) `in_progress` task, so a stale apply still gets `stale_version`/`stale_session` and a double apply its idempotent answer.

**Run id the canon check looks for** (`orchestrator_pkg/gate_run_id.py`): `run_phase_gate` gets the task's `splitId` and an id for the `phase_history[<phase>] has run_id` check. Only an entry recorded during THIS task counts (`at` between the claim `startedAt` and now + 5 min; for a split task a `split` that is absent or names it). Among those the config's `runId` if present, else the newest; with none, the sentinel `<runId>:no-phase_history-entry-since-claim`, so the check fails and names it. Phase skills mint their own `SHIPWRIGHT_RUN_ID` when none is set; `phase-runner.md` exports the run's `runId` before a skill's finalization block (project, design and plan keep a pre-set id); all four skills pass `--run-id "$SHIPWRIGHT_RUN_ID"`. The build check `phase_history[build] has sections` takes the newest entry for the id, preferring the current split. An absent `runId` stays None; an explicitly blank one stays blank and is ask-level. `integration-tests/test_phase_gate_real_skill_canon.py` runs the skills' real finalization blocks against the gate.

**What counts as a finding.** A `canon_degraded` note counts as ask here (an override over it records `fail`). A degraded or crashed (`[gate-error]`) check is `retryable: false`, as is a Phase-Quality critical-gate finding (`kind: critical_gate`, read from the latest Stop-hook audit file). A missing verifiers package therefore stops EVERY enforced apply: the gate fails closed. `plugins/shipwright-run/tests/test_phase_gate_cache_layouts.py` proves `shared/scripts/tools/verifiers` resolves in every shipped layout (Claude cache `<cache>/shipwright/shipwright-run/<version>` and its `plugins/shipwright-run` mirror, both next to `<cache>/shipwright/shared`; Codex bundle `<bundle>/origin/shipwright-run` + `<bundle>/shared`; dev checkout and worktree). On a fresh install `ensure_shared_cache.py` mirrors `shared/`.

**Enforcement is ON by default** (`ENFORCE_PHASE_GATE_DEFAULT = True`, a function parameter; no config key or environment variable turns it off; tests pass `enforce_gate=False`). Rollback is a code change and release.

- A resumed older run is gated from its next apply; the way past a phase it cannot satisfy is `--override-reason`.
- A raw `orchestrator.py complete-phase-task` with an `ok:true` result on a `single_session` run is refused `use_single_session_apply` (exit 2); an `ok:false` strict-stop still goes through.
- Off and no override: the gate is not called (the failed-task refusal and attempt realignment still apply).
- Tests that drive a run use `shared/testkit/minimal_valid_project.py`; a validator or canon change it no longer satisfies must update it in the same diff.
- The separate `SHIPWRIGHT_ENFORCE_CRITICAL_GATES` switch (W5/W6/W7 promotion) stays opt-in.
- **Known event loss:** a phase skill records `phase_completed` before apply, and `record_event` dedups it by `(phase, splitId)` per session (first wins), so the loop's end event carrying `phaseTaskId` is dropped. Canon C1's event lookup is not scoped per run or split either.

**Skipping a phase.** `recover-phase-task --force-status skipped --reason "<why>"` (and `single-session-recover`) moves an `in_progress` task to terminal `skipped` with no gate and no override record. The reason is always required, stored as `skipReason` and sent as a `phase_skipped` event (see Crash Recovery). No successor is planned, so the pipeline does not advance past it (`single-session-next` answers `blocked`). Operator command only; `phase-runner.md` forbids a phase-runner recovering anything. `skipped` stays distinct from `done` in `phase_tasks[]`, and the design validator does not treat a skipped task as an exemption.

**Record on the task** (`runId` = `gate_run_id.canon_run_id`, the id the canon check ran against). Every apply that ran the gate and completed (pass, unchecked pass, `not_checked` or override) writes `phase_tasks[].gate = {result, checked, phase, splitId, runId, at, issueCount, informCount, overridden}` in the **same locked write** as the completion (`phase_gate.gate_record` via `complete_phase_task(on_complete=...)`; the override record runs first, so its refusal reads `override_requires_human` and writes neither). A rejection writes neither, an ungated test apply writes none, any recover drops it, `validation_overrides[]` means a person waived something (an override writes both). Inform notes are returned in the apply payload's `gate` block, not persisted.

**Re-dispatch fences the earlier attempt.** `single-session-next` on an `in_progress` task (gate retry, crash resume) rotates its `version`, so an older phase-runner result is refused `stale_version` (exit 2), re-checked under the lock, and changes nothing. A stale or double design apply freezes nothing: apply reads the split authority before the lock and writes `splits_frozen` + `splitMode` inside the completion's locked write (`completion_hook`, after the owner and version check). Order of a design apply: gate, split authority read, freeze inside the lock; a rejected apply leaves the config byte-identical. An edit to the design or project config between the gate's split check and the freeze is not caught.

**Rejection:** `{ok:false, reason:"phase_gate_failed", issues, inform, checked, attempt, gate_rejections, max_gate_retries, retries_exhausted, retryable, terminal, override_allowed}`, exit 1; run config and task unchanged, the rejection counted in loop state (`gateRejections`). `override_allowed` is false unless autonomy is `guided`/`autonomous`.

- `terminal` is `null` while a retry is due: neither `attempt` nor the rejection number exceeds `MAX_GATE_RETRIES` = 2. Both counters reset on advance, recover, and when `single-session-next` realigns a drifted pointer.
- With no loop state describing this task of this run (none, another run's, another task, malformed) `attempt` and `gate_rejections` are `null` and the terminal is taken **at once**.
- Then `ask_human` (guided or unknown autonomy; non-mutating) or `failed` (autonomous/unattended: apply calls `mark_phase_failed` and returns the strict-stop shape `ok:true`, `run_status:"failed"` plus a `gate` block; recover with `single-session-recover`).

**The cap holds in code.** An `ask_human` terminal records `gateTerminal = {phaseTaskId, version, issues}` in loop state. While it matches the frontier task's current `version`, `single-session-next` (and the resume card's resolver) answers `{action:"ask_human", reason:"phase_gate_terminal", task, version, issues, override_allowed, recover_useful}`, exit 0, and claims, rotates and counts nothing. A person then picks `single-session-apply --override-reason` with that `version` (only when `override_allowed`), `single-session-recover` (not offered when `recover_useful` is false, i.e. an archived split) or `mark-phase-failed`. The marker is also recorded for a terminal no loop state counted (none, a prior run's, a pointer at another task): onto this run's loop state, else a fresh one. A version bump or moved frontier makes the marker stale; an unreadable loop state never blocks. Only the single-session loop writes and honours it; a raw `claim-phase-task` is not refused.

**Archived split.** For a non-final split the build skill runs `archive_split` before apply (`sections` becomes `[]`, the sections move to `split_<prefix>_sections`). The build validator and canon build checks read the task's split through `sections_for_split` (`phase_validators_split`, mirrored by `shared/scripts/tools/verifiers/build_split.py`, pinned equal): when `current_split` is another split they judge the archived bucket, only if `archive_split` recorded that exact name in `completed_splits`. An ask on an archived split is `kind: archived_split` (a finding with its own kind keeps it and gains `archived_split: true`) and `retryable: false`. Canon checks get `split_id` only for an archived split; a `run_build_checks` too old to take it is an ask-level `canon_degraded`. Not covered: v1 `update-step --step build` passes no split, and the plan canon checks get none.

**Override:** `--override-reason "<why>"` runs the gate (enforced or not) and writes the `validation_overrides[]` record, plus `phase_task_id`, `split_id`, `autonomy`, `entrypoint: "single-session-apply"`, in the same locked write as the completion (a raising hook writes nothing: `on_complete_failed`).

- Refused: blank reason (`override_reason_required`), `ok:false` result (`override_requires_ok_result`), autonomy outside `guided`/`autonomous`, case and spaces ignored (`override_requires_human`, re-checked on the locked config, raw value recorded; the type is `phase_gate.OverrideRefused`).
- A stale apply keeps its CAS answer, a double apply its idempotent one with `override_skipped: "task_not_open"`. The gate is read before the lock.
- **Limit:** nothing proves a person made the override; whoever can run `single-session-apply` can pass it. `phase-runner.md` forbids a phase-runner calling apply, `complete-phase-task` or the override.

**Claim and completion rules.** A raw `claim-phase-task` re-claim does not rotate `version` (only `single-session-next` dispatches and rotates, via `redispatch_phase_task`; re-claim by the same session is idempotent). A version-less task reads as version 1 (`phase_task_core.DEFAULT_TASK_VERSION`). `complete_phase_task` refuses an `ok:true` completion of a `failed`/`skipped` task (`invalid_status_for_completion`, exit 2); only recover re-opens one.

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
  → verifier checks every planned journey against spec names/body text;
    a greenfield gap blocks, an inherited brownfield gap stays a tracked follow-up
  → runs Playwright E2E (against dev server)
  → writes shipwright_test_results.json to project root
  → returns JSON result to orchestrator
orchestrator
  → parses result (unit/smoke/e2e with real counts)
  → if E2E plans exist but E2E skipped: AskUserQuestion
  → calls update-step --step test --status complete
  → validate_test() fires (results file exists, all layers have results)
  → update_build_dashboard.py with "X/Y unit, A/B E2E"
  → update_compliance.py --phase test (reads test results for evidence)
```

### opus-plan-reviewer (Plan Phase, Step 5-int)

```
Step 5, before Branch A/B/C, no dispatch token, no hook:
  the skill resolves `plan_review` via resolve_model_tier.py, then
  spawns opus-plan-reviewer directly via the Agent tool
opus-plan-reviewer subagent (Read/Grep/Glob only; `model: inherit` in its
  frontmatter, the Agent tool's model= carries the resolved tier,
  omitted when "inherit")
  → reads {planning_dir}/plan.md + {spec_file}
  → returns findings (JSON) to the skill, writes no files
plan SKILL
  → triages each finding fix/disclose/decline, appends
    `## Internal Plan Review` (with `Ran: yes|no`) to plan.md
  → logs non-trivial findings to decision_log.md
  → on spawn/parse failure: records `Ran: no`, continues to Branch A/B/C;
    the Pre-5b Checkpoint decides whether the Self-Review Fallback runs
    before Step 5b's marker write
  → writes NO review-record row and NO marker (this phase has no run_id;
    findings count and reason go on Step 5b's `mark-review-state.py` call)
```

### opus-plan-reviewer (Iterate Phase, Internal Plan Review sub-step)

```
Medium+ complexity, before Branch A/B/C, over the iterate spec + mini-plan:
  the skill resolves `plan_review` via resolve_model_tier.py (§F), then
  spawns shipwright-plan:opus-plan-reviewer (cross-plugin Agent spawn)
opus-plan-reviewer subagent
  → reads the iterate spec + mini-plan, returns findings (JSON)
iterate SKILL
  → triages each finding fix/disclose/decline, appends
    `## Internal Plan Review` to the iterate spec (never plan.md),
    notes `Ran:`/`Status:` in the iterate ADR
  → on spawn/parse failure (incl. shipwright-plan not installed): records
    `Ran: no`, continues to Branch A/B/C (the Step 8 cascade still reviews
    the diff, so this pass is additive, not a fallback trigger)
  → when `Ran: yes`: records a `plan_internal` review-record row via
    record_review_pass.py, the row an operator-configured
    `floors.plan_review` judges
```

### architecture-internal-reviewer (Plan Phase, Step 5-int-arch)

```
Step 5, right after Step 5-int, before Branch A/B/C, no token, no hook.
A SEPARATE fresh-context agent from opus-plan-reviewer:
  the skill reuses `plan_review` (no fifth role, no second
  resolve_model_tier.py call), authors {planning_dir}/architecture_brief.md
  from the template FIRST (Step 5a later re-reads/refreshes the same file),
  then spawns architecture-internal-reviewer via the Agent tool
architecture-internal-reviewer subagent (Read/Grep/Glob only, model: inherit)
  → reads the architecture brief + {spec_file}, NEVER plan.md (anchoring
    defense; prose-only)
  → returns findings (JSON), writes no files
plan SKILL
  → triages each finding fix/disclose/decline, appends
    `## Internal Architecture Review` (with `Ran: yes|no`) to plan.md
  → logs every finding to decision_log.md
  → a declined/disclosed severity:high STOPs per gate_catalog.json
    `plan.architecture-internal-review-high-severity-declined`
  → on spawn/parse failure: records `Ran: no`, continues to Branch A/B/C
  → under a real Codex CLI driver (decided by harness identity, not by
    `--driver codex` or `CODEXTENDER_ACTIVE`, both also true under
    Codextender): does NOT spawn; runs
    `review_via_codex.py --role architecture_internal` (own schema, own
    basename `architecture_internal_reply.json`, inputs brief + spec, high
    reasoning effort) and records `Ran: yes`. Under Codextender the Agent
    tool works (proxy-mapped to `sol`): it spawns and records `Ran: yes`
  → writes NO review-record row and NO marker; does NOT carry the Pre-5b
    gate (only Step 5-int or a completed Branch A review count there)
```

### architecture-internal-reviewer (Iterate Phase, Internal Architecture Review sub-step)

```
Medium+ complexity, right after the Internal Plan Review sub-step, before
Branch A/B/C, over the iterate spec; never the plan or mini-plan:
  the skill reuses `plan_review` (resolved at §F, no second call), authors
  .shipwright/planning/iterate/{run_id}/architecture_brief.md from the
  template FIRST (step 2a later re-reads/refreshes it), then spawns
  shipwright-plan:architecture-internal-reviewer (cross-plugin Agent spawn)
architecture-internal-reviewer subagent
  → reads the architecture brief + the iterate spec, returns findings (JSON)
iterate SKILL
  → triages each finding fix/disclose/decline, appends
    `## Internal Architecture Review` to the iterate spec, notes
    `Ran:`/`Status:` in the iterate ADR
  → on spawn/parse failure (incl. shipwright-plan not installed): records
    `Ran: no`, continues to Branch A/B/C
  → under a real Codex CLI driver only (not Codextender): does NOT spawn,
    dispatches `review_via_codex.py --role architecture_internal` over the
    brief + the sanitized spec copy, records `Ran: yes` with a
    `--transport codex` row (on transport error: `Ran: no (capability
    failure)`, and the Step 7 sweep closes the row)
  → when `Ran: yes`: records an `architecture_internal` review-record row via
    record_review_pass.py (metadata-only, same shape as `plan_internal`),
    also judged by `floors.plan_review`
  → campaign sub-iterates: `sub-iterate-runner` has the `Agent` tool and
    spawns this arm and `opus-plan-reviewer` itself (Step 3.5, model =
    the campaign's plan-review tier), recording `architecture_internal` /
    `plan_internal` `completed`; only when the spawn cannot happen does it
    record `not_run --reason-code no-spawn-site` (never promoted by the
    orchestrator's `3f-bis`)
  → the EXTERNAL architecture call is also wired in campaigns (runner
    Step 3.5 Branch A, `campaign-step-3-5-plan-review.md`): the runner authors
    the brief, and a `reject` from either reviewer HALTS the unit
    (`escalated` / `architecture_review_rejected`, both verdicts + the
    recommended alternative in result.json; `autonomous_loop.py record`
    exits 3, the 3f STRICT-STOP, and campaign-mode.md finalize step 5
    surfaces it)
```

### section-writer (Plan Phase)

```
section-writer subagent (has a Write tool)
  → generates section spec content
  → WRITES {planning_dir}/sections/{NN-name}.md itself
  → SubagentStop write-section-on-stop.py = non-blocking fallback
    (no-op if the file exists; salvages from the transcript only if missing)
plan SKILL completes
  → update-step --step plan --status complete
  → validate_plan() fires (sections exist in config + files on disk)
```

### Autonomous-run rules in design, plan and build (no hooks)

"Autonomous run" means: a brief package (`brief_package` in `shipwright_run_config.json`), or autonomy autonomous/unattended, only while the run's status is not `complete`. Interactive runs are unchanged unless stated: these points stay questions there.

```
design SKILL, Brief mode (`scripts/checks/record-non-ui-frs.py`, after Step 6,
  before the `fr-coverage` gate)
  → every unmapped FR whose `brief.md` section states `UI: none` on its own
    line (a missing mockup reference does not count) is written under
    `## Non-UI FRs` in design-manifest.md citing ONE decision-log entry the
    tool appends (`write_decision_log.py`); no screen is invented
  → exit 1 lists `ask[]` (no `UI: none` marker, or a section naming an
    unmapped Mockup): only those stay a question (interactive: `action: ask`)
design SKILL `standalone` gate (`check-design-gates.py`,
  lib `autonomous_rules.standalone_findings`)
  → with an applied brief package: an external `<a href>` carried by the
    package's own `mockups/` is kept (`kept_approved_links`) once
    `verify_package` re-checks the package against the hash run_config records
    (never from the editable `uploads/` copy; the package is read in place
    after the check, a documented swap window); a failed check keeps nothing
    (`package_unverified`, STOP and ask, even with a green gate); every other
    external reference fails. Logged once with
    `record_autonomous_decision.py --kind approved-links`
  → a brief requirement no mockup shows: `--kind brief-wins` (screens stay as
    approved, Build adds it, known difference)
plan SKILL Step 9 design check (`check-plan-gates.py --gate sections` +
  `check-design-contradictions.py --record-decisions`, lib `plan_design_check.py`)
  → compares section text with approved screens in .shipwright/designs/screens
    (quoted UI text near-misses, breakpoint widths, kit colors); fails on an
    unresolved mismatch or a `Design contradiction:` line not marked
    `rule cannot decide`; the rule (screen over section text, explicit brief
    override over screen) is written as `Design decision:` and logged as
    `Plan Design Decision — {split}/{section}`. Interactive: notes only.
    Build treats a recorded `Design decision:` as resolved and stops only on
    an unresolved `Design contradiction:`
  → size target vs behaviour: a section's "under ~N lines" is soft; the
    spec-reviewer's size-target carve-out passes a split into further modules
    and rejects cut behaviour or a raised limit (build SKILL +
    `references/requirement-writeback.md`); ask only when no split is possible
plan SKILL Step 9 boundary gate
  → only changes since `setup-planning-session.py`'s baseline count (table below)
build SKILL Steps 1/2 + spec-reviewer item 6
  → an explicit brief value (its words occur in brief.md) wins over plan text
    and screens (`--kind brief-wins`)
  → two constraints that cannot both hold keep the hard one over a visible
    extra, measured (`--kind hard-constraint`)
  → installing dev tooling declared by package.json, pyproject.toml or the
    stack profile runs with an ADR (`--kind dev-tooling --scope <section>`):
    JavaScript installs only with `--ignore-scripts`, and only while every
    install-deciding file is unchanged since the section started
    (`setup_implementation_session.py`'s build baseline)
  → no ranking possible, anything undeclared, or a manifest edited in this
    section: a question
```

### spec-reviewer / code-reviewer / doubt-reviewer (Build Step 6, Iterate Step 8)

```
orchestrator spawns a review subagent with the run_id in plain text in the
  prompt (write-review-payload-on-stop.py finds it only in the subagent's
  transcript; SHIPWRIGHT_RUN_ID does not reliably reach a SubagentStop hook)
review subagent (Read/Grep/Glob only, no Write tool)
  → returns findings (JSON) as its final message, the ONLY copy until the
    orchestrator acts
orchestrator (mandate): writes the reply to its payload file and calls
  record_review_pass.py BEFORE any other reasoning or the next spawn
  (a compaction in between would lose the finding)
  → SubagentStop write-review-payload-on-stop.py = salvage backstop (no-op if
    reviews.json already has a terminal record for this review_type; else it
    extracts run_id + reply from the transcript and records it)
```

---

## The FR table's optional `Capability` column

The FR table may carry a `Capability` column (a CAP id, assigned by the AI) directly after `Area`: `| ID | Area | Capability | Name | Priority | Description | Basis | Layers |` (`fr_table_shape.FR_TABLE_COLUMNS_WITH_CAPABILITY`). `/shipwright-project` writes it when the project has an `intent.md` (an Extension without one keeps the seven-column shape); adopt's `spec_table.py` writes it only when intent planning stamped the features.

- **Every reader takes a spec with and without it.** Header-driven: `fr_table_reader`, `ac_catalog`, `fr_scope_check`, `grill_trace_fr_coverage`, adopt `traceability_layers`, compliance `_requirement_parse`. Fixed-shape readers handle both: `fr_layer_cell_writer` (accepts either canonical header, exactly one header line per document, column count from that header), `_baseline_label_hits`, `_baseline_touch_spec`, `_baseline_b_packs`, the path-a/path-b row prompts.
- `_baseline_label_hits._spec_lines` resolves bookkeeping columns (`IGNORED_COL_RE`: `Basis`, `Layers`, `Capability`, `Status`, ...) from the table header, kept across headings. `_baseline_touch_spec` leaves `Capability` out of the normative digest: moving a requirement to another capability changes nothing it promises, so it also leaves no change-history or drift entry (`fr_change_history`); audit P2/P3 see the effect.
- Readers in other repos that index cells by position (shipwright-webui `fold-map.ts`, leadwright `tests/lib/spec-ac-parsing.ts`) must be checked when columns change.
- Pinned by `shared/tests/test_fr_table_capability_column.py` and the two plugin tests with that name suffix.

## intent.md parser, Scenario paths parser and audit group P

**`shared/scripts/lib/intent_parser.py`** (stdlib only). `parse_intent(text)` turns `.shipwright/planning/intent.md` into the shape of `shared/schemas/intent.schema.json`; `read_intent(project_root)` returns that dict, or `None` for a missing file (no intent declared, never an error). Format: YAML-like front matter with exactly `intent_version: 1` and `product`; up to four `##` sections in the order Intent, Non-goals, Capabilities, Key scenarios; each element ONE line `- <ID>: <text> [<status>]`, a capability `- CAP-nn <name>: <text> [<status>]`, status (`confirmed` or `assumption`) LAST.

- Raises `ValueError` naming the line on: missing or malformed front matter, an unknown or repeated key, an unsupported version, an unknown, repeated or out-of-order section, any other non-blank non-element line, an id of the wrong kind for its section, a name on anything but a capability, a repeated id, and hidden or markup characters (`shared/scripts/lib/intent_markup.py`).
- Zero-padding is part of the id (`CAP-1` ≠ `CAP-01`). CRLF and a BOM are accepted. No limit on counts or length.
- The schema owns status vocabulary, two-digit padding, no FR id in a text and a capability needing a name, so such a file still parses and the schema or gate P names the rule.

**`shared/scripts/lib/scenario_paths.py`.** `parse_scenario_paths(spec_text)` reads the AI-owned `## Scenario paths` table of a `spec.md` (`| SCN | FRs it passes |`; FRs separated by commas, semicolons or spaces); `collect` merges rows across specs. Tokens are reported verbatim; group P judges them. `fr_table_reader.FrTableRow` has `capability_cell` and `capability_from_named_col` (by header name; empty and `False` without the column), consumed by group P.

**Audit group P** (`plugins/shipwright-compliance/scripts/audit/group_p.py`), **ADVISORY**. Registered in `_registry.py` and `audit_detector`'s default groups, so it runs in `run_audit.py` and the Stop hook's detection. No P finding is ever `fail`: a hit is `pass` with a detail starting `advisory —`.

| Check | Rule |
|---|---|
| P0 | `intent.md` parses and follows `intent.schema.json`; a file that does not parse skips P1-P6 |
| P1 | each live FR names exactly one existing CAP |
| P2 | each CAP has at least one FR |
| P3 | each CAP with FRs has at least one scenario (derived SCN → path → FR → CAP, never stored) |
| P4 | each path step names a live FR |
| P5 | each path row names a scenario that exists in `intent.md` |
| P6 | information only: counts, live FRs, unconfirmed elements, scenarios without a path, longest sentence; no size rule |

- One violation trips one rule: an FR with zero, several or an unknown CAP (or different CAPs in two specs) counts toward no CAP; a path row reported by P4/P5 still links its CAP, so P3 does not echo it.
- While no spec has a Capability column, P1 prints one line and P2/P3 skip. Without `intent.md` every P check is `skip` "not applicable".
- `ALL_GROUPS` in `compliance_lifecycle.py` excludes P (backlog convergence expects A-I): `ADVISORY_ONLY_GROUPS = {P}`; `test_audit_group_registry_stop_gate_integration.py` pins registry == `ALL_GROUPS` plus `ADVISORY_ONLY_GROUPS`, without overlap. `shared/config/gate_catalog.json` catalogs question gates, not audit groups.
- Tests: `plugins/shipwright-compliance/tests/test_audit_group_p.py`, `shared/tests/test_intent_parser.py`, `shared/tests/test_intent_schema.py`.

## Intent questions, read page, capability map and intent in the project and design phases

Code, never the agent, builds what the person is asked and reads first. No hook, phase or validator is involved: pure functions over `intent.md` plus command-line tools.

### `shared/scripts/tools/intent_confirm_question.py`

Prints exactly one AskUserQuestion input (`{"questions": [...]}`, at most four questions) for a group (`all`, `intent`, `non_goals`, `capabilities`, `scenarios`) or for changed elements (`--diff ID --old-file F | --old-ref REF [--info-json F]`). Logic: `shared/scripts/lib/intent_question.py`.

- The info file maps an element id to `moves` (FR ids), `included`/`excluded` (at most 8 different element ids) and nothing else; a question with notes or an earlier OLD text gets a call of its own.
- Stderr says `plan <hex6>; call N of M`; `--call N --plan <hex6>` prints the next dialog (`--plan` required from call 2, refused when `intent.md` changed since call 1).
- `--no-pick-list` asks non-goals as Accept/Reject. A preview over the limit exits 1 unless `--allow-oversize`, and then the header ends in `!` (e.g. `Intent: CAP!`), and question and preview say `OVERSIZE`.
- **Output satisfies the recorder** (`shared/scripts/lib/intent_confirmation.py`): element lines verbatim, one `Stand vN <hex6>` line, labels from the fixed registry `shared/scripts/lib/intent_labels.py` (`Accept`/`Reject`, `Take the new version`/`Keep the old one`, German `Annehmen`/`Ablehnen`, `Neue Fassung übernehmen`/`Alte Fassung behalten`, ...), a reject always offered, NO recommended option, order fixed by code. No "Don't understand" label: free-text Other is an edit, which the recorder never treats as confirmation.
- Only non-goals are a pick-list (F11 reds an unticked candidate left in the file; 2 to 4 candidates per question, balanced, each readable in full in its description, else Accept/Reject). A group over `PREVIEW_MAX_CHARS` (3000, not measured live) is split, never cut.
- **Visible text.** `--lang de|en` (default `de` when `.shipwright/planning/intent.de.json` exists, else `en`) puts the `Stand` line and the verbatim element lines in the QUESTION TEXT (no previews, since a panel may not render them), split at 1980 characters (`shared/scripts/lib/intent_question_visible.py`; the terminal panel shows the first 2000). `de` adds a German reading line above each verbatim line (`--de-json`): information only, never bound or stored. `--lang preview` is the older preview shape; it never verifies, and its non-goal pick-list falls back to Accept / Reject when a candidate cannot be read in full. The visible-text shape has no such fallback, because the full text is in the question.
- **What the recorder counts as shown:** only the question text, only element lines at column 0. Unverified (and refused by the tool): an element or `Stand` line seen only in a preview or indented; a multi-select candidate the text does not show; a character markup can use to hide or reword text (`\ < > &`, backtick, square bracket other than the final `[status]`); an invisible character (control, format, bidi, zero-width, variation selector, filler, combining overlay; allowlist in `shared/scripts/lib/intent_markup.py`, also a P0); a lone carriage return; more than 1980 characters. A forged line, wrong digest or missing text leaves the record unverified.

### Read page, `Stand` line and writers

- **`shared/scripts/tools/intent_render.py [--detail]`** prints the read page (every element with id, text, status marker, the `Stand` line, the FR mapping greyed) or the capability map (a block per CAP, one line per FR title from the `Capability` column, the scenarios crossing it, test counts from `test-traceability.json`; no AC text; unassigned FRs under "Not assigned"). Pure function of the files (LF, no clock). Logic: `shared/scripts/lib/intent_page.py`.
- **`Stand vN <hex6>`** (`shared/scripts/lib/intent_stand.py`): `<hex6>` (first six hex of `doc_digest`) is the binding the recorder checks; `vN` (rank among the digests in `.shipwright/intent-confirmations.d/`) is a reading aid.
- **`format_intent(doc)`** (`intent_parser.py`) is the canonical writer (`parse(format(d)) == d`; it re-parses its output and refuses a changed reading). Every writer of `intent.md` goes through it.
- **`shared/scripts/tools/intent_change_report.py level|block --base-ref REF [--event-json F] [--page-link URL]`** (`shared/scripts/lib/intent_change_level.py`, `intent_what_changed.py`): `level` prints JSON: the change level from the diff to the working tree (`none` < `fr_ac` < `cap_scn` < `intent`, highest wins; a status flip with equal text is no change; no `intent.md` on either side says `not applicable (no intent declared)`), changed elements, `needs_question` (feed to `intent_confirm_question.py --diff ID --old-ref REF`) and `removed` (nothing to ask; F11 still wants a record). `block` prints the F12 "what changed for you" lines (1 to 3) from the spec-impact record and FR titles, never AC text: `none` is one line; FRs get a capability header and one sentence each; a CAP/SCN/intent change ends with the page link and "Needs your confirmation". Procedure: shipwright-iterate `references/change-level.md`.

### Intent first in `/shipwright-project`; scenarios in design

- Step 1b writes `.shipwright/planning/intent.md` BEFORE Steps 2, 3 and 6 (elicitation order intent, non-goals, capabilities, scenarios, FRs, ACs; `shared/requirement-elicitation.md` section 0). Writer: `shared/scripts/tools/intent_write.py` (`shared/scripts/lib/intent_draft.py`).
  - `draft --from-json F` assigns ids in input order, forces every status to `assumption` and writes via `format_intent` (refused while the file holds a `confirmed` element).
  - `confirm` is the only agent-run place a status becomes `confirmed`, only for an element whose CURRENT text the hook recorded as a verified accept (`intent_confirmation_rule.evaluate`); it drops an unticked non-goal and never writes a record.
- Step 4: `intent_render.py --summary` (page in `.shipwright/runtime/intent-page.md`, path constant in `shared/scripts/lib/intent_summary.py`, shared with `intent_change_report.py`; one line per capability), dialog 1 (`intent_confirm_question.py all`, passed through unchanged), dialog 2 (2 to 4 plain contrast questions, never recorded), `intent_write.py confirm`, then split approval. Not interactive (Codex, or a driven run on `project.manifest-confirm` `auto-default`): nothing is asked, everything stays `assumption`.
- The FR table template carries `Capability` and a `## Scenario paths` table. Step 8 runs `check_intent_first` (`verifiers/intent_first_check.py` in `project_checks.run_project_checks`, WARNING, Full Application only: `intent.md` present and parseable, every live FR names an existing capability, every capability has an FR and a scenario path) and prints the summary in the final banner.
- **Design:** a flow file carries `<!-- Scenario: SCN-nn -->` (`screen_registry.parse_flow_scenarios`; the flows inventory entry gains `scenarios`). `check-design-gates.py --gate flows` adds `warnings` (`design_gate_extras.flow_scenario_warnings`: no scenario, or an unknown one; nothing without `intent.md`) and never fails on them.

---

## `test-evidence.md`: contents and readers

`.shipwright/compliance/test-evidence.md` has a provenance header (`Generated:`, `Source-State:`, `Consistency-audit:`, `Test-Evidence-Phase:` added by `update_compliance`) and a body of `## Summary`, `## Per-Requirement Drill-down` (`_test_evidence_drilldown.py`: one row per requirement with the RTM status from `build_rows`, tests passing, the skip-aware Result, unit/integration/e2e layer state from the traceability manifest, an event count linking to the RTM row, a Last verified link), `## Full Suite Runs` and the code-review evidence.

- **Full suite:** `test_run` events, or a synthesis from real full suites only (`_latest_suite.full_suite_events`). An event with `tests.scope: diff` is never one (nor raises the bar; shown as `(diff run)`). `full` or unmarked events count when they reach half of the largest run recorded (`FULL_SUITE_FRACTION`); a large unmarked partial run is still listed (known limit), and a lone run is its own baseline. With only diff runs recorded, dashboard and report say so instead of `0/0`.
- A requirement whose latest tested event had failures (explicit `skipped`, `total - passed - skipped > 0`) reads `Failing: N tests in the latest run` in both documents.
- **Staleness:** `audit_staleness.py` compares the body with a fresh render, so open triage cards, `test-traceability.json`, specs and `intent.md` also make the committed copy stale until the next refresh.
- Without recorded work events the report keeps its legacy body without a drill-down.

**Readers** (none reads the body; pinned by `shared/tests/test_test_evidence_readers_inventory.py` and `plugins/shipwright-compliance/tests/test_test_evidence_readers.py`):

| Reader | What it uses |
|---|---|
| `phase_validators_late.py` | the file exists |
| `test_evidence_phase_source.py`, `verifiers/test_evidence_phase.py` (I2) | the `Test-Evidence-Phase:` line |
| `verifiers/iterate_compliance.py` (W3) | the `Source-State: run=` line |
| `audit_staleness.py` | strips headers, compares the rest with a fresh render |
| `_control_block.py`, `compliance_report.py` | link text |
| `pr_review_skip_safety.py` | names it in a comment; the PR-review skip works on the `.shipwright/compliance/` prefix (`pr_review_generated.py`) |
| adopt `dry_run_reporter.py`, `adr_seeding.py` | proposed write path, prose |
| `churn_merge.COMPLIANCE_MDS`, `derived_snapshots.DERIVED_MDS` | snapshot and regenerate-on-merge lists (`artifact_migrations.py` moves the directory as a whole) |
| WebUI `shipslog-docs-reader.ts` (e2e A16/A16b) | lists the file by name, skips a missing one silently, never parses it (`mission-context/test-evidence.ts` reads the per-run `iterates/<run>.test-results.json`) |

**Dropping the file** needs a WebUI iterate first (both e2e specs seed it; remove its `COMPLIANCE_DOCS` row); then one Shipwright iterate drops the validator requirement, I2/W3, the three snapshot lists and the adopt seeding.

## The intent report: page one of `dashboard.md` and `intent-report.json`

`dashboard.md` opens with **page one**: everything before `<!-- intent-report:page-one-end -->`, at most 40 lines (`intent_report.PAGE_ONE_MAX_LINES`, a line budget handed to `_intent_report_render.page_one`; pinned by `test_intent_report.py` and `test_intent_report_on_shipwright.py`). After title and provenance lines (`Generated:`, `Source-State:`, `Consistency-audit:`, `Profile:`, `Scope:`, where verifiers read them): the **grade line**, one verdict sentence, the **capability table** (`Capability | Scenarios proven | FRs covered | Open gaps`) and `Needs attention` (at most five capabilities, worst first). Under a short budget the attention list shrinks first, then the table (most open gaps first) with a row pointing to the full table behind the marker. Behind the marker, in `<details>` folds: control block with seven dimensions, CI-security section (accepted risks, inline suppressions), quality indicators with bloat rows (and velocity in events mode), external-review table. The consistency-audit section and artifact table stay visible; computation notes are the footer.

Page one is computed by code (`lib/intent_report.py`, `lib/_intent_report_render.py`):

| What | Rule |
|---|---|
| FR covered/tested | the RTM's own status is `Tested` (`_rtm_capability_view.build_rows`) |
| scenario proven | its `## Scenario paths` row names at least one live FR and all are `Tested` |
| scenario of a capability | its path passes an FR of that capability (the P3 derivation) |
| open gaps | untested FRs + unproven scenarios + one when no scenario passes through |
| FR outside every declared capability | counted apart (`unassigned`), in no row, in the verdict sentence when untested |
| scenario without a path | never proven, on no row, counted in `summary.scenarios_without_path` and the verdict sentence |
| grade line | `Grade <letter> (<floored score>/100)`, then what is wrong: a cross-check never run, unreadable, partial, failed or older than `CROSS_CHECK_STALE_DAYS` (30), and dimensions with a gap; joined by `, but` for A/B (`grade.contradicts`), else `;`. Age changes the sentence, never the grade. With nothing wrong: `...; the cross-check passed <n> days ago.` (`today` at 0, no age when unknown). Ungradeable: `Not gradeable` |

**`.shipwright/compliance/intent-report.json`**: the same numbers, published as `shared/schemas/intent_report.schema.json` (`report_version` 1; nothing else defines the shape). Additive contract: readers ignore unknown keys; a change of meaning bumps the version.

- Written only when `.shipwright/planning/intent.md` parses (else a stale copy is removed and the dashboard shows the grade line without a table).
- **Write order** (`generate_file`): render both, check the report (`intent_report.unpublishable`; a report breaking its shape raises and replaces neither; an unreadable schema or missing `jsonschema` does not block), then replace `dashboard.md`, then the report, each atomically (`shared/scripts/lib/atomic_write.py`, `durable_atomic_write`). No cross-file transaction: an OS error writing the report warns and leaves the dashboard current; interleaved runs in one worktree can pair files of two runs (compare `generated` with `Generated:`).
- Readers go through `shared/contracts/compliance.py`: `read_intent_report(project_root)` returns `None` without a report, retries a Windows sharing violation (`durable_read_text`) and raises `ValueError` for a damaged one; also `validate_intent_report`, `intent_report_schema_path()`, `INTENT_REPORT_RELPATH`, `INTENT_REPORT_VERSION`. Pinned by `integration-tests/test_intent_report_contract.py`.
- **Snapshot lists:** `derived_snapshots.INTENT_REPORT` is in `DERIVED_SNAPSHOTS`, not in `RESTORABLE_SNAPSHOTS` (no iterate commits it, a mid-run reset must not restore an older one; carried across an integrate merge best-effort). Gitignored (`shared/templates/shipwright-gitignore.template` and the framework block), so no churn artifact; `compliance_refresh.EXCLUDED` keeps the release refresh from committing it.

## The drift reviewer: two readings that must agree

The AI half of the drift check. It runs at iterate F1 (Drift Check) on every change, for the requirements the change touches (`plugins/shipwright-iterate/skills/iterate/references/F1.md`; a skill step, no hook, nothing blocks: exit 1 is a warning for the F12 summary). The release sweep stays code only.

`uv run shared/scripts/tools/ac_drift_review.py --project-root <p> [--changed-since BASE_REF [--event-json F] [--max-frs N]] [--fr FR-xx ...] [--emit-triage] [--evidence F] [--json] [--dry-run]` reviews with real model calls the requirements the change touches plus any `--fr`; with neither flag, the ones the code check D1 routes (`shared/scripts/lib/ac_drift.py`).

| What | Rule |
|---|---|
| Reads | specs and `intent.md` (capabilities, Capability column, non-goals) via `lib/ac_drift_review_inputs.py`; `--catalog-file`, `--intent-json` read fixtures |
| Which requirements | `--changed-since` (`lib/ac_drift_touched.py`) unions, spec first: criteria added, reworded or removed, name/description changed or new requirement; `affected_frs`/`new_frs` of the F5b extras (`--event-json`); FR ids in added or removed diff lines outside `.shipwright/` (untracked files count). Only FRs with criteria; at most 12 (`--max-frs`), the rest named on stderr. Without a usable `intent.md` (capabilities and Capability column) not applicable (exit 0). An `intent.md`-only change triggers nothing; an untouched requirement waits for the next change or a manual `--fr` |
| Agreement | a card needs two independent readings that both say `drift` and name the same theme (`lib/ac_drift_agree.py`: same capability or non-goal id, or half of the shorter theme's content stems). The second reading runs only after a first `drift`. A lone theme is `disputed` (evidence kept, no card); an incomplete reading is `not_checked`. Summary limits (8 sentences, 2000 characters) are equal in agent file and code (tested) |
| The two calls | `back_translate`: ONLY one requirement's criteria (no id, name, description, capability) → `{"summary"}`; `compare`: summary next to the requirement, its capability, other capabilities and non-goals → `{verdict, kind, cap, non_goal, theme, reason}` |
| Isolation | each call is its own `claude -p --model sonnet` process (`lib/ac_drift_review_model.py`) in an empty directory: `--tools ""`, empty MCP file, `--setting-sources ""`, no session record, user CLAUDE.md and memory off; data on stdin, instructions (body of `plugins/shipwright-compliance/agents/ac-drift-reviewer.md`) in `-p`. The agent file has `model: inherit` (an Agent-tool spawn passes `model=sonnet`) and `tools: Read` (an empty list is undocumented for plugin agents; the CLI route has none) |
| Code checks answers | `lib/ac_drift_review.py`: closed shapes, lengths, existing ids, field rules (cap only for `other_cap`, non-goal only for `non_goal_violated`, a capability other than its own). Criterion text is fenced as data, tag lookalikes stripped |
| Fallback | one retry per call, then `not_checked` with the reason, no card, exit 1 (also when a card cannot be written). A wrong answer can only create or miss an information card |
| Flagged criteria | chosen by code (D1), never the model |
| Writes | `--emit-triage`: one card per agreed finding (`source=drift`, `severity=low`, `kind=maintenance`, `dedup_key=drift:<FR>:ac-theme`, no recency window, outbox on idle main, never into a non-Shipwright tree). `--evidence` writes inputs, answers, cost |
| Intent status | an unconfirmed element reaches `compare` labelled `(not confirmed by the operator)` as a hint only |
| Relation to I11 | I11 keeps its own merged finding per FR; this card stands alone |
| Cost | two calls (about USD 0.03) per clean FR, four (about USD 0.06) per flagged one, at most 12 per change (about USD 0.75, about 1.4 with all retries); overall deadline `--deadline-seconds` (480 with `--changed-since`, none manually) and a breaker after the first transport failure, naming what is left (exit 1). Never run by a hook |

The Codex bundle does not include it.

## Scenario markers and the per-change scenario selection

**Marker.** `pytest.mark.scenario("SCN-xx")` binds a test to one key scenario of `intent.md` (module `pytestmark`, class or function). It is registered next to `covers` in every pytest config that registers `covers` (root and each plugin; `test_scenario_bindings_real.py` keeps the lists equal) and read from source by `shared/scripts/tools/scenario_index.py` (AST, no imports). Only the literal form counts; a non-literal argument, an aliased mark (`mark.scenario`, `pt.mark.scenario`) and an unparseable file naming `mark.scenario` are reported. A mark inside `pytest.param(marks=...)` or under `if`/`try` is neither read nor reported. The F11 test-tag gate treats it like `covers`/`covers_none` (`_tag_binding_py._is_tag`): binding a test is not a body edit.

Bound: SCN-01 (iterate golden trace), SCN-02 (simple pipeline), SCN-03 (release golden S-scenarios, deploy release/health/rollback), SCN-04 (adopt evidence stamp chain), SCN-05 (profile resolution, brief to run config, architecture rules CLI), SCN-06 (security finding to triage, decision surviving a sweep), SCN-07 (parallel merge cascade, culprit attribution), SCN-08 (grade CLI), SCN-09 (install), SCN-10 (audit run, group I). Every other scenario is listed in `shared/config/scenario_selection.json` under `unbound` with its reason (SCN-14 unattended overnight run, SCN-11 Codex being removed, SCN-17 the update script needs a remote).

**Selection** (`shared/scripts/tools/select_scenarios.py`; decision `scenario_select.py`, reach `scenario_reach.py`). Takes the merge-base diff against `--base-ref` (default `origin/main`, `suite_gating_paths.changed_paths`) and with `--json` prints one object (`schema` 1): `reached` (ranked, nearest hop of up to five changed files), `selected` (at most `max_scenarios` = 2 within `budget_minutes` = 5, each with `runs[]`, one pytest invocation per test root), `dropped` (with reason: cap or budget), `unbound`, `blind` (changed files the reach cannot see: every name ignored, or a python module with an ignored stem), `unreached`.

- Paths under `ignore_paths` (`.shipwright/`, `CHANGELOG-unreleased.d/`) are counted in `bookkeeping_files_ignored`, not matched.
- A file reaches a scenario test when the test, a helper it imports from its own folder tree, or a conftest above it names it; names are followed up to `max_hops` 3 (generic names in `ignore_names` are not), the same "names" reading as F0's unit selection (`suite_selection_refs.tokens_of`). A helper closure stops at its test root.
- Ranking (total order): FR overlap with `--frs`, reach score (`sum 1/(1+hop)`), cheaper run, id. Minutes come from the config's measured `minutes`.
- **Exit codes:** `0` selection made (possibly empty) or `--check` clean; `2` bad usage or unreadable config or `intent.md`; `3` changed files cannot be worked out (selection EMPTY with the reason); `5` `--check` found a problem.

**Check** (`select_scenarios.py --check [--json]`) fails on: a malformed mark, a bound scenario not in `intent.md`, a scenario neither bound nor `unbound` with a reason, or both, a misfitting `unbound`/`minutes` entry, a bound scenario without `minutes`. `test_scenario_bindings_real.py` runs it on this repo.

**Measurement** (`shared/scripts/tools/measure_scenario_selection.py`): `time` runs every bound scenario (must be green, else exit 4) and prints minutes (golden release tests need a POSIX shell; the config figures come from WSL via `scripts/f0.py`); `history --count 20` replays the selection on the last squash merges with today's bindings, printing reached, taken, dropped, minutes, target, and `reached_more_than_cap`/`none_reached`.

**Release suite:** `run_release_suite.py` runs every bound scenario in full before a release (gate in `release.py prepare`, see "Release suite gate"). Nothing wires the per-change selection into F0; the scenario tests are ordinary tests already covered by F0's unit selection and CI.

Harnesses:

- **SCN-01:** `integration-tests/test_scn01_iterate_golden_trace.py` runs the real iterate tools (`classify_complexity`, `setup_iterate_worktree`, `ac_decision` + `write_plan_stub`, `record_review_pass`, `finalize_bundle`, `verify_iterate_finalization --strict`) on a scratch project with stubbed `gh` (`shared/testkit/release_scratch.py`, `gh_stub.py`), offline (`UV_OFFLINE`, dead proxy), canned request, diff, replies and "checks green"; legacy root-file layout. Golden trace `integration-tests/golden/scn01_iterate.trace.json`, regenerate only on purpose: `uv run integration-tests/_scn01_trace.py --regen`.
- **SCN-02:** `shared/testkit/pipeline_scenario.py`, test `integration-tests/test_scenario_simple_pipeline.py`, golden trace `integration-tests/golden/scn02_simple_pipeline.trace.json` (renew: `uv run shared/testkit/pipeline_scenario.py <path>`): the real orchestrator CLI and phase gates with canned phase output and a real loopback fetch of the built app.
- **SCN-09:** `shared/testkit/install_scratch.py`, test `shared/tests/test_scenario_install.py`: the real `install.sh` and `verify-setup.sh` on a throw-away machine (empty HOME, a clone path with a space, stand-ins for `claude`, `uv`, `curl`; Git Bash `usr/bin/bash.exe` on Windows).

## `change-history.md`, `sbom.md` and `audit-report.md`

**`change-history.md` is a pointer:** provenance header, `Total commits: N`, a pointer to the dashboard block and `CHANGELOG.md`, and the `## AI Attribution` rows (`Total commits`, `AI-assisted commits`, `Human-authored commits`). The detail is the dashboard fold **Change activity** (`_change_activity.py`): work events per capability, last 30 days and all time, and the AI share. Capabilities are the intent report's (`report["capabilities"]`; no or undeclared capability is *Unassigned*); an event counts under every declared capability of its requirements, under *Unassigned* only when none; the window is measured against the pinned `data.timestamp` (`n/a` without one); AI share counts commits whose author or `Co-authored-by` names Claude (`CommitEntry.is_ai_assisted`). An unreadable git history while work events exist reads "Commit history unavailable", never 0 percent or "No commits found".

**`sbom.md`** opens, under its header, with at most 10 lines (`sbom_render.summary_body`, cap `BODY_MAX_LINES`): package count with runtime/dev split, license counts, `## Action items` (copyleft, then declared-none, then unresolved; at most three, then `+N more`; "every license is resolved" only when none is unresolved or copyleft), a pointer line. The full table stays in a `<details>` fold, because a tagged release must list every package. The same producer writes **`sbom.cdx.json`** (`sbom_cyclonedx.py`, CycloneDX 1.5; tests pin the required structure, the official schema is not shipped): derived and local, gitignored, in `DERIVED_SNAPSHOTS`, not `RESTORABLE_SNAPSHOTS`, best-effort carried, excluded from the release refresh (`compliance_refresh.EXCLUDED`; publishing it is an operator decision). Nothing consumes it.

**Dependency dedup** is one collector step (`collectors/_dep_merge.merge_dependencies`, end of `_collect_dependency_rows`; markdown, CycloneDX and dashboard counts read it). Identity: ecosystem, canonical name, version (PEP 503 for pypi; npm only case-folded). Scope is `runtime` if any use is; license evidence prefers resolved over `unknown` over `not-installed` (two resolved licenses keep the alphabetically first). npm version = installed (lockfile, else `node_modules/<name>/package.json`), else the declared range; an unlocked python row carries the pyproject floor. Such rows (`DependencyInfo.declared`) are marked `shipwright:version-kind = declared-range`, and equal ranges with different installed versions stay two rows.

**`audit-report.md`:** header (`# Shipwright Detective Audit`, blank, `Generated:`, `Project:` = directory name, never a machine path; `audit_freshness.mark_audit_report_stale` inserts its banner after it), one bold result sentence, **What this audit asks** (a plain question per group with outcome), **Failures** (found, why it matters from `_audit_report_render.GROUPS`, fix; the import-gate error first), **Advisories** (passes whose detail starts with `advisory`, with fix), passes folded, everything not run as ONE folded line with no fix command. A failed check is never folded.

**Readers** (pinned by `shared/tests/test_report_cleanup_readers_inventory.py` and `plugins/shipwright-compliance/tests/test_report_cleanup_readers.py`):

| Reader | What it uses |
|---|---|
| `phase_validators_late.py` | both files exist |
| `verifiers/infrastructure_checks.py` (I3, I4) | mtime of `change-history.md`, freshness of `sbom.md` |
| `audit_staleness.py`, `group_e.py` (E3, E4) | body against a fresh render, headers stripped |
| `compliance_report.py` | link text, artifact rows; the copyleft warning points to `sbom.md` |
| `shared/tests/_real_producer_fixtures.py` | body markers `\| Total commits \| 2 \|` and `requests` |
| `compliance_refresh_produce.py` | the "git history could not be read" line in `change-history.md` and `dashboard.md` (`shared/scripts/history_marker.py`): refresh refused (`history_unavailable`), `--allow-shrink` included |
| `compliance_refresh.py` (release, `--refresh-pr`) | body size: `content_floor_violation` refuses a regenerated file under half the committed one; a legitimate shrink (e.g. a report format change) needs one `--allow-shrink`, which names the waived paths |
| `derived_snapshots`, `churn_merge`, `artifact_migrations`, `update_compliance` | names in snapshot/regenerate lists, directory move |
| adopt `dry_run_reporter.py`, security `pr_review_skip_safety.py` | write path, a comment; never the body |
| WebUI `shipslog-docs-reader.ts` (e2e A16/A16b) | lists both by name, skips missing silently; fixtures seed their own bodies |

**Dropping these files** needs the WebUI iterate first (as for `test-evidence.md`); then one Shipwright iterate drops the validator requirement, I3/I4, the snapshot lists, the E3 render and the adopt seeding.

## Config File Data Flow

The `shipwright_*` settings, baselines and registers named below live in `.shipwright/config/` (the dev-server record in `.shipwright/runtime/`); only the event log `shipwright_events.jsonl` and the run-config pointer stub stay at the project root. A project that still keeps them at the root stops with `root_after_flip` until migrated (`docs/migrations/root-files-into-config.md`).

| Config File | Written By | Read By |
|---|---|---|
| `shipwright_run_config.json` | orchestrator.py (`phase_tasks[]` only through `phase_task_lifecycle`, incl. `skipReason`, the gate record, the `version` rotation) | All phases (resume), dashboard, validators |
| `shipwright_project_config.json` | /shipwright-project | Orchestrator (splits), compliance (requirements), validators |
| `shipwright_build_config.json` | /shipwright-build, update_section_state.py | Orchestrator (progress), dashboard, compliance, validators |
| `shipwright_test_results.json` | test-runner (full record); `record_coverage_total.py` (`coverage` block); `stamp_test_results.py` (`source_state` block; last step of test Step 5 and iterate F5) | Compliance (test evidence), validators |
| `.shipwright/agent_docs/iterates/<run_id>.test-results.json` | iterate F5c `append_iterate_entry.py`: validates `iterate_latest.run_id`, then atomically installs the exact bytes of `shipwright_test_results.json` once. Tracked, never summary-retention-pruned; `shipwright_test_results.json` stays out of iterate commits | F11 immutable-evidence gate |
| `shipwright_compliance_config.json` | update_compliance.py, run_audit.py (`last_audit`/`last_full_audit`) | Compliance (phases_covered; audit record → the `Consistency-audit:` line of every evidence document) |
| `.shipwright/compliance/release-audit.json` (tracked) and `.shipwright/runtime/release_audit.json` (gitignored local record) | see below | `Consistency-audit:` line and the dashboard's Consistency Audit section (release audit first, on-demand runs second); `lib/release_audit_record.py` |
| `shipwright_plan_config.json` | /shipwright-plan | Build (section references) |
| `shipwright_model_config.json` | Operator, hand-authored | see "Model tier config" |
| `shipwright_iterate_config.json` | /shipwright-project or /shipwright-adopt; operator overrides | /shipwright-iterate, see "Iterate config keys" |
| `panel_authorization.json` (a conversion campaign's T0 folder), `SHIPWRIGHT_PANEL_CODEX_HOME` | Operator, on main / in the shell | Conversion panel unit `Tq` (`conversion_panel.py external`): routes fixed (GPT: locked-down Codex CLI; GLM: `openrouter`). The env var names a logged-in Codex home without a global `AGENTS.md`; unset, `CODEX_HOME` or `~/.codex` is used and refused when it has one (`docs/plugin-conversion-rules.md`) |
| `shipwright_changelog_config.json` (optional) | Operator | `/shipwright-changelog` Step 5.4 (`sync_release_manifests.py`: `published_manifests`, e.g. `bootstrapper/package.json`, kept at the release version) and `changelog_checks.check_manifest_version_matches_tag` (Step 7). Absent or empty = no-op. `plugins/shipwright-changelog/skills/changelog/references/manifest-sync.md` |
| `shipwright_project_session.json` | /shipwright-project | session resume |
| `shipwright_plan_session.json` | /shipwright-plan | session resume |
| `external_review_state.json` | see "External review marker" | `check-plan-gates.py --gate review` (plan Step 6), `setup-planning-session.py` resume gate, compliance `W5`, evidence collector, all via `evaluate_review_state` |
| `shipwright_security_config.json` | /shipwright-security | /shipwright-security, compliance (scan results) |
| `findings.json`, `.shipwright/securityreports/latest.json` (+ `history/scan-*.json`) | /shipwright-security (`scan.py`, `run_scan_and_report.py`) | `generate_security_report.py`, `security.yml` critical gate (jq), `shared/scripts/security_findings.py`; see "Security scan outputs" |
| `.shipwright/triage.jsonl` (`security-scan:{repo}` unit) | /shipwright-security (`security_triage_emit.emit_scan_card`, via `run_scan_and_report.py` + `generate_security_report.py`) | Triage Inbox / Command Center |
| generated gitleaks TOML (temp) | `gitleaks_config.render_config` | `gitleaks` CLI |

**Release-audit record writers.** `refresh_compliance_docs.py --verify-commit --release-audit` writes the local record (`tools/release_audit_flow.py`). `--stage` (release) and `--pr` (documents-only refresh, `compliance_delivery.deliver_pr(extra=...)`) carry it into the committed slot. `--stage --release` (`tools/release_audit_candidate.py`) writes it BEFORE the release commit, with finding ids in `open_ids`.

**Model tier config** (`shipwright_model_config.json`, optional, in `.shipwright/config/` of the MAIN repo; schema `shared/schemas/model_config.schema.json`; absent = `inherit` for every role):

- `/shipwright-iterate` and `/shipwright-build` resolve the per-role Claude tier (`review`/`finalization`/`execution`/`plan_review`) at Planned Run Summary / Session Report via `resolve_model_tier.py` (`lib.model_tier_config`). Plan Step 5-int and 5-int-arch and iterate's internal review sub-steps resolve `plan_review` before the cross-plugin spawns (without shipwright-plan: `Ran: no (shipwright-plan not installed)`).
- An optional `floors` block is read at F11 by `review_record_model_tier`'s advisory `model_tier_note()` (never blocking): `review` judges `spec`/`code`/`doubt`; `plan_review` judges `plan_internal` and `architecture_internal`, never the external `plan` row.
- `codex_review`/`codex_plan_review` (a Codex model slug) set the Codex-CLI review transport's model (`lib.codex_review_transport.run_codex_review`). Precedence (`lib.codex_review_model_resolution.resolve_codex_review_model`): `review_via_codex.py --codex-model` > `SHIPWRIGHT_CODEX_REVIEW_MODEL` (spec/code/doubt) or `SHIPWRIGHT_CODEX_PLAN_REVIEW_MODEL` (plan_review) > config key > `CODEX_REVIEW_MODEL` (`gpt-6.2-sol`). Only a syntactic allowlist validates the slug.

**`CODEXTENDER_ACTIVE`** (env var set by whatever launches `claude` in Codextender mode): every `--driver claude|codex` selection in plan, build and iterate takes the `codex` roster (`{glm, opus}`) when it is set, because the diff was authored by a Codex-backed model, so the `claude` roster's OpenAI leg would not be independent. This covers hardcoded `claude` sites and `{driver}` placeholders (Resolution rule in iterate `references/iteration-planning.md`). Any non-empty value counts (disable by unsetting). It is separate from `is_codex_runtime()` (`shared/scripts/lib/codex_runtime.py`), which asks whether the plugin root is a Codex bundle and is `False` under Codextender; do not merge them.

**Iterate config keys** (`shipwright_iterate_config.json`; project values deep-merge over `shared/config/external_review.json`):

- `events_context.mode`: `compact` (default), `shadow` (compact prompt, measures full cost), `full` (explicit rollback/forensics).
- `external_review.gpt_leg.provider` (`api` default | `codex`): transport of the "openai" reviewer (OpenRouter/direct metered, or Codex CLI); `external_review_config.gpt_leg_provider()`; falls back to `api` when codex is unavailable.
- `external_review.gpt_leg.routes` (optional ordered `codex`/`openrouter`/`direct`; `external_review_routes.gpt_leg_routes()`): falls through on runtime failure too, recording each skipped or failed route in `attempts`. Applies to the `external_review.py` command and key/availability checks; `llm_review.run_review` (adopt's onboarding review) still follows `provider`.
- `external_review.require_all_legs` (default `false`): fewer answers than `reviews_expected` exit 1, `success: false`; `mark-review-state.py --partial --missing-legs <legs>` records it as `completed` plus `partial`.
- `agent_doc_ceiling.blocking` (default `false`): see the size ceiling below.

**External review marker** (`external_review_state.json`; written by plan Step 5b and iterate medium+ via `mark-review-state.py`, with per-reviewer `verdicts` and derived `contradiction`): `marker_schema` 4 = `glm`/`openai` (`--driver claude`), 5 = `glm`/`opus` (`--driver codex`), 6 = `model-1`/`model-2` (operator gateway, `SHIPWRIGHT_REVIEW_GATEWAY_*`), all from `CURRENT_REVIEWER_ROSTERS` via `schema_for_roster()`. Readers also accept schema 3 (`deepseek`/`openai`), schema 2 (`gemini`/`openai`) and unversioned markers, and fail closed on mixed or triple sets. The review CLI emits `review_schema: 2` (1 was implicit, `gemini`/`openai`).

**Security scan outputs.**

- All three findings files carry a `coverage` array, one row per weakness class, `status` ∈ `covered`, `degraded`, `not_requested`, `not_available` (`scan_coverage.build_coverage()` from capabilities, scan types, scan errors). A crashed tool already sets `degraded: true` and fails; `coverage` makes a never-installed tool visible. Empty or absent means "not reported" (unknown, never clean). `schema_version` stays 1. A manifest read from a caller file is sanitized (`coverage_sanitize`). Incomplete coverage is not a CI verdict.
- The `security-scan:{repo}` card is ONE collapsed card per repo (counts per severity, unchecked classes, a launch payload telling the agent to state the counts and ASK the scope before fixing), alongside the unchanged per-finding mirrors (`{tool}:{rule}:{file}:{line}`). Labels and caller values are rendered as data, since the payload is read back as instructions.
- `gitleaks_config.render_config` EXTENDS a project `.gitleaks.toml` (`[extend] path`), so local and CI scans honour the same accepted findings. `extend.useDefault` and `extend.path` are mutually exclusive, so the project file then owns the built-in ruleset; a config with no rules makes the `secrets` coverage row `degraded`.

### Where the root file names live: `shared/scripts/lib/shipwright_paths.py`

No module names a root `shipwright_*` file itself: it asks the resolver, which holds one registry row per file (key, name, kind `config|baseline|register|derived|marker|state|pointer`, lock, whether it moves).

- API: `rel(key)` / `path(key, root)`; `main_path(...)` for the file read at the MAIN repo root (`shipwright_model_config.json`); `rel_at(key, commit)` for readers using `git show`, `cat-file`, `ls-tree` or `git status --porcelain`; `lock_for(key, root)` (only `run_config` and `ac_registry` have a data-file lock; the events lock serialises `sync_config`) and `lock_beside(path)`; lists `CONFIG_MARKERS`, `CONFIG_FILES`, `DERIVED_SNAPSHOTS`, `RESTORABLE_SNAPSHOTS`. The layout move changed no lock: every lock is the same lock file, kept at the root whichever place the data lives in.
- `FLIPPED = True`: `path()` and `planned_rel()` target `.shipwright/config/`; `path()` looks in the new place first (`.shipwright/runtime/` for dev-server state), then at the root; a root file without a migrated copy raises `root_after_flip` (nothing is written until migrated); two copies raise `LayoutError`. The root keeps only the run config's `SHIPWRIGHT-POINTER/1` stub and the event log. Under pytest the resolver stays legacy unless `SHIPWRIGHT_TEST_FLIPPED=1`.
- Every reader and writer of a moving file goes through it, hooks included (`session_start_using_shipwright`, `master_stop_check`, `suggest_iterate`, `required_checks_state`, `generate_handoff_on_stop`, `iterate_worktree_gate`); a hook's stale-cache fallback still names the root file. `test_shipwright_paths_constant_joins.py` forbids joining a root to a name frozen at import.
- **Startup effect.** Plugin code appends `shared/scripts/lib` to `sys.path` for that one import and restores it (its own `lib` must not be shadowed), so a plugin cache newer than its `shared/` cache fails at import: cache sync (`scripts/update-marketplace.sh`, `scripts/check_plugin_cache_sync.py --strict`) is a hard step after a merge.
- **Guard:** `shared/tests/test_shipwright_paths_guard.py` fails on a new literal, a built `shipwright_<name>` or `.lock` suffix, a git-object reader using `rel()` instead of `rel_at()`, and an unlisted rule over the whole `.shipwright/` tree (allowlists carry reasons). Bash, YAML, deploy-profile JSON, SKILL/agent/reference markdown and templates are held to a per-file count that may only fall (`shared/tests/fixtures/shipwright_paths_carriers.json`; regenerate: `uv run python shared/tests/_shipwright_paths_scan.py --write`).

#### What a module does on `LayoutError`

Two copies (or an unfinished move) are never guessed at. `LayoutError.say(who)` writes one `[shipwright:<who>] <fix text>` line to stderr.

- **Gates fail closed** with the fix text and their infra exit, never a bare traceback (exit 1 would alias "blocked"): `check_ac_ratchet_f0`, `check_ac_coverage_ratchet`, `fr_split` (exit 2), `validate_adoption` (a finding, exit 1), Brief intake and `brief_resume_guard` (`layout_error` refusal; a run config nobody can read may record a package), `iterate_test_results.read_current_evidence` (`EvidenceError`), compliance audit A4 (FAIL, never skip; `load_audit_config` hands it to A4). A baseline never widens what it excuses (`known_failures`: present and malformed). A partial audit (`--only` without A) refuses while the audit config is in two places.
- **Hooks and readers fail open and say so:** `suggest_iterate`, `session_start_using_shipwright` (checks every moved file), `master_stop_check`, `required_checks_state` (env value or default), `check_file_size` (default limit), `iterate_worktree_gate` (does not arm), the RTM gate (default threshold plus warning), `warning_followups` and `iterate_tests_block` (no result from a guess), `generate_handoff_on_stop` (partial handoff naming the fault).
- **Writes refused:** event appends while the sync config is faulty (`require_writable_layout`; a guessed `legacy` could split a drops repo's log), evidence producers (`refused_layout_error`), the adopt event seeder. Readers get `legacy`, `events_sentinel` writes nothing, each says so once per process; the orchestrator says a refused best-effort event, teardown absorb and follow-up seal report two sync configs.
- **Probes over a foreign root** read the state as "a Shipwright project is there" (`nested_project_detector`, `setup_adopt`); `finalize_security_compliance` reads it as pipeline mode.
- Pinned by `shared/tests/test_layout_error_handling.py` and one per plugin root (`shared/testkit/layout_states.py` builds the state); `shared/tests/test_layout_error_inventory.py` lists every production caller: each names `LayoutError` (or asks `layout_fault`) or is in `PROPAGATES` with a reason; a new caller in neither fails. `shared/scripts/hooks/` is a sensitive path for PR review, like the plugin hooks.

---

## Context Loading by Phase

Each plugin reads project context at startup.

### Artifact Read Matrix

| Artifact | project | design | plan | build | test | deploy | iterate | compliance |
|----------|---------|--------|------|-------|------|--------|---------|------------|
| constitution.md | read | read | read | read | read | read | read | read |
| CLAUDE.md | ext | C2 | C2 | C2 | — | — | B2 | — |
| conventions.md | ext | — | C2 | C2 | — | — | B2 | — |
| conventions.md architecture-rules block (written by `render_architecture_rules.py`) | — | — | — | `code-reviewer` (section review) | — | — | `code-reviewer` (cascade, campaign sub-iterates, 3f-bis) | — |
| decision_log.md | ext | — | C2 | C2 | — | — | B2 | read |
| decision-drops/*.json (pending, 20 newest) | — | — | — | — | — | — | B2 | — |
| decision-drops/bullets/*.md (pending: 20 newest + `N more pending`, warning > 40; `route_bullets.py --summary`) | — | — | — | — | — | — | B2 | — |
| architecture.md | ext | C2 | C2 | C2 | B2 | — | B2 | — |
| sync_config.json | ext | — | — | — | — | — | B2 | — |
| spec.md (all splits) | ext | Step 1 | own | own section | — | — | B2 | read |
| git log | ext | — | C2 | C2 | — | — | B2 | read |
| test_results.json | — | — | — | — | B2 | B3 gate | B2 | read |
| visual-guidelines.md | — | creates | — | build | 3.6 | — | design ref | — |
| events.jsonl | — | — | — | — | — | — | post-Scout bounded query (`full` explicit only) | read |
| area_catalog.json | project seed | — | plan seed | build refresh | — | — | post-Scout match + refresh | — |
| run_config.json | — | — | — | — | — | — | B2 | read |
| stack profile `traceability.test_roots` (project + bundled profiles, never `~/.shipwright/profiles`) | — | — | — | — | — | — | — | read (`test_links` collector, only when `shipwright_compliance_config.json` sets none) |
| project_config.json | — | Step 1 | — | — | B | B2 | — | read |
| build_config.json | — | — | — | D (read+write) | — | — | — | read |
| known_failures.json | — | — | — | — | 2.5/5 | — | — | read |
| claude-plan-e2e.md | — | — | creates | — | 2.5 | — | — | read |

**Key:** `read` = loaded at startup, `ext` = Extension scope only, `C2`/`B2`/`B3`/`2.5`/`5` = step name, `own` = only its own spec/section, `gate` = must pass before proceeding, `creates` = generated by that phase, `read+write` = reads, mutates, writes back, `—` = not loaded.

**Iterate event context.** B2 loads the non-event artifacts, then classification and Repo Scout establish changed paths and likely FRs; only then does `event_context.py query` select the bounded, untrusted-data bundle. A missing or stale catalog falls back to Scout path ownership and bounded recent/global events; an index failure to a bounded direct-log read. No degradation silently expands to full or yields no history. Compliance, verifiers, dashboards and finalization read `events.jsonl` directly. `full` is an explicit, counted operator fallback.

**Always-loaded doc size ceiling.** The iterate context loader (`references/context-loading.md` step 1a) runs `shared/scripts/tools/check_agent_doc_ceiling.py` before reading `conventions.md`, `architecture.md`, `decision_log_index.md`, the constitution and root `CLAUDE.md` (the constitution is the installation's `{shared_root}/constitution.md`; the other four are the project's). It reads only sizes, measures each against ONE ceiling (80,000 bytes) and prints a row per doc; an oversized one says `read about K of N bytes of <path> - not fully read`, so the agent declares the shortfall. Ceiling, doc list and default live in `shared/config/conventions.json` (`agent_doc_ceiling`, ships to every project): **report only**, exit 0. `agent_doc_ceiling.blocking: true` in the project's `shipwright_iterate_config.json`, or `--blocking`/`--report-only`, sets the mode (blocking: exit 1 when a doc is over or unmeasurable); exit 2 = unreadable section or config, or the project root is not a directory. This repo sets blocking, and `shared/tests/test_agent_docs_this_repo.py` runs the check in CI. No hook, no writer, no artifact.

**Codextender read.** `CODEXTENDER_ACTIVE` is read at each `external_review.py` invocation (not cached at phase start), in addition to resolving the driving harness.

### Artifact Write Matrix

Longer rules for several rows follow the tables.

#### Project context and planning

| Artifact | Created by | Updated by |
|---|---|---|
| `CLAUDE.md` | project | — |
| `AGENTS.md` | project, adopt | — (adopt re-runs preserve/append, as for `CLAUDE.md`). Codex CLI reads it natively. Both producers render the same body as `CLAUDE.md` (`host_name="Codex"`) plus `shared/templates/codex-agents-md-appendix.md`: `scripts/lib/agents_md_renderer.py` (adopt), `project-scaffolding.md` step 2 (project) |
| `CONTEXT.md` (project root, domain glossary) | project interview (`shared/scripts/tools/write_context_term.py`, one `Language` entry per sharpened term, `file_lock` + `durable_atomic_write`) | same producer, idempotent upsert; `Relationships` / `Flagged ambiguities` are preserved, never written (no producer; hand-edit only, never during an interview). Format: `shared/context-format.md`. Read via `read_terms()` of `shared/scripts/tools/context_md_format.py` (never re-derive the parser; exact case and prose); read by `verify_grill_trace_completeness.py` |
| `{planning_dir}/grill-traces/<requirement_key>.json` | project interview (`shared/scripts/tools/write_grill_trace.py`, one file per requirement at confirm-before-acting, `requirement-elicitation.md` §9, `--payload-file`) | same producer, upsert per `requirement_key`, never touching another requirement's file. See "Grill-trace completeness gate" |
| `.gitignore` (canonical `.shipwright/` block) | adopt Step E.6 (`shared/scripts/lib/gitignore_canon.py`), project (`write-project-config.py --status complete`) | re-runs back-fill; iterate setup self-heals. See "Gitignore canon" |
| `conventions.md` | project, adopt | `write_decision_log.py` (convention impact), reflection protocol (build, test, deploy, iterate), `render_architecture_rules.py` (marked block: project step 7, adopt generator, manual) |
| `architecture.md` | project | release routing of answered doc-inbox notes |
| `.shipwright/agent_docs/area_catalog.json` | shared `area_catalog.py`, triggered by project or adopt | same producer via plan (planned paths), build (realised), iterate (unmapped provisional). `.shipwright/adopt/derived-catalogue.json` is a separate artifact |
| `sync_config.json` | project | iterate (FR mappings) |
| `{migrations.dir}` (profile) | build, iterate (create + apply DEV, serialized) | deploy (PROD apply only) |
| `.shipwright/reminders.jsonl` (gitignored, MAIN repo root) | `shared/scripts/tools/reminder_cli.py add` | `done`/`snooze` only. See "Reminders" |

#### Decisions and the doc inbox

| Artifact | Created by | Updated by |
|---|---|---|
| `decision_log.md` | project (init) | plan, build, deploy via `write_decision_log.py`; iterate via a per-run drop folded at `/shipwright-changelog` by `aggregate_decisions.py`. See "Decision log rules" |
| `.shipwright/planning/adr/<run_id_sanitized>-<slug>.md` | operator (iterate F3) | manual; never overwritten. See "ADR spec files" |
| `.shipwright/planning/adr/INDEX.md` | `shared/scripts/lib/adr_index.py` | regenerated by `write_decision_drop.py` (F3; F6 must `git add` it), `aggregate_decisions.py` (every real release pass) and adopt Step E (`adr_seeding._refresh_adr_index`, a subprocess call to `rebuild_adr_index.py`, not an import). By hand: `uv run {shared_root}/scripts/tools/rebuild_adr_index.py --project-root .` (never `aggregate_decisions.py`, which folds and deletes drops). Drift guard `shared/tests/test_adr_index_producers.py`. Not in `DERIVED_SNAPSHOTS` |
| `.shipwright/agent_docs/decision_log_index.md` | `shared/scripts/lib/decision_log_index.py` | `write_decision_log.py` and `aggregate_decisions.py`. Lists decisions **in force** only: `- ADR-NNN date title` (title ≤ 85 UTF-8 bytes, no link; design `- DR-NNN (design) …`). Out of force: replaced (`Superseded-by`, a later `Supersedes` field or `(supersedes ADR-NNN)` title marker) or `Status` superseded/deprecated/rejected. By hand: `rebuild_decision_log_index.py`. Drift guard `shared/tests/test_decision_log_index_producers.py`. Not in `DERIVED_SNAPSHOTS` |
| `.shipwright/agent_docs/decision_log_index_superseded.md` | same library | the decisions not in force; created only once needed; staged by `release_commit.py`, re-derived after a merge (`integrate_regenerate.py`), churn-allowlisted. Entries marked by `--supersedes` on `write_decision_log.py` / `write_decision_drop.py` (applied at release; a drop whose target is missing or already replaced stays and is reported). Check F3 fails on a `Supersedes`/`Superseded-by` naming no ADR |
| `.shipwright/agent_docs/decision-drops/*.json` (**tracked**) | `write_decision_drop.py` (iterate F3, in the iterate's own worktree). Required, no default (`lib/adr_answers`): `--supersedes ADR-NNN[,…]` or `none` (stored `supersedes` / `supersedes_none`) and `--kind decision` or `finished-work`; without both nothing is written | `/shipwright-changelog` Step 6 folds and deletes each, keeping and reporting one whose `supersedes`/`kind` cannot be applied; the release commit stages the deletion. F6 stages the directory. Unique file per run, so no `CHURN_ALLOWLIST` entry |
| `.shipwright/agent_docs/decision-drops/bullets/<target>--<key>--<wt8>--<nonce8>.md` (doc inbox, **tracked**) | `write_doc_bullet.py`, `lib/doc_inbox.add_note` | routed at release, never folded. See "Doc inbox" |
| `.shipwright/agent_docs/decision-drops/routing/<note name>.json` (**tracked**) | `lib/doc_inbox.route`, `judge_doc_notes.py`, `route_bullets.py --answer` | See "Doc-note routing" |
| `.shipwright/agent_docs/decision-drops/routing/decided.jsonl` (**tracked**, append-only) | `lib/doc_inbox_ledger.record_applied`, before a note is removed (if the line cannot be written the note stays) | one line per applied note (file name, answer, `answered_by`, votes, text SHA-256, never the text); the release commit carries it with `decision-drops/`; the routing sweep leaves it and nothing reads it back. A removed note: `git log -1 --diff-filter=D --format=%h -- <path>`, then `git show <hash>^:<path>` |
| `.shipwright/agent_docs/decision-drops/INDEX.md` (**gitignored**) | `shared/scripts/lib/decision_drops_index.py` | refreshed by `write_decision_drop.py` and `aggregate_decisions.py`; by hand `rebuild_decision_drops_index.py`. No churn entry, no drift guard; the file lock guards one checkout only |

#### Release artifacts

| Artifact | Written by | Read by / notes |
|---|---|---|
| published package manifests (e.g. `bootstrapper/package.json`) | changelog Step 5.4 `sync_release_manifests.py`, only paths in `shipwright_changelog_config.json` | verified against the COMMITTED blob (`--verify-commit`, Step 6, before `git tag`). `references/manifest-sync.md` |
| `.shipwright/runtime/manifest_sync_result.json` (gitignored) | Step 5.4 | Step 6 `--verify-commit --result-file`: the frozen list of what 5.4 wrote |
| `release_run.json` in the checkout's git directory (`git rev-parse --git-path shipwright/release_run.json`; `.shipwright/runtime/` only outside git) | `release.py prepare` (new, or kept for the SAME version while its tag does not exist) and the real `aggregate` | see "`release_run.json`" |
| `.shipwright/runtime/release_state.json` (untracked) | `release.py commit-and-tag`, after the tag exists and the tag/CHANGELOG check passed | `close-phase`'s `verify` (local and origin tag name this commit) and the release-in-progress guard. Version, tag, release commit, passed checks, time; optional `published_commit`, `merged_via` (`merge`/`squash`/`rebase`), `proof` (`pr_head`, `tree`, `base_before`), written by `release.py push-tag` after a proven squash or rebase merge, read via `scripts/hooks/release_merge_proof.py` |
| `session_handoff.md`, `shipwright_run_config.json` `phase_history[changelog]` | `release.py close-phase`, **dispatched (pipeline) runs only** | see "Changelog close-phase" |
| `CHANGELOG-unreleased.d/Changed/upgrade-notes-<page>_NNN.md` | `release.py prepare` via `write_changelog_drop.py`, once per `docs/migrations` page whose "Do you have to do anything?" answer is not a plain no, never after the version's section exists | `aggregate_changelog.py`; the model reviews it |
| `CHANGELOG-unreleased.d/<Category>/release-fallback_NNN.md` | `release.py aggregate` (real run only), once per cherry-picked bullet, via `write_changelog_drop.py` | rendered and consumed by the same aggregation |
| `release_pr_body.md` in the git directory (never in the tree) | `release.py pr-body` (Step 7) | `gh pr create --body-file`: `## Changelog` plus this version's section; overwritten next release |
| `.shipwright/runtime/release_notes_v{version}.md` (gitignored) | changelog Step 7 `publish_release_notes.py` after the tag push | see "GitHub Release notes" |

#### Dashboards, events and evidence

| Artifact | Created by | Updated by |
|---|---|---|
| `build_dashboard.md` | `update_build_dashboard.py` | build, test, deploy, iterate, **Stop hook** (all plugins). In an iterate-driven project the committed copy comes from the release (`tools/release_dashboard.py`); pipeline phases still commit theirs |
| `session_handoff.md` | `generate_handoff_on_stop.py` | all plugins (Stop hook), `finalize_iterate.py`. See "Session handoff sections" |
| `events.jsonl` (`shipwright_events.jsonl`) | `record_event.py` | build, iterate, test, deploy, changelog, orchestrator (append-only). Campaign sub-iterates (runner Step 4, manual `--campaign`/`--sub-iterate-id`) stamp `campaign` + `sub_iterate_id` into `work_completed` via F5b `--event-extras-json` |
| `.shipwright/runtime/events-context-index.json` | `shared/scripts/tools/event_context.py` | see "Events context index" |
| `.shipwright/compliance/context-cost/events-context-{metrics.jsonl,report.md}` | `event_context.py query` | replaces the run's one metrics line and regenerates the rolling report; never loaded into agent context |
| `test_results.json` | test, iterate | test, iterate |
| `.shipwright/compliance/*` | compliance plugin | `update_compliance.py` (all phases), **Stop hook** (best-effort), `finalize_iterate.py`. See "`ci-security.json`" |
| `.shipwright/compliance/layer_promotion_ledger.json` | `promote_required_layers.py` (ledger entry BEFORE the spec cell it justifies), `record_layer_promotion_decision.py` (operator-only `demoted`/override) | read by the promoter (`latest_decision` gates re-decisions) and F11 `check_binding_completeness`. Never in the triggering iterate's own PR: B1a commits it with the `spec.md` change as its own `chore(compliance):` PR (`layer_promotion_delivery.deliver_as_own_pr`) and rolls the commit out of the iterate branch |

#### Registers, baselines and adopt outputs

| Artifact | Created by | Updated by |
|---|---|---|
| `shipwright_accepted_risks.yaml` (**tracked, human-authored**) | operator | never by tooling. See "Accepted-risk register" |
| `shipwright_inline_suppressions.json` (**tracked, human-authored**) | operator | never by tooling. See "Inline-suppression baseline" |
| `.shipwright/planning/requirement-impact/<run_id>__<phase>__<scope>.json` (**tracked**) | `shared/scripts/tools/record_requirement_impact.py` | design and build. See "Requirement-impact declarations" |
| `.shipwright/adopt/derived-catalogue.json` | adopt Step E (`scripts/lib/derived_catalogue.py`, via `spec_document.write_spec`) | idempotent overwrite. Records which requirements were DERIVED from code and how many nobody confirmed (read by Step H: commit body's required `unconfirmed_fr_count` + banner). Reading FAILS CLOSED: `confirmed` must be a boolean equal to `basis in CONFIRMED_BASES` |
| `.shipwright/planning/intent.md` (adopt) | adopt Step E (`scripts/lib/intent_artifacts.py`: `plan_intent` before the spec, `finish_intent` after; `intent_parser.format_intent` writes) | only when absent and only from the enrichment's `intent` block, every element `assumption`; never `confirmed`, never `.shipwright/intent-confirmations.d/`. An existing file is never rewritten (a re-adopt reuses its ids, matched by capability name and scenario text). `.shipwright/adopt/intent-questions.json` holds one "is it meant to be like this?" question per unconfirmed element; `derived-catalogue.json` gains an `intent` count block (`elements`/`confirmed`/`assumption`/`caveat`) its reader ignores. Gate P reads the result; an element's status never changes a rule |
| `shipwright_known_failures.json` | adopt Step E.18 (`scripts/tools/record_inherited_baseline.py`) | idempotent overwrite, hand-edited later. Read by `shared/scripts/known_failures.load_accepted_baseline` (audit and test phase). `known_failures[]` + `baseline_failure_count` are failing tests; the additive `inherited_coverage_gaps` block never feeds the count (the count excuses a red run). `baseline_observed: false` is the default: onboarding does not run the suite |
| `.shipwright/agent_docs/compliance_overrides.log` (**tracked**) | operator or agent, appending the line a soft-blocked hook names; the hook appends `CONSUMED` (+ untracked `O_EXCL` marker under `.shipwright/locks/`) | `check_rtm_coverage`, `check_security_scan` (`plugins/shipwright-compliance/scripts/lib/compliance_override.py`; one-shot, 30 min). Not `.shipwright/compliance/compliance_overrides.log` (Sec2's input) |
| `.shipwright/triage.jsonl` (**tracked source of truth**) | `shared/scripts/triage.py` | see "`triage.jsonl`" |
| `.shipwright/triage.outbox.jsonl` (**gitignored**) | `shared/scripts/triage.py` | see "`triage.outbox.jsonl`" |
| `.shipwright/runtime/codex-activation/<session_id>.json` (gitignored) | `codex_activation_mint.py` (exclusive-create, once per session) | `codex_pretooluse_gate.py` creates a sibling `.consumed` marker, never rewrites. See "Codex Activation Protocol" |

#### Grill-trace completeness gate

`shared/scripts/tools/verify_grill_trace_completeness.py`, format `shared/grill-trace-format.md`. Registered as `check_grill_trace_completeness` in `shared/scripts/tools/verifiers/project_checks.py::run_project_checks()`, so `_validate_project` re-runs it on every `update-step --step project` and it BLOCKS (Step 8, `references/step-8-completion.md` item 7, documents it).

- STOP conditions: blank dimension, greenfield `assumed`, undefined term, outcome without a fit criterion.
- Structural guards: `grill_trace_coverage` (requirements exist but zero traces and no transcript, or a transcript with zero traces); `interview_transcript_present` and `human_signoff` (`grill_trace_entry_channel.py`: traces without transcript or brief-mode pointer, a pointer/`brief:` trace with no recorded `brief_dir`, or a self-attested `confirmed_by`); `fr_trace_coverage` (ERROR, `grill_trace_fr_coverage.py`: a live FR row without a trace); `glossary_source_available` and `glossary_delta_declared` (`grill_trace_glossary.py`).
- Undefined terms are checked against `shared/glossary.md` (bold bullets) plus `CONTEXT.md` (`read_terms()`).
- Only `/shipwright-project` is wired (`adopt`/`iterate` are reserved surfaces). Structural completeness only, never prose quality.

#### Gitignore canon

- Source of truth `shared/templates/shipwright-gitignore.template`; the line-level merge adds only missing rules inside a managed BEGIN/END block (`merge_canonical_block`). `shared/tests/test_gitignore_template_congruent.py` guards drift against this repo's own block; a new gitignored `.shipwright/` directory is added to the template (it propagates). Self-heal by hand: `uv run shared/scripts/lib/gitignore_canon.py --project-root <path>`. Adopt runs it as its own CLI step.
- `setup_iterate_worktree.py` step 4.6 (`shared/scripts/lib/gitignore_selfheal.self_heal_gitignore`, logic in `gitignore_canon.plan_merge`) commits the back-fill on the iterate branch (a `chore` commit), which keeps `.shipwright/triage.outbox.jsonl` ignored.
- The block re-opens `.shipwright/config/`, ignores its content and re-includes `shipwright_*.json`, `shipwright_*.yaml` and `audit_config.json`, so a basename rule before the block cannot hide a config file. In a migrated repo `shared/scripts/lib/config_gitignore.py` finds a wildcard rule AFTER the block (`git check-ignore --no-index -v` in a throw-away repo, no operator global config) and appends exact-name re-includes when that works; a rule naming the file, or an ignored parent, is only reported (`setup_iterate_worktree` warns with the hidden paths).

#### Reminders

`lib/reminder_store.py` (`FileLock`, tolerant `jsonl_records`); secret-shaped text is refused (`lib/reminder_secrets.py`); append-only `status` events, the last valid event per id wins. **`reminder_cli.py` is the ONLY writer**: the WebUI must call it (its TypeScript lockfile does not coordinate with the Python lock). Created only on the operator's request; no hook or campaign creates one. Never put reminder fields into triage items. Loss on `git clean -fdx` or re-clone is accepted. `reminder_cli.py due` only reads: it folds this store and reads triage through `triage.read_all_items`, returning one versioned list (`contractVersion` 1) of due reminders and parked triage entries with `revisitDue`; triage text is redacted because the WebUI mails it (`shared/tests/test_reminder_due_contract.py`).

#### Decision log rules

- Drop schema `shared/schemas/decision_drop.schema.json`. Each field is hard-rejected over 500 characters; overflow goes into the ADR spec file, linked with `--spec-ref`.
- A record of finished work is not a decision (`lib/adr_retention.RETENTION_RULE`, in both writers' `--help` and iterate F3). A drop with `--kind finished-work` is folded with full text and `Status: deprecated` (no in-force line); a drop without `kind` folds as a decision. No release step cuts new entries to stubs.
- Maintainer tool of this repo only (not shipped): `scripts/repair_decision_log.py --plan <json> [--apply]` stubs duplicates, marks pairs, closes a code block that hid entries, and cuts superseded and finished-work entries to retention stubs (heading, status, date, section, run id, details link, commit hash).

#### ADR spec files

- Named by `run_id` (`lib.iterate_entry.sanitize_run_id_for_filename`), never a guessed number. The first `# ` heading is the `INDEX.md` label (an `ADR-NNN` prefix is stripped; filename fallback): retitle the ADR, never the index. New files must not put an `ADR-NNN` in the heading (the number is assigned at release).
- Adopt seeds into the same folder with the older `<NNN>-<slug>.md` form (`scripts/lib/adr_seeding.py::_seed_adr_spec_folder`); it is a one-time step, and `_next_adr_start_number` reads both the log and the folder.

#### Doc inbox

One `- ` bullet line per file, LF; `<target>` is `architecture`, `conventions` or `learnings`. Written by `shared/scripts/tools/write_doc_bullet.py` (iterate F2/F3a; build, test, deploy reflection) and `lib/doc_inbox.add_note` (`write_decision_log.py --architecture-impact`, and the release's fallback note anchored `ADR-NNN`). The subfolder and `.md` suffix keep `*.json` consumers from reading a note as an ADR.

- **Routed, never folded:** `lib/doc_inbox.route` (called by `aggregate_decisions.py`) removes a note only when its record was answered.
- Readers use the effective text (document + waiting notes): `check_agent_doc_budget`, `check_agent_doc_shape`, `architecture_doc.read_target_texts` (F11 `check_architecture_documented`, Group F5, which also accept a routed note while the run's ADR drop is open), context load B2. `check_decision_drop_committed` also requires the run's note files committed; `check_conventions_reviewed` counts a fresh waiting conventions note; `prompt_injection_scan` scans each file with no allowlist marker and promotes high findings to critical.
- F6 stages `bullets/*--{run_id}--*.md`. The WebUI lists waiting notes from 0.31.0.

#### Doc-note routing

One record per waiting note. Writers: `lib/doc_inbox.route` at release (proposal, `answer` empty); `tools/judge_doc_notes.py` (run by `release.py aggregate` on a real run before routing; writes `panel` verdicts and, on unanimity without a constitution flag, `answer` `rule`/`delete` with `answered_by: reviewers`); `tools/route_bullets.py --answer` (the operator; refused inside an unattended campaign unit).

- The release applies answered records only: `rule`/`check`/`constitution` add one line under `## Rules` (or the named section) of `conventions.md`/`architecture.md`; `check` and `constitution` also file one triage card (source `doc-inbox`); `delete` removes the note. An applied record stays only while an ADR drop of that run is open. Nothing here can stop a release: a damaged record or unwritable doc keeps the note and warns.
- **Reviewers** (`lib/note_panel`, `lib/note_panel_voices`): Claude CLI without tools; GPT over the configured route (`codex` with tools and web search off, an answer showing a tool call is discarded, no fallback; else the chat legs); GLM over OpenRouter. No outside route (or `feedback_iterations: 0`, `doc_note_panel.external: false`): two Claude calls; one outside route: a second Claude call joins; a review gateway cannot be called, so nothing is decided. Off: `doc_note_panel.enabled: false` or `SHIPWRIGHT_NOTE_PANEL=off`.
- They read the waiting notes and the rules sections of the documents their batch touches; batches of five, one 330 s budget (the release allows 400 s), the rest waits. A constitution flag on any note holds back every other verdict of its batch; the second Claude call reads in reverse order; if a voice is known unable to answer, nobody is asked.
- Code keeps back links, invisible (`Cf`) characters, wording about reviewers, safeguards, the constitution or other notes, and a fixed list of destructive and remote-execution commands (`lib/note_panel_screen`). Split, flag or unsendable note: left for the operator (`--list --needs-me`), not re-asked for the same text. Missing or off-schema answer: asked again next release.
- `release.py` reports what was decided (else the waiting count); `close-phase` ignores `bullets/` and `routing/` when checking that drops were consumed.

#### `release_run.json`

Holds version, date, run id, `created_at`, the project root (a state of another root in the same git directory reads as absent), `prepare`'s decisions (mode, autonomy, commit count, `trunk` with `trunk_source`, `prepare_branch`, `drops_before` = bytes of every pending changelog drop, which `cancel` writes back and then removes), `sync`'s evidence and manifest pathspecs (what `commit-and-tag` commits), `commit-and-tag`'s release commit, `record-event`'s branch kind, PR URL and PR base (`branch`, read by the release guard), `release_ended` (`closed`/`cancelled`, set by `close-phase`/`cancel`) and `took_over` (`prepare --take-over-release`). Every later `release.py` call reads the date (`aggregate --release-date` default) and run id (`SHIPWRIGHT_RUN_ID` does not survive separate shell calls). A damaged file reads as absent.

#### Changelog close-phase

- In a dispatched run `release.py close-phase` writes C3 (`generate_session_handoff.py --canon-marker --phase changelog`) and the `phase_history[changelog]` entry the master's gate reads (`orchestrator_pkg/gate_run_id.py`; `single-session-apply` never writes `phase_history`). C2 is met by the dashboard the release wrote before its commit; `update_build_dashboard.py --phase changelog` leaves a release dashboard alone.
- A hand-invoked release writes neither and restores every derived snapshot to `HEAD` (`derived_snapshots.restore_derived_to_head`).
- The release never calls `orchestrator.py update-step`: the tag/CHANGELOG checks (`check_git_tag_exists`, `check_changelog_version_matches_tag`) run in `commit-and-tag` via `checks/verify_release_tag.py`. The master's gate is `_validate_changelog` canon C1-C3 plus `phase_history[changelog]` with the run id.

#### GitHub Release notes

`publish_release_notes.py` extracts the tagged `CHANGELOG.md` section from the git blob (`extract_changelog_section.py`), condenses it in one tool-less LLM completion (`condense_release_notes.py`, no tool definitions, so injected text cannot act), and gates it with `validate_release_notes.py` (fixed headings, size cap, no raw HTML, bare URLs or off-repo links). `create_github_release.py` runs `gh release create --verify-tag --notes-file` with exactly those bytes. Best-effort, never blocks; each stage reports `ok`/`exists`/`skipped: <reason>`/`failed: <reason>` in the Step 7 summary. `publish_release_notes.py`, `condense_release_notes.py` and `verify_iterate_finalization.py` carry a PEP 723 `# /// script` header, so plain `uv run` works anywhere; `finalize_iterate.py` launches compliance `update_compliance.py` with `uv run --project`. Older tags are not backfilled. `references/release-workflow.md`.

#### Session handoff sections

Renderers in `shared/scripts/lib/`:

- `handoff_iterate.render_iterate_progress`: reads `.shipwright/planning/iterate/{run_id}/reviews.json` (`lib.review_record_core`) and reports `not started`/`not due yet`/`interrupted`/`complete`/`unreadable`. Best-effort: B1's resume check reads `reviews.json` itself.
- `handoff_pipeline.render_pipeline_phases` (`## Pipeline Phases`: finished, interrupted, failed phases and the dispatch pointer), from `run_config.phase_tasks[]` plus `.shipwright/run_loop_state.json`; absent for configs without `phase_tasks[]`. It sits above the event-derived `## Recovery` tally. The finished count is measured against `run_config.pipeline` (or the task count if larger). The pointer is called *dispatched* only when attempt ≥ 1 or the task is `in_progress`, else **Next up**.
- `shared/` must not import from a plugin, so the loop-state path is duplicated; `integration-tests/test_handoff_reads_real_loop_state.py` fails on drift.

#### Events context index

Disposable, gitignored, rebuildable from the event log, area catalog and git history (`shared/scripts/lib/commit_trailers.py` backfills `commit`/`changed_files` from `Run-ID:` trailers). Cache validity checks the log fingerprint AND the re-resolved base-ref sha (`coverage.commit_map.resolved_sha`). `coverage.fields.<key>` splits `unavailable` into `not_applicable` (no run_id/commit linkage) and `missing` (actionable); `supersedes_event_id` is only `not_applicable`. `coverage.missing_work_completed` lists capped (`truncated`-flagged) event ids with a missing field. Never an audit source.

#### `ci-security.json`

When a phase regenerates the dashboard, `update_compliance.py` first runs the fail-soft network producer `plugins/shipwright-compliance/scripts/tools/refresh_ci_security.py`: it pulls the latest `security.yml` run's `findings.json` (shared `github_api` helpers) and rewrites the tracked, public-safe `.shipwright/compliance/ci-security.json` (scan date, findings by severity, critical-gate verdict, prompt-injection count). The dashboard reads only that file; `_control_block.build_grade_inputs` lights the Security dimension from it (`open_high_critical` → `security_open_high_critical`; n/a when not ingested). No gh, no fresh run or fetch failure leaves the file untouched.

#### Accepted-risk register

`shipwright_accepted_risks.yaml`: `target`, scanner-native `rule`, `expires` re-review date, `rationale_ref` (must NAME a recorded decision), `statement`. It records an acceptance; the applying wiring stays where it is (`.trivyignore{.yaml,.yml,}`, `SHIPWRIGHT_SEMGREP_*` in `security.yml`).

- Read by `plugins/shipwright-compliance/scripts/lib/accepted_risk_view.py`: one dashboard row per acceptance; a suppression with no entry is shown as drift. A lapsed entry stays listed as `EXPIRED — re-review`.
- Enforced by `shared/tests/test_accepted_risks_register.py` over `shared/scripts/tools/accepted_risks_cli.py`: `check` fails both ways (unrecorded suppression, stale record); `expire` fails past due. An absent register reconciles as empty. `check` honours Trivy's own expiry (`expired_at:` or `exp:YYYY-MM-DD`, lapsed from that date), so renewing only the register reports `STALE`.
- `github-dismissal` targets are UNCHECKED offline; `accepted_risks_cli.py converge` (`accepted_risks_converge.py` over `alert_convergence`/`alert_match`) matches `(tool, rule, path)`, stamps `[shipwright-accepted-risk: <id>]` on its dismissals, reopens only its own marked alerts when an acceptance expires or goes, never touches a human dismissal. Operator-invoked, read-only without `--apply`, wired into no workflow (no job may mass-dismiss alerts).
- Never regenerated: no `CHURN_ALLOWLIST` entry.

#### Inline-suppression baseline

`shipwright_inline_suppressions.json`: the anti-ratchet baseline for inline `# nosemgrep` (the channel the register has no `target` for). Per rule `max_sites`, `rationale_ref` (validated by the register's imported `DECISION_REF_RE`) and a rule-specific `statement`.

- Read by `shared/scripts/inline_suppressions.py` over `inline_suppression_scan.py`; rendered by `plugins/shipwright-compliance/scripts/lib/inline_suppression_view.py` as visibility, not per-site review.
- Enforced by `shared/tests/test_inline_suppressions_repo_guard.py` (calls `reconcile` directly); `shared/scripts/tools/inline_suppressions_cli.py` is the operator front-end (tests `test_inline_suppressions_cli.py`).
- Blocks: a rule above `max_sites`, a rule with no entry, any unreadable file, a **dead** entry (rule suppressed nowhere). A shrinking count is advisory. An absent baseline reconciles as empty.
- File set from `git ls-files` minus prose and JSON/JSONL (no comment syntax), not an extension allowlist; outside git a filesystem walk, which says so.
- Limits: a rule id in a string literal is counted (safe direction); a bare `nosemgrep` is not counted. Never regenerated: no churn entry.

#### Requirement-impact declarations

Design (one per feedback round, `review-loop.md` Option B step 7) and build (one per section, SKILL.md Step 10b / section-builder Step 15a) declare a requirement impact and refuse to finish unless a requirements file was touched or a one-line reason says why not. One file per `(run_id, phase, scope)`: no `merge=union` or churn entry, no stale round satisfies a later run, and a damaged file is isolated (`requirement_impact_store.read_declarations` returns records plus structured problems, incl. conflict markers). Covered by the canon `!/.shipwright/planning/` re-include.

- **Evidence is never the caller's.** A build section uses its OWN commit (`--base-ref HEAD^ --head-ref HEAD`, `requirement_impact_git.changed_paths`); the branch base would include earlier sections; `base == head` is refused. A design round first captures a baseline (`--snapshot-baseline`, under `requirement-impact/_baselines/`), since nothing is committed before build. The baselines are the round registry (not the gitignored `design-feedback-round*.md`).
- Three git outcomes: `git` (authoritative), `skipped` (no binary or repo: warn, proceed, `touch_check.source` records it), `error` (bad ref: reject).
- Read by `shared/scripts/tools/check_design_round_declarations.py` (design's Option-A gate: every snapshotted round needs a declaration; exits non-zero) and `check_section_file_attribution.py` (every changed file, **deletions included**, is in `## Files to Create/Modify` or a recorded `--extra`; a section with no declaration fails; the phase's own artifacts are excluded as `section_file_list.FRAMEWORK_BOOKKEEPING`).

#### `triage.jsonl`

Tracked source of truth. Producers append **per tree**; F6 stages it so deltas ship in the iterate PR; the churn resolver (`resolve_churn_conflicts._reconcile_triage`) unions concurrent appends; only `.lock`/`.bak` siblings are ignored. `triage.py` creates the header on first append. Wire format `shared/schemas/triage_item.schema.json`; optional `frId`/`suiteId`/`eventId` cross-links (the RTM links open findings per FR, `_rtm_status.py`: status `Open finding → [trg-…]`; the aggregator stamps an anchor per card; guide § 4.11.2).

| Producer | `source` and key facts |
|---|---|
| `audit_phase_quality_on_stop.py` (Stop) | phase quality |
| `plugins/shipwright-compliance/scripts/audit/audit_detector.py::mirror_findings_to_triage`, called only by `audit_compliance_lifecycle.py` | `compliance`; written only after a delivered merge (A-D/F-I, E `not_applicable`) or a verified release (A-I). The Stop hook `audit_compliance_on_stop.py` detects and prints, never writes |
| `generate_security_report.py::_emit_findings_to_triage` | security |
| `plugins/shipwright-test/scripts/lib/performance_check.py::_emit_failures_to_triage` | performance (per commit) |
| `shared/scripts/hooks/check_drift.py::_emit_drift_to_triage` (SessionStart), `shared/scripts/artifact_sync.py::_emit_drift_to_triage` (F1) | drift |
| `plugins/shipwright-compliance/scripts/lib/sbom_generator.py::emit_undeclared_triage` (from `update_compliance.py` when it regenerates `sbom.md`) | `sbom`, low, `compliance`; one per workspace with unresolved licenses (`sbom:undeclared:<manifest>`, top 20 + install/regenerate `launchPayload`); auto-dismissed `sbomResolved` |
| `plugins/shipwright-compliance/scripts/lib/test_evidence.py::emit_test_failure_triage` | `test-evidence`; one per failing layer of the latest `test_run` (`test-fail:<layer>`; high for e2e/integration/pgtap, low for unit; `eventId`; `/shipwright-iterate --type bug` payload); auto-dismissed `testEvidenceResolved`. `record_event.py` takes `--integration-passed/total`, `--pgtap-passed/total` |
| `shared/scripts/tools/suite_race_triage.py::emit_race_followups` (F0 runner CLI) | `f0-suite`, high, bug; one per unit red in parallel but green on its alone re-run (`f0-race:<unit-id>`, `match_commit=False`, `window_seconds=None`, `suiteId`, re-run commands). No auto-dismiss (races are intermittent); only an operator closes it, and a dismissed card does not suppress a later observation. Card built by `suite_report.py` from allowlisted scalars, never test output. If it cannot be recorded, the runner exits `3` |
| `plugins/shipwright-test/scripts/lib/warning_followups.py::emit_warning_followups` (test Step 5.0, reads `shipwright_test_results.json`) | `test-warning`: per failing spec file (`test-warning:e2e:{file}`), inconsistent category (`:consistency:`), diverging screen (`:fidelity:`), retry-pass (`:flaky:{file}::{title}`, low); an unitemizable failure gets one `test-warning:{layer}:layer` item |
| `plugins/shipwright-test/scripts/lib/journey_coverage.py` | `journey-coverage`: per planned journey without a browser test, BROWNFIELD only (routes to `/shipwright-adopt`); greenfield gaps block the phase |
| `plugins/shipwright-security/scripts/lib/security_triage_emit.py` | the per-repo scan card (see Config File Data Flow) |

- Both test-phase producers use `match_commit=False`, `window_seconds=None`, exclude `shipwright_known_failures.json` entries by identity, never count a skip as failure, and are best-effort (an append failure changes no exit code).
- `plugins/shipwright-compliance/scripts/audit/group_f.py` also holds detective hygiene checks mirrored here: F4 (ADR over 60 lines without `spec_ref`), F5 (architecture drift), F6 (`CLAUDE.md` over 200 lines), F7 (more than 5 inline `Iterate X.Y (ADR-NN)` annotations). `scripts/check_plugin_cache_sync.py` (cache vs HEAD by SHA-256; warn, `--strict` exit 1, `--json`) emits no triage.
- **Dismissal writer:** `accepted_risks_converge.py` (`converge --apply` only) dismisses OPEN `source="security"` per-finding items covered by a `github-dismissal` acceptance (`statusBy="acceptedRiskConverger"`, `statusReason="acceptedRiskResolved"`, both in `triage_gc.MACHINE_DISMISSERS`/`MACHINE_REASONS`), never the repo-wide `gh-security:{owner}/{repo}` unit.
- **Main-tree sweep:** `setup_iterate_worktree.py` step 5 (`shared/scripts/lib/sweep_drift.py`) moves uncommitted append-only drift of the main tree's log into the outbox and restores the file to HEAD. `lib.sweep_drift_restore` renames it to `.shipwright/triage.jsonl.salvage-<pid>-<n>` before `git checkout`; a late well-formed append is adopted, anything else stays in the salvage file and is named; a failed rename aborts the restore. It plans before mutating and refuses (`sweep-outbox skipped: <reason>`): `main_tracked_diverged`, `main_tracked_index_diverged`, `main_tracked_unparseable`, `main_tracked_glued_line` (both name `triage_repair.py`), `main_tracked_changed_during_adopt`.
- **F11:** `shared/scripts/tools/ensure_current.py::_absorb_dirty_triage_log` commits a dirty log (path-scoped) right before the pre-merge integrate.

#### `triage.outbox.jsonl`

Per-tree, gitignored buffer (canon `/.shipwright/*` plus an explicit ignore line, no re-include; path `triage._outbox_path`; header-less).

- **Route here on idle main** (HEAD on the default branch with an `origin` remote): `audit_phase_quality_on_stop.py`, `check_drift.py`, `import_github_findings.py` / `github_triage.import_findings` (all `gh-*` units), direct `triage_add`, and `audit_compliance_lifecycle.py --scope merge|release` (both target the main tree). `shared/scripts/tools/check_required_checks.py` routes here always (`to_outbox=True`). `plugin_sync_reminder_on_stop.py` appends no triage.
- **Do NOT route here** (`to_outbox=False`, they run inside a phase branch): `generate_security_report.py`, `performance_check.py`, `warning_followups.py`, `journey_coverage.py`, `artifact_sync.py`, `suite_race_triage.py`; a stray main append is folded by `reconcile_main_triage` before fast-forward.
- **Swept** into the iterate branch by `setup_iterate_worktree.py` (`lib/sweep_outbox.sweep_outbox_to_branch`, whole-section lock, commit on `iterate/<slug>`), then removed once origin-delivered, matched by canonical form (raw text if none); the exception is a line `churn_merge.dedup_triage_lines` superseded.
- `triage.read_all_items` reads tracked ∪ outbox; `triage_gc` and `_reconcile_triage` work on the tracked log only.

---

## Between-Phase Actions

Executed by the orchestrator between skill invocations (orchestrate SKILL.md):

1. **Phase Validation & Completion**: `update-step --status complete` runs `phase_validators.py`; ASK issues are put to the user.
2. **Record Phase Event**: `record_event.py --type phase_completed --phase {phase}` appends to `shipwright_events.jsonl`.
3. **Upstream Success Check**: the previous phase must be in the `phase_tasks[]`-derived completed set of `shipwright_run_config.json`.
4. **Incremental Compliance Update**: `update_compliance.py --phase {phase}` (non-blocking, errors swallowed).
5. **Dashboard Update**: `update_build_dashboard.py --phase {phase}` refreshes `.shipwright/agent_docs/build_dashboard.md`.

### Split-Loop (Build Phase)

After build completes for a split, `update_step()` calls `get_build_progress()`; if `all_done == false` it resets the `plan` and `build` `phase_tasks[]` entries to `awaiting_launch` and records `split_completed` (`record_event.py --type split_completed --split {name}`). Test, changelog and deploy run only after `all_done == true` (compliance docs update after every completed phase).

---

## Event Emission Points

Writers of the event log `shipwright_events.jsonl`:

| Emitter | Event type | When | Detail |
|---|---|---|---|
| WebUI / Iterate SKILL.md | `task_created` | task created or iterate starts | description, intent?, priority? |
| Project SKILL.md (Step 8) | `phase_completed` (project) | scaffolding + specs validated | split count via `--detail` |
| Design `review-loop.md` (finalize) | `phase_completed` (design) | design finalized | screen/flow count |
| Plan SKILL.md (Step 9) | `phase_completed` (plan) | sections validated | section count |
| Orchestrator (between phases) | `phase_started` | phase begins | `splitId` (top level) per split |
| Orchestrator (between phases) | `phase_completed` | phase validated | `splitId`; deduplicated, see below |
| Orchestrator (`single-session-apply`) | `phase_failed` | applied task ends `failed` | `splitId`; `detail` JSON `phaseTaskId`, `splitId`, `runId` |
| Orchestrator (`recover-phase-task` / `single-session-recover --force-status skipped`) | `phase_skipped` | operator forces `skipped` (needs `--reason`) | `splitId`; `detail` JSON `phaseTaskId`, `splitId`, `runId`, `reason`, `recoveredFrom`; not deduplicated |
| Orchestrator (split loop) | `split_completed` | all sections of a split done | — |
| Build SKILL.md (Step 10) | `work_completed` (source=build) | section committed | — |
| Iterate F5b (`finalize_iterate.py`) | `work_completed` (source=iterate) | before the F6 commit, which stages it | — |
| Test SKILL.md (Step 5) | `test_run` | full suite executed | unit/e2e/smoke counts |
| Deploy SKILL.md (Step 5) | `phase_completed` (deploy) | smoke test passed | deploy URL |
| Changelog SKILL.md (Step 7) | `phase_completed` (changelog) | PR created or tag pushed | version + PR URL |
| Compliance `_grade_snapshot.py` | `grade_snapshot` | a dashboard regen that moves the grade | `grade`, `score`, tree attribution |

All events share `v`, `id`, `ts`, `type`, optional `session`.

**`phase_completed` dedup** (`record_event.py`): on `(phase, splitId)`, so each split of a multi-split phase records its own end (phase span = min `phase_started` .. max `phase_completed`); single-split phases carry `splitId=null`. A writer with a session id (`SHIPWRIGHT_SESSION_ID`) is blocked only by a matching event of the SAME session (a prior event without a session does not block it). A writer without a session id is blocked by any matching event.

**Iterate gate:** every `work_completed` with `source=iterate` carries `--affected-frs`/`--new-frs`, or `--change-type` ∈ `{docs,tooling,compliance,infra}` with `--none-reason '<one line>'` (`record_event.py::_fr_or_change_type_gate_error`, all intents incl. BUG; exit 1, nothing written; runs before the spec-impact gate).

### `grade_snapshot`: when one is written

A snapshot records a change, not a heartbeat. A regen appends only when grade or score differs from the most recent snapshot of the same `lineage` class (`main`/`branch`), compared after `event_amended` overlays (malformed amendments and broken lines fail open and append). A `lineage` outside `{main, branch}` is non-comparable, so such records always append. The comparison never raises. Dedup is opt-in (`append_event_idempotent(..., deduplicate_grade_snapshot=True)`): only the compliance emitter opts in; a manual `record_event.py --type grade_snapshot` always appends. The lock covers one checkout, so a stale or concurrent worktree can append a duplicate (union merge keeps both). Old lines are never compacted.

Every `PHASE_REPORTS` entry of `update_compliance.py` includes `dashboard`, so any compliance regen can emit one. In `/shipwright-run` or adopted projects the orchestrator regenerates on the default branch, so `main` lineage is normal; in this monorepo regens happen in iterate worktrees, so `main` snapshots are rare. Filter on the field, never assume its distribution.

### `grade_snapshot`: attribution and consumer rules

A grade belongs to a **tree state**. Shape and attribution: `shared/scripts/grade_snapshot_shape.py` (git work in `tree_lineage.py`), used by the compliance emitter and `record_event.py`; best-effort, never fails a regen.

| Field | Meaning |
|---|---|
| `lineage` | `"main"`: the checked-out branch IS the default branch (or, detached HEAD only, HEAD is its ancestor). `"branch"`: any named non-default branch regardless of ancestry. `"unknown"`: could not tell |
| `branch` | short name; absent when detached, unresolvable, over 255 chars or with control characters |
| `base` | merge-base of HEAD with the default branch, lowercase hex 7-64 chars (do not assume SHA-1 width); absent when unobtainable |
| `dirty` | whether tracked content differed from the checked-out commit when the producer started, before it wrote anything; absent = old event or git could not answer |

1. Absent `lineage` (old event) ≠ `"unknown"` (producer failed). Exclude both from lineage-filtered series; nothing is backfilled.
2. `base` is a common ancestor reachable from the default branch, not necessarily on its first-parent chain.
3. A `branch` snapshot is NOT a point on the default branch's trend (it measures `base` plus unmerged changes, and concurrent branches share a `base`): it answers a per-branch delta. Only `main` snapshots belong on the trend. An absent branch snapshot means "same grade as the last branch-class measurement this log saw", not "no regen ran"; count runs via `work_completed`.
4. Dedup works in append order, a trend is plotted in `base` order: a detached-HEAD regen on an old commit (`main` lineage) can suppress a later one, so carry the last value forward rather than render a hole.
5. Do not order the trend by `ts`.
6. `dirty` qualifies the tree against HEAD, not `base`. `false` lets `base` describe the graded content only where `base == HEAD`; `true` is normal for an iterate's pre-F6 regen; absent is not `false`. Untracked files are outside it.

**Capture of `dirty`** (`shared/scripts/source_state_capture.py`): taken at producer entry, before any write (a producer's own writes are output, not input). `capture_dirty` is first-call-wins, bound to run id and tree, mirrored in `SHIPWRIGHT_SOURCE_DIRTY` / `SHIPWRIGHT_SOURCE_DIRTY_RUN` / `SHIPWRIGHT_SOURCE_DIRTY_ROOT` and a hashed per-run/per-tree slot, inherited by subprocesses; an explicit `--run-id` beats `SHIPWRIGHT_RUN_ID`. **A producer that writes tracked files before spawning the regen must call `capture_dirty` at its own entry** (wired: `finalize_iterate`, `resolve_churn_conflicts.regenerate_tracked_snapshots`, `update_compliance`). Limits, both biased to `true`: which entry captured it is not recorded, and a sibling process's tracked write (e.g. a phase's `record_event.py`) counts.

**Trust:** `lineage`/`branch`/`base` are derived from the tree; no producer takes them as input and `record_event.py --type event_amended --fields` refuses all four attribution keys. `dirty` is a producer's report (setting the `SHIPWRIGHT_SOURCE_DIRTY*` variables can assert it), and `--grade`/`--score` are free text, so none of this is tamper evidence.

### Where the event log is written

`shipwright_events.jsonl` is per tree and version-controlled. `resolve_events_path` (`lib/events_log.py`, parity-pinned copy `collectors/change_history.py::_resolve_events_path`) returns `project_root / shipwright_events.jsonl` literally, no `git --git-common-dir` redirect (per-run drop files: see "Event-log layout: one file per run"). In an iterate worktree the event goes to the worktree's copy and F6 stages it into the PR; the main tree is never written. F11 `check_events_has_commit` fails closed when a tracked log's `work_completed` is not in the commit. The out-of-band F7 (`record_event.py`) and F7b seal (`commit_event_followup.py`) write the main tree and serve only replay and non-worktree phases. `resolve_main_repo_root` (`lib/repo_root.py`, re-exported by `lib/events_log.py`) does not locate the event log.

Concurrent iterate PRs can conflict at EOF: keep both lines. Readers skip corrupt lines, so a bad merge loses events silently; validate with `uv run shared/scripts/tools/validate_event_log.py --project-root .`. An abandoned iterate's events never reach `main`.

---

## Architecture Impact Tracking

`--architecture-impact` on `write_decision_log.py` records an update note:

| Impact type | Target document | Section |
|---|---|---|
| `component` | `.shipwright/agent_docs/architecture.md` | `## Architecture Updates` |
| `data-flow` | `.shipwright/agent_docs/architecture.md` | `## Architecture Updates` |
| `convention` | `.shipwright/agent_docs/conventions.md` | `## Convention Updates` |
| `none` | — | no update |

- Routing SSoT `lib.architecture_doc.IMPACT_TARGETS`, used by the producers (`write_decision_log.py`, the release fallback), iterate `references/F2.md`, F11 `check_architecture_documented` and compliance **F5**, which check each impact drop's `run_id` against the routed doc (a `convention` run id is also accepted in `## Architecture Updates`).
- F11 checks the iterate's own `run_id` (`records_for_run`). F5 and `shared/tests/test_architecture_md_reflects_arch_impact.py` check all drops whose `run_id` is in this tree's committed event log (`events_log.finalized_run_ids`), so a leftover uncommitted drop of an earlier sub-iterate in a shared worktree does not false-flag; with no event log they check all.
- **Note format:** `- **<run_id|ADR-NNN>** (YYYY-MM-DD): <Impact> — <sentence>. → decision_log (Run-ID/ADR)`, written as a doc-inbox note. Iterate notes use the **run_id**, `ADR-NNN` only on the direct `write_decision_log.py` path. A new note is capped at 600 characters (`write_doc_bullet.py` at write time, F11 `check_agent_doc_budget` otherwise); detail belongs in the ADR.
- The release aggregator writes no document: when a run has no note yet (`architecture_doc.run_id_documented_for_impact` counts waiting and routed ones) it leaves one in the inbox, as does `write_decision_log.py`.
- **Shape gate** F11 `check_agent_doc_shape` (`tools/check_agent_doc_shape.py::find_violations`, `lib/agent_doc_shape.py`), forward-only: every NEW waiting architecture/convention note has that shape, and no dated bullet may be ADDED to `## Architecture Updates`, `## Convention Updates` or `## Learnings` (against the merge-base; full-corpus mode from 2026-12-14, `agent_doc_shape.CLOSED_FROM`): those lists are closed. Existing entries are never judged, removed or rewritten; an undated hand-added line is not judged. This repo removed its lists (`shared/tests/test_agent_docs_this_repo.py` keeps them away).
- **CLAUDE.md growth cap:** F11 `check_agent_doc_budget` (`tools/check_agent_doc_budget.py::find_violations`, `lib/agent_doc_budget.py`) fails an iterate that grows `CLAUDE.md` by more than `CLAUDE_MD_MAX_NEW_LINES` (30) lines against the base; only when it exists at base and worktree. `SHIPWRIGHT_CLAUDE_MD_GROWTH_OK=1` skips just this rule and is noted on success. Both producers (`shared/templates/claude-md-template.md`, `claude_md_renderer.py`) carry the rule: one line per invariant plus an ADR pointer.

### Reflection Protocol

`references/reflection.md` in each plugin writes doc-inbox notes at the end of build (Step 10a), test, deploy and iterate (F3a).

| Learning type | Mechanism | Target |
|---|---|---|
| Decisions (pattern chosen, convention corrected) | `write_decision_log.py --architecture-impact convention` (iterate: decision drop + F2 note) | `conventions` note (with ADR ref) |
| Observations (gotchas, framework quirks) | `write_doc_bullet.py --target learnings` | `learnings` note (no ADR) |
| Cross-project insights | Claude Code Memory (main conversation only) | `.claude/` memory |

---

## GitHub Repo Hygiene

`/shipwright-project` Step 7 sets `delete_branch_on_merge=true` when the project has a GitHub remote, so branches merged in the UI are deleted too (`/shipwright-changelog` Step 7 merges with `gh pr merge {pr_url} --{method} --match-head-commit {head} --delete-branch`).

---

## Merge gates in this repo's own CI

`ci.yml`'s `Python (lint + test)` job (`python-checks`) is a Required Check, so every blocking step in it blocks the merge.

### Job topology

- Every test runs in the matrix job `test-groups` (`Test group (<group>[ K-of-N])`), whose legs start after `test-plan` (`Plan test groups`). Each leg is serial (no xdist, one pytest root per process) and uploads `.ci-junit/` and `.cov-data/` (hidden, hence `include-hidden-files`) as `ci-tests-<group>-<shard>`.
- `Tests (shared)` and `Tests (plugins + integration + replay)` (`tests-shared`/`tests-main`) are fail-closed aggregators over plan and matrix; they run no test. None of these is a Required Check (all are in `required_checks_advisory`).
- `python-checks` holds no tests (a `needs` job starts only after the legs). It lints, collects and gates, `needs: [test-plan, test-groups]`, with **`if: always()`**: a skipped required check counts as passing, so the step `Test jobs finished green (fail-closed on needs)` fails on every `needs` result other than `success`. A cancelled run therefore ends red, not skipped.

### The guards in `python-checks`

| Step | Script | What it proves | Local mirror |
|---|---|---|---|
| `Run CI-gate guard` | `shared/scripts/tools/check_ci_gate_coverage.py` | no test dir is unreferenced by CI, no gate went loose (`\|\| true`, `continue-on-error`) outside `LOOSE_GATE_ALLOWLIST`, `security.yml`'s critical gate fails closed | `verify_local.py` |
| `Contract surface (gate)` | `scripts/verify_contract_surface.py` | the bytes of `grade.py --format json` and `analyze_codebase.py` match the published cross-repo contract | `verify_local.py` |
| `Sweep delivery surface (gate)` | `scripts/verify_sweep_delivery_surface.py` | an operator's triage dismiss survives the outbox sweep to origin | `verify_local.py` |
| `Converted-skill prompt mechanics (gate)` | `shared/scripts/tools/check_prompt_mechanics.py` | a skill in `shared/config/converted_skills.json` has no chained or multi-command fenced shell block (beyond capped `escapes`) and no unlisted shell command | `verify_local.py` |
| `Conventional commit line on main (gate)` | `scripts/commit_checks.py landed` | see below | `verify_local.py` |
| `Coverage data set (gate)` | `shared/scripts/tools/check_ci_coverage_data_set.py` | every `.cov-data/.coverage.*` file of the legs arrived (one per root, `.shard-K-of-N` for shards; a plugin without `scripts/` is not measured), derived from `suite.ci_groups`, and every plugin label resolves to its `scripts/` in `combine_coverage` | CI only (artifacts exist only there) |
| `Diff coverage (gate)` | `.github/actions/diff-coverage-gate` | coverage of the changed lines (when `coverage.xml` exists) | CI only |
| `Repair-PR safety (gate)` | `shared/scripts/tools/check_repair_safety.py` | a PR whose head branch contains `fix-main-` does not repair itself by weakening tests; the checker comes from the PR's BASE revision | CI only |
| `CI test lanes only shrink (gate)` | `shared/scripts/tools/ci_test_groups.py` | see "CI test groups" | CI only |
| `Verify test-root JUnit coverage (gate)` | `shared/scripts/tools/ci_junit_plan.py verify` | each of the 18 test roots planned by `Plan test-root JUnit outputs` produced its `--junit-xml` | CI only |
| `Keystone AC gate (gate)` | `shared/scripts/tools/check_keystone_ac_gate.py` | see below | CI only |
| `AC coverage ratchet (gate)` | `shared/scripts/tools/check_ac_coverage_ratchet.py` | see below | F0 (`check_ac_ratchet_f0.py`) |
| `Orphan AC binding (gate)` | `shared/scripts/tools/check_orphan_ac_binding.py` | see below | CI only |

Not gates: `Check traceability manifest against a fresh regeneration` and `Check-body suspects (advisory, non-blocking)` (below).

**Conventional commit line on main.** The line the squash merge puts on `main` (repository setting `COMMIT_OR_PR_TITLE`) must be a Conventional Commit: the PR title when the PR has more than one commit (merge commits counted), else that commit's first line. Title, author and number come from the event payload (no API read). `Revert "`, `Release vX.Y.Z` and `dependabot[bot]` pass; `fixup!`/`squash!`/`amend!` and merge subjects do not. Repair: `gh pr edit <n> --title`, then close and reopen (a re-run replays the old payload); for a one-commit PR set the title and push a second commit. Locally the title comes from `gh pr view`; without an open PR or `gh` it is not checked. A title edited after the run is not re-checked.

### Local mirror: `scripts/verify_local.py`

```bash
uv run scripts/verify_local.py     # runs the five mirrored guards, before you push
```

- It runs each gate as a **subprocess** with ci.yml's exact command, never by import (an eager `lib` import would bind the wrong `lib` for the interpreter: green locally, red in CI).
- The unmirrored gates and their reasons are registered in `CI_ONLY_GATES`. `shared/tests/test_verify_local_ci_drift.py` fails on a bespoke guard in neither registry and on a local command that stops matching CI, across all workflows and jobs.
- A local pass never replaces CI: CI checks the pushed commit on a clean pinned checkout, this checks the working tree (it says so, and warns when dirty).
- **F0 invokes it** after the leak guard, before the suite, only when the file carries the marker `SHIPWRIGHT_MIRRORED_MERGE_GATES` (a consumer project's own `scripts/verify_local.py` is not run). **F11 invokes it again** after every `ensure_current` integration, before the push (eight phases write tracked files after F0, and a concurrent PR's gate step can arrive in that merge); a failure is a late STOP. A push outside an iterate is covered only by running it yourself. There is no pre-push hook.

### Rules for adding a blocking step

- Confirm the check passes locally before it blocks.
- **Suffix a blocking step's name with `(gate)`**: `check_ci_gate_coverage.py` recognises gates by command or name, so an unsuffixed bespoke script could later be loosened unnoticed. `shared/tests/test_checks_that_gate.py` pins both directions and fails on an unwired `scripts/verify_*_surface.py`.

### Traceability manifest drift (non-blocking)

`shared/scripts/tools/ci_manifest_drift_check.py` regenerates `.shipwright/compliance/test-traceability.json` from this run's JUnit and compares it with the committed one (`compare_traceability_manifest.py`: structural fields count, execution-derived ones never). Exit 0 no drift, 1 structural drift (reported as `::warning::`), 2 a step failed (the only failing case). It deliberately has no `(gate)` suffix and no allowlist entry. A drift-free push run uploads the manifest as execution evidence.

### Keystone AC gate

A behaviour-changing PR must name its changed acceptance criteria and re-run their bound tests green in this run. Changed ACs come from `spec.md` (per-`[ACnn]` digests, `lib.ac_identity.read_all`, merge base vs head); **every** link bound to each changed AC must be `status: enabled` and `executed: pass` in the manifest (one green sibling is not enough). Exit 0 clean (advisory and report-only `unbound` included), 1 hard finding, 2 infrastructure fault; JSON verdict on stdout. `pull_request` only. It must run AFTER the regeneration step (which rewrites `test-traceability.json`, so a hand-edited manifest is inert); `shared/tests/test_ci_yml_keystone_step_shape.py` pins order, trigger and the `(gate)` name. It does not use `resolve_execution_evidence` (that answers for push runs on the default branch). It protects only bound ACs, stops a bound AC being quietly unbound, and grows as binding does.

### AC coverage ratchet and orphan AC binding

Both read the regenerated manifest (after the regeneration step).

**`AC coverage ratchet`** ("AC without a test"): compares unbound ACs with `shipwright_ac_coverage_baseline.json` (regenerate with `--write`) and blocks only a NEW unbound AC. It needs no merge base, so it also runs on `push` to `main`, where `--check-baseline-growth --parent-sha <sha>` (`verifiers/_ac_baseline_growth.py`) additionally blocks when the baseline file grew (`baseline_grew_since_parent`); ci.yml passes the push event's `before` SHA (all commits of the push), `HEAD~1` only as a local fallback. This catches a PR that grandfathers its own new gap, but detectively: the push run is not a required check and the next push no longer sees it. Not caught: an already-baselined AC that regresses without the baseline file changing. The job is read-only.

**F0 mirror** (`shared/scripts/tools/check_ac_ratchet_f0.py`, after the suite): regenerates the manifest into a scratch copy (`.scratch/`) from the working tree's `@covers` tags with F0's retained JUnit and runs the real ratchet on it; the real tree is never written.

**`Orphan AC binding`** ("a test whose AC vanished"): hard, no baseline, `pull_request` only. Arm 1: a manifest binding under an AC id the spec no longer mints. Arm 2 (base vs head): a binding dropped on an AC whose text this PR did not touch, which catches the first PR of a two-PR unbind, as far as the base manifest is trustworthy.

### Check-body suspects (advisory)

`shared/scripts/tools/check_test_body_suspects.py` flags an AC whose text is unchanged while a bound test's body changed (a refactor or a quiet weakening: a human decides). It reuses `_ac_binding_regression.head_and_base_minted` plus an AST digest per test. Its CLI always exits 0; the result is in the JSON `status` (`clean`/`advisory`/`not_evaluated`), not in a `continue-on-error`. Trigger: `if: github.event_name == 'pull_request'`. No `(gate)` name; same ordering as the checks above.

### `security.yml` critical gate

`shipwright-critical-gate` blocks on **critical findings only**. It prints `critical-gate PASS|FAIL — N critical (blocking), N high, N medium, N low`, writes a severity table to the job summary and emits `::warning::` when it passes with open highs. `test_checks_that_gate.py` pins the report and the blocking rule; blocking on highs would be a posture change needing an ADR.

### Required-check drift (`check_required_checks.py`)

Which checks must be green is configured outside the repo (ruleset or branch protection), so it drifts: **unenforced** (a workflow check runs on every PR but is not required) and **phantom** (a required name no workflow produces, so every PR stays pending).

```bash
uv run shared/scripts/tools/check_required_checks.py --project-root .
```

- **A producer, not a CI gate** (the Actions token cannot read protection): runs with the operator's `gh` auth. On divergence it files ONE triage card (`source="required-checks"`, outbox), deduped on `repo@branch` plus the exact divergence. Comparison: `shared/scripts/lib/required_checks_drift.py`; tests `test_required_checks_drift.py`, `test_check_required_checks_cli.py`.
- **Deliberately advisory checks** are listed in `shipwright_run_config.json` as `"required_checks_advisory": [...]` (`load_advisory_checks`; missing or malformed declares nothing). It silences `unenforced` only, never `phantom`; an existing card must be dismissed by hand. `ADVISORY_CONTEXTS` is empty.
- **Readability vs content:** a repo that requires nothing is compared with an empty set (everything unenforced). Exit **2** only when neither ruleset nor classic protection could be read, and when `gh` is missing or hangs. A 404 counts as "no policy" only after the repo was proven readable (`resolve_default_branch`).
- Rulesets are read through `repos/{repo}/rules/branches/{branch}` (evaluated for that ref, no admin scope); `--branch` overrides the default.
- Check names come from **every** workflow (`all_workflow_check_names`), not `automerge_readiness.KNOWN_WORKFLOWS` (only the three adopt scaffolds).
- `workflow_check_sets`: **possible** = every job of a non-dormant workflow, `if:`-gated ones included (a skipped job reports success), used to disprove phantoms. **candidates** (only these can be unenforced) = provably on every PR into the branch: no job `if:` or `github.event_name ==/!= '<literal>'`/`true`, and a `pull_request` trigger with no `paths`, no partial `types`, only literal `branches` (must list the target) or `branches-ignore` (must not). Globs and other expressions are possible-only; dormant workflows are in neither. The classifier can miss a phantom but never invents one.
- Not provable: posted statuses (`POSTED_STATUS_CONTEXTS`) stay candidates without analysing the posting script or stage-1 branch filter (so `--branch <non-main>` can misreport); unprovable filters stay silent. Name parity is not policy effectiveness: audit `if: false` and path-filtered required checks separately.

### CI test groups

**Definition.** `suite.ci_groups` in `shipwright_test_config.json` is the ONE map from test root to CI job (parser `shared/scripts/lib/ci_groups.py`; CLI `shared/scripts/tools/ci_test_groups.py`: matrix, run a leg, gather, check lanes against the PR base). ci.yml names no root itself. A group lists `roots`; one long root may be split into `shards` (whole files, balanced by test count, deterministic); `scanners: true` marks the one leg installing Semgrep/Trivy/Gitleaks; `tasks` adds `events-replay-gate` or `slow-lane`. The `_comment` holds measured durations (advisory).

**Every test runs.** A normal run uses F0's selection; the slow lane (in the `integration` leg) runs the complement per root from `slow_lane`.

- A root whose normal run deselects anything (`-m` explicit or in its `addopts`) needs a `slow_lane` entry that is the exact complement (truth table at every plan, `shared/scripts/lib/ci_markers.py`) or a `lane_exempt` entry naming that `-m` and where those tests run (today only shipwright-grade `empirical`, in `grade-empirical.yml`). A config the planner cannot read (`pytest.ini`, `-k`/`--ignore` in addopts) fails the plan.
- `CI test lanes only shrink (gate)` stops dropping a `slow_lane` root, changing its expression or adding a `lane_exempt` root, against the PR base.
- A failing test is fixed, never listed; the map refuses a `known_broken` key.
- `lane_whole_files` names files a slow lane runs WHOLE because their gate needs all markers in one session (today the two D2V gate files in `shared/tests`; their fast tests run twice).

**Fail-closed hand-off.** Every leg leaves a sentinel in `.ci-junit/legs/`; `Gather test-group reports (every leg, every shard)` fails on a missing sentinel or slow-lane report and folds a sharded root's reports into its ONE report only after proving the shards partitioned one identical collection exactly once. Everything downstream (JUnit verification, manifest, coverage) sees one report per root. `ci.yml` runs each root as a serial pytest process and has no Windows leg.

**How to add a test root.** Add its path to one group's `roots` (the group with the lowest measured total, or a new group if one exceeds the target). Until then `Plan test groups` refuses, and `test_every_discovered_test_root_is_in_exactly_one_group` (`shared/scripts/tools/tests/test_ci_test_groups.py`) fails. A root under `shared/` also goes into one group of the `windows` block.

**The Windows job.** `windows-tests.yml` (not required; PRs touching `shared/**`, `scripts/**` and the root environment files, and every push to main) runs the shared roots on Windows. Matrix from the `windows` block (`shared/scripts/lib/ci_groups_windows.py`; CLI `ci_test_groups_windows.py`): every root under `shared/` in exactly one group, roots and shards only. A root in the `xdist` allowlist keeps its workers, capped at 4. `Plan Windows test legs` refuses an unmapped or doubled root; `Shared tests (Windows)` is the fail-closed verdict (all legs green, `check-shards` proves exact coverage). Its `paths` filter omits `shipwright_test_config.json`, so a reshape of only the `windows` block first runs on main (`test_ci_test_groups_windows.py` still catches a missing or doubled root before merge). The `_comment` records leg count against GitHub's concurrent-job limit.

---

## Self-Healing Artifacts

A phase that finds a prerequisite artifact missing derives it from project context before skipping (constitution, ALWAYS).

### Derivation Chain

| Missing Artifact | Derived From | Used By |
|---|---|---|
| `.shipwright/designs/visual-guidelines.md` | CSS `:root` variables in `.shipwright/designs/screens/*.html` | Build and Iterate (Browser Verify), Test (Consistency) |
| `.shipwright/designs/screen-routes.json` | mockup filenames + router config (`src/router.tsx`) | Test and Build (Design Fidelity) |
| `.shipwright/planning/claude-plan-e2e.md` | `screen-routes.json` + `architecture.md` | Test (E2E spec generation) |
| `dev_url` in build config | `CLAUDE.md` (`PORT=`), `package.json` scripts (`--port`) | Test (Smoke, E2E), Build and Iterate (Browser Verify) |
| `playwright.config.ts` | template + `dev_url` port | Test (E2E), Build and Iterate (Browser Verify) |

### Which Phases Auto-Generate

| Phase | Can Auto-Generate |
|---|---|
| **Build** (Step 4.5) | `visual-guidelines.md`, `dev_url` |
| **Iterate** (sub-iterate-runner Browser Verify) | `dev_url` (same fallback chain as Build 4.5) |
| **Test** (Step B3) | `visual-guidelines.md`, `screen-routes.json`, `claude-plan-e2e.md`, `dev_url`, `playwright.config.ts` |
| **Plan** (Step 8) | `claude-plan-e2e.md` (UI project, default on) |

### F0 Fresh Verification Gate (the suite runner)

F0 re-runs the suite before every iterate commit (every unit the change can reach, see "Diff-driven unit selection"; CI runs everything):

```bash
uv run "{shared_root}/scripts/tools/run_test_suite.py" \
  --project-root "{project_root}" --run-id "{run_id}"
```

**Opt-in:** without a `suite` block in `shipwright_test_config.json` the runner refuses with an actionable message and F0 keeps the project's own test command.

#### Units, interpreter and parallelism

- **Unit selection base:** units are discovered, never hardcoded, by the same rule as `ci.yml` (`plugins/*/` with `pyproject.toml` + `tests/`, the three `shared/` test dirs, `integration-tests/`). Guard: `shared/scripts/tools/tests/test_f0_ci_parity.py`.
- **Interpreter:** every `uv run` of the runner carries `--python`, pinned as `suite_units.PYTHON_VERSION` (spread via `UV_RUN`) and mirrored by a tracked `.python-version` at the root and in each plugin dir. `test_f0_ci_parity.py` fails when argv pin, a version file or a workflow's `uv python install` disagree; `test_suite_units.py` when a new `uv`/`uvx` call bypasses `UV_RUN`. Patch level floats.
- **Parallelism:** units run as parallel processes, one pytest root per process (ADR-044). In scoped Linux F0, a selected, xdist-enabled `shared/tests` is split using `suite.ci_groups`' shard count and whole-file partitioner: collection writes a structured inventory of selected items (terminal output is not evidence), each part is one serial pytest process, up to three at once within slots, and the root passes only with every part's JUnit and coverage. An infra retry repeats the split at the same width; after a genuine test failure F0 requires a new whole-root serial verdict. Split results are not reused across invocations; too few files to fill the parts means one serial run (reported); an empty or invalid collection fails.
- **xdist** is per-unit OPT-IN (`suite.xdist`); a global `-n auto` is FORBIDDEN. `shipwright-compliance` must stay off the list (shared-state races in `test_test_evidence.py`); `integration-tests` stays serial inside its unit (cache-fanout tests already spawn many subprocesses).

#### Verdicts, retries and faults

- **Did pytest run?** Proven by the JUnit report file, never by output: rc 1 + report = test failure; rc 1 + no report = infra fault.
- **Safety net:** a unit with a genuine test failure is re-run serially, without xdist, alone, after the pool drains, in a clean temp dir; that verdict is authoritative. Red in parallel but green alone does not stop; it warns (race or flake) and is filed.
- **Race follow-up:** `shared/scripts/tools/suite_race_triage.py` files one card per unit in the **tracked** `.shipwright/triage.jsonl` (`source="f0-suite"`, `dedupKey="f0-race:<unit-id>"`, high, `to_outbox=False`), shipped by F6. Never auto-closed; a dismissed card does not suppress a new one. It carries the re-run commands, no test output, and says the cause is undetermined. A non-reproducing infra fault is not filed. Text composed in `suite_report.py`.
- **Faults and process trees:** an infra fault is retried ONCE with the identical command shape (never stripping xdist); a deterministic one (rc 5, usage error, unprovisionable xdist) reproduces and fails. A hang is capped by `suite.timeout_seconds` (default 1800). Output is drained into a fixed 64-KiB tail. On Windows a handshake-blocked launcher enters a kill-on-close Job Object before it may spawn uv; POSIX uses a process group; descendants are reaped before temp state and leases unwind.
- **Failure evidence:** every failed attempt publishes a byte-capped, credential-redacted JSON record labelled `untrusted` under the main repository's gitignored `.shipwright/runs/<safe-run-id>/f0-diagnostics/` (linked worktrees resolve that stable root before writing, so F11 worktree cleanup cannot orphan the path); a race card carries only that `evidencePath`. A publication failure cannot hide a red verdict and stops an otherwise recovered run.
- **Long-run visibility:** locked, ASCII, length-capped queued/start/completion records per unit plus heartbeats (run id, completed, total, elapsed); `initial_completed` counts first attempts during an authoritative retry. After a proven interruption, disjoint file shards of the affected root may be used for diagnosis (one root per process, JUnit and exit evidence), never as an F0 verdict: the complete canonical runner must still exit zero before F1.

#### Exit codes

`0` green · `1` a unit is red · `2` unusable `suite` config or host-resource coordination · `3` a race was observed and could NOT be recorded · `4` diff-coverage gate not passed (below threshold or measurement failed). A red run keeps `1`; an unrecorded race outranks `4` (`suite_coverage.final_exit_code`). The append decides whether the record exists; a read-back failure alone never reddens.

#### Failed-only retry

A unit red in its parallel attempt is retried on the red tests only (`--lf --lfnf=none --cov-append`, the first attempt's pytest cache, no xdist) when pytest's `lastfailed` count equals the failed testcases in its JUnit (0 < n <= 10). Otherwise, and on rc 5, an unmergeable report, a re-run of other than exactly the red tests, any `<error>`, a collection error, `-x`/`--maxfail`, a crashed worker or truncated first output, the whole unit re-runs serially. INFRA faults never take this path. The retained report is the first with red cases replaced; coverage is appended; a green result is still filed as a race (`retry_kind=failed-only`). Limit: order-dependent failures pass alone. Code: `suite_retry.py`, `suite_failed_only.py`.

#### Cross-invocation resume

After a RED run the next F0 re-runs only each red unit's red tests (`--lf` on saved `lastfailed`, merged into the saved JUnit, coverage appended) and skips green units, **but every unit the files changed since that run can reach runs in FULL, red or green** (the diff-driven selection rules, on the saved-tree → working-tree list, `suite_resume._reached_units`; without `suite.selection`: own tree + every unit naming the file).

- State `.shipwright/runs/f0-evidence/resume/<checkout-hash>/` (gitignored): written atomically with per-file SHA-256 only while a unit is red, deleted by a green run, bound to the `origin/main` merge base, <= 24 h, <= 3 reuses; hashes ALL tracked and untracked files.
- Full unit run on: no or torn state; test files added, removed, renamed or EDITED (any file under the test target, or `conftest.py` above it); pytest or dependency config changes; another run's token; > 10 red ids; `<error>`; rc 5; a short or long re-run; unmergeable report; no saved coverage.
- Restored coverage drops every edited file; a diff-coverage refusal triggers ONE whole-suite re-run with the reason recorded.
- Evidence: console `RESUMED F0 RUN - NOT a full run`, manifest `resumed`/`resume_fallback`, staged `resumed_local` with each report's `base`. The evidence index (`refresh_index`, F11 `fresh_evidence`) tags carried cases `reused: true` (still passes), and F11 warns `F0 evidence is resumed-local` (never blocks). `SHIPWRIGHT_F0_RESUME=0` opts out. Code: `suite_resume.py`, `suite_resume_state.py`, `suite_resume_cov.py`, `suite_resume_report.py`.

#### Diff-gated slow tests

Tests run when the change can break them. `suite.diff_gated_markers` maps a pytest marker to its `units`, `trigger_paths` and optionally `mark_files` (files the runner marks itself, for a unit with a frozen pytest config).

- Once per invocation `suite_selection.resolve` computes the changed files (merge-base with `origin/main` → working tree: committed, staged, unstaged, deleted, both sides of a rename, untracked). No trigger touched: the unit runs with `-m "not <marker>"` (composed with an existing `-m`; a unit whose `addopts` has `-m` is refused, exit 2) and, with `mark_files`, `-p shipwright_f0_marks` (`shared/scripts/pytest_plugins/`, list in `SHIPWRIGHT_F0_MARKS`, `tryfirst`; a missing or malformed map is a usage error).
- Everything runs when a trigger is touched (the gate's own config always counts) or the diff cannot be computed (no `origin/main` or merge base, git failure, non-UTF-8 path, project root not the git top level). A stale `origin/main` only adds files.
- The decision applies to retries, resume (its signature hashes the marked set) and the repro command. F0 prints `SKIPPED locally`/`ran` + why + merge base per marker, records `diff_gated_markers` in the manifest; `stage_f0_evidence.py` stages skipped ones as `diff_gated_local`. A ledger row must not cite a deselected test as `tested`. Timing records do not label gated runs.
- **CI loads none of this.** The only entry is `slow_git` on `shipwright-changelog` (real-git and golden end-to-end files; triggers: the plugin, `shared/testkit/**`, the gate, and every repo file the changelog code names directly, incl. `shared/config/gate_catalog.json`, files its tests read via `REPO_ROOT`/`SHARED` and those in `golden.lock.json`/`promise_list.json`). Accepted risk: a change deeper in the import closure skips it locally. Guards: `test_slow_git_marker_coverage.py`, `test_suite_gating*.py`.

#### Diff-driven unit selection

**CI (`ci.yml`, `suite.ci_groups`) runs EVERY test root on every PR; local F0 runs only the units the merge-base diff can reach.** One diff per invocation (`suite_gating_paths.changed_paths`) feeds this and the gated markers. Rules per changed file (`suite.selection` is the source of truth):

- a `run_all_paths` match (root `pyproject.toml`, `uv.lock`, `conftest.py`, `.python-version`, root `shipwright_*.json`, `.github/**`, `shared/testkit/**`, `shared/scripts/pytest_plugins/**`, `.gitignore`, `.gitattributes`), the test config or a selector file → every unit;
- a file in a unit's own tree → that unit (`plugins/<p>/**` without a unit → every unit);
- `plugins/<p>/**` → also `plugin_dependents` (`integration-tests`); a non-Python plugin file (prompt, reference, `hooks.json`) also `plugin_doc_units` (`shared/tests`);
- `shared/**` outside the test roots → also `shared_units` (three shared roots + `integration-tests`);
- every unit with a file that NAMES the changed file (module by import name, else file name; Python counts imports and whitespace-free literals); for code under `plugins/` or `shared/` the name is followed transitively through shared code that imports or names it (`suite_selection_refs`). Only Python is followed; a document reaches the units naming it, plus `shared_units` when shared code names it;
- a unit with a file that globs a type (`'*.py'`) AND names `plugins` reads every plugin file of that type; a plugin file reaches another unit's file by name only when that file (or a file in its folder or a parent) also names the plugin; names reached through shared code need no companion;
- a file nothing claims → `unclaimed_units`, unless a per-run artifact under `inert_paths` (`.shipwright/planning/iterate/**`, `CHANGELOG-unreleased.d/**`, `.shipwright/agent_docs/iterates/**`); a selection that would be empty runs `unclaimed_units`.

Further rules:

- **Per run:** every unit with a `test_*.py` tagged with one of the run's frozen ACs (`ac-record.jsonl`; `covers("FR-xx.yy/ACnn")` or dotted) also runs (`suite_selection_ac`), for the F11 cross-layer gate. No record adds nothing; an unreadable one runs everything; only the last freeze counts; tags match whole. Limits: Python only; the resume's re-selection does not apply it.
- Unknown diff, git or read failure, or an empty diff → every unit. `SHIPWRIGHT_F0_FULL=1` or `--full` forces a full run (gated markers included) and turns resume off. A repo without `suite.selection` runs every unit; its resume uses default rules (own tree + direct namers).
- Skipped units are printed with reasons at start and end (`N skipped locally, NOT passed`), recorded as `outcome: "skipped"` plus `unit_selection`, staged as `selection_local` (only units that ran are staged; a `skipped` the selection does not name is refused), and named by the F11 warning `F0 evidence is resumed-local ... or diff-selected`. A ledger row must not cite a skipped unit's test as `tested`. When diff coverage fails with units skipped, F0 and the F11 cross-layer gate print a note naming them and `SHIPWRIGHT_F0_FULL=1`.
- Selection is resolved BEFORE the `f0-cpu` lease, which asks only for the selected width (`selection_cpu_weight`, capped at `max_workers`). Every `SHIPWRIGHT_F0_*` variable is stripped from unit processes (`_exec`), then the unit's lease marker and marks env are set.
- Accepted risk (CI catches it, on Linux only): a test walking a directory without naming the file or type; a data file read only through a shared helper; plugin-internal importers. A Windows-only regression in a skipped unit surfaces at the next full local run.
- Guards: `test_suite_selection.py`, `test_suite_selection_real_map.py`, `test_suite_selection_wiring.py`.

#### Diff coverage in F0

F0 runs CI's `Diff coverage (gate)` before the push.

- Each unit measures into its own `.cov-data/.coverage.<label>` (`instrument_for_coverage`); `combine_coverage.py` (also ci.yml's) folds them into one repo-relative `coverage.xml`; `uvx diff-cover@<pin>` gates the merge-base diff.
- One deliberate divergence: `--diff-file=<run-owned patch>`, built with a private temporary index from the merge base and `git add -A` of the working tree (includes untracked, excludes ignored; real index and HEAD untouched). Disposable files belong under the ignored `/.scratch/`; other untracked sources participate.
- The compare ref is `origin/main`, refreshed with `git fetch --no-tags origin main` (no prompts, 120 s) and verified. A failed fetch or unresolved ref is `4`; a shallow checkout without merge base names `git fetch --deepen=100 origin main`. A red suite fetches and builds nothing. Gate-owned git calls use `git -C <root>` without inherited `GIT_DIR`/`GIT_WORK_TREE`/`GIT_COMMON_DIR`/`GIT_INDEX_FILE`; `origin` must be CI's remote.
- Fails CLOSED except `eligible == 0` (`n/a`); a measurement attempted but missing is `4` (stricter than ci.yml's `hashFiles` guard). rc `1` counts as below threshold only with diff-cover's pinned failure signature; a launcher rc `1` is an infra failure. Local can be stricter than CI where a test skips locally (missing `bash`/`npm`/`docker`/`gh`, platform guard).
- An OS lock spans reset → suite → combine → gate. The XML is invocation-owned until the verdict, then published atomically; before an authoritative retry the failed attempt's coverage files are removed.
- Sources (`.py`/`.pyi`) and test/coverage/interpreter/dependency config are fingerprinted before the suite, after suite/fetch/patch and after diff-cover; a change exits `4`.
- F0 executes the checkout's tests and git filters: trusted repositories only. Artifacts are gitignored. Guards `test_f0_diff_coverage_parity.py` (pin, threshold, ref and command shape against `.github/actions/diff-coverage-gate/action.yml`; ci.yml must keep running it).

#### Host resources and heavy runs

- **Local Linux with a systemd user manager and cgroup v2:** F0 takes a weighted slot per test attempt from a pool shared by runners of the same OS account, released when the attempt's scope drains. While room exists, fitting requests from invocations holding fewer CPUs go first; after 30 s the oldest waiter reserves capacity until it fits. An undrainable abandoned scope keeps only its share reserved; after a drain grace period a request larger than the remaining budget fails with a diagnostic. Per-run cap `suite.max_workers`; host capacity `cpu_count - 2`.
- **Other platforms:** a repository-keyed, whole-run FIFO lease. The uv warm-up and per-worktree coverage locks keep their boundaries. Drain older runners before switching versions (lease formats do not coordinate); Windows and WSL share no pool.
- **Every heavy local test run takes a slot:** replay, full-suite evidence and behaviour snapshots use the same `f0-cpu` pool. On scoped Linux each test command holds its own scope and slot, released before its output is consumed or the final report written; replay bounds concurrency by `--jobs` and the host limit; legacy platforms use batch admission with warn-and-run, scoped Linux refuses failed coordination; on CI the slot is a no-op. A nested runner inherits its parent's slot through `SHIPWRIGHT_F0_LEASE_HELD`. **Test timeouts never count the wait.**
- **Host health:** before the suite lock F0 times five `git --version` and five `python -c pass` starts (`suite_host_health.py`); a median above 0.25 s (git) or 1.0 s (python) prints a loud block suggesting a reboot. Never fails F0; `SHIPWRIGHT_F0_HOST_CHECK=0` skips it.

#### Full-suite evidence: `scripts/run_full_suite_evidence.py`

F0 verifies this iterate's diff; its reports are not staged for the cross-layer compliance gate. This repo tool produces requirement→test execution evidence: it takes roots and id-rebase bases from `conftest.py::discover_test_roots` (no second table), runs each root as its own process the way `ci.yml` does (`cd` into a plugin; from the root with `-m "not slow and not cross_plugin"` for `shared/`), and stages all reports with `evidence_drop.stage_reports`. `evidence_drop.py stage` takes repeated `--junit <base>=<path>` (shipwright-iterate `references/F5.md`), stored byte-identical as `junit-01.xml` … with each `base` in `_provenance.json`.

#### F0 is an accelerated pre-gate; CI stays serial

Retries remove false STOPs but cannot prove serial equivalence for units that passed. **`ci.yml` stays SERIAL by design** and is the authoritative serial gate; `test_f0_ci_parity.py::test_ci_stays_SERIAL` fails if CI gains `-n auto`, `--numprocesses` or `pytest-xdist`. Retries get a clean temp dir, but the working tree is shared and not reset.

### Browser Verify + End-to-End Verification Gate Semantics (Build Step 8 / 4.5, Iterate Step 9 + F0.5)

Browser Verify is **mandatory** whenever the section or iterate diff touches a frontend file, remediation tasks included. A missing `dev_server` in the profile is not a skip: fall back to `shipwright_build_config.json#dev_url` → `package.json` autodetect → escalate. Frontend detection is `shared/scripts/lib/detect_frontend_changes.py`, the one source across build and iterate **at trivial/small**.

**At medium+ in iterate the authoritative gate is F0.5**, file-path-agnostic: a backend-only diff with user-visible effect needs `surface = web`. Iterate Step 9 is then early signal. The production gate is `shared/scripts/surface_verification.py`; the post-commit audit is `check_surface_verification` (`shared/scripts/tools/verifiers/surface_check.py`, re-exported by `iterate_checks.py`).

- Both fail closed on: missing block, `tests_run == 0`, `exit_code != 0` after the retry cap, `surface == "none"` without justification.
- The audit adds at medium+: `none` needs a closed `surface_none` reason code and is refused when the diff touches a UI, API-route, SSE/WS or message-contract file (`_surface_detect.py`); a real surface's numbers must be backed by this run's staged evidence at the verified revision (`_surface_evidence.py`; absent or stale fails; trunk-merge hunks do not make it stale, a later fix, amend or hand-resolved conflict does).
- Staging (`evidence_drop.stage`, `stage_f0_evidence.py`) refuses reports older than a branch-changed file, deletions included (`lib/_evidence_drop_guard.py`): re-run the tests, then stage.

**`surface = native`** (Expo / React Native): a UI diff is driven in a browser (`web`, Playwright report) unless EVERY touched UI file lies in a native package; then `--surface native` takes Jest results (`_surface_native.py`). Native means the nearest `package.json`, at the verified commit AND the merge-base (unless new), depends on `react-native` or `expo` and no web framework (`react-dom` counts only without `react-native-web`); `*.web.tsx`, `.html`, `.vue` are refused. Evidence: Jest JSON (`evidence_drop.py stage --vitest`) or JUnit with the `file` attribute (jest-junit `addFileAttribute`, `--junit <package dir>=<xml>`); only JS/TS results under a touched native package count, each touched package needs a passing one, and `tests_run` is checked against the assertion count. A backend `src/**/*.ts` in the same diff still counts as UI.

### Iterate F11 gates and event fields

#### Whose run is `iterate_latest`?

An iterate does not commit `shipwright_test_results.json`, so a fresh worktree holds `main`'s copy: the previous run's evidence, told apart only by `run_id` (`restore_derived_to_head` restores a deleted ledger but does not reset a modified one). The ledger gate, the F0.5 audit and the silent-revert `declared_removals` read it through `verifiers/_iterate_latest.read_iterate_latest`, which returns `current` / `foreign` / `unattributed` / `malformed` / `missing` and hands out the block only for `current`. The durable home is the per-run F5c entry, which the ledger and F0.5 audits read first.

#### Test-completeness gate

At every complexity, F5 writes a `test_completeness` ledger into `shipwright_test_results.json.iterate_latest`: each behaviour is `tested` (with evidence) or `untestable` (closed `reason_code`). F11 `check_test_completeness_ledger` (`verifiers/_ledger_completeness.py`, re-exported by `iterate_checks.py`) ERRORs on a testable-but-untested behaviour, an `untestable` row without a valid code, or fewer rows than ACs. A trivial iterate records `{"status": "n/a", "reason_code": "trivial-auto"}` and fails without it.

#### Review-driver gate

Under Codextender (`CODEXTENDER_ACTIVE`) `external_review.py` and `llm_review.run_review` coerce `--driver claude` to `codex` (glm + opus) and record `driver`, `driver_requested`, `codextender_active` and `driver_enforced_reason`. `check_review_driver` (`verifiers/review_driver_check.py`) STOPs F11 when an `external-{plan,code}-review-raw.json` says `driver=claude` with `codextender_active: true`, or while F11 runs under Codextender (any non-empty value, `0` included).

#### Review refresh (campaign, after a squash or a merge of main)

`review_attested.py` answers yes/no (a squash or a `docs/` change reads stale). `tools/review_refresh.py refresh` reports `spec`, `code`, `doubt` as `current | stale | missing` (`lib/review_attestation.py`) with the files that made each stale and an evidence line when the head carries the reviewed code. Only where the reviewed code is unchanged and the working-tree record and reply files equal the committed ones does it print the re-binding `record_review_pass.py` line (`record_command`; where only `docs/*.md` moved, `conditional_record_command`). Changed code or a missing row prints `next_step` (re-run the reviewer). Lines are POSIX shell. `review_refresh.py commit` prints the attestation against a temporary commit object (no ref moves); `--write` commits only `reviews.json` (`git commit --only`, hooks run). The orchestrator decides whether to re-record.

#### Review-record gate

Every review pass closes its row in `.shipwright/planning/iterate/<run_id>/reviews.json`. `check_review_record` (`verifiers/review_record_check.py`, predicates `review_record_floor.py`, closure `review_record_closure.py`) STOPs at EVERY complexity while a row is `pending`; while `self` is neither `completed` with evidence nor, at medium+, closed `independent-review-follows` beside an evidenced code review; or while a `not_run`/`not_applicable` row lacks a closed `reason_code` (`trivial-auto` at trivial only; per-type codes from small up).

- **`unavailable` on an external pass needs the captured error.** `plan`/`external_code` closed `unavailable` need in the run dir the adapter's failure envelope (its `review_schema`, `success: false` or `degraded: true`, non-empty `error`/`degraded_reason`, the pass's `mode`, and the `capture` stamp `external_review.py --run-id` writes naming THIS run), or, with no JSON, a non-empty `<raw stem>.stderr.txt`. Symlinks, successful and all-legs-`skipped` replies are refused. `record`/`close-missing` mask URLs and key shapes (`lib/review_capture_redact.py`, best-effort); the stamp binds a run, it is not provenance. Read from the commit when committed (`lib/review_unavailable.py`, `review_record_unavailable.py`). A passing line names every `unavailable` pass; `shared/scripts/tools/review_unavailable_note.py` prints the PR-body/F12 line (warns on a stray `.stderr.txt`) and with `--file-triage` files one re-run card (`iterate` source) per run. At medium+ a CAMPAIGN entry (branch `iterate/campaign-*--U<n>` or a `sub-iterates/` spec) passes with `external_code` `unavailable` + `code` `not_run delegated-to-orchestrator` (3f-bis promotes `code` before merge).
- **Evidence, not a status** (medium+): a `completed` `code`/`external_code` row needs a non-empty `findings`, `provider`, `raw_excerpt`, or `recorded_by` naming an adapter other than `none`.
- **Order:** `spec` is the sixth `reviews` key (`schema_version` stays 1; older records keep it under `gates`, still read). A `completed` `code` row with `spec` not `completed` FAILS (exempt only a record with no `spec` row in either section; `external_code` is outside).
- **A missing F5c entry fails** (complexity comes from it).
- **Transport:** optional `transport` (`agent`|`codex`) and `transport_note`. `codex` only when the harness has no Agent tool (Codex CLI, never Claude Code or Codextender) and ran `review_via_codex.py` (`shared/prompts/codex_review_dispatch.md`); `record_review_pass.py record --transport`. The model-tier verifier (`review_record_model_tier.py`) exempts `codex` rows. A codex failure followed by an agent run is `--transport agent --transport-note "codex transport failed: ..."`.

#### Spec-impact gate

Every FEATURE/CHANGE/BUG iterate classifies spec impact at Step 2 (ADD / MODIFY / REMOVE / NONE). Both event-write paths fail closed on a `work_completed` that names no FR and records no `--spec-impact none --spec-impact-justification --spec-impact-reason-code`. F11 `check_spec_impact_recorded` (`iterate_checks.py`) FAILS when the iterate's own work touched no `.shipwright/planning/**/spec.md` and recorded no `none`. Paths come from `git_helpers._iterate_changed_paths` (merge-base range when a trunk base can be corroborated, else the commit; trunk-anchored, so under `stacked` a predecessor's spec edit counts, `test_spec_impact_range_limits.py`). Compliance **D5** flags feature/change events without FR linkage.

#### Architecture-documentation and decision-log gates

- `check_architecture_documented` (`iterate_checks.py`) ERRORs when the run's drop declares `architecture_impact` `component`/`data-flow`/`convention` and its `run_id` is missing from the routed doc (see "Architecture Impact Tracking"), or on a corrupt or unknown-impact drop; SKIPs without a drop or with `none`. It shares `shared/scripts/lib/architecture_doc.py` with compliance **F5** (which skips when the checkout has no pending drops).
- `check_iterate_no_direct_decision_log` ERRORs when the iterate's own changes (`merge-base..HEAD`) modified `.shipwright/agent_docs/decision_log.md`: an iterate records a decision drop (F3), and `ADR-NNN` is assigned at release by `aggregate_decisions.py` (parallel appends would collide).
- `check_adr_in_iterate_history` accepts a run-id ADR only when the drop carries it (parses, `run_id` matches, non-empty `decision`) or `decision_log.md` has the `**Run-ID:**` line. The `sub-iterate-runner` runs F3, F5c and this verifier before push.

#### FR linkage, change type and test evidence on `work_completed`

- `record_event.py` takes `--change-type {docs|tooling|compliance|infra}` and `--none-reason` for work touching no FR (the `build_dashboard.md` FR column shows the tag). Enforced: `affected_frs` or `new_frs` non-empty, or `change_type` + `none_reason`.
- **Behaviour-affecting work must be FR-linked:** `spec_impact` `add`/`modify`/`remove` without `affected_frs`/`new_frs` is rejected (`fr_gate_behavior_affecting_requires_fr`) whatever `change_type` says. All arms of `lib.fr_gates.run_fr_gates` (incl. `lib/spec_impact_gate.py`) run on the CLI and at F5b, independent of intent. The classification (`shared/scripts/lib/fr_classification.py`) is shared with the Control-Grade adapter: `events_fr_tagged` counts traced changes (FR-linked or satisfied no-FR), and the dashboard's `Recent changes traced to an FR` is INFO only. Group D **D1** counts an FR covered when any event ever named it.
- **And evidenced:** `lib.fr_test_evidence_gate.missing_test_evidence_error` requires `tests.total > 0` or a valid `--no-tests-reason` (`fr_gate_missing_test_evidence`) for behaviour-affecting FR-linked events, and ALWAYS for non-empty `new_frs`. A behaviour-preserving event that only references `affected_frs` is not gated. `_reconciliation.compute_reconciliation` (shared with the RTM's "Needs re-verification" and the `change_reconciliation` dimension) marks an FR when a behaviour-affecting event has no later tested one.
- **F5b test totals:** `finalize_iterate._record_event` folds a `tests` block from F5's `iterate_latest` (`lib/iterate_tests_block.fold_into_event`; sums `unit`, `integration`, `e2e`, `smoke`, `pgtap`; sets `e2e_run`). An explicit `tests` in `--event-extras-json` wins and is validated (corrupt raises). A ledger of another run is treated as absent; absent, unreadable, non-int or zero leaves the key out (which the evidence gate may then refuse). Shape: `shared/scripts/tests_block.validate_tests_block`, as in `record_event.py`.
- **`tests.scope`** (`full`|`diff`) comes from the F0 runner's record (`tools/f0_run_scope.stamp_scope`, newest retained run of this run id): `diff` on a skipped unit, resume or gated marker; `full` only when none and all units passed; else omitted, with a stderr note (only the five newest runs are retained, shared across sessions). A typed value is overwritten; `event_amended` cannot set it. An amendment that replaces `tests` keeps the recorded `scope`.

#### `phase_timings` and `iterate_timings`

**`phase_timings`** (`[{phase, started, duration_ms}]`, groups `scope build review test finalize`, SSoT `shared/scripts/lib/iterate_phase_groups.py`, pinned to `session_plan._PHASE_CATALOG`): the iterate SKILL (§6a) calls `shared/scripts/tools/iterate_phase_timing.py mark <group>` (first wins) into the gitignored `.shipwright/agent_docs/iterates/<run_id>.phase_timings.jsonl`; F5b folds it into `work_completed` (`fold_into_event`, `normalize_phase_timings`, which rejects the whole block on one bad entry). Best-effort; the WebUI reads it when present.

**`iterate_timings`** (measurement only): a tree of 7 top-level groups (`discovery_diagnosis planning implementation verification review finalization delivery`) and 15 nested spans; catalog `shared/scripts/lib/iterate_timings.py::SPAN_PARENTS`, per-span table in iterate `references/iterate-timings.md`.

- **Self-instrumented:** `check_iterate_isolation.py` (`--stage f0`) records `pre_f0_validation`; `run_test_suite.py` records `f0_queue` (lease wait, `extra.stage` `warmup`/`cpu`) and `canonical_f0_active` with one `f0_unit_result` per unit (`extra.unit`/`conclusion`/`retry_shape`); `external_review.py --run-id` records `external_review`; `deliver_pr.py::deliver()` records `delivery_wait` and `ci_wait` only with `record_timing=True` (default False, set by `main()`).
- **Agent-emitted** (`shared/scripts/tools/iterate_timing.py start|end`, `|| true`): group boundaries, `self_review`/`spec_review`/`code_review`/`doubt_review`, `reviewer_wait`, `remediation`, `focused_tests`, `post_ci_remediation`. Missing ones report as `unattributed`.
- **Sidecar:** `.shipwright/agent_docs/iterates/<run_id>.iterate_timings.jsonl` (gitignored, append-only; agent `start`/`end` pairs correlated by `(name, parent)` order, producer `span` lines; no retention policy).
- **Durable field:** F5b sets `work_completed.iterate_timings` (`lib.iterate_timings_normalize.fold_into_event`): `{name, parent, source, outcome, start_utc, end_utc, duration_ms, exclusive_ms, attempt, extra}`, validated per entry (a bad span is dropped with a reason, the rest persist). Absent, never zero, on failure; it alters no verdict or gate.
- **Boundary:** the event is committed before delivery, so `delivery` and the end of `finalization` are never in it (they reach the sidecar only). `FOLD_TIME_CAPTURABLE_SPANS` names the 5 groups that can close; coverage, `degraded` and "Total wall-clock" are measured against those.
- **Report:** `shared/scripts/tools/iterate_throughput_report.py` (best-effort from F5b) reads the event log and writes `.shipwright/compliance/performance/iterate-throughput.md` (latest breakdown, median/P90 of the last 10 instrumented runs, `N/7` coverage); never loaded as agent context.

### Scripts Supporting Self-Healing

| Script | Self-healing | Details |
|---|---|---|
| `dev_server.py` | reads `dev_url` from `shipwright_build_config.json` only when no profile is named, the profile is a reserved sentinel (`generic`, `detecting`), or the profile declares neither `services` nor `dev_server` | an unknown, corrupt or too-new profile is an error (non-zero exit, `kind` in JSON), never this fallback |
| `playwright_setup.py` | substitutes the build config's port into the template | no hardcoded port 3000 |

**Stack-profile reads.** Loaders never open `shared/profiles/<name>.json` themselves: they resolve the NAME through `shared/scripts/profile_resolver.py` (project `.shipwright/profiles/` > user `~/.shipwright/profiles/` > bundled, first file wins, no fall-through) via `shared/scripts/profile_consumer.py`. Each resolution logs `source=` (and a shadow warning for a reused bundled name) to stderr; the JSON carries `profile_source`. Skill prose uses `resolve_profile.py` or hands the name to a loader. Guards: `shared/tests/test_stack_profile_prose_guard.py` (markdown, `hooks.json`) and `shared/tests/test_stack_profile_py_guard.py` (no `*.py` builds a profile path; no resolver error is swallowed). `docs/stack-profiles.md`.

| Loader | Reads | Named profile unknown / corrupt / too new | Sentinel (`generic`, `detecting`) / none |
|---|---|---|---|
| `dev_server` (`profile_config`) | `services` / `dev_server` | error JSON with `kind` | `dev_url` fallback |
| `validate_env.py` (`--init`, adopt `_scaffold_env_local`) | `required_env_vars`; run-config `profile` | `success:false` / `action:"error"`, exit 2 or 3 | skipped |
| shipwright-test `test_runner.py` | `testing.*`; run-config `profile` | `{success:false, kind}`, exit 2 or 3 | sentinel: default commands; nothing named: legacy `supabase-nextjs` |
| shipwright-test `performance_check.py` (`--profile` / `--profile-path`) | `testing.performance` | JSON error, exit 2 or 3 | skip "no budgets (no profile)", exit 0 |
| shipwright-design `setup-design-session.py` | `design_system`; project-config `profile` | JSON error, exit 2 or 3 | sentinel: defaults; absent: `supabase-nextjs` |

**Project interview** (`/shipwright-project` step 7): candidates from `resolve_profile.py list --json` (project, user, bundled; invalid rows have `valid: false` + `error`/`kind`, shown, never offered; `warnings` = directory problems). A user may pick a custom profile; an invalid or unlisted pick stops with the resolver's message; no match keeps `generic`. `write-project-config.py --profile-root` (lookup only; the config goes to the project above `<project>/.shipwright/planning`) validates the name: exit 4 when it does not resolve, exit 1 when the shared tree is missing on a complete scaffold; the early `in_progress` call with `generic`/`detecting` skips the check.

Command-running loaders (`test_runner` with `shell=True`, `dev_server` spawning `services[].command`) run only inside a user-invoked phase (`/shipwright-test`, `/shipwright-preview`, build browser verify), never from a hook.

---

## Minimum Phase Completion Canon (C1–C5)

A five-step finalization checklist that every decision-taking phase satisfies so cross-artifact invariants stay aligned. Enforced by `shared/scripts/tools/verifiers/*_checks.py` (one module per phase), dispatched through `shared/scripts/tools/verify_phase.py`. Compliance is not a canon target.

### Canon Steps

| Step | Requirement | Tool | Severity |
|---|---|---|---|
| **C1** | `phase_completed` event in `shipwright_events.jsonl` | `shared/scripts/tools/record_event.py --type phase_completed --source <phase>` | **ERROR** |
| **C2** | `.shipwright/agent_docs/build_dashboard.md` reflects the phase | `shared/scripts/tools/update_build_dashboard.py --phase <phase>` | **WARNING** |
| **C3** | `.shipwright/agent_docs/session_handoff.md` carries a canon marker naming THIS phase and its latest recorded completion | `generate_session_handoff.py --canon-marker --phase <phase>` + the phase's completion producer (`append_phase_history.py`; `append_iterate_entry.py` for `iterate`) | **WARNING** |
| **C4** | `.shipwright/agent_docs/decision_log.md` has a new ADR referencing the phase | `shared/scripts/tools/write_decision_log.py --title …` | **ERROR** (decision-taking phases only) |
| **C5** | `CHANGELOG.md [Unreleased]` has a bullet under the right Keep-a-Changelog category | `shared/scripts/tools/append_changelog_entry.py --category <Added\|Changed\|Fixed\|…> --entry "…"` | **ERROR** (user-facing phases only) |

### C1 Evidence Sources — Events, Drops, and `phase_history`

`check_c1_phase_event_recorded` accepts, besides `phase_completed`:

- **`iterate`** emits `work_completed`, never `phase_completed`: such an event with `source: iterate` satisfies C1, and so does a pending decision drop under `.shipwright/agent_docs/decision-drops/`.
- **A terminal `phase_history` entry** in `shipwright_run_config.json::phase_history[<phase>]` (`outcome` `adopted`, `adopted-skipped`, `tagged`, or `completed`, which no phase emits today) satisfies C1 for any phase, also when `shipwright_events.jsonl` is empty or absent (a freshly adopted project). In practice it matters for adopt-onboarded phases and `changelog`.

### C3 Freshness — Did THIS Phase Leave the Note?

**C3 takes no run id** (and uses no file mtime): it joins the canon marker against the phase's own completion record, both on disk. Code: `tools/verifiers/handoff_phase_canon.py`. A caller-resolved run id is unusable here: build, test, changelog and the release-target phase set `SHIPWRIGHT_RUN_ID` only when unset (they inherit an earlier phase's id), and a hook-launched subprocess never inherits the skill's shell export.

**Which record.** `lib/phase_history.py::COMPLETION_PRODUCER` names one per phase: the seven pipeline phases append to `shipwright_run_config.json::phase_history[<phase>]`; `iterate` uses the F5c file-per-run ledger under `.shipwright/agent_docs/iterates/`. A drift test asserts every phase in `C3_CANON_PHASES` has a producer that resolves to a runnable tool.

| Case | Verdict |
|------|---------|
| marker names this phase and its latest recorded run | **PASS** |
| same, but the completion carries an event anchor and the note's anchor is older | WARNING — a later step completed without re-writing the note |
| marker names this phase, run id is an older entry | WARNING |
| marker names this phase, run id absent from the record | WARNING (own reason) |
| marker names another phase, **this phase completed after that phase did** | WARNING — it left no note |
| marker names another phase, **this phase completed before that phase did** | SKIP, naming the owner |
| either side's time missing, unparseable, or too coarse to settle the order | WARNING (stated, never inferred) |
| no marker / no completion record / unreadable / missing | WARNING (each its own reason) |

**Clock rules:**

- The marker's `timestamp` is NOT the write time: `generate_session_handoff.py` stamps `latest_event_dt`, the newest `ts` in `shipwright_events.jsonl`. `append_phase_history.py` stamps `event_at` from the same function, and C3 compares the marker against `event_at`, never `at`. A correct canon block leaves them equal; a tie is not "later".
- A matching run id alone is not evidence of a note (`build` appends one completion per split under one id; F5c can rewrite its entry in place). Where the completion carries an anchor, the note must not predate it. The gate is the anchor's existence, not an entry count; without an anchor the run id answers alone.
- When another phase owns the note, the two phases' completion wall clocks (`at`) are compared with each other, not pipeline order and not anchors (`record_event` dedups `phase_completed` on `(phase, splitId)` within a session, so a same-session re-run inherits an old anchor).
- A bare `YYYY-MM-DD` is a DAY, not midnight: across days it settles the order; within one day, wherever the clock is consulted, the result is a stated WARNING.

**Known bounds** (same-phase branch): (1) a completion that records no new event and does not re-write the marker reads as a pass; (2) the clock check works only for completions that carry `event_at`; an entry without one is judged on the run id alone. `adopt`'s `config_writer.py` REPLACES the whole run config with anchorless entries, so a re-adopt resets it. `--preserve-canon-marker` on F11 keeps the previous run's marker until this run's F5b.

**Ordering.** The canon block runs `record_event.py`, then the marker, then the completion producer, then `orchestrator update-step` (which runs the validators). Exceptions:

- `build`'s split-level closure contains no `record_event` (C1 runs per section, `section-state.md`), so the split's anchor is what its sections last recorded.
- `iterate` inverts the order: `finalize_bundle.py` runs F5c (ledger) BEFORE F5b (marker). If they run in separate turns or F5b aborts, C3 reports the note as from an earlier run; an F5c re-run after F5b fails.

`test_canon_marker_write_contract.py` guards the flags on every invocation, not this ordering.

**Applicability.** `security`, `compliance` and `adopt` write no canon marker, so C3 reports an explicit SKIP (the Stop-hook canon runner invokes C3 for every phase in `PLUGIN_TO_PHASE`). The producing set is `C3_CANON_PHASES`, kept aligned with `PLUGIN_TO_PHASE` by a two-direction drift test.

**Mid-phase handoffs must not erase the marker.** `build` Step 11 writes a mid-split handoff to the same path without `--canon-marker` and passes `--preserve-canon-marker`. Preservation applies only to a write that never asked for a marker, not to a degraded `--canon-marker` write with `SHIPWRIGHT_RUN_ID` unset. The preserved marker keeps the Stop hook's regeneration skip in force for the rest of the split (intended).

### C4 Skip Criteria — Who Gets an ADR

C4 applies to actual architectural decisions: `iterate`, `project` (initial architecture choices and constraints), `plan` (decisions that constrain build), `build` (per section). **Skipped** for `design` (transforms an existing spec), `test` (execution), `changelog` (release event), `deploy` (operational), `compliance` (derived).

### C5 Skip Criteria — User-Facing vs. Operational

| Phase | Category and bullet |
|---|---|
| `iterate` | per change |
| `project` | **Added**: "Project initialized: …" |
| `design` | **Added**: "UI mockups: N screens, M flows" |
| `build` | **Added**/**Changed**/**Fixed** per section, appended at phase completion |
| `deploy` | **Changed**: "Deployed to <env>" |

**Skipped** for `plan` (internal), `test` (status lives in `shipwright_test_results.json`), `changelog` (owns CHANGELOG prepends; writing `[Unreleased]` would collide with release tagging), `compliance` (derived).

### C5 Drop-Directory Model

`check_c5_changelog_unreleased_has_phase_entry` first reads the inline `## [Unreleased]` → `### <category>` bullets. When that sub-section is missing or empty (drop-directory projects), it counts staged files under `CHANGELOG-unreleased.d/` recursively (`*.md`, `.gitkeep` excluded), **category-agnostic** (a bug-only iterate stages only a `Fixed/` drop): `≥ 1` → PASS.

### Helper Scripts

Finalization artifacts are written through deterministic, lock-serialised tools. All use `shared/scripts/lib/file_lock.py` (`fcntl.flock` on POSIX, `msvcrt.locking` on Windows; hard timeout 5 s, 10 s for iterate append).

- **`shared/scripts/tools/append_iterate_entry.py`** writes `.shipwright/agent_docs/iterates/<run_id>.json` atomically, migrates a legacy array to the directory on first touch (state-machine sentinel), applies 200-entry retention, quarantines invalid or duplicate legacy rows, and holds `shipwright_run_config.json.lock` for the whole transaction.
- **`shared/scripts/tools/write_changelog_drop.py`** writes one `CHANGELOG-unreleased.d/<category>/<run_id>_NNN.md` per F4 call (`O_EXCL`). **Idempotent per `(run_id, category, bullet)`**: identical content returns the existing drop, a different bullet gets its own counter. `write_decision_drop.py` has the same guard (keyed on the ADR's semantic fields, ignoring date and commit). It replaces `append_changelog_entry.py` for iterate F4.
- **Breaking marker:** `--breaking` (finalize bundle: `changelog[].breaking: true`) names the drop `<run_id>_NNN.breaking.md`; the marker is in the NAME, nothing is guessed from text. `lib/changelog_drop_marker.py` is the one definition, read by the writer, `aggregate_changelog.py` (marked bullets lead the section under `### Breaking Changes`, not repeated under their category) and `setup-changelog.py` (loads it by path). A pending marked drop raises the suggested version like a breaking commit (`1.2.3` to `2.0.0`, `0.x` to the next minor; reason `breaking change (marked drop)` or `breaking change (pre-1.0) (marked drop)`). A re-run of `prepare` after an interrupted release keeps its version: `release_prepare` reuses the stored one when its consumed drops include a marked one, its section is in `CHANGELOG.md` and its tag does not exist. Test: `plugins/shipwright-changelog/tests/test_breaking_marker_boundary.py`.
- **`shared/scripts/tools/aggregate_changelog.py`** (release time) renders a versioned section from the drops, inserts it above the first existing `## [version]` heading, and deletes only the drops it included. It warns about leftover `## [Unreleased]` bullets; with `--move-unreleased` (passed only by `release.py aggregate`) a bullet under one of the six category headings moves into the new section and only unheaded ones are warned about. **Re-runnable:** the section is written before drops are consumed; a re-run whose recorded section matches the remaining drops replaces it and consumes them; a disagreement (partially consumed set, hand edit, two sections for the version) refuses with a non-zero exit, touching neither. Structure comes from `shared/scripts/changelog_sections.py` (shared with the plugin-side writer).
- **`shared/scripts/tools/append_changelog_entry.py`** remains for non-iterate flows using the `[Unreleased]` append.
- **`shared/scripts/tools/append_phase_history.py`** atomically updates `shipwright_run_config.json::phase_history[<phase>]` (50 entries per phase); not used for `iterate`.
- **`shared/scripts/tools/finalize_bundle.py`** is a pure orchestrator: one call from a `--payload-file` JSON runs F1 (`artifact_sync`), F3 (`write_decision_drop`), F4 (`write_changelog_drop`), F5c (`append_iterate_entry`), F5b (`finalize_iterate`) in dependency order and aborts naming the failed step. It writes no artifact itself, so a whole-bundle re-run never duplicates. F5, F2/F3a and F6 stay manual. `decision.supersedes` and `decision.kind` are required and checked before any tool runs. Contract: iterate skill `references/F-finalize-bundle.md`.

### `phase_history` Schema

A top-level field of `shipwright_run_config.json`, parallel to `iterate_history`:

```json
{
  "phase_history": {
    "project": [{"run_id": "…", "at": "…", "event_at": "…", "date": "…", "outcome": "…", "splits": N}],
    "design":  [{"run_id": "…", "at": "…", "event_at": "…", "date": "…", "screens": N, "flows": M}],
    "build":   [{"run_id": "…", "at": "…", "event_at": "…", "date": "…", "split": "…", "sections": N}]
  }
}
```

- Retention: 50 entries per phase.
- `at` is the completion instant (wall clock, ISO-8601 UTC), `date` the same truncated to a day, `event_at` the newest event time (`latest_event_dt`), **the only one C3 may compare against the marker**. `--entry-json` may set none of the three; `event_at` is omitted (not nulled) on a project without events. Old entries carry `date` alone: read it as a day.
- `iterate` writes `.shipwright/agent_docs/iterates/<run_id>.json` (richer schema: branch, spec path, tests_passed, adr); F5c stamps `event_at`, and a caller cannot inject it. Its `date` is a full instant. The legacy `iterate_history` key stays empty on new projects; iterate is not mirrored into `phase_history`.
- The two histories are deliberately separate schemas. For "when did phase X last complete" use `lib/phase_history.py::latest_completion`, which routes each phase to its record via `COMPLETION_PRODUCER`; do not hand-roll a merge or read the `phase_history` bucket directly.

### Verifier Package Layout

```
shared/scripts/tools/
  verify_phase.py                  # Unified CLI: --phase <phase>|all
  verify_iterate_finalization.py   # Thin wrapper (backwards-compatible CLI)
  codex_completion_oracle.py       # Read-only run-scoped completion verdict: --project-root --phase --session [--since]
  append_changelog_entry.py        # Canon C5 write path
  append_phase_history.py          # phase_history write path
  verifiers/
    __init__.py
    common.py                      # CheckResult, readers, generic C1/C2/C4/C5, ADR F1/F2/F3
    handoff_marker.py              # Reads session_handoff.md + its canon marker. Judges nothing.
    handoff_freshness.py           # The F11 check: does the note name the run finishing NOW
    handoff_phase_canon.py         # Canon C3: did THIS phase leave the note (takes no run id)
    iterate_checks.py              # iterate finalization checks (incl. F0.5 surface, spec-impact, no-direct-decision_log)
    project_checks.py              # Project phase-own + canon + phase_history
    design_checks.py               # Design phase-own + canon (skip C4)
    plan_checks.py                 # Plan phase-own + canon (skip C5) + check-plan C2/C3/C4 imports
    plan_gate_checks.py            # The four Step-9 gates: dependency order, FR coverage,
                                   #   section->requirement trace, section quality (appended to run_plan_checks)
    build_checks.py                # Build phase-own + canon hybrid + check-plan B3/B6 imports
    eslint_rules_check.py          # Build: the profile's architecture-rule ESLint blocks survived app creation
                                   #   (`eslint_architecture_rules_present`; no hook change)
    test_checks.py                 # Test phase-own + canon (skip C4+C5)
    changelog_checks.py            # Changelog canon + git-tag/version special checks
    deploy_checks.py               # Deploy phase-own + canon (skip C4+C5)

shared/scripts/lib/
  drift_parsers.py                 # Structure/dev-block/FR/ADR pure parsers
  file_lock.py                     # Cross-platform advisory lock
  plan_manifest.py                 # SECTION_MANIFEST parser (names + declared dependencies + order rule)
  plan_section_quality.py          # Section shape + section<->requirement linkage (both directions)
  review_verdict.py                # Reviewer verdict sentinel + deterministic contradiction compare
  review_marker.py                 # external_*review_state.json shape + evaluate_review_state (one authority)
```

### Canon Coverage per Phase

**Code-level coverage**, not runtime status of a project: derived from the phase `SKILL.md` finalization step (`plugins/shipwright-<phase>/skills/<phase>/SKILL.md`), `shared/scripts/tools/verifiers/<phase>_checks.py`, and `_VALIDATORS[<phase>]` in `plugins/shipwright-run/scripts/lib/phase_validators.py` (defined there or in `phase_validators_split.py` / `phase_validators_late.py`, wired through `_run_canon_checks`).

Legend: ✅ present · ⏭ skip by policy · n/a not applicable

| Phase | C1 event | C2 dashboard | C3 handoff | C4 ADR | C5 CHANGELOG | phase_history | Verifier module | Phase validator |
|---|---|---|---|---|---|---|---|---|
| **iterate** | ✅ F5b `work_completed` | ✅ F5 (`check_build_dashboard_has_run_id`) | ✅ F5/F11 | ✅ F3 | ✅ F4 | ✅ the F5c ledger, NOT `phase_history` | `iterate_checks.py` + cross-artifact warnings (compliance, architecture, conventions) | `verify_iterate_finalization.py` |
| **project** | ✅ | ✅ | ✅ (canon-marker) | ✅ (Step 7) | ✅ | ✅ | `project_checks.py` | `_validate_project` |
| **design** | ✅ | ✅ | ✅ (canon-marker) | ⏭ transformation | ✅ | ✅ | `design_checks.py` + FR coverage (check-plan C1 import) | `_validate_design` |
| **plan** | ✅ | ✅ | ✅ (canon-marker) | ✅ (Step 2/5) | ⏭ internal | ✅ | `plan_checks.py` + section-manifest/FR-orphan/section-id (check-plan C2/C3/C4 imports) + `plan_gate_checks.py` | `_validate_plan` |
| **build** | ✅ per section | ✅ per section | ✅ phase-level | ✅ per section | ✅ phase-level (one bullet per section) | ✅ with `sections[]` sub-array | `build_checks.py` + B3 test-files + B6 commit-sha (check-plan imports) + `eslint_architecture_rules_present` | `_validate_build` |
| **test** | ✅ (`phase_completed` alongside `test_run`) | ✅ | ✅ (canon-marker) | ⏭ events, not decisions | ⏭ results in `shipwright_test_results.json` | ✅ | `test_checks.py` + `check_test_results_file_fresh` | `_validate_test` |
| **changelog** | ✅ | ✅ | ✅ (canon-marker) | ⏭ process management | n/a (plugin owns prepend) | ✅ | `changelog_checks.py` + `check_git_tag_exists` + `check_changelog_version_matches_tag` | `_validate_changelog` |
| **deploy** | ✅ | ✅ | ✅ (canon-marker) | ⏭ execution | ⏭ operational history | ✅ | `deploy_checks.py` + `check_test_gate_passed` | `_validate_deploy` |
| **compliance** | n/a | n/a | n/a | n/a | n/a | n/a | (not wired; detective audit on demand) | (not a pipeline phase) |

`eslint_architecture_rules_present` is skipped unless the profile has an ESLint rule; **error:** a missing, unpaired or out-of-array block once `package.json` exists; **warning:** stale block, legacy `.eslintrc*` only, config code after the blocks; repair: `check_eslint_architecture_rules.py --apply` (also named in build Step 12).

**Compliance is intentionally NOT canon-wired:** it is not in `PIPELINE_STEPS`; `/shipwright-compliance` (`skills/compliance/SKILL.md`) runs `scripts/audit/run_audit.py` (`--fix` / `--only` / `--format`) on demand and never blocks. Compliance **docs** are updated best-effort by the shared Stop hook (`generate_handoff_on_stop.py`), `finalize_iterate.py` (primary path for iterate) and `orchestrator.run_compliance_update()` (between phases in `/shipwright-run`). Advisory WARNING checks `check_compliance_reflects_run_id` and `check_conventions_reviewed` detect stale cross-artifacts; architecture docs are enforced by the F11 gate `check_architecture_documented` and the F5 detective.

**ADR integrity (F1/F2/F3)** runs from `common.py` in every phase verifier: F1 sequential ids, F2 valid status, F3 supersession targets exist.

### Stop-Hook Conditional Skip

So that `generate_handoff_on_stop.py` does not overwrite a canon handoff at turn end:

1. `generate_session_handoff.py --canon-marker --phase <phase>` writes YAML frontmatter with `canon_generated: true` and `run_id: <SHIPWRIGHT_RUN_ID>` at the top of `session_handoff.md`.
2. If that frontmatter exists **and** its `run_id` equals the current `SHIPWRIGHT_RUN_ID`, the Stop hook skips regeneration (no mtime heuristic).
3. Non-canon handoffs, and canon ones with another run id, regenerate.
4. **Safe degrade:** `--canon-marker` without `SHIPWRIGHT_RUN_ID` warns on stderr and writes no frontmatter, so the hook regenerates normally.

### Audit Targets for the Verifier

The canon verifier targets **Shipwright-managed consumer projects** (with `shipwright_run_config.json` in `.shipwright/config/`). Run against the framework's own plugin-development checkout, `verify_phase.py --project-root . --phase all` can report phase-own failures by design; the authoritative audit there is code-level (the coverage matrix above).

### Writers of the run config

Writers of `shipwright_run_config.json`:

- **Read-modify-write** (unknown top-level fields such as `phase_history` survive):
  - orchestrator `plugins/shipwright-run/scripts/lib/orchestrator_pkg/config_io.py::save_run_config` (called by `update_step` in `orchestrator_pkg/step_planning.py` and by `orchestrator_pkg/legacy_migration.py`; re-exported through `orchestrator.py`);
  - `plugins/shipwright-run/scripts/lib/phase_task_core.py` (phase-task lifecycle, planning, recovery);
  - `append_phase_history.py`, `append_iterate_entry.py` (legacy-array migration), `shared/scripts/hooks/generate_handoff_on_stop.py` (`phase_tasks` backfill), `shared/scripts/lib/brief_dir_intake.py record`, adopt `tools/backfill_phase_tasks.py`.
- **Create:** `create_config` (`orchestrator_pkg/config_factory.py`, initialises `phase_history: {}`, carrying over the `phase_history` of an existing standalone config; saved through `save_run_config`); project `write_run_config.py` refuses an existing file.
- **Replace:** adopt `scripts/lib/config_writer.py::write_run_config` writes the whole file; nothing of an earlier one survives.

## Branch integration (Run-ID-bearing branches)

When integrating `main` into an `iterate/<slug>` branch, or any branch whose history has a `Run-ID:` trailer, use `git merge`, NOT `git rebase`.

```
GOOD:  git merge main          # preserves Run-ID trailer SHAs reachable
BAD:   git rebase main         # re-parents commits, drops trailer SHAs
```

`plugins/shipwright-compliance/scripts/audit/audit_staleness.py` finds the last single-producer snapshot commit with `git log --grep=Run-ID: --diff-filter=AM -- .shipwright/compliance/ .shipwright/agent_docs/` on the current branch. A rebase rewrites those SHAs and may drop merge-commit trailers; the Group E audit then reports `snapshot_unavailable`.

* Pull main with `git merge --no-ff main` (or plain `git merge main`); the merge commit needs no `Run-ID:` trailer.
* With `gh pr merge`, prefer `--merge` or `--squash` over `--rebase` (same trailer drop).
* Force-pushing a rebased history over merged Run-ID commits is destructive; recover the pre-rebase ref via `git reflog show iterate/<slug>`.

The convention is doc-only (drift-protected by `shared/tests/test_branch_integration_doc.py`); there is no `pre-rebase` guard.

## Brief package intake and Project brief mode

`/shipwright-run --brief <dir>` reads a Brief package (layout and hash: `shared/scripts/lib/brief_package.py`). Common rules:

- The expected hash is first taken from `brief.json`, then held in run_config, outside the package (trust on first use). `approved_by: "fixture:<id>"` is accepted only with `SHIPWRIGHT_ACCEPT_FIXTURE_APPROVAL=1`.
- `update-step` is inert in a driven run; the Project checks run through the apply-path phase gate (`single-session-apply`, enforcing by default).
- Residual risk: the package is verified and read in place (no run-scoped snapshot, `evidence/` outside the hash), so a swap between check and read is not caught.

### Intake and run config

| Step | Code | Reads | Writes |
|---|---|---|---|
| Intake (directory) | `brief_intake.py` routes to `brief_dir_intake.intake_dir` (loaded by file path, ADR-045), which calls `brief_intake_checks.py` | the package (`brief.md`, `visual-guidelines.md`) | nothing; the result carries `profile`/`deploy_target`/`autonomy` from `brief.json` (brief fields override derived values) |
| Intake (file / wizard brief) | `brief_intake.py` loads `brief_profile.py` (file path) only for a brief that can name a profile; asks `profile_resolver.py` (project > user > bundled) | the brief; the named profile | nothing; `profile` beats inference, an unusable name is `profile_error` + exit 3 (`profile_unusable`); a brief naming none never touches the resolver |
| `write-config` (project plugin) | `write_run_config.py --brief-dir` | the package | refuses (exit 5) before writing; else `brief_dir` + `brief_package {package_sha256, approved_by, approved_at, fixture_approval_accepted}` in `shipwright_run_config.json` |
| `write-config` (run plugin) | `brief_dir_intake.py record` right after `orchestrator.py write-config` | the package | the same two run_config keys |
| Every resume, next and apply | `single-session-resume` / `-next` / `-apply` call `orchestrator_pkg/brief_resume_guard.py` first (code-enforced; the Project-phase gate also runs `brief_package_hash`) | `brief_dir` + recorded hash | nothing; exit 3 = hash mismatch, changed approval, or missing record |
| Every recorded gate answer | `brief_dir_intake.py verify` (agent-instructed, not code-enforced) | the same | nothing; exit 3 as above |

- **Content check at directory intake:** `brief.md` gets the Project phase's own check (`brief_project_mode.py check`, same `check_capabilities` as `apply`, in its own interpreter); issues refuse the intake as `invalid_content` (exit 3; `write_run_config.py` exit 5), so a thin brief fails before the run starts.
- **Token warning:** `warnings` lists the design kit's tokens missing from `visual-guidelines.md` (`--color-*` and `--font-size-*` declarations, e.g. `--color-bg: #f6f7f9`) and declared pairs missing a contrast rule of `tokens-contract.md`, via the design plugin's `check_brand_tokens.py` (skipped with a warning when absent). Advisory; never blocks.

### Project phase

| Step | Code | Reads | Writes |
|---|---|---|---|
| Project phase | `tools/brief_project_mode.py apply` (+ early `verify-traces` / `check-fr-names`) | `brief.md` | transcript pointer, `requirements.md`, grill-traces, `CONTEXT.md` terms |
| Project phase gate | `verifiers/brief_mode_checks.py` via `run_project_checks` (apply-path phase gate, `update-step`) | run_config `brief_dir`, `brief.md`, grill-traces, `spec.md` | `brief_evidence_anchors`, `brief_fr_names` results (none without `brief_dir`) |

Brief mode adds content checks the shape-only grill gate cannot make: empty sections and dimensions are refused when artifacts are written; unresolved anchors and FR Names that differ from the brief fail the gate. That gate does not re-verify the package hash.

### Design phase: applying the package

`shipwright-design` `scripts/checks/apply-brief-package.py` runs when run_config records `brief_dir` and re-verifies the hash first (exit 3 if refused). Any non-zero exit means STOP for the agent.

- **Reads:** the package (`screen-map.json`, `mockups/`, `design_system` file) and the FR rows Project minted in `spec.md`.
- **Writes:** `.shipwright/designs/uploads/` (byte-identical), `screens/NN-id.html` (Linked-FR comment injected), `visual-guidelines.md`, `design-manifest.md`, and LAST `brief-package-applied.json` (the verified package hash). Nothing is written when any check fails.
- **Existing files:** a differing upload (CRLF equals LF) is never overwritten (`exists_differs`, exit 1). An existing screen is kept only when it links its minted FR ids and at least one upload of the package exists (a reset), else `pre_existing_screen`, exit 1 (move it away). The tool lists `foreign_existing` and `kept_existing_differs`, which the agent reports. An existing `visual-guidelines.md` is kept. Accepted hole: a foreign screen carrying exactly the minted ids in a reset.
- **Compose:** the tool only places screens (mockup plus comment). After exit 0 the agent recomposes each screen still equal to the plain mockup copy from the kit and the package tokens, by instruction only, no tool check (`references/brief-compose.md`).
- **Re-entry:** same hash → `already_applied`, exit 0, writes nothing (review-loop edits survive), after checking every upload is byte-identical and every screen exists (else `applied_files_missing`, exit 1). Deleting the marker re-applies: writes only missing targets, restores a missing upload, keeps edited screens, rebuilds a missing `design-manifest.md` (regenerated on every non-no-op apply, never on `already_applied`). An upload edited by hand: copy it back from the package, re-run.
- **Changed package:** refused by the hash check (exit 3); a marker with a different hash is `package_changed_since_apply`, exit 1, nothing written. Redoing an applied Design phase is an operator decision (remove `.shipwright/designs/`, re-approve, restart the run, run the tool again; nothing is copied back).

### Design phase gates for a brief package

| Check | Code | Reads | Result |
|---|---|---|---|
| `brief_design_applied` (brief runs only: run_config `brief_dir` or `brief_package`) | `verifiers/brief_design_checks.py` via `run_design_checks` (`design_checks.py`; plan shared with the writer in `tools/brief_design_plan.py`) | the package (`screen-map.json`, `mockups/`), `spec.md` FR rows, `.shipwright/designs/` | red unless: the package still verifies (`verify_run_config`, checked BEFORE screen-map or mockups are read), `brief-package-applied.json` holds the recorded hash, every upload is byte-identical (CRLF equals LF for text), and every mapped screen links at least the FR ids minted for its entry (FIRST `Requirements` comment; extras fine) |
| `brief_chat_first_applied` (only when `brief.json` `ux_shape` is `chat-first`) | `verifiers/brief_chat_checks.py` via `run_design_checks` (plan in `tools/brief_chat_plan.py`) | the verified package (`brief.json`, `chat-map.json`, `screen-map.json`), `spec.md`, `.shipwright/designs/` | red unless: `chat-map.json` agrees with `screen-map.json` (every chat-only capability names a screen whose requirements list it), each such pane-state screen links its minted FR ids, and every golden path has its generated, standalone flow mockup `flows/NN-<id>.html` (written by `apply-brief-package.py`) |

- The package stays the contract for the life of the project: a later FR or screen rename turns `brief_design_applied` red by design. It re-runs only at a later design phase gate (`phase_gate` → `_validate_design`) or by hand (`verify_phase --phase design|all`), not in build/iterate/adopt/compliance.
- It does NOT prove the screens came from the tool or that the design set equals the package: foreign material in `screens/`, `uploads/` or `flows/` (`foreign_existing`) can satisfy FR coverage and flows.
- The chrome gate also refuses a chat chip (`chip` / `chip-*` class) carrying `nav-item` / `topnav-link` (`design_gate_html.chip_nav_class_violations`). Agent instructions incl. every STOP outcome: `shipwright-design` `references/chat-first.md`. Not covered: a chat-only capability missing from `chat-map.json`.

### Phase boundary baselines

Shared logic: `shared/scripts/lib/phase_boundary_baseline.py`. A baseline records what was already dirty when a phase session starts, so the boundary gate does not charge earlier phases' uncommitted output to this one. All files are gitignored (the `.shipwright/*` whitelist).

**Design (FR-01.04 #11).** SKILL step B runs `lib/boundary_baseline.py --project-root` first (`setup-design-session.py` calls the same function; the design module binds the shared logic to its own file); `check-design-gates.py --gate boundary` reads it.

- File `.shipwright/design-boundary-baseline.json` (outside `.shipwright/designs`, so wiping that keeps it): commit, run = `SHIPWRIGHT_SESSION_ID`, salt, path → salted sha256 of each already-dirty file from `git status`.
- The gate reports only paths new or changed since, including a baseline-dirty file restored or deleted.
- A second setup at the same commit and run keeps the original (a resume cannot launder its own writes); HEAD moving within the run carries old entries forward under the old salt.
- Another run's baseline (identity enforced only when `SHIPWRIGHT_SESSION_ID` is set), a missing or corrupt file, a `--project-root` that is not the git top level, or a failed write (`boundary_baseline: not_written`) → the whole-tree judgment (strict). A dirty submodule or untracked nested repo cannot be hashed and is always reported.
- Residual: a restarted session at the same HEAD records a fresh baseline (accepted).

**Plan (FR-01.03 #7).** `setup-planning-session.py` (First Actions D2, every session) records `.shipwright/plan-boundary-baseline-<split>.json`; `check-plan-gates.py --gate boundary` reads it. Same format and rules plus `scope` = the split: plan runs once per split under one run id, so another split's baseline is never carried forward or trusted. Output field `boundary_baseline`; with `not_written` the gate judges the whole dirty tree. Same new-session residual.

**Build section (dev-tooling manifest check).** `setup_implementation_session.py` records `.shipwright/build-boundary-baseline-<section>.json` for every section (`boundary_baseline` in its output); `record_autonomous_decision.py --kind dev-tooling --phase Build --scope <section>` reads it via `phase_boundary_baseline.path_unchanged`.

- Adds `manifests` (`manifest_salt`): a raw-byte fingerprint, taken at section start whether dirty or not, of every file that decides what an install fetches or runs (`phase_boundary_baseline.WATCHED_MANIFESTS`: `package.json`, the npm/pnpm/yarn lockfiles, `.npmrc`, `.pnpmfile.cjs`, `pnpm-workspace.yaml`, `.yarnrc(.yml)`, `pyproject.toml`, `uv.lock`, `uv.toml`, `setup.py`, `setup.cfg`). No git filter (CRLF compares as bytes); a committed edit still differs.
- Fingerprints are carried over when setup re-runs for the same section, also in a new session.
- Changed, or no baseline of this run and section: the install becomes a question. Residual: a manifest edited and committed in section 01 is the start state of section 02.

### Autonomous rule decisions

Both tools: in an interactive run nothing is written, exit 1 (`action: ask`); in an autonomous one each decision writes one decision-log ADR.

| Tool | Called by | Reads | Writes |
|---|---|---|---|
| `shared/scripts/tools/record_autonomous_decision.py --kind approved-links\|brief-wins\|hard-constraint\|dev-tooling` (rules in `lib/autonomous_rules.py`) | agent-instructed: design `upload-mode.md`, build SKILL Steps 1/2, `requirement-writeback.md` | run_config (`brief_package`/`autonomy`, `brief_dir`, `profile`), package `brief.md` and `mockups/` (approved links only after `verify_package` against the recorded hash), `.shipwright/designs/screens` and `flows`, `package.json`/`pyproject.toml` and the phase baseline (dev tooling: `--ignore-scripts`, manifest unchanged since the phase started) | one ADR (approved links: once, by title); `brief-wins` and `hard-constraint` also append `KD-NN` to `.shipwright/designs/known-differences.md` (waives no screenshot-check result) |
| `shared/scripts/tools/record_autonomous_choice.py --kind precedence --winner/--loser hard-requirement\|brief\|approved-screen\|plan`, or `--kind routine --topic changelog-entry\|tag-uncommitted\|test-screenshots\|decision-log-entry` | agent-instructed: `phase-runner.md` | run_config (`brief_package`/`autonomy`, `brief_dir`), package `brief.md` (a `brief`/`hard-requirement` winner needs a quote found there) | one ADR per choice (once, by title); a losing approved screen also appends a `KD-NN`. A winner that does not outrank the loser writes nothing, exit 1 (`action: ask`) |
