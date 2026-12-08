# Iterate Spec: shell-guards-both-shells

- **Run ID:** iterate-2026-12-08-shell-guards-both-shells
- **Type:** change
- **Complexity:** medium (floor: `cross_component`, hooks.json and hook scripts)
- **Status:** implemented

## Goal
Shell commands arrive through two tools, `Bash` and `PowerShell`. The command guard and the
compliance commit/deploy gates are registered for `Bash` only, and three of the guard's blocks
send no reason. Close both, and settle the unregistered second guard script. (Triage trg-610f5a87.)

Verified on `origin/main` 0d07ae56d: both findings still open. Probes: a matcher change alone
lets a backtick-continued force push or hard reset, and `{git reset --hard}`, pass.

## Acceptance Criteria
- [x] `shipwright-build` and `shipwright-compliance` register their shell PreToolUse hooks for `Bash|PowerShell`.
- [x] A PowerShell payload with a force push to main, `git reset --hard` or `--no-verify` exits 2, also when
      continued with a backtick, inside `{ }`, or called through `&` with a quoted Windows path.
- [x] A PowerShell recursive delete (`Remove-Item` and its aliases with `-Recurse`) of a drive root, the
      filesystem root or the home folder exits 2; a recursive delete of a project folder exits 0.
- [x] Every block of `validate_command.sh` writes its reason to stderr.
- [x] The commit coverage gate reads `git -C <windows path>` from a PowerShell command as that repo.
- [x] The iterate span marker also fires for PowerShell calls.
- [x] The unregistered `shared/scripts/hooks/validate_command.sh` is removed.

## Spec Impact
- **Classification:** modify
- **ADD:** none
- **MODIFY:** FR-01.05 (command guard), FR-01.10 (commit and deploy gates)
- **REMOVE:** none

## Out of Scope
- Audit points F3 to F10, M1 to M3, L1 (other triage items).
- `bare_python_stdin_guard` (stays Bash only: it guards a heredoc/stdin hang; the PowerShell tool
  runs with stdin on the null device).
- Widening or narrowing what the existing Bash rules block.
- Register entries for `never-reset-hard` / `never-no-verify`.
- A sandbox: variables, `Start-Process`, `cmd /c`, `pwsh -Command`, .NET delete calls and
  pipelines into `Remove-Item` stay documented limits.

## Design Notes
No UI.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| Claude Code PreToolUse/PostToolUse payload (`tool_name`, `tool_input.command`) | `validate_command.sh`, `check_rtm_coverage.py`, `check_security_scan.py`, `mark_implementation_span.py` | JSON on stdin |

## Verification (medium+)
- **Surface:** cli
- **Runner command:** pytest over the build hook tests that pipe real PreToolUse payloads into the hook
- **Evidence path:** `.shipwright/runs/iterate-2026-12-08-shell-guards-both-shells/`

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Translate into the existing readers rather than only widening matchers; two translator holes and three open decisions to settle before build.
- **Findings:**
  - security/medium, fixed: expandable here-strings keep `$( )` visible; only literal ones become data.
  - security/medium, fixed: typographic quotes and dashes are normalised.
  - architecture/medium, fixed in part: rewrite only for `tool_name == PowerShell`, absent means Bash. Declined: judging raw AND rewritten text, because the POSIX reading of PowerShell text is wrong by construction and would block ordinary commit messages.
  - architecture/medium, fixed: new modules the shell hook runs stay Python 3.6 syntax, pinned by a test.
  - completeness/medium, fixed: FR spec, guide, guard docstrings in the diff; delete-rule forms listed as tests.
  - low, fixed: brace depth, `iex -Command`, one rewrite at the top of the commit gate, span marker, named Bash-only exception list in the integration test, guarded exit-code capture.
  - performance/low, disclosed: one more interpreter start per PowerShell call.
