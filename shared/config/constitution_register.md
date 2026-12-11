# Constitution enforcement register

> GENERATED from `shared/config/conventions.json` (section `constitution`) by
> `shared/scripts/tools/constitution_register.py --write`. Edit the JSON, never this file.
> It says, per rule of `shared/constitution.md`, how the rule is enforced. A rule that needs judgement
> is recorded as such; this register never turns judgement into a gate and carries no coverage number.

## pre-phase (4)

| id | enforcement | mechanism | note |
|---|---|---|---|
| `think-before-coding` | prompt-only (judgement) | - | Drift test only. |
| `simplicity-first` | prompt-only (judgement) | - |  |
| `surgical-changes` | prompt-only (judgement) | - |  |
| `goal-driven-execution` | prompt-only (judgement) | - | Pre-build AC record (ac_decision.py) covers part of this in iterate; the rule itself needs judgement. |

## always (27)

| id | enforcement | mechanism | note |
|---|---|---|---|
| `tests-before-commit` | prompt-only (mechanisable) | - | Iterate F0 runs the suite; no commit-time gate. |
| `down-sql-rollback` | prompt-only (mechanisable) | - | Not enforced. The Shipwright repository's pre-commit carries a rollback-file check, but that repository has no migrations folder, so it guards no real file, and no such check ships to projects. |
| `apply-migrations-before-tests` | prompt-only (mechanisable) | - |  |
| `conventional-commits` | validator | `scripts/commit_checks.py`<br>`scripts/hooks/commit-msg` | monorepo-only: holds in the Shipwright repository itself, not in projects that use it. The commit-msg hook (git hooks installed) checks each commit's first line; the CI step 'Conventional commit line on main (gate)' in .github/workflows/ci.yml checks, on a pull request, only the line that lands on main. Exemptions are listed in scripts/commit_checks.py. A title edited after that run, a rewritten merge message and a direct push to main are not checked. |
| `parameterized-queries` | prompt-only (judgement) | - |  |
| `validate-at-boundaries` | prompt-only (judgement) | - |  |
| `new-commit-after-hook-fail` | prompt-only (mechanisable) | - |  |
| `self-review-before-commit` | validator | `shared/scripts/tools/verifiers/review_record_check.py` | Iterate only, trivial and small; checked at F11 after the commit, build and run are ungated. |
| `review-in-stages` | validator | `shared/scripts/tools/verifiers/review_record_check.py` | Iterate only; F11 checks the stage order and the code-review floor after the commit. |
| `browser-verify-frontend` | validator | `shared/scripts/tools/verifiers/visual_review_check.py` | Iterate delivery only: F11 checks current desktop/phone and console evidence when frontend files change. Build remains prompt-enforced. |
| `log-deviations` | prompt-only (judgement) | - |  |
| `compliance-after-phase` | prompt-only (mechanisable) | - | The Stop audit hook is diagnostic and never blocks; the per-phase update is the orchestrator calling update_compliance.py (run pipeline only). |
| `file-size-caps` | hook | `shared/scripts/hooks/check_file_size.py`<br>`shared/scripts/hooks/bloat_gate_on_stop.py`<br>`scripts/hooks/pre-commit`<br>`shared/scripts/lib/anti_ratchet.py`<br>`shared/scripts/lib/anti_ratchet_diff.py` | check_file_size.py is advisory; the hard block is the pre-commit anti-ratchet (growth of allowlisted entries, and files newly over the limit without one). monorepo-only part: that commit-time block in scripts/hooks/pre-commit holds in the Shipwright repository itself, not in projects that use it, where only bloat_gate_on_stop.py, a Claude Code Stop hook, blocks on the same two conditions for the files the session was marked for. That hook passes silently in a project without a bloat baseline, fails open on errors and sees only the main session's Write and Edit changes, not a subagent's. |
| `ac-at-falsifying-layer` | prompt-only (mechanisable) | - | Parts are mechanisable (a criterion with no test); which layer can falsify it needs judgement. The drift test test_constitution_ac_layer_rule_drift.py only pins the wording. |
| `fix-code-not-test` | prompt-only (judgement) | - |  |
| `defect-test-seen-failing` | prompt-only (judgement) | - | Whether a test fails for the defect it names needs the fix taken out by hand. |
| `never-weaken-rls` | prompt-only (judgement) | - |  |
| `service-role-setup-only` | prompt-only (mechanisable) | - |  |
| `integration-localhost-only` | prompt-only (mechanisable) | - |  |
| `diagnose-before-skipping` | prompt-only (judgement) | - |  |
| `generate-missing-prerequisites` | prompt-only (judgement) | - |  |
| `verify-after-edits` | prompt-only (mechanisable) | - |  |
| `reread-in-long-sessions` | prompt-only (judgement) | - |  |
| `state-truncation` | prompt-only (judgement) | - |  |
| `read-authoritative-state` | prompt-only (judgement) | - |  |
| `claim-checked-at-source` | prompt-only (judgement) | - |  |
| `filed-or-fixed-only-after-seeing` | prompt-only (judgement) | - |  |

