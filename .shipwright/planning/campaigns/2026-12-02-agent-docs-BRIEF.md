# Campaign brief: agent docs carry rules and current state (`agent-docs`)

Date: 2026-12-02 · Status: rev 4, operator decisions complete (§6c), ready to start after root-files R3 · Branch strategy: `serial`, one PR per unit, each through a full iterate.
Base: `origin/main` = `3840c5409`. Sources: the docs-weight survey of 2026-12-02, operator decisions of 2026-12-02 (§6a), the orchestrator's refinements (banner names the release; untagged tests are a progress measure). Rev 2 answers a Codex review (9 findings) and an Opus review (15 findings); all 24 accepted, two in modified form. Rev 3 answers an Opus re-check (9 findings, all accepted, §7). Rev 4 records the operator's answers (§6c) and answers a third Opus review (§7). Compliance documents belong to intent-pyramid §6b / U6a1-U6d and are only referenced.

## Management summary

**Problem.** The documents every agent loads before it works have become diaries. `conventions.md` (346 KB) is 97% history (578 Learnings, 302 Convention Updates); its rules are about 10 KB. `architecture.md` (166 KB) is 87% update bullets. `decision_log.md` holds 749 ADRs (`### ADR-` headings), its index is 128 KB: one marked superseded, ten duplicates, an estimated quarter records of finished work. These files exceed what one Read call returns and nothing reports it. And every compliance document says the cross-check "last ran 2026-07-28 — FAIL", because no automatic audit ever records itself.

**Goal.** Agents read the rules in force and the current state. History stays in git. A lesson becomes a rule (preferably a code check) or is deleted. Compliance documents name the audit of their own release, and no audit outcome blocks a release.

**What we build: 15 units in four groups.**
1. **A (A1a-A4):** release audit recorded in the release commit and shown in the banner; ADRs get a valid "superseded" status, an index of decisions in force, dedupe and a retention rule.
2. **B (B1-B4):** learnings collect in an inbox; at release each is routed to rule, code check or delete; the operator decides constitution changes; unattended releases never wait. Then a one-time distillation of ~1,208 bullets.
3. **C (C1-C3):** a fixed size ceiling for always-loaded docs, a decision per stale snapshot file, section-wise reading of `hooks-and-pipeline.md`.
4. **K (K1-K3):** code checks for the cheapest prose rules of the constitution.

**Reaches customers.** A1a/A1b (compliance banner, release behaviour), A2 (ADR tool), A4 (retention rule), B1 (release routing), B4 (retired section gates), C2 (report only), K1 (guard), K3 (register text). Each unit states it.

**Cost.** 15 serial PRs. Four model passes (§4a), estimated 120-160 batched calls plus reviewer samples. Starts after root-files R3 has merged.

**Decisions: all nine are answered (§6c); §6b keeps the plain-language wording of each question.**

## 0. Rules for this campaign

- **Reader inventory before any deletion, archive or format change** (as intent-pyramid U1a/U6a2): direct reads, string literals, tests, `C:/01_Development/shipwright-webui` (read only), leadwright. **leadwright is private: its readers are counted and named by path only; its text never enters this repo, a PR or a review.**
- Project files through `shipwright_paths`; no hard-coded names. 300-line cap, no new bloat-baseline entry; tight files: `write_decision_log.py` 376, `group_f.py` 375, `aggregate_decisions.py` 291 (baseline exceptions), `audit_disclosure.py` 291, `refresh_compliance_docs.py` 292: new logic in new modules.
- One test root per pytest process; heavy tests through F0; standing review cascade; a runner never merges; cache sync after each merge.
- `docs/hooks-and-pipeline.md` changes in the same diff as any hook, step, reader or writer (21 test files pin it).
- The changelog plugin is DFP-converted: A1a, A1b, B1 and C1 change its release path, so each carries an ac-at-start `change` item and updated golden traces (P21).
- Every unit states **Reaches customers: yes/no** and, for yes, what a consumer project sees.
- Each unit's AC decision names its FR (ongoing changes: FR-01.11; not verified per unit).

## 1. Verified facts (`origin/main`, file:line)

