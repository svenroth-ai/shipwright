# Iterate: command guard reads substitutions; own recursive-delete rule retired

- **Run ID:** iterate-2026-12-08-guard-substitution-delete-scope
- **Intent:** bug
- **Complexity:** medium (cross_component: a hook script changes)
- **Status:** complete

## Problem

1. The forced-push check has its own line-based reader. It treats a command
   substitution inside double quotes as quoted text, so a forced push to the
   main branch written that way is not stopped, in Bash and in PowerShell. The
   other git checks already use `shell_commands.py`, which reads substitutions.
2. The plugin's own recursive-delete rule is a text match in Bash: it stops
   harmless deletes below the home folder and of absolute temp paths, stops
   text that only mentions the command, and misses other flag spellings. A
   second, parsed rule covers PowerShell.

## Decision (operator, 2026-12-08)

Fix 1. Remove the plugin's own recursive-delete rule in both shells. Claude
Code checks removals of critical paths itself (documented under
"Critical paths" in its permission-modes page: filesystem root, drive roots,
their direct children, home, working directory and parents).

## Acceptance Criteria

- AC-1: a forced push to the main branch inside a command substitution that is
  itself inside double quotes or an unquoted heredoc exits 2 with a reason on
  stderr, for Bash and PowerShell payloads. (restores FR-01.05/AC09)
- AC-2: the same text inside single quotes or a quoted heredoc exits 0.
- AC-3: the guard exits 0 for any recursive delete, in both shells, and no
  message, comment or document claims that the plugin stops one.
  (removes FR-01.05/AC15)
- AC-4: the other checks (forced push, hard reset, skipped git checks, DROP
  DATABASE) and their fallbacks behave as before.
- AC-5: the constitution register states what covers the "never delete root or
  home" rule now and where nothing does.

## Spec Impact

- **Classification:** modify
- **MODIFY:** FR-01.05 (AC15 removed; AC09 restored)

## Known cost of the removal

- A recursive delete of a folder below home (for example the SSH key folder)
  was stopped in Bash as a side effect of the text match. Nothing in the plugin
  stops it now; the session's permission mode decides.
- The platform check can be switched off in bypass mode, and does not exist for
  other agent harnesses. The plugin's rule was not registered for Codex either.

## Out of Scope

- Any new delete rule.
- Replacing the forced-push reader altogether.

## Affected Boundaries

| Producer | Consumer | Format |
|---|---|---|
| `powershell_guard.py` stdout (rewritten command) | `validate_command.sh` | UTF-8 text, exit 0 or 4 |
| `shell_commands.split` | `force_push_guard.py` | list of word lists |

## Verification (medium+)

- **Surface:** cli
- **Runner:** pytest over the real hook script (`plugins/shipwright-build/tests`)
- **Evidence:** F0 report

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** removal plan missed the pending release note and left the register value open; nested shell strings and shell-stdin heredocs stayed unread.
- **Findings:** security/medium nested and stdin scripts: fixed, tested. completeness/medium register value: fixed (`unimplemented`). completeness/medium release note: fixed. completeness/low test bound to the wrong criterion: fixed (requirement-level tag). architecture/low unused imports: fixed. architecture/low new over-block on unreadable text: disclosed in the guard docstring, tested.
- **Known limitations:** the criterion number AC15 of FR-01.05 is free again; the repository has no convention for retiring one.
- **Status:** 5 fixed, 1 disclosed

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** removing is the smallest sound option; confirm the host covers PowerShell and say where the rule is no longer enforced.
- **Findings:** completeness/medium PowerShell coverage: confirmed on the permission-modes page, recorded in the register. security/medium rule has no plugin enforcement: register and guide say so. completeness/low more substitution forms and parse failure: tested. smallest-option/low: agreed.
- **Known limitations:** none beyond "Known cost of the removal".
- **Status:** 3 fixed

## External Plan Review
- glm=revise, openai=revise. Accepted: native PowerShell quoting tests, per-shell coverage wording in the register. Not taken: keeping the old verdict when the new reading fails; the coarse check decides instead, which can only add a block and only for text naming a forced push to main.

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-12-08-guard-substitution-delete-scope/architecture_brief.md`
- **Verdicts:** glm=approve · openai=approve
- **Smallest thing that would do (per reviewers):** as proposed
- **Findings:** the dependency on the host's check is stated in the register entry (accepted).
- **Reconciliation:** the plan had rejected one parsed rule for both shells; both reviewers agree.

## Confidence Calibration
- **Boundaries touched:** hook stdin and exit code; PowerShell rewrite to shell hook; shell reader to forced-push check.
- **Empirical probes run:** real hook process before the change (quoted substitution passed, harmless deletes blocked) and after (substitution blocked, deletes pass).
- **Test Completeness Ledger:** quoted, nested, `-c`, `eval` and stdin forced pushes blocked (tested); literal forms allowed (tested, both shells); unreadable text falls back (tested); no delete rule (tested, both shells); other checks unchanged (existing tests, 592 passed in the build root); shared rewrite resolves in repo and cache layout (integration test).
- **Confidence-pattern check:** depth: every changed branch has a real-process test. Breadth: both tool names and both fallback modes.

## Local PR-review preflight (resolved)
Decision `block`, five points, none a code defect:
- Removing the delete rule, setting the register row to `unimplemented`, and the tests that now assert
  a recursive delete passes (three points): the intended change. The reviewer asks for a maintainer's
  explicit approval; the operator gave it in the run's chat on 2026-12-08, to a question naming the
  removal in both shells and the merge.
- The integration test's marker moved from AC15 to AC14: AC15 is removed and recorded in `affected_acs`.
- The new second reading "is not yet reviewed": it passed the spec, code, doubt and external code
  reviews, which found three defects, all fixed.