## ask-first (10)

| id | enforcement | mechanism | note |
|---|---|---|---|
| `ask-destructive-db` | hook | `plugins/shipwright-build/scripts/hooks/check_destructive_migration.sh` | PostToolUse reminder on Write/Edit of migration-path .sql (DROP TABLE/COLUMN, ALTER TYPE, TRUNCATE, DELETE without WHERE): the file is already written; SQL run through Bash is not covered; fails open without Python. |
| `ask-mixed-migration` | prompt-only (mechanisable) | - |  |
| `ask-prod-deploy` | validator | `plugins/shipwright-deploy/scripts/lib/release.py` | release.py refuses target prod without confirm_prod; other deploy paths are not gated. |
| `ask-rollback` | prompt-only (judgement) | - |  |
| `ask-skip-test-layer` | validator | `plugins/shipwright-run/scripts/lib/phase_validators_late.py` | Run pipeline only; severity is ask, not a stop; a pgTAP skip is not checked for a reason. |
| `ask-migration-apply-failure` | prompt-only (judgement) | - |  |
| `ask-override-gates` | validator | `plugins/shipwright-run/scripts/lib/orchestrator_pkg/cli_update_step.py`<br>`plugins/shipwright-run/scripts/lib/orchestrator_pkg/phase_gate.py`<br>`plugins/shipwright-run/scripts/lib/orchestrator_pkg/validation_record.py` | Force needs a non-blank reason; only guided or autonomous runs may override. |
| `ask-profile-change` | prompt-only (judgement) | - |  |
| `ask-after-3-failed-fixes` | prompt-only (judgement) | - |  |
| `ask-plain-language` | prompt-only (judgement) | - |  |

## never (18)