**Audit banner.** Rendered by `_audit_disclosure_render.py:95-121` into the five compliance mds from `last_audit`/`last_full_audit` in `shipwright_compliance_config.json` (`audit_disclosure.py:56-58`). The only writer, `record_audit_run` (`:213-275`), is called only by on-demand `run_audit.py:102-109`. The lifecycle audit (`audit_compliance_lifecycle.py:52-67`) never records. It runs after the release commit (`release_commit.py:173-178`); scope `release` requires a verified release commit and refuses a dirty tree (`:229-239`) and may mirror or dismiss findings (`:58-66`, `may_mirror`); the release state is `.shipwright/runtime/release_state.json` (`release_commit.py:37`), gitignored by `/.shipwright/*` (`.gitignore:157`); and an incomplete run already **blocks the tag** (`refresh_compliance_docs.py:190-200` returns 1, `release_commit.py:179-180`). Group E compares regenerated docs with the latest snapshot *commit* (`audit_staleness.py:164-215`: `Run-ID:` or `chore(release)`), so a pre-commit run and the post-commit run compare against different baselines. `REFRESH_SET` is pinned to seven files and to the compliance directory (`test_compliance_refresh.py:64-85`, `EXCLUDED` for second producers).

**ADRs.** Index supersession only from a title marker (`decision_log_index.py:17-21,56-60`). `adr_headers.py:30-45` already parses `**Supersedes:** ADR-NNN` and allows statuses `proposed|accepted|rejected|superseded|deprecated`; F2 (`verifiers/common.py:752-769`) rejects any other status, F3 (`:773-791`) rejects a dangling `Supersedes`. Group G3 (`group_g.py:19-24,255-261`) rejects ADR ids in commit bodies that are not in the log; F4 (`group_f.py:74-84`) reads entry bodies. `adr_headers.py:90` takes the first `Status` match only. New numbers = max remaining + 1 (`write_decision_log.py:29-37`). Files naming ADR-001..008: 115; ADR-009..016: 14.

**Bullets.** `doc_bullets.py:57-65` routes `architecture|conventions|learnings` bullets; `fold` (`:205-237`) writes them into the docs and deletes the files; called from `aggregate_decisions.py:155`, run by `release_aggregate.py:83` before `sync`. Two more writers of dated bullets: `aggregate_decisions.py:221-229` appends a fallback bullet via `_append_architecture_update` when `architecture_doc.run_id_documented_for_impact` is false, and `write_decision_log.py:232-260` (`_append_architecture_update`) appends directly for plan, build and deploy. Group F (`group_f.py:210-240`) fails a drop without a bullet in the Updates sections. `render_architecture_rules.py:60` places the rules block before the first `## …Updates|Learnings` heading. `gitattributes_union.py` gives these docs union merge. WebUI: `mission-context/doc-updates.ts` and `doc-bullets.ts` read pending and folded bullets by run anchor; `shipslog-docs-reader.ts:43-46,107` lists four agent docs and skips missing ones; `mission-context/decisions.ts:31,241` reads `decision_log.md` by `Run-ID`.

**Other.** `F3.md:30-32` "always-loaded Layer-1" is stale. `mandated_load_coverage.py:26` counts lines only and is called for spec files only. Stale snapshots last written by #799 (2026-09-26); classed in `compliance_refresh.py:95-98`; "refreshed by nobody" (`hooks-and-pipeline.md:288-290`). `test_status_overrides.md` has no code reader. The PreToolUse Bash guard is `validate_command.sh`, registered in `shipwright-build/hooks/hooks.json:13-20`, which calls `force_push_guard.py`. Sanctioned `reset --hard` in prompts: `campaign-mode.md:1030`, `worktree-setup.md:5`; `--amend` in adopt `step-h-validate-commit-handoff.md:173`. `force_push_guard.py:42-153` tokenises with `shlex` and reads only the git subcommand's own arguments. `sub-iterate-runner.md:11` quotes "no `--no-verify`". The register's `enforcement` vocabulary is closed (`constitution_register.py:160`) and `hook` must name a mechanism registered in a `hooks.json` (`:179`). `scripts/install.sh` installs no git hooks; `install-hooks.sh` sets `core.hooksPath` for this repo only. `AGENTS.md:108-111` repeats "ALWAYS read it first".

## 2. Units