- **Known limitations:** pipeline into `iex`/`Remove-Item`, paths in other variables, `cmd /c`, `Start-Process`, `pwsh -Command`, .NET delete calls.
- **Status:** 11 fixed, 1 disclosed, 1 declined (part of a medium finding)

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Build it; option B is the smallest that closes the probed gaps.
- **Findings:**
  - security/medium, fixed in part: Bash input unchanged (tested). Declined: block every PowerShell call when the rewrite fails, because a broken install would then disable the shell; a coarse over-blocking check applies instead and says so.
  - completeness/medium, fixed: delete spellings enumerated in tests; bare `C:` counts as a drive.
  - completeness/low, fixed: all `hooks.json` searched; the one Bash-only hook is named with its reason.
- **Known limitations:** as above.
- **Status:** 3 fixed (one in part)

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-12-08-shell-guards-both-shells/architecture_brief.md`
- **Verdicts:** glm=approve · openai=approve
- **Smallest thing that would do (per reviewers):** as proposed
- **Findings:** keep the translator free of policy (done); keep the bypass probes as standing tests (done).
- **Reconciliation:** matcher-only was rejected on the probe results; reviewers agree.

## External Plan Review
glm=revise, openai=revise. Fixed: substitutions inside strings, aliases/abbreviations/case, call-operator paths (tested), path forms and multiple targets, stderr notice on compliance fallback, git name case-folded in the PowerShell rewrite only. Declined: "backtick-newline without a space" (PowerShell's own tokenizer reads it as whitespace between tokens, and keeps a newline inside a token); block on translator failure (see above).

## Code Review Triage
- Internal code review: 7 findings. Fixed: quote-escape bypass (high, repro now a test), relative `..` over-block, fallback message, docs note, awk fallback, registration assertion, deploy-gate import fallback. Declined: the same import fallback in the coverage gate (a missing sibling lib is a broken install the fail-open log already records, and the file is at its size baseline).
- External code review (glm=revise, openai=revise). Fixed: relative delete targets are read from the working folder; `iex`/`git` rewriting only touches command names; filter patterns are not targets; every check reads the rewritten command; deploy-gate import fallback. Declined: `_on_path` is defined in the file; the escaped `tool_name` inside a Bash command cannot match the payload grep; the shared tree is a sibling in the installed cache as in the repo. Disclosed: a quoted comma in a folder name is read as a list.
- Pre-existing and left alone (both shells): the force-push guard does not see a push inside a double-quoted `$( )`.
- Doubt review: 2 medium, 3 low, all fixed with tests (payload `cwd` for relative targets; unknown variable followed by `..`; escaped quotes in the deploy gate; `*>` redirection; comment-only command).

## Confidence Calibration
- Boundaries touched: PreToolUse/PostToolUse hook payload (`tool_name`, `tool_input.command`, `cwd`); `hooks.json` matchers of build, compliance and iterate; the cross-plugin file load of `shared/scripts/lib/powershell_command.py`.
- Empirical probes run: real hook processes fed JSON payloads (block and allow cases); PowerShell tokenizer probe for backtick continuation; matcher-only probe showing backtick and script-block bypasses.
- Test Completeness Ledger: every behaviour below is tested; no testable behaviour is left untested.
  | Behaviour | Evidence |
  |---|---|
  | Git guards judge PowerShell commands | `plugins/shipwright-build/tests/test_powershell_guard_hook.py` |
  | Recursive delete of root or home is blocked, project folders are not | same file |
  | Every block states its reason on stderr | same file |
  | Commit and deploy gates judge PowerShell commands | `plugins/shipwright-compliance/tests/test_powershell_gates.py` |
  | Implementation span is marked for PowerShell commits | `shared/tests/test_mark_implementation_span_powershell.py` |
  | Rewrite rules | `shared/tests/test_powershell_command.py` |
  | Registrations and the installed layout compose (integration) | `integration-tests/test_shell_hooks_cover_both_tools.py` |
- Confidence-pattern check: the reviews found four defects in the rewrite and guard that the first tests did not reach (quote escape, working folder, variable `..`, redirection). Each is now a test. Remaining limits are named in the guard docstring; this is a denylist, not a sandbox.