| id | enforcement | mechanism | note |
|---|---|---|---|
| `never-recursive-delete-root` | unimplemented | - | No Shipwright mechanism. Claude Code checks removals itself (permission-modes page, Critical paths, read 2026-12-08): Bash rm and rmdir on root, drives, their direct children, home and the working folder and its parents ask for approval or are denied, can miss some commands, and the prompt can be switched off in bypass mode; PowerShell Remove-Item on system and home paths is denied in every mode. Folders below home are not covered, and other agents may have no such check. |
| `never-force-push-main` | hook | `plugins/shipwright-build/scripts/hooks/force_push_guard.py`<br>`plugins/shipwright-build/scripts/hooks/validate_command.sh` |  |
| `never-reset-hard` | hook | `plugins/shipwright-build/scripts/hooks/git_bypass_guard.py`<br>`plugins/shipwright-build/scripts/hooks/powershell_guard.py`<br>`plugins/shipwright-build/scripts/hooks/validate_command.sh` | Holds only where the shipwright-build plugin is enabled in Claude Code (its PreToolUse hook on the Bash and PowerShell tools, on by default there); do not rely on it for other agents or tools. A project switches it off with command_guard.enabled false in its iterate settings file, which an agent can write. A deny list over shell text: git aliases, variable indirection, calls inside scripts, a command piped into a shell or into iex, and one handed to cmd /c, pwsh -Command or Start-Process are not seen; other ways to lose work (git checkout, restore, clean) are not covered. |
| `never-no-verify` | hook | `plugins/shipwright-build/scripts/hooks/git_bypass_guard.py`<br>`plugins/shipwright-build/scripts/hooks/powershell_guard.py`<br>`plugins/shipwright-build/scripts/hooks/validate_command.sh` | Holds only where the shipwright-build plugin is enabled in Claude Code (its PreToolUse hook on the Bash and PowerShell tools, on by default there); do not rely on it for other agents or tools. A project switches it off with command_guard.enabled false in its iterate settings file, which an agent can write. A deny list over shell text: git aliases, variable indirection, calls inside scripts, a command piped into a shell or into iex, and one handed to cmd /c, pwsh -Command or Start-Process are not seen; neither are core.hooksPath or environment variables that disable hooks. |
| `never-drop-database` | hook | `plugins/shipwright-build/scripts/hooks/validate_command.sh` | Reads Bash and PowerShell commands only; the statement inside a .sql file run by a tool is not seen. |
| `never-skip-or-weaken-tests` | prompt-only (judgement) | - |  |
| `never-paper-over-flaky-tests` | prompt-only (judgement) | - | Whether a retry or sleep hides a root cause needs judgement; a mechanical check would flag legitimate waits. |
| `never-yagni` | prompt-only (judgement) | - |  |
| `never-hardcode-secrets` | hook | `shared/scripts/hooks/check_secrets.sh` | PostToolUse on Write/Edit (file already written); skips fixtures; pattern-based; fails open without Python. |
| `never-commit-env` | validator | `scripts/commit_checks.py`<br>`scripts/hooks/pre-commit` | monorepo-only: holds in the Shipwright repository itself, not in projects that use it. Refused at commit time when the git hooks are installed; example, sample, template and dist files pass. No CI counterpart. |
| `never-sensitive-detail` | prompt-only (judgement) | - |  |
| `never-triage-own-work` | prompt-only (judgement) | - |  |
| `never-bare-python-stdin` | hook | `plugins/shipwright-iterate/scripts/hooks/bare_python_stdin_guard.py` | Bash tool only; the PowerShell tool is not guarded. |
| `never-blind-retry` | prompt-only (judgement) | - |  |
| `never-amend-blocked-commit` | prompt-only (mechanisable) | - |  |
| `never-loop-over-3` | prompt-only (judgement) | - |  |
| `never-claim-all-pass` | prompt-only (judgement) | - |  |
| `never-intent-self-confirm` | hook | `plugins/shipwright-iterate/scripts/hooks/intent_confirmation_hook.py`<br>`shared/scripts/lib/intent_confirmation_rule.py`<br>`shared/scripts/tools/verifiers/intent_confirmation_check.py` | ENFORCED (campaign intent-pyramid U2a1). A PostToolUse hook on AskUserQuestion (shipwright-iterate only, deduped by tool_use_id; dwell_s from the transcript's tool_use timestamp, null on failure) re-parses intent.md and writes a chained record to .shipwright/intent-confirmations.d/<session_id>.<worktree>.jsonl (one file per session and worktree); a PreToolUse guard denies Write/Edit and shell redirects on that directory; F11 (check_intent_confirmation) reds a confirmed element whose latest record is missing, unverified, not an accept, hash-mismatched or in a broken chain, and an unparseable intent.md as cannot verify. Limits: tamper-evident, not tamper-proof (a naive hand-written line is visible; a scripted forgery via the library is not detectable by F11; deleting the last line of a file is not detectable; the guard is a best-effort pattern match). The record rule covers `confirmed` elements only: an `assumption` element needs no record and may be added or reworded freely (operator-approved ASK FIRST relaxation, intent-pyramid U2b). What a dialog SHOWS is bound through the text every UI renders (U2b): the question text and its Stand line count as shown, previews are an extra; the record goes to the tree the run pointer names. Weaker fallback: digest-only record (answer plus file digest, no proof of what was shown), dormant while the payload is known to carry previews (a question that shows no text, neither question text nor preview, confirms nothing). The payload finding comes from recorded transcripts (the toolUseResult object), NOT from a live hook run: a subagent cannot fire a hook. The live check is still open (the first real dialog, U2b Stop 2). A wrong assumption fails closed and visibly: no answers dict means no record, no shown text means verified false, and F11 reds a confirmed element either way. Under Codex there is no AskUserQuestion hook, so confirmation is unavailable there, elements stay assumption and F11 reds a confirmed one. Open until the U2a2 question builder: the meaning of a question (a multi-select asking what to REMOVE records its ticks as accepts; a single-select accept covers every element its question text shows; only a cheap shape check runs: registry labels plus a reject option) and who answered (an SDK harness can supply answers; permission_mode is recorded for information only) are not bound; the hook records into the tree the run pointer names (U2b); a record can be lost by git history rewrites that never name the folder (F11 does compare the working tree and the merge-base). |

## escalation (6)

| id | enforcement | mechanism | note |
|---|---|---|---|
| `esc-two-same-root` | prompt-only (judgement) | - |  |
| `esc-three-failed` | prompt-only (judgement) | - |  |
| `esc-e2e-groups` | prompt-only (judgement) | - |  |
| `esc-missing-dependency` | prompt-only (judgement) | - |  |
| `esc-prod-deploy` | validator | `plugins/shipwright-deploy/scripts/lib/release.py` | Same gate as ask-prod-deploy. |
| `esc-destructive-sql` | hook | `plugins/shipwright-build/scripts/hooks/check_destructive_migration.sh` | PostToolUse reminder on Write/Edit of migration-path .sql (DROP TABLE/COLUMN, ALTER TYPE, TRUNCATE, DELETE without WHERE): the file is already written; SQL run through Bash is not covered; fails open without Python. |

## test-layer (5)

| id | enforcement | mechanism | note |
|---|---|---|---|
| `layer-unit` | validator | `plugins/shipwright-run/scripts/lib/phase_validators_late.py` | Run pipeline only; severity is ask. |
| `layer-integration` | validator | `plugins/shipwright-run/scripts/lib/phase_validators_late.py` | Checks the final outcome only; the autofix retries are prose; run pipeline only. |
| `layer-pgtap` | validator | `plugins/shipwright-run/scripts/lib/phase_validators_late.py` | Checks the final outcome only; the autofix retries and a pgTAP skip reason are not checked; run pipeline only. |
| `layer-smoke` | validator | `plugins/shipwright-run/scripts/lib/phase_validators_late.py` | Run pipeline only; severity is ask. |
| `layer-e2e` | validator | `plugins/shipwright-run/scripts/lib/phase_validators_late.py` | Run pipeline only; severity is ask. |

## question-discipline (2)

| id | enforcement | mechanism | note |
|---|---|---|---|
| `question-stop-after-ask` | prompt-only (mechanisable) | - |  |
| `question-use-askuserquestion` | prompt-only (mechanisable) | - |  |