| ID | Title | Complexity | depends_on |
|---|---|---|---|
| A1a | Audit record shape, release-only slot, banner text; no audit outcome blocks | medium | |
| A1b | Release audit before the commit, same Group E baseline, post-commit compare | medium | A1a |
| C2 | Fixed size ceiling for always-loaded docs (report now, required by B4) | small | A1b |
| A2 | ADR `superseded` status + successor field, `--supersedes`, compact in-force index | medium | C2 |
| A3 | ADR repair: stub 009..016 and two later copies, mark chains | medium | A2 |
| A4 | ADR retention: finished-work records become stubs; F3 wording | medium | A3 |
| B1 | Inbox replaces the fold; release routing; no new dated bullets | medium | A4 |
| B2 | Distil Architecture Updates (328) into current state | medium | B1 |
| B3 | Distil Convention Updates (302) | medium | B2 |
| B4 | Distil Learnings (578); remove sections; ceiling required | medium | B3 |
| C1 | Stale snapshots: dashboard stays and is refreshed at release, handoff and inbox untracked (6c-6) | small | B4 |
| C3 | `hooks-and-pipeline.md`: section tool, CLAUDE.md and AGENTS.md read rule | small | C1 |
| K1 | Guard: `reset --hard`, `--no-verify` | medium | C3 |
| K2 | Monorepo commit checks: Conventional Commits, `.env`, `down.sql` | medium | K1 |
| K3 | Register update and backlog of the remaining mechanisable rules | small | K2 |

### A1a: record, slot, banner. Medium. Reaches customers: yes (banner in their compliance docs; releases no longer stop on an audit).
- **Scope.** One record shape `{kind: release|on_demand, release, base_commit, ran_at, scope, verdict, open_findings, checks, verified}` in a release-only slot `last_release_audit` that only the release writes; `last_audit`/`last_full_audit` stay for on-demand and `--refresh-pr` runs, which can never replace the release slot. Where the record lives is 6b-1. Banner reads the release slot first: "Audit for release v0.38.0 (base abc1234): 3 open findings"; date secondary; on-demand runs as a second line. A commit cannot name its own SHA, so it names the base commit. Release path: a failed, incomplete or mismatching audit never stops the tag (operator decision 2; changes `refresh_compliance_docs.py:190-200`); each writes a card and `verified: false` into the local release state. Because that state is gitignored, the next producer that commits compliance evidence (next `--refresh-pr`, iterate finalize or release) copies the post-commit result into the committed record, so other clones and CI see "release audit unverified".
- **Done when.** Tests for all three outcomes (fail, incomplete, mismatch) tag and leave a card; an on-demand run does not change the release slot; old records without the new keys still render; a fresh clone after the next producer commit shows the unverified state.

### A1b: audit before the commit. Medium. Reaches customers: yes (release order).
- **Scope.** A new lifecycle scope `candidate` (scope `release` cannot be reused: it needs a verified commit and a clean tree, and it may mirror or dismiss): runs A-I without the commit precondition, never mirrors or dismisses (`may_mirror` false), and refuses when paths outside the release pathspec are dirty. Only the post-commit `release` scope keeps backlog authority. In `release.py sync` after the Step 5.5 regeneration: run `candidate` on the working tree, Group E in a candidate mode that compares the regenerated docs with the working-tree files about to be committed (the same bytes the post-commit run compares with the commit, replacing the snapshot-commit lookup only for this run); write the record; re-render the banner line; stage the record. Post-commit `--release-audit` recomputes and compares the open-finding id sets with the record; a mismatch only sets `verified: false` and a card (A1a), and the next render shows "previous release audit unverified".
- **To verify first:** whether Group E or `--verify-commit`'s fixpoint check re-renders the banner; if yes, the two-pass render must be a fixpoint (test).
- **Coordination.** Intent-pyramid U6b's grade line reads this record: A1b lands before U6b or U6b adopts the shape.
- **Done when.** Fixture release: committed docs name the release; pre- and post-commit finding sets agree on a clean fixture; a forced difference tags with `verified: false`; a dirty unrelated file makes `candidate` refuse; `candidate` changes no triage item.

### C2: size ceiling. Small. Reaches customers: yes, report only. `shared/config/conventions.json` ships to every project, so it holds the ceiling and a report-only default; blocking is a per-project override in the project-owned, non-shipping `shipwright_iterate_config.json` (proposed key `agent_doc_ceiling.blocking`, resolved via `shipwright_paths`), set in this repo from B4.
- **Scope.** A byte ceiling of **80,000 bytes (~20k tokens at 4 bytes/token)** per always-loaded doc (`conventions.md`, `architecture.md`, `decision_log_index.md`, `shared/constitution.md`, root `CLAUDE.md`), The harness Read limit (~25k tokens) is harness knowledge, not a repo fact; 80 KB leaves margin. Called from the iterate context loader, which prints "read K of N" for an oversized doc.
- **Done when.** Report on `main` lists bytes per doc; a synthetic oversize doc fails the blocking mode; the switch defaults to report-only for consumers.

