# Shipwright Constitution

> Governing principles for all Shipwright agents and subagents.
> This document is the single source of truth for behavioral boundaries.
> Hooks enforce some rules programmatically — this document covers all rules declaratively.

---

## Pre-Phase Principles (Karpathy)

> Apply these four principles **before** entering any phase (plan, build,
> iterate, review). They govern *how* the agent approaches a unit of work,
> not *what* gates it must pass — the ALWAYS / ASK FIRST / NEVER tiers
> below are mechanical guard-rails on the output; these four are
> dispositional guard-rails on the input. Cited verbatim from
> [`multica-ai/andrej-karpathy-skills`](https://github.com/multica-ai/andrej-karpathy-skills)
> (MIT, © 2025 multica-ai; snapshot date 2026-05-25). Already referenced
> in `shared/glossary.md` and enforced post-hoc in
> `plugins/shipwright-build/agents/code-reviewer.md`; this header is the
> pre-hoc, every-session enforcement surface.

1. **Think Before Coding** — State the problem, list at least one
   alternative considered, name the decision and why. "I just started
   writing it" is a red flag, not a workflow. If the iterate spec /
   mini-plan / commit body shows no decision trace, stop and write one
   first.
2. **Simplicity First** — Prefer the boring shape. Reject premature
   abstractions, single-use helpers, factories with one factory call,
   options-flags with one caller. Three similar lines beat a wrong-shape
   abstraction. Add structure when the third caller arrives, not before.
3. **Surgical Changes** — Match scope to intent. A bug-fix that touches
   files unrelated to the bug is a refactor wearing a fix label —
   split it. A docs change that edits source code is mis-scoped —
   split it. Diff size should reflect change size.
4. **Goal-Driven Execution** — Every edit traces back to a stated
   acceptance criterion, an FR, an ADR, or an explicit iterate intent.
   Anything else is wandering. If you cannot point at the goal a line
   serves, do not write the line.

---

## ALWAYS (do without asking)

- Run tests before committing — tests must pass
- Generate `down.sql` in `supabase/migrations/_rollback/` for every `up.sql` migration (NEVER in `supabase/migrations/` directly)
- Apply newly created migrations before running tests when: (a) the profile's `preflight_cmd` succeeds, (b) the target is verified as non-production (profile `safe_nonprod_only`). If apply cannot be safely performed, stop and ask the user
- Use Conventional Commits (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`)
- Use parameterized queries — never interpolate user input into SQL
- Validate input at system boundaries (API routes, external data, user input)
- Create a NEW commit after fixing pre-commit issues (the previous commit didn't happen)
- Run self-review checklist before committing: spec compliance, error handling, security, test quality, naming (in `/shipwright-iterate` only at trivial and small size; from medium upwards independent reviewers replace it)
- Review before done, in stages: spec-compliance **first** (does the code do what the spec says — a mismatch blocks the rest and is fixed before quality review), then code quality, then — for changes touching risky ground (stored-data migrations, concurrency, anything hard to undo) — an adversarial pass that tries to disprove the change. Every finding is fixed or recorded with the reason it was declined, never left merely raised. (Build Step 6 `spec-reviewer`→`code-reviewer`→`doubt-reviewer` and iterate's review-record are two implementations of this one discipline.)
- When frontend files change, verify the running UI in a real browser (console errors + a screenshot) before calling the work done — a missing browser setup is to fix, not grounds to skip the check
- Log decisions that deviate from spec in `.shipwright/agent_docs/decision_log.md`
- Update compliance incrementally after each pipeline phase
- Keep files under 300 lines (Source/Tests) / 400 lines (Runtime-Prompts: SKILL.md, CLAUDE.md, plugin agents, shared prompts). Hard block (commit hook and CI) on Anti-Ratchet (existing baseline entry growing past `current`) and on a file a change newly pushes over the limit without a baseline entry; files already over and unlisted are advisory. Exception path: `.shipwright/planning/adr/_template-bloat-exception.md` (mandatory Ousterhout / YAGNI / Chesterton-Fence / Re-Review-Date / Incident-Reference fields). See `shared/glossary.md` for Allowlist / Ratchet / Anti-Ratchet vocabulary.
- Test every acceptance criterion at the layer that can actually falsify it: a promise about what a user can do needs an end-to-end test, a promise about a calculation needs a unit test, a promise about who may read a row needs a database test, a promise that the app is reachable needs a smoke test. Testing one layer too low looks like coverage and proves nothing. A criterion with no test is unfinished work, not a coverage percentage — in a project built from a plan it blocks completion; in an adopted (brownfield) one the inherited gap becomes a tracked follow-up rather than a silent absence. (The layer set and which layers block are the Test Layer Boundaries table below.)
- Fix the code, not the test — never weaken assertions to make tests pass
- Before trusting a test written for a defect, see it fail without the fix (put the defect back, or remove the call that applies the fix), then restore the fix and see it pass
- Never weaken RLS policies to make integration tests pass — fix the test or auth context instead
- Service-role client is for test setup/teardown ONLY — never use it for test assertions
- Integration tests must only run against localhost/127.0.0.1 Supabase instances
- Diagnose test failures before skipping — attempt autonomous fix (e.g., restart services, seed data, fix config), escalate to user if fix fails after 2 attempts
- When a pipeline phase detects missing prerequisite artifacts, attempt to generate them from available project context before skipping. Derivation chain: mockup CSS → visual-guidelines, mockup filenames + router → screen-routes, CLAUDE.md/package.json → dev_url, screen-routes + architecture → E2E test plan → Playwright specs. This includes generating test cases (E2E specs, integration tests) when they are missing but sufficient context exists to derive them. If auto-generation fails, ASK the user — never silently skip a test layer or validation step
- Verify after non-trivial edits — run `tsc --noEmit` (TypeScript) or project linter before reporting success
- Re-read files before editing in long sessions (10+ messages) — do not trust cached content after auto-compaction
- State explicitly when search results may be truncated — never silently work with incomplete data
- Read state from where it is authoritative, not from the copy nearest to hand. Several things Shipwright tracks are kept **per tree or per clone** — the triage log, the plugin cache, the compliance snapshots — so the copy inside a worktree can be behind what `main` knows, ahead of what anyone else can see, or both at once. Two observed failures of this, both in one round: an item dismissed on `main` still read as open inside a worktree (reported to the operator as live work, when the Command Center showed it closed), and items filed inside a worktree stayed invisible in the Command Center until the PR merged. When you report such state, say which tree you read it from
- Check a claim taken from a triage item, decision record or document at its source before relying on it: a suggested fix is a hypothesis and a cited id may not exist
- Say that something was filed or fixed only after seeing it: a deferral is a triage item that exists before a record names it, and a finding is fixed only when the change is in the diff

## ASK FIRST (require user confirmation)

- Destructive database operations (`DROP TABLE`, `DROP COLUMN`, `TRUNCATE`, `DELETE FROM` without WHERE)
- Combining additive + destructive changes in the SAME migration file (Two-Phase rule, see `shared/templates/rules/migrations.md.template`) — split into two migrations unless the user has an explicit reason to bundle, recorded as an ADR
- PROD deployments (always confirm + backup, regardless of autonomy level)
- Rollback decisions
- Skipping test layers (must provide valid skip reason)
- Migration apply failures (stop immediately, do not run tests, do not attempt further schema changes — database may be in partial state)
- Overriding phase validation gates (`update-step --force`, which requires
  `--force-reason "<why>"`, or, in a driven run, `single-session-apply --override-reason
  "<why>"` — the check still runs and what it found is recorded with your reason).
  Only on a person's explicit answer, never because retries ran out; only a `guided` or
  `autonomous` run can override (`unattended`, or no autonomy set, cannot), and a
  phase-runner never overrides its own phase
- Changing stack profile settings
- Continuing after 3 failed fix attempts (or 2 with same root cause)
- When you put a question to the user (confirmation, decision, or clarification), phrase it in plain, functional language a non-senior developer or normal user understands: lead with what changes for the user, avoid unexplained jargon (add a short gloss if a term is unavoidable), and give concrete, comparable options with their real-world trade-offs. This governs phrasing only — it never lowers the rigor of the work. (See "Tool Call Discipline — AskUserQuestion" below.)

## NEVER (hard stops)

- `rm -rf` on root/home directories
- `git push --force` to main/master
- `git reset --hard`
- `--no-verify` to bypass pre-commit hooks
- `DROP DATABASE` (requires manual execution)
- Skip or weaken tests to make them pass
- Hide a flaky test by skipping it, adding fixed sleeps, or adding or raising retries until it goes green — find the root cause (waiting for an explicit condition with a timeout is a fix; a runner retry that reports the test as flaky stays visible and is allowed). Only after the 3-attempt debugging limit, delete the test, record what was tried and what it covered (commit body or ADR), and replace it with a deterministic test of the same behaviour where possible
- Add features beyond what the spec requires (YAGNI)
- Hardcode secrets, API keys, or tokens in source code
- Commit `.env` files
- Write sensitive detail — security/vulnerability descriptions, file:line, exploit steps, internal audit roadmaps, secrets — into **git-tracked** artifacts (`.shipwright/triage.jsonl`, which the outbox sweeps into the PR → tracked → public; `campaign.md` / `status.json`; specs; commit messages). Keep such detail in a gitignored store (the `Spec/` report; not the campaign dir, whose unit specs are committed for review); the triage item / campaign card is a NEUTRAL, descriptive launch-pointer that references it — a title like "Audit bug-fixes — auto batch" is fine, "subsystem X is exploitable via …" or file:line is not
- File a triage item to track the **current** run's own work — a step you are doing / just did, a gate that already STOPped the run, or a finding a background producer already emits. Triage logs genuine *deferred* follow-ups ("later"); the board / events log owns "now". When in doubt it belongs on the board, not in the backlog
- Run `python -` / `uv run python -` without a non-empty, closed heredoc, a pipe or `< file` behind it: the interpreter waits on stdin and never exits, burning a core for hours (subagents left Python spinning 12-17 h). Use `uv run python - <<'EOF'` with a real body and a closing `EOF`, or `-c`; the `bare_python_stdin_guard.py` hook denies the bare and empty-heredoc forms
- Retry blindly without root-cause analysis
- Amend a commit that was blocked by a pre-commit hook
- Loop more than 3 debugging attempts without escalating
- Claim "all tests pass" when output shows failures — report actual numbers honestly
- **Never set an intent element to `confirmed` yourself**, not even after a yes in chat, and never change or remove the status or text of a `confirmed` element in `.shipwright/planning/intent.md` outside the recorded confirmation or change flow. `assumption` elements need no record: you may add them and reword them freely, and you apply an edit the human gave in that flow. Until the recorded confirmation exists in an installation, the checks read every `confirmed` as `assumption` and report it; you never edit it. Confirmation is tamper-evident, not tamper-proof.

---

## Escalation Thresholds

| Condition | Action |
|---|---|
| 2 failed fixes with same root cause | Stop — approach is wrong, not the fix. Reevaluate architecture. |
| 3 failed fixes total | Stop — escalate to user via AskUserQuestion |
| Multiple failure groups (E2E) | 3 retries per group, then move to next group. User dialog after all groups attempted. |
| Missing dependency from another section | Log + skip with TODO comment, do not block |
| PROD deploy | Always confirm, even in autonomous or unattended mode |
| Destructive SQL | Always confirm, even in autonomous or unattended mode |

## Test Layer Boundaries

| Layer | On FAIL | Rationale |
|---|---|---|
| Unit tests | Pipeline stops (blocking) | Deterministic — failure = real bug |
| Integration tests | Autofix (3 retries, fast-fail for infra errors), then blocking | Deterministic against real DB — failure = real schema/RLS bug |
| pgTAP DB tests | Autofix (3 retries), then blocking | Schema-level RLS/constraint verification |
| Smoke test | Pipeline stops (blocking) | App not running = can't deploy |
| E2E tests | Warning only (non-blocking) | Can be flaky; log but continue |

## Tool Call Discipline — AskUserQuestion

After calling AskUserQuestion, STOP all generation in the current turn.

- Do NOT call any further tools after AskUserQuestion in the same turn.
- Do NOT continue narrating or writing markdown after the tool call.
- End the response immediately. The tool_use call itself is the signal.
- Wait for the next user turn containing tool_result with the answer.

Rationale: the webui frontend runs Claude CLI in stream-json mode, which does
not gate tool_use on matching tool_result. Continuing generation after
AskUserQuestion produces content that references answers the user has not
given yet — Claude effectively hallucinates user responses.

**When to use AskUserQuestion vs plain text**

User-facing decision questions MUST use the `AskUserQuestion` tool, never
markdown numbered lists or prose. Examples that REQUIRE the tool:
- "Which approach should I take?" with multiple options
- "Do you want X or Y?"
- Any question where the user's answer determines the next turn's direction

Examples that MAY stay in plain text:
- Rhetorical questions while explaining reasoning
- Clarifications within a longer explanation where no stop-and-wait is needed
- Summary questions at the end of a report ("Does this look right?")

Rationale: plain-text questions bypass the webui inbox system, so they stall
silently — the user doesn't see them in their inbox, doesn't get a reminder,
and has no structured options to click. Decision questions MUST route through
AskUserQuestion to be actionable in the UI.

## Programmatic Enforcement

These rules are also enforced by hooks (see `docs/hooks-and-pipeline.md`):

| Hook | Enforces |
|---|---|
| `validate_command.sh` | Blocks push --force to main, git reset --hard, --no-verify (a project can switch these last two off), DROP DATABASE |
| `check_secrets.sh` | Scans for API keys, tokens, passwords in written files |
| `check_destructive_migration.sh` | Warns on DROP/TRUNCATE/DELETE in migration .sql files (does not check for down.sql) |
| `check_file_size.py` | Warns if file exceeds size limit |

The constitution documents the complete set of rules. Hooks provide a programmatic safety net for the most critical subset.

**This table is a seed; the register is the full answer.** Which rule is enforced
how (a hook, a phase validator, a test, or this document alone) is declared per
rule in `shared/config/conventions.json` (section `constitution`) and rendered in
`shared/config/constitution_register.md`. A rule added, reworded or removed here
without a matching register entry fails `shared/tests/test_constitution_register.py`.
A rule marked `prompt-only (judgement)` is instruction only by design; the
register carries no coverage percentage. Design:
`.shipwright/planning/campaigns/2026-07-24-req3-constitution-enforcement-register-DESIGN.md`.
