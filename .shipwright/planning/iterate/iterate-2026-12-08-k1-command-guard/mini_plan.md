# Mini-plan: K1 command guard (git reset --hard, --no-verify)

## Inventory (done first)

Commands an agent runs from an instruction that the guard would stop:
- campaign-mode.md, 3f-bis fencing branch: a hard reset of the unit worktree to HEAD^ (drops the just-made review-record commit).
- worktree-setup.md, layer-promotion recovery: a hard reset to the parent commit (after confirming a clean worktree).
Both are rewritten to `git reset --keep`, which moves HEAD and the index the same way, but refuses instead of overwriting uncommitted changes. No allowlist, no new tool.
Not seen by a PreToolUse Bash hook (calls inside programs): layer_promotion_rollback.py, layer_promotion_delivery.py, update-marketplace.sh, the baseline replay verifier, test code. Prose mentions (F7b, using-shipwright, constitution, runner prompt) are not commands.

## Design

1. `shell_commands.py` (new, build plugin hooks): a small quote- and heredoc-aware splitter from command text to argument lists. Quoted text and heredoc bodies are data. Command substitutions (also inside double quotes and unquoted heredocs) are commands. Unterminated quote raises (caller treats as undecided). The existing line-based splitter of force_push_guard reads a multi-line quoted commit message line by line, so it cannot meet "text inside quotes or a heredoc never matches"; force_push_guard itself stays unchanged.
2. `git_bypass_guard.py` (new): reuses force_push_guard's wrapper skipping and git option handling. Rules: never-reset-hard (`reset` with `--hard` or an unambiguous abbreviation), never-no-verify (`--no-verify` on commit/merge/pull/push/rebase/am; `-n` clusters on commit and am only, since -n means something else elsewhere). Only the subcommand's own options count: values of value-taking options and everything after `--` are ignored. Follows `bash -c`, `eval`, a shell reading a heredoc or here-string.
3. `validate_command.sh`: calls the guard like force_push_guard; exit 3 = block (message with rule id on stdout JSON and stderr), 0 = allow, anything else = coarse over-blocking fallback.
4. Switch: `command_guard.enabled: false` in the project's shipwright_iterate_config.json (resolved through shipwright_paths, the same home as agent_doc_ceiling). Only a literal false switches off; missing, unreadable or wrong shape keeps the guard on. Read only when a command would be stopped.
5. Docs: hooks-and-pipeline.md (build hook table), guide.md (hook table + off switch). Constitution and register stay untouched (register is unit K3).
6. Tests first: inventory commands run through the guard; block/allow matrix; switch; shell integration; fallback. Update the one prose test that pins the old reset text.

## Known limits

A deny list over shell text, not a sandbox: git aliases, `core.hooksPath` or environment overrides, calls from inside scripts, the PowerShell tool and a command piped into a shell are not seen. With no Python or a crashed guard the coarse fallback also ignores the off switch.

## Alternative approach considered

Extend force_push_guard with the two rules and fix its line-based splitter there. Rejected: it changes a shipped, tested guard whose limits are documented, and pushes the file near the size cap.
