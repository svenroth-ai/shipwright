# Mini-Plan: shell-guards-both-shells

- **run_id:** iterate-2026-12-08-shell-guards-both-shells

## Files
| File | Change |
|---|---|
| `shared/scripts/lib/powershell_command.py` | new: `to_posix(text)`, rewrites PowerShell quoting so the existing POSIX-style readers see the same command |
| `plugins/shipwright-build/scripts/hooks/powershell_guard.py` | new: prints the rewritten command; exit 3 on a recursive delete of root/home |
| `plugins/shipwright-build/scripts/hooks/validate_command.sh` | PowerShell branch; stderr on all blocks |
| `plugins/shipwright-build/scripts/hooks/force_push_guard.py` | git executable matched case-insensitively |
| both `hooks.json` | `Bash\|PowerShell` |
| `check_rtm_coverage.py`, `check_security_scan.py` | rewrite PowerShell commands before reading them (rtm file is in the bloat baseline: must not grow) |
| `plugins/shipwright-iterate/hooks/hooks.json`, `mark_implementation_span.py` | add PowerShell |
| `shared/scripts/hooks/validate_command.sh` + its tests | delete |
| `conventions.json` / `constitution_register.md` note, `docs/hooks-and-pipeline.md`, `shared/constitution.md` if needed | sync |

## `to_posix` rules (outside single-quoted strings)
backtick-newline becomes a space; backtick-char becomes an escaped char; a literal backslash is
doubled; `{`/`}` become command separators except after `$` or `@`; `<# #>` comments are dropped;
here-strings become one single-quoted argument; `iex`/`Invoke-Expression` become `eval`.

## Failure behaviour
No interpreter or a crashed translator: the guard continues with the raw command (coarse checks as
today) plus a coarse grep for a recursive delete of root/home, and says so on stderr.
Compliance gates: translator import failure means the raw command is used.

## Work breakdown
1. Tests first: payload tests for the build hook (PowerShell and Bash), translator unit tests,
   compliance gate tests, hooks.json matcher test.
2. Translator and delete rule. 3. Wire the shell hook. 4. Compliance and span hooks. 5. Delete the
   dead script, sync docs.

## Test strategy
Subprocess tests with real payloads; one integration test: for each registered shell hook in the
three `hooks.json`, the matcher covers both tools and a PowerShell payload composes end to end.

## Alternative approach
Change only the matchers and add stderr (the audit's own diff). Rejected: the probe shows
backtick continuation and `{ }` pass the git guards, so PowerShell would look covered and not be.
Also rejected: parsing with PowerShell's own parser (a `pwsh` start per command, absent on many hosts).
