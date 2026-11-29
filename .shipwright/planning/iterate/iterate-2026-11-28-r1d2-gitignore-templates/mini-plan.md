# Mini-plan: R1d-2 — moved config files stay trackable; the last silent gates speak up

Run: `iterate-2026-11-28-r1d2-gitignore-templates`. Campaign BRIEF `.shipwright/planning/campaigns/2026-11-14-root-files-into-shipwright-dir-BRIEF.md`, items 4.1, 4.7.5, 11.7.4; result recorded as 15.

## Steps
1. `shared/templates/shipwright-gitignore.template` and this repo's managed block: after `!/.shipwright/compliance/` add `!/.shipwright/config/`, `/.shipwright/config/*`, `!/.shipwright/config/shipwright_*.json`, `!/.shipwright/config/shipwright_*.yaml`, `!/.shipwright/config/audit_config.json`, `/.shipwright/config/*.lock`, `/.shipwright/config/*.tmp` (reopen, re-ignore all, re-include the family, lock/tmp last). Revised after plan/code/doubt review: the first draft's `shipwright_*` also re-included `.orig`/`.bak`/`~` copies. Existing projects get the missing lines from `plan_merge` before the block's END marker, still after `/.shipwright/*`.
2. New `shared/scripts/lib/config_gitignore.py`: `config_rels()` (post-move paths from the resolver), `is_migrated(root)`, `ignored_by(text, repo_root)` (throw-away repo with nested ignore files + `info/exclude`, no global config, no `GIT_DIR`; `git check-ignore --no-index -v -n -z --stdin`; `None` when git cannot answer), `apply_config_reinclude(text, repo_root)` (exact-name re-includes for wildcard-hidden paths, only when effective; a rule naming the file is reported, never overridden).
3. `gitignore_selfheal.self_heal_gitignore`: call it after the events re-include, only for a migrated repo; `HealResult.config_hidden` on every later return; `worktree_setup_sweeps` warns when non-empty.
4. `review_record_tier.SENSITIVE_PATH_RE`: add `known_rels("inline_suppressions")`.
5. `group_a._check_a4_config_paths`: a config that exists but cannot be parsed, or one the project's own `audit_config.json` declares that is missing in both places (`load_audit_config` sets `a4_declared`), fails as unverifiable (no file growth: `group_a.py` and `audit_detector.py` are grandfathered).
6. Docs: `docs/hooks-and-pipeline.md` `.gitignore` row; BRIEF item 15; the carriers ratchet gets `audit_config.json x1` for the template (an ignore rule cannot call the resolver).

## Tests
`shared/tests/test_shipwright_paths_config_gitignore.py` (git answers everything): template-built repo with and without a basename rule before the block; this repo's `.gitignore`; rule after the block healed and idempotent; ignored `.shipwright` reported; git unavailable; self-heal end to end; sensitive path both places. `plugins/shipwright-compliance/tests/test_audit_a4_moved_config.py`: A4 moved and unreadable config.

## Risks
- The probe runs only in a migrated repo: one `git init` + one `check-ignore`, two more when something wildcard-hidden is healed. Accepted.
- Lines the heal appends sit after the managed block and are never retracted by the canon; they are exact paths, so a later template change cannot be undercut by them.
