# Command guard for hard resets and skipped git hooks (campaign agent-docs, unit K1)

Run-ID: iterate-2026-12-08-k1-command-guard. Reaches customers: yes (the build plugin's PreToolUse Bash hook).

## Decision

`validate_command.sh` calls a new `git_bypass_guard.py`, which stops `git reset --hard` (`never-reset-hard`) and
`--no-verify` on commit, merge, pull, push, rebase and am, plus `-n` on commit and am (`never-no-verify`).
Active right after the update; a project switches it off with `command_guard.enabled: false` in its
`shipwright_iterate_config.json` (operator decision 6c, question 8).

## Inventory of commands an instruction asks an agent to run

| Place | Before | Now |
|---|---|---|
| campaign-mode.md, 3f-bis fencing branch | hard reset to HEAD^ | `git reset --keep HEAD^` |
| worktree-setup.md, layer-promotion recovery | hard reset to the parent | `git reset --keep HEAD^` |

The brief offered "a named tool or an allowlisted exact form". `--keep` needs neither: it moves to the same commit
and refuses instead of overwriting uncommitted changes. It is stricter than before, not identical: unrelated
uncommitted files now survive the reset. Calls made inside programs (layer promotion rollback and delivery,
update-marketplace.sh, the baseline replay verifier) are not seen by a command hook and are unchanged.

## Known limits

A deny list over shell text, not a sandbox. Not seen: git aliases, `core.hooksPath` or environment variables that
disable hooks, variable indirection, calls inside scripts, a command piped into a shell, the PowerShell tool, and
other ways to lose work (`git checkout -- .`, `git restore`, `git clean`). The off switch is a file an agent can
write. Without Python or with a broken guard the coarse fallback over-blocks within one simple command and does not
see the off switch. `/shipwright-adopt` writes the iterate config whole (`config_writer.write_iterate_config`), so a
re-adopt drops the off switch and the guard is on again.

The hook calls the interpreter directly, not through `uv run`, on purpose: it runs before every Bash command, so
latency counts, and it must work where uv is missing. `uv python find` is only the last candidate when no
interpreter on PATH runs. The guard files stay parseable by Python 3.6.

## Fix round after the code and doubt reviews

Coarse fallback judged per simple command and anchored on the subcommand; uv-managed interpreter as last candidate;
walrus operators removed; paren matching and word building made linear; instruction blocks the splitter cannot read
are judged by the real hook; the pre-commit hint no longer names the bypass; the 3f-bis text says what a refused
`reset --keep` leaves behind. Not changed: `force_push_guard.py`, which still tokenises with `shlex`.

## Internal Architecture Review (architecture-internal-reviewer, opus)

| Finding | Disposition |
|---|---|
| Build it, as a separate guard | accepted |
| Share the tokeniser with force_push_guard | rejected for this unit: wrapper and git-option handling are imported, but changing the shipped main-branch protection is outside K1; follow-up |
| Name the full flag set (`-n`, push/merge) | accepted-and-fixed |
| `-c core.hooksPath=` | rejected: not in the K1 scope, and scratch-repo setups use it legitimately; listed as a limit |
| Decide the unavailable-guard behaviour | accepted-and-fixed: over-block, tested |
| Only `reset --hard` is enforced; guard is not a sandbox | accepted: recorded above |

## Internal Plan Review (opus-plan-reviewer, opus)

| Finding | Disposition |
|---|---|
| high: nested heredoc commit message must not reach the fallback | accepted-and-fixed: tested through the hook |
| Narrow the fallback | accepted-and-fixed |
| Define where the switch is read; failures keep the guard on | accepted-and-fixed |
| Block message must not name the off switch | accepted-and-fixed |
| Quoted `#`, `<<` in arithmetic, optional-argument options, abbreviations | accepted-and-fixed |
| `--keep` is stricter, not identical | accepted: recorded above |
| Third Python start per Bash call | accepted as cost; one dispatcher is a follow-up |
| State the indirection and PowerShell gaps | accepted-and-fixed |

## Architecture Review (external)

Verdicts: glm approve, openai revise. Both asked for one parser in the forced-push guard (option B): rejected for
this unit, same reason as above. openai also suggested allowlisting the sanctioned commands: rejected, `--keep`
needs no allowlist.

## External-Plan-Review-Findings (glm approve, openai revise)

| Finding | Disposition |
|---|---|
| high: the off switch is lost when the guard falls back | accepted-and-fixed for parse errors (switch read first); rejected for missing Python or a broken guard, documented |
| `--keep` can refuse; test it against real git | accepted-and-fixed: real-git test; the callers already stop on a non-zero exit |
| Quoted flags are real flags | accepted-and-fixed: tested |
| Completion gates not in the mini-plan | rejected: they are the iterate's own phases |
| Reuse parsing helpers literally | accepted-and-fixed |

## External-Code-Review-Findings (glm revise, openai revise)

| Finding | Disposition |
|---|---|
| high (both): ADR, cascade record and F11 not in the diff | rejected: written at finalization; the cascade is the orchestrator's |
| high: pipeline status would be that of `tr` | rejected: the script sets `pipefail`; hook tests see exit 2 |
| Abbreviated value option swallows nothing | accepted-and-fixed |
| Array assignment blocked | accepted-and-fixed |
| Fallback misses a backslash continuation | accepted-and-fixed |
| Abbreviated subcommands (`git res`) | rejected: git refuses them ("is not a git command") |
| `rebase -X theirs --no-verify` passes | rejected: it is blocked; test added |
| Off switch broken in the cache layout | rejected: the layout matches; test added |
| low: fallback note on stderr for harmless commands | rejected: same as the force-push guard |
| low: no hook-level test for unparsable plus switched off | accepted-and-fixed |

## Self-Review

Eight items, all pass (`self-review-payload.json` in the run directory).

## Confidence Calibration

- Boundaries: hook stdin payload to guard; `command_guard` key in the project config to guard.
- Probes: 68 test commands run in real bash with git stubbed, compared with the guard's judgement (0 mismatches);
  60 000 random inputs (no exception other than "cannot parse"); BOM, CRLF and empty config, non-ASCII, invalid
  UTF-8, empty and CRLF command (all as intended). Run twice, the second time after the review fixes, without a finding.
- Not probed: other shells than bash, `case` patterns inside command substitutions (documented in the splitter).