### A2: ADR status and in-force index. Medium. Reaches customers: yes (tool flag, index format).
- **Scope.** Parser inventory first (`adr_headers.py`, `decision_log_index.py`, F2/F3/F4, G3, `aggregate_decisions.py`, WebUI `decisions.ts`). `write_decision_log.py --supersedes ADR-NNN[,…]` (new module) writes `**Supersedes:** ADR-NNN` on the new entry (already parsed) and on each target inserts or replaces the `**Status:**` line (only 16 of 749 entries have one today; never a second one: `adr_headers.py:90` reads the first) with `**Status:** superseded` plus a separate `**Superseded-by:** ADR-MMM` (valid for F2); a check (beside F3) refuses a `Superseded-by` target that does not exist. Same flag on `write_decision_drop.py`. The index reads both fields and the legacy title marker; `decision_log_index.md` lists ADRs in force with rows ≤ 125 bytes: `- ADR-NNN YYYY-MM-DD <title>`, title capped at 85 UTF-8 bytes (cut on a character boundary), **no anchor link** (the `(decision_log.md#slug)` target is about 88 of the 172 bytes per row today; readers grep `### ADR-NNN`, decision 6c-7); superseded and stubbed ones go to a generated `decision_log_index_superseded.md` beside it.
- **Done when.** F2 and F3 pass on a superseded entry; an entry carries exactly one `Status` line; a dangling `Superseded-by` fails; ADR-042 leaves the in-force index; drift test green; the C2 report shows the new index size.

### A3: ADR repair. Medium. Reaches customers: no (this repo's log).
- **Scope.** Keep ADR-001..008 (115 referencing files); replace ADR-009..016 (14 files) and the later copies of 077/088 and 309/311 by stubs `### ADR-NNN: duplicate of ADR-MMM` with `**Status:** superseded` and `**Superseded-by:**`, so G3, F3 and references still resolve. Mark the chains with A2's flag, starting with 397→400→403→507→523→731, then a model sweep by subject (§4a); every link cites its evidence; unsure links go to a list in the PR.
- **Done when.** A test finds no two entries with identical bodies; F2, F3, G3 green; the unsure list is in the PR.

### A4: ADR retention. Medium. Reaches customers: yes (rule in the tool help and F3).
- **Scope.** Rule: a record of finished work (split, baseline bump, campaign wrap-up, "clarify") is not a decision. Its body leaves `decision_log.md`; a one-line stub with `**Status:** deprecated` stays, so numbering stays monotonic (`write_decision_log.py:29-37` takes the max), G3/F3/F4 resolve and WebUI `decisions.ts` still finds the `Run-ID`. Superseded entries keep their body or become stubs per 6b-3. Classification: deterministic pre-pass, then model pass (§4a). Replace `F3.md:30-32`'s "always-loaded Layer-1" with how the log is read (index, then grep).
- **Done when.** `decision_log_index.md` ≤ 80,000 bytes (falsifiable, no "report the gap"); every stubbed entry listed with its class; F2/F3/F4/G3 and WebUI e2e `mission-decisions-drops`, `A16` green.

### B1: inbox and routing. Medium. Reaches customers: yes (their releases route bullets).
- **Scope.** Inventory: `doc_bullets.py`, `architecture_doc.py`, `gitattributes_union.py` + adopt `gitattributes_scaffolder.py`, `render_architecture_rules.py:60`, `agent_doc_budget(_check).py`, `agent_doc_shape(_check).py`, Group F, the fallback in `aggregate_decisions.py:221-229`, the direct append in `write_decision_log.py:232-260` (plan, build, deploy), iterate F2/F3a, test step-5, F-finalize-bundle, the four `references/reflection.md` (build, deploy, iterate, test), build Step 10a, section-builder 14a, WebUI `doc-updates.ts`, `doc-bullets.ts`, `shipslog-pending-docs.ts`. Change: Learnings go through `write_doc_bullet.py` like the other two targets; `doc_bullets.fold` is replaced by `route` at the same place (`aggregate_decisions.py:155`), which never writes bullets into the docs. Both `_append_architecture_update` paths route to the inbox instead (or are deleted where the drop already carries the bullet); `architecture_doc.run_id_documented_for_impact` accepts "disposed or pending in the inbox", so the fallback no longer fires for every architecture-impact drop. Per item a proposal `rule | check | delete | constitution`, written to a decisions file in the inbox. Answered items apply in the release commit (rule text edited; `check` keeps a one-line rule marked "pending check: card X" until the check exists; delete). Constitution items apply only on an operator answer. **Unattended or campaign release: no question, nothing waits; unanswered items stay in the inbox.** Retry: idempotent, applied items leave the inbox only with the release commit; cancel: nothing changes. Group F accepts "drop has a disposition or is pending in the inbox". From this unit on, a new dated bullet in the Updates/Learnings sections is rejected (shape check), so old plugin caches and union merges cannot regrow them.
- **Done when.** Fixture release routes one item of each kind; a fixture release with an architecture-impact drop, and a `write_decision_log.py` call with an impact, write nothing to `architecture.md`; unattended release finishes with items pending; re-run applies nothing twice; WebUI pending panel still lists inbox items; `hooks-and-pipeline.md` write matrix updated.

