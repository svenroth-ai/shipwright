# Iterate Spec: r1d2-gitignore-templates

- **Run ID:** iterate-2026-11-28-r1d2-gitignore-templates
- **Type:** change
- **Complexity:** medium. It touches the canonical `.gitignore` template every consumer receives, this repo's `.gitignore`, the iterate-setup self-heal (shared infra), the required PR-review tier's sensitive-path list and a compliance audit check.
- **Status:** implemented

## Goal
This is the seventh R1 PR of the root-files campaign (BRIEF `.shipwright/planning/campaigns/2026-11-14-root-files-into-shipwright-dir-BRIEF.md`, items 4.1, 4.7.5 and 11.7.4; split recorded as 14, result as 15). R1d-1 closed the gates that read a moving file through git history. R1d-2 closes the ones that would go silent through ignore rules, a sensitive-path list and a skipping audit check. Today `/.shipwright/*` ignores `.shipwright/config/`, and this repo's unanchored `shipwright_*_config.json` would ignore a NEW config file there even with the folder re-included. A moved or new config file would silently fall out of `git add`. A PR editing the inline-suppression baseline is not a sensitive path. The A4 audit check skips silently when a config cannot be read.

## Design
1. **Canonical block re-includes the config folder.** The template (and this repo's managed block, kept congruent by the drift test) adds `!/.shipwright/config/` (reopen the folder), `/.shipwright/config/*` (ignore everything in it again), then by name pattern `!/.shipwright/config/shipwright_*.json`, `!/.shipwright/config/shipwright_*.yaml` and `!/.shipwright/config/audit_config.json` (the resolver's file family), then `/.shipwright/config/*.lock` and `*.tmp` as defence in depth. Git takes the last matching rule, so a project's basename rule placed BEFORE the block (`shipwright_*_config.json`, `*.json`) no longer hides a file there, while stray files (merge `.orig`, editor backups, notes) and locks and temp files stay ignored. `.shipwright/runtime/` (the dev-server state) stays ignored. `shipwright_test_results.json` stays tracked in consumers (the default of BRIEF 11.7.6).
2. **The self-heal detects basename rules placed AFTER the block.** New `shared/scripts/lib/config_gitignore.py`, used only once the repo has a file under `.shipwright/config/` (the migrated layout; mirrors the events drops gate). It copies the merged `.gitignore`, the repo's nested `.shipwright/.gitignore` / `.shipwright/config/.gitignore` and `info/exclude` into a throw-away repo (with `GIT_DIR`-style variables removed) and runs `git check-ignore --no-index -v -n -z --stdin` on the post-move path of every moving file (from the resolver). A path hidden by a WILDCARD rule gets an exact-name re-include appended after every rule, only when a second probe shows that works. A path hidden by a rule naming that very file is the project's deliberate choice and is never overridden. Whatever stays hidden (deliberate rule, excluded parent, or git failing the second probe) is named in the result's `config_hidden` on every path that computed it, and `setup_iterate_worktree` turns it into a warning. Git unavailable changes nothing. Mirror of `lib/events_gitignore.py` (issue 978, S7).
3. **`SENSITIVE_PATH_RE` names `inline_suppressions` in both places**, the same trust class as the risk register (BRIEF 4.1 / 11.7.4 d).
4. **A4 does not skip on a broken input (BRIEF 4.7.5).** It already finds the config in either place through the resolver. Unverifiable now FAILS instead of skipping: a config that exists but cannot be read or parsed (any `ValueError`, including the integer-size limit), and a config the project's OWN `audit_config.json` lists in `a4_path_fields` that is missing in both places (`load_audit_config` marks `a4_declared`). Under the built-in defaults an absent config stays a skip: the defaults name `plan_config`, which many projects simply do not have, so failing there would fail every such project.
5. **Docs and BRIEF.** `docs/hooks-and-pipeline.md` (the `.gitignore` row) describes the config re-include and the probe. BRIEF item 15 records the result and moves the WebUI's `pr-review-run.yml:183` regex and the vendored consumer bloat copies to the R1e cards (there is no consumer bloat/CI template in this repo, 11.6).

