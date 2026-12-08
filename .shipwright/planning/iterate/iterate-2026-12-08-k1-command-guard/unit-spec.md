# Sub-Iterate: K1 — Guard: reset --hard, --no-verify

Complexity: medium

## Scope

Source: `.shipwright/planning/campaigns/2026-12-02-agent-docs-BRIEF.md`, section 2, unit K1 (read sections 0, 1 and 3 first; section 6c decisions are binding). The brief's scope text for K1 is the scope of this unit; do not restate it here.

## Acceptance Criteria

- [ ] The 'Done when' of unit K1 in the brief holds, each item as a test or a checkable fact
- [ ] Full iterate: ADR, recorded Opus review cascade, F11; `docs/hooks-and-pipeline.md` updated in the same diff where a hook, step, reader or writer changes

## Unit scope and done-when (copied from the campaign brief, unit K1)

### K1: command guard. Medium. Reaches customers: yes (build plugin's PreToolUse Bash hook).
- **Scope.** A Python guard called from `validate_command.sh` like `force_push_guard.py`, registered via `shipwright-build/hooks/hooks.json:13-20` (active wherever the build plugin is installed). Blocks `git reset --hard` and `--no-verify`, parsing argv as `force_push_guard.py` does: only the git subcommand's own flags count, `git -C <path> reset --hard` included, text inside quotes or a heredoc commit message never matches. First inventory sanctioned uses (`campaign-mode.md:1030`, `worktree-setup.md:5`, any others): rewrite each to a named tool, or allowlist its exact form. Subprocess calls inside scripts (`layer_promotion_rollback.py:154`, `update-marketplace.sh:685,711`) are not seen by the hook. `never-amend-blocked-commit` moves to the K3 backlog.
- **Done when.** Tests run the exact prompt commands from the inventory and pass; a plain `git reset --hard` and `git commit --no-verify` and the `-C` form are blocked with the rule id; a quoted mention, a heredoc commit message containing the words, and a prompt line like `sub-iterate-runner.md:11` ("no `--no-verify`") pass; the consumer switch and its default follow 6b-8.

Operator decision 8: customer projects can switch the guard off by a setting; it is active immediately after the update.