### B2-B4: distillation. Medium each. Reaches customers: B4 yes (section gates retired), B2/B3 no.
- **Scope.** Deterministic pre-pass per bullet (run_id, age, does the named file/symbol exist, does an ADR cover it), then the model pass (§4a) proposes the B1 disposition; a reviewer re-checks a sample and every rule/check/constitution item. B2 rewrites `architecture.md` structure sections to the current state (one model rewrite) and removes Architecture Updates; B3 merges surviving convention bullets into rules; B4 does Learnings, removes the sections, retires the section gates, moves the `render_architecture_rules.py:60` anchor to a fixed heading, and switches C2 to blocking in this repo. Constitution proposals are collected for one operator answer at the end of B4. The ledger lives in each iterate's spec folder.
- **Done when.** Every bullet has one disposition; both docs hold no dated bullet and are ≤ 80,000 bytes; the rules block renders in place; WebUI `doc-updates.ts` shows folded history as absent without error.

### C1: stale snapshots. Small. Reaches customers: yes (which derived documents a project commits), decision 6c-6.
- **Start condition.** The leadwright reader count for these three files is taken first, by path only (§0).
- **Scope.** Reader inventory (method: `git grep -l` per file name, `.shipwright/` excluded, code and tests counted separately; the unit's PR states the counts; the review measured 34/46, 36/67, 22/20 for dashboard, handoff, inbox; plus WebUI `shipslog-docs-reader.ts:43` and e2e `A16-ships-log.spec.ts:157`, `A16b`; F11 `check_session_handoff_fresh` (a missing file is only a warn, `handoff_freshness.py:74`); Canon C3; `audit_staleness.py:90-101` Group E `DOC_REGISTRY`; `release_close.py:3`; `compliance_refresh.py:97,131-133`; `derived_snapshots.py:129-135`). Apply 6c-6 (decided):
  - `build_dashboard.md` stays on `main`. This **supersedes decision F10** (`release_close.py:3`: a release never commits it) for this file only. Its release producer writes the release version where a session file would carry a run id; the `session_scoped` classification (`compliance_refresh.py:97`) changes accordingly. Its "Recent Changes" rows are capped. C1 carries an ac-at-start `change` item and updated golden traces (the S13 trace names these files).
  - `session_handoff.md` and `triage_inbox.md` stop being committed: `git rm --cached` plus a `.gitignore` entry (today only `runtime/` is ignored, `.gitignore:232-236`). **Both stay in `DERIVED_MDS`/`DERIVED_SNAPSHOTS`** (the list an iterate must never commit; `churn_merge.py:35-39`; the drift assertion `SESSION_HANDOFF in DERIVED_MDS` stays true). The local producers stay; remove both from Group E's `DOC_REGISTRY`; the CLASSIFICATION/EXCLUDED reasons are updated.
  - **Consumer migration:** `artifact_migrations.py` adds the `.gitignore` lines and `git rm --cached` for projects that already track them; note in the PR that the first pull deletes the local copy until a producer runs again.
  - Independently: delete `test_status_overrides.md` (no code reader; drop from `test_pr_review_filter.py:57`) and `known_issues.md` (its producer recreates it when it has content).
- **Done when.** `git ls-files` lists neither `session_handoff.md` nor `triage_inbox.md`; `.gitignore` covers both; the CLASSIFICATION keys equal `DERIVED_SNAPSHOTS` (existing test) and Group E's `DOC_REGISTRY` no longer lists the two; a fresh worktree gets a warn, not a fail, from the F11 handoff check; every path in the unit's inventory list is green, plus WebUI e2e A16/A16b; the next release commits a `build_dashboard.md` that names the release version.

### C3: read hooks-and-pipeline.md by section. Small. Reaches customers: no.
- **Scope.** No split, no committed line ranges (merge-conflict magnet). A tool `show_section.py "<heading>"` prints one section by heading anchor, plus a `--list` mode for the headings. Root `CLAUDE.md:91` and `AGENTS.md:108-111`: "list the sections, then read every section your change touches" (CLAUDE.md 198/200 lines: line-neutral).
- **Done when.** The tool prints every `##`/`###` section; a test fails on an unknown heading; both files ≤ their limits.

### K1: command guard. Medium. Reaches customers: yes (build plugin's PreToolUse Bash hook).
- **Scope.** A Python guard called from `validate_command.sh` like `force_push_guard.py`, registered via `shipwright-build/hooks/hooks.json:13-20` (active wherever the build plugin is installed). Blocks `git reset --hard` and `--no-verify`, parsing argv as `force_push_guard.py` does: only the git subcommand's own flags count, `git -C <path> reset --hard` included, text inside quotes or a heredoc commit message never matches. First inventory sanctioned uses (`campaign-mode.md:1030`, `worktree-setup.md:5`, any others): rewrite each to a named tool, or allowlist its exact form. Subprocess calls inside scripts (`layer_promotion_rollback.py:154`, `update-marketplace.sh:685,711`) are not seen by the hook. `never-amend-blocked-commit` moves to the K3 backlog.
- **Done when.** Tests run the exact prompt commands from the inventory and pass; a plain `git reset --hard` and `git commit --no-verify` and the `-C` form are blocked with the rule id; a quoted mention, a heredoc commit message containing the words, and a prompt line like `sub-iterate-runner.md:11` ("no `--no-verify`") pass; the consumer switch and its default follow 6b-8.

### K2: monorepo commit checks. Medium. Reaches customers: no.
- **Scope.** Monorepo only: no consumer install path exists (`install.sh` has none). A commit-msg hook in `scripts/hooks/` and a CI check on PR commits for Conventional Commits; `.env` and `down.sql` (profile `migrations`) in `scripts/hooks/pre-commit`, after checking root-files R1d's state (that hook reads the bloat baseline by name). A consumer version is a later decision (6b-9).
- **Done when.** Each check fails on its violation and passes legitimate cases; `install-hooks.sh` installs the commit-msg hook without replacing a different `core.hooksPath` (existing behaviour kept).

### K3: register. Small. Reaches customers: yes (register text ships).
- **Scope.** `conventions.json` §constitution, within the closed vocabulary (`constitution_register.py:160`): K1 as `hook` with mechanisms `validate_command.sh` (registered, `:179`) and the new guard; K2 as `validator` with its `scripts/hooks/` and CI paths and `note: monorepo-only` (not `hook`: git hooks are not in a `hooks.json`). Backlog cards for `never-amend-blocked-commit`, `tests-before-commit`, `verify-after-edits`, `apply-migrations-before-tests`, `ask-mixed-migration`, `service-role-setup-only`, `integration-localhost-only`, `browser-verify-frontend`, `compliance-after-phase`, `ac-at-falsifying-layer`, `new-commit-after-hook-fail`, `question-stop-after-ask`, `question-use-askuserquestion`.
- **Done when.** Register regenerated, drift test green.

## 3. Start conditions

This brief committed to `main` through an iterate. **Start after root-files R3 has merged** (it moves `shipwright_compliance_config.json` and edits `DERIVED_SNAPSHOTS`; no campaign may run while R3 merges, root-files BRIEF:43). Before each unit, an overlap check of open worktrees and branches (`git for-each-ref` + `git diff --name-only origin/main...<b>`): A1a/A1b overlap intent-pyramid U6b/U6c; B1 overlaps the changelog plugin. Cache sync clean.

## 4. Acceptance and cost

**Acceptance.** All units merged and green; `conventions.md`, `architecture.md`, `decision_log_index.md` ≤ 80,000 bytes with C2 blocking in this repo; no dated bullet in either doc; the next release's documents name that release's audit and the release tagged whatever the audit said; the inbox routed, unanswered items still pending.

**4a. Model passes (estimate, ~40 items per call, to be measured in the first batch).** B2-B4 classification ~1,208 bullets ≈ 30 calls + ~20% reviewer sample; B2 current-state rewrite 1-3 calls; A3 supersession sweep over ~749 ADRs grouped by subject ≈ 20-40 calls; A4 finished-work classification ≈ 20 calls. The deterministic pre-pass (missing file or symbol, existing ADR, duplicate body) runs first for bullets **and** ADRs. Total roughly 120-160 calls plus review.

## 5. Out of scope

Compliance documents (intent-pyramid U6a1-U6d). **Untagged tests** (16,689 entries in `test-traceability.json`) are a progress measure: DFP conversions shrink them per plugin through each orphan list. Recommendation for intent-pyramid U6a1: commit counts per plugin and test root, generate the full list on demand. `planning/iterate` and `iterates/` (retention 200 exists). Moving generated documents to release assets (decision 3).

## 6. Decisions

**6a. Made (2026-12-02), binding.** (1) `decision_log.md` may be trimmed or archived. (2) A stale or failed audit never blocks a release. (3) Generated documents stay on `main`. (4) This campaign owns agent docs; compliance documents stay in intent-pyramid U6. (5) Each learning becomes a rule (constitution with the operator, project conventions or a stack profile, preferably a code check) or is deleted: ongoing intake plus one-time distillation. (6) Agents get current state, not history.

**6c. Answered by the operator (2026-12-02), binding; the list under 6b is kept for the wording of each question.** 1: own file for the release-audit record. 2, 3, 4, 5, 8, 9: recommendations accepted. **6: mixed.** `build_dashboard.md` stays on `main`, is regenerated at release and its "Recent Changes" rows are capped (the WebUI Ship's Log lists it, `shipslog-docs-reader.ts:43`). `session_handoff.md` and `triage_inbox.md` are no longer committed: both are only a readable view that is rebuilt locally (the inbox from `.shipwright/triage.jsonl` plus the outbox, which stay the source for the WebUI and the sweep; the WebUI reads neither view). F11 `check_session_handoff_fresh` and Canon C3 keep reading the local copy. No WebUI change. **7: ceiling 80,000 bytes per always-loaded doc; report only for customers, blocking in this repo.** The decision index stays beside the log (it already is that split); its rows lose the anchor link and the title is capped at 85 bytes (measured: 741 rows x 172 B = 129 KB today; without the link about 88 B per row, so about 65 KB for all 741 rows, less after A3/A4 move stubs and superseded entries out). Capping the title alone would save only about 0.6 KB, so the link removal is the part that matters.

**6b. Open (plain language).**
1. **Wo das Ergebnis der Release-Prüfung gespeichert wird.** In der bestehenden Compliance-Einstellungsdatei oder in einer eigenen neuen Datei bei den Compliance-Dokumenten. Beides ändert eine heute fest geprüfte Dateiliste. Empfehlung: eigene Datei. Sie wird in der Liste als Datei geführt, die ein anderes Werkzeug schreibt, nicht die Dokument-Erneuerung (so wie heute schon der Durchsatz-Bericht). Dadurch bleibt die Liste der sieben erneuerten Dokumente unverändert.
2. **Zur Bestätigung (keine Wahl): unvollständige Prüfung beim Release.** Heute stoppt eine Prüfung, die nicht durchläuft, das Release. Nach Entscheidung 2 geht das Release künftig durch und es entsteht eine Karte. Bitte bestätigen.
3. **Überholte Entscheidungen.** Volltext behalten (mit Vermerk «überholt durch») oder auf eine Zeile kürzen? Empfehlung: kürzen, die Geschichte bleibt in Git.
4. **Welche Kopie der doppelten Entscheidungen bleibt.** Empfehlung: die älteren Nummern 001-008 (115 Dateien verweisen darauf, auf 009-016 nur 14); die anderen werden Verweis-Zeilen.
5. **Lernnotizen bei automatischen Releases.** Wenn niemand antwortet, bleiben die Notizen im Eingangskorb, das Release wartet nicht. Einverstanden?
6. **Die drei veralteten Statusdateien (Dashboard, Übergabe, Triage-Übersicht).** Gilt «erzeugte Dokumente bleiben auf main» auch für sie? (a) Ja: sie bleiben und werden bei jedem Release neu erzeugt. (b) Nein: sie werden nicht mehr eingecheckt und bleiben nur lokal. (a) hält alles an einem Ort, braucht aber einen neuen Erzeuger; (b) ist weniger Arbeit, ändert aber, was die Weboberfläche und Prüfungen finden.
7. **Grössengrenze für Pflichtlektüre bei Kunden.** Nur melden (Empfehlung) oder auch blockieren?
8. **Schutzprüfung «kein reset --hard / kein Umgehen der Commit-Prüfung» bei Kunden.** Soll ein Projekt sie abschalten können? Empfehlung: ja, per Einstellung. Und: Ist sie bei Kunden nach dem Update sofort aktiv, oder erst, wenn sie eingeschaltet wird? Empfehlung: sofort aktiv, abschaltbar (die Befehle sind ohnehin in der Verfassung verboten).
9. **Commit-Prüfungen (Commit-Format, `.env`, fehlende Rücknahme-Datei für Datenbank-Änderungen).** Vorerst nur in diesem Repo (Empfehlung) oder gleich mit Installationsweg für Kunden?

## 7. Review disposition

All 24 findings were checked against the code and accepted. None rejected. Two in modified form:
- **Opus "tag, banner says unverified".** The banner is already committed when the post-commit audit runs, so it cannot change. Taken as: tag, card, `verified: false` in the release state, and the next render says "previous release audit unverified" (A1a/A1b).
- **Codex 1 / C1 untracking.** Not presupposed in rev 2; the operator decided in §6c-6 (mixed), and C1 now specifies exactly that.

Rev 4 (Opus review of the 6c edits), verified against `main` and accepted:
1. HIGH 6c-6 contradicts documented decision F10 (`release_close.py:3`: a release never commits `build_dashboard.md`/`session_handoff.md`) and `compliance_refresh.py:97,131-133` (`build_dashboard.md` is `session_scoped`: a default-branch refresh would invent a run id). C1 supersedes F10 for `build_dashboard.md` only, writes the release version in place of a run id, and changes the classification entry.
2. HIGH "remove from the derived list" was wrong: `DERIVED_SNAPSHOTS`/`DERIVED_MDS` (`churn_merge.py:35-39`) is the list an iterate must never commit; both files stay in it. C1 untracks with `git rm --cached` plus `.gitignore`.
3. HIGH the index title cap saves only about 0.6 KB (titles average 65 B; 21 of 741 rows exceed 100 B); the size is the anchor link `(decision_log.md#slug)`, about 88 B per row. 6c-7 and A2 now drop the link and cap the title at 85 UTF-8 bytes; the 55 KB estimate becomes about 65 KB for all 741 rows and below that after A3/A4 stubs.
4. MED Group E `audit_staleness.py:90-101` lists all three files; MED consumer migration for projects that already track them; MED two Done-when lines rewritten as checkable facts; LOW counts (method stated), `known_issues.md` (deleted now, recreated by its producer), "inserts or replaces" Status line, stale rev/summary/table text, leadwright reader count made a C1 start condition.

Rev 3 (Opus re-check of rev 2), all verified on `origin/main` and accepted:
1. HIGH B1 two more bullet writers: confirmed `aggregate_decisions.py:221-229`, `write_decision_log.py:232-260`; added to B1 inventory, scope and test.
2. HIGH A1b `release` scope not reusable: confirmed `audit_compliance_lifecycle.py:229-239,58-66`; new `candidate` scope.
3. MED gitignored release state: confirmed `.gitignore:157`, `release_commit.py:37`; next producer persists the result; fresh-clone test.
4. MED shipped `conventions.json`: report-only default there, blocking override in `shipwright_iterate_config.json`.
5. MED closed register vocabulary: confirmed `constitution_register.py:160,179`; K2 as `validator` + monorepo-only note.
6. MED K1 argv parsing: confirmed `force_push_guard.py` uses `shlex`; tests for quotes, heredoc, `-C`, prompt text.
7. LOW one Status line: confirmed `adr_headers.py:90`; replace, plus a `Superseded-by` existence check.
8. LOW summary: A4 and K3 added; one ADR count (749 headings).
9. LOW §6b wording: plain explanation, new question in 8, item 2 a confirmation.

## 8. Risks

- Distillation drops a real rule: every `delete` of a bullet whose file still exists is reviewed; ledger in the PR.
- Release-path changes trip the changelog promise lock: ac-at-start items and golden traces in A1a, A1b, B1, C1 (the S13 trace names the snapshot files).
- K1 blocks a sanctioned prompt: the inventory and exact-command tests come first.
- Union merge or an old cache re-adds bullets: rejected from B1 on.
- Not verified: the Read token limit; whether Group E or the fixpoint check re-renders the banner; the 25-30% finished-work estimate (30-sample, by title); the model-pass costs (§4a, estimate).