## Acceptance Criteria
- [x] AC1: In a repo built from the canonical template (fresh, or merged by the canon into a pre-R1d-2 block), `git check-ignore --no-index` reports no moved path as ignored, with or without a project basename rule before the block; locks, temp files, merge/editor backups, unknown files and the runtime dev-server file stay ignored.
- [x] AC2: The same holds for this repo's own `.gitignore`, and nested fixture copies stay ignored.
- [x] AC3: A wildcard rule after the block is found and healed by exact name (idempotent); a rule naming the file is reported, never overridden; an ignored `.shipwright` folder is reported, never patched with dead lines; a nested ignore file counts; an inherited `GIT_DIR` does not leak into the probe; git unavailable changes nothing; the iterate self-heal waits for the migrated layout, commits the heal and reports what it cannot fix, and setup turns that into a warning.
- [x] AC4: The inline-suppression baseline is a sensitive path in both places (anchored, not a basename).
- [x] AC5: A4 reads a moved config; a config that exists but cannot be parsed fails as unverifiable, and so does a config the project's own `audit_config.json` declares that is missing in both places.

## Spec Impact
NONE. No file moves yet. In an unmigrated repo the new rules match nothing that exists, the probe finds nothing hidden in this repo or a template-built one, and A4 only changes for a config that is already unreadable today (it was a silent skip).

## Out of Scope
- **R1e:** `LayoutError` handling per module, the hook matrix test (14.6), the WebUI card (its `pr-review-run.yml:183` regex, vendored anti-ratchet, pre-commit and `bloat-check.yml`, re-vendoring the checker) and the leadwright card.
- **R2:** the migration tool's `git check-ignore` precondition.
- **R3:** the move and the consumer templates that flip with the writers (`claude-md-template.md` imports, `session-handoff.md.template`, `codex-agents-md-appendix.md`).

## Affected Boundaries
Affected: every consumer's `.gitignore` (through adopt/project and the iterate self-heal), the iterate setup's warnings, the required PR-review tier (sensitive-path decision) and the compliance audit's A4 finding.

## Confidence Calibration
- **Boundaries touched:** the canonical `.gitignore` template and the self-heal that writes consumer `.gitignore` files, the PR-review sensitive-path regex, one audit check.
- **Empirical probes run:**
  1. `git check-ignore -v --no-index` on ten representative paths in this repo after the edit (config files, `audit_config.json`, lock, tmp, unknown file, runtime file, root config).
  2. A first probe implementation passed paths through text-mode stdin; on Windows every path got a trailing CR and nothing matched. Switched to `-z` bytes; the tests now pin the template-built and this-repo answers.
  3. A full F0 run.
- **Confidence:** high for the rules (git itself answers in every test); medium for consumer reach, which depends on each consumer running an iterate (self-heal) or adopt/project.
- **Test Completeness Ledger:**

| Behavior | Status | Evidence |
|---|---|---|
| AC1 template keeps every moved file trackable, with/without a rule before the block; junk, locks, tmp, runtime stay ignored | tested | test_shipwright_paths_config_gitignore.py::test_the_canonical_template_keeps_every_moved_file_trackable |
| AC1 a pre-R1d-2 block merged by the canon works too | tested | ::test_a_pre_r1d2_block_merged_by_the_canon_works_too |
| AC2 this repo's `.gitignore` | tested | ::test_this_repos_gitignore_keeps_every_moved_file_trackable |
| AC3 wildcard rule after the block healed by exact name, idempotent | tested | ::test_a_wildcard_rule_after_the_block_is_healed_by_exact_name |
| AC3 a rule naming the file is only reported; an ignored folder is reported, no dead lines | tested | ::test_a_rule_naming_the_file_is_the_projects_choice_and_only_reported, ::test_an_ignored_shipwright_folder_is_reported_never_patched_with_dead_lines |
| AC3 nested ignore file, inherited GIT_DIR, operator global excludes, git unavailable | tested | ::test_a_nested_ignore_file_counts, ::test_the_probe_ignores_an_inherited_git_dir, ::test_the_operators_global_excludes_do_not_decide, ::test_git_unavailable_changes_nothing |
| AC3 self-heal waits for the migrated layout, commits, reports; setup warns | tested | ::test_the_self_heal_waits_for_the_migrated_layout, ::test_the_self_heal_appends_the_reinclude_and_reports_what_it_cannot_fix, ::test_setup_warns_with_the_hidden_paths |
| AC4 inline-suppression baseline sensitive in both places | tested | ::test_the_inline_suppression_baseline_is_a_sensitive_path_in_both_places |
| AC5 A4 moved, unreadable, declared-missing, BOM | tested | plugins/shipwright-compliance/tests/test_audit_a4_moved_config.py (4 tests) |
| integration: the self-heal commits into a real git repo and git itself judges every rule | tested | the self-heal and check-ignore cases above |

