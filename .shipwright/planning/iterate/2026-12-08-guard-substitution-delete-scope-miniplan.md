# Mini-plan: iterate-2026-12-08-guard-substitution-delete-scope

## Files

- `plugins/shipwright-build/scripts/hooks/force_push_guard.py` (edit)
- `plugins/shipwright-build/scripts/hooks/validate_command.sh` (edit)
- `plugins/shipwright-build/scripts/hooks/powershell_guard.py` (edit: rewrite only)
- tests: `plugins/shipwright-build/tests/test_hooks.py`,
  `test_powershell_guard_hook.py`,
  `integration-tests/test_shell_hooks_cover_both_tools.py`
- `shared/config/conventions.json`, `shared/config/constitution_register.md`,
  `shared/constitution.md`, `docs/guide.md`, `docs/hooks-and-pipeline.md`,
  `README.md`, `.shipwright/planning/01-adopted/spec.md`

## Work breakdown

1. Failing tests for the substitution cases (AC-1, AC-2).
2. `force_push_guard.main`: after the existing reader finds nothing, also judge
   every command `shell_commands.split` returns (it descends into
   substitutions); keep the `-c`/`eval` recursion on those words. Union only:
   it can add a block, never remove one. A reader error returns "undecided",
   so the coarse check decides.
3. Remove the delete rule: the grep in the shell script, the delete branch of
   the PowerShell fallback, `protected()`/`_deletes_protected` and exit 3 in
   `powershell_guard.py`. Tests for it are removed; one test pins that a
   recursive delete now passes (AC-3).
4. The integration test proves the shared rewrite resolves by its output
   instead of by the removed exit code.
5. Register, constitution table, guide, hooks reference, README, spec.

## Test strategy

Real hook process for every behaviour; both tool names; fallback paths
(guard missing, no interpreter) stay covered.

## Alternative approach

One parsed delete rule for both shells, blocking root, drives, their direct
children and home. Rejected: it repeats the platform's own check with a
narrower list and keeps a parser to maintain.