- **Confidence-pattern check:**
  - **Depth.** Every ignore answer comes from `git check-ignore`, in temp repos built from the real template and in this repo.
  - **Breadth.** Fresh template, an older merged block, this repo, rules before and after the block, nested and global ignore sources.
  - **Integration composition.** The self-heal runs end to end against a real repo with a remote; the setup warning is checked through `run_canon_and_outbox_sweeps`.

## End-to-End Verification
- **Surface:** cli
- **Runner:** pytest over the config-gitignore, gitignore canon/self-heal, path guard and A4 test files.

## Internal Plan Review (opus-plan-reviewer)
Verdict: approve. Fixed: the self-heal no longer overrides a project's deliberate rule (a rule naming the file is only reported; heals are exact-name and only for wildcard rules) and waits for the migrated layout (the events drops gate); the re-include narrowed to `shipwright_*.json`/`.yaml` so `.orig`/`.bak`/`~` copies stay ignored; the probe drops inherited `GIT_DIR`-style variables; nested ignore files and `info/exclude` are copied into the probe; `config_hidden` is carried on the skip and error returns; a test of an older block merged by the canon. Noted: A4 with two copies of a config (`LayoutError`) is R1e; `known_failures` and `ac_coverage_baseline` as sensitive paths are left as a follow-up (BRIEF 4.1 names only `inline_suppressions`).

## Internal Architecture Review (architecture-internal-reviewer)
Verdict: build. Medium, fixed: `shipwright_*` was broader than the moving files (narrowed). Low: the warning is best-effort on early guard returns (BRIEF 15 names R2's precondition as the guaranteed check); appended lines are never retracted (now exact paths, documented); the WebUI regex stays non-sensitive until the R1e card.

## External Plan Review
GPT revise, GLM revise. Fixed: the folder is re-ignored after reopening so unknown files stay ignored (GPT); nested ignore files reach the probe (GPT); A4 catches every read/parse failure (GPT); `try`/cleanup of the temp repo (GLM, `ignore_cleanup_errors`). Answered: GLM's generic `!/.shipwright/config/*` would re-include junk; the family patterns cover every resolver name and a test fails when a future name falls outside them. A4 turning a silent skip into a fail is the intended change (BRIEF 4.7.5). Concurrent setups each commit on their own branch.

## Architecture Review
External (`--mode architecture`): GPT reject, GLM approve; contradiction resolved. GPT wanted only the shipped rules plus R2's migration precondition; BRIEF 4.1 requires the self-heal to detect basename rules, and the heal now acts only in a migrated repo and only by exact name, so it cannot cost a repo that needs nothing. GLM's alternative (append unconditionally) would add lines to every consumer; rejected for the same reason.

## Spec Review (spec-reviewer)
First pass REJECT (contradiction): A4 kept "absent from both places = skip" against BRIEF 4.7.5. Fixed by option (b): a config the project's own `audit_config.json` declares that is missing in both places fails as unverifiable; under the built-in defaults (which name `plan_config`) absence stays a skip, recorded in BRIEF 15. Lows fixed: `config_hidden` on the skip/error paths; the setup warning has a test.

## Code Review (code-reviewer)
Approve with changes. Medium, fixed: the `shipwright_*` re-include took backups (narrowed). Low, fixed: temp-dir cleanup can no longer raise; `config_hidden` on skip/error returns with a warning test; nested ignore files counted and the operator's global config excluded.

## External Code Review
GPT revise, GLM approve. Fixed: a failing second probe now reports the hidden paths instead of dropping them (both); A4 catches `ValueError` (huge-integer limit); an empty path list short-circuits. Answered: when the config re-include cannot work, the canonical lines `plan_merge` adds are still written, since they protect other paths (the outbox, locks) and are not dead; only the config lines are withheld. Permission-denied on an existing config now fails A4 as unverifiable, intended.

## Doubt Review (doubt-reviewer)
Fixed: the glob re-include of backups (narrowed); the probe now runs without the operator's global config and excludes file; nested ignore files and `info/exclude` are probed; A4 reads a config with a byte-order mark; temp cleanup; `config_hidden` carried. Moved to R2 (BRIEF 15): a root file the project ignored and does not track must stay ignored at its new place, because the canonical name patterns beat a per-file rule placed before the block. Context only, not introduced here: a non-UTF-8 `.gitignore` the canon rewrites loses its undecodable bytes.
