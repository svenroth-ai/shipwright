# Shipwright -- The AI-Powered SDLC for Claude Code

> **Ship right, not just fast.** An AI software factory that you control, turning vibe coding into agentic engineering you can trust.

## 1. What is Shipwright?

**You can only keep changing software safely if whatever builds it knows what is already true.** That means what the product is meant to do, how it is built, and why the calls were made. Giving an AI that written record is now common, and the good tools do it well; the model no longer starts from zero each session. But a written record only helps while it stays true. On their own, these tools hold a baseline, and whether a new change quietly contradicts it is left to you to notice. That is where trust actually slips: not when something is first built, but later, when a decision you had already settled gets undone and no one sees it.

That is the part Shipwright looks after. On every change it checks the work back against the baseline (the requirements, the architecture, the decisions) and it won't wave through a change that silently drops a requirement or reverses a past call. The baseline isn't a document kept on the side; it is the agent's source of truth the next time it runs. Traceability and change history just fall out of working this way.

### The Problem

AI-assisted coding promises speed, but speed without structure produces fragile, untested, undocumented software. "Vibe coding" -- asking an AI to write code from a loose description -- skips requirements analysis, testing, security review, and deployment planning. The result works on the happy path and breaks everywhere else.

### The Solution

Shipwright is a structured Software Delivery Lifecycle (SDLC) pipeline built on Claude Code. Instead of generating code from a prompt and hoping for the best, Shipwright runs your project through a cleanly orchestrated pipeline of standalone skills -- from requirements decomposition to deployment -- in a single command, or one skill at a time when that's all you need:

```
/shipwright-run "A SaaS time tracking app with Supabase and Next.js"
```

Shipwright infers your stack, interviews you about requirements, designs the UI, plans the implementation, builds with TDD, runs tests, scans for vulnerabilities, deploys, and generates a changelog. You stay in control; the pipeline does the heavy lifting.

After the initial build, daily work happens through `/shipwright-iterate` -- complexity-adaptive, keeps every artifact in sync. Every skill also works standalone, so you can reach for `/shipwright-plan`, `/shipwright-test`, or `/shipwright-security` on its own, any time.

For example, `/shipwright-iterate "Add a dark mode toggle"` lands as a failing test written first, the change, your specs and traceability updated to match, and a clean Conventional-Commit PR that is security-scanned and gated on green checks, with nothing you had already settled quietly undone.

Every phase emits events into an append-only log. That log is the single source of truth, and the raw material for audit-ready compliance documentation (traceability matrix, test evidence, SBOM, change history), regenerated automatically as a side effect of every phase completion. Drift that accumulates between sessions (manual edits, force-pushes, content rot that passes mtime checks) is caught on demand via `/shipwright-compliance`: a cross-artifact detective audit across 10 check groups (A–I and P). You get the compliance paperwork that usually costs weeks of manual work as a byproduct of just building the software.

You can drive all of this from the Claude Code VSCode Extension or CLI terminal, or through the **Shipwright Command Center**: a local web UI with a kanban board across every Shipwright task, live transcripts per task, and a global inbox for agent questions. Instead of hunting through terminal windows or VS Code sessions, one place shows where everything stands. When you launch a new pipeline or iterate from the Command Center, the `claude` command runs in an embedded terminal right on the task page. The Command Center never spawns Claude itself; it follows the session transcript live.

### Three ways to use it

- **Full pipeline** -- `/shipwright-run "..."` drives the complete initial build, from requirements through deployment.
- **Daily iteration** -- `/shipwright-iterate "..."` for every change after the first deploy. Classifies intent, assesses complexity, runs the right amount of process.
- **Single skill** -- `/shipwright-plan`, `/shipwright-test`, `/shipwright-security`, or any other skill on its own -- even on projects that never used Shipwright before.
- **Grading any repo** -- `/shipwright-grade <path|url>` is read-only and needs no Shipwright adoption at all: point it at any git repository (yours or someone else's) for a Control Grade (A–F) assessment.

All three work from the Claude Code VSCode Extension or CLI terminal directly. The Command Center WebUI layers a multi-project kanban on top. Claude runs in an embedded terminal on the task page, you just stop juggling windows and VS Code sessions to see what's where.

### Who is Shipwright for?

Shipwright is for engineers, BAs, architects, and tech leads who work with Claude Code, and have noticed that AI velocity alone does not get you to a shippable product. What they build (or oversee) gets seen by others: customers, colleagues, markets. They are not necessarily engineers in the classical sense, but they have enough technical judgment to know that more prompting does not produce more quality. They are looking for the guardrails that turn AI from "fast" into "fast *and* good." Shipwright is the discipline layer (Specs, Tests, traceable decisions, living traceability), and the Masterclass guides the path from "AI as a tool" to "AI as a professional discipline."

**Tool users, actively run Shipwright in their own projects:**

- **Developers** that want more than just vibe coding. A structured pipeline from day one, with a visual dashboard to stay on top.
- **IT Allrounders** who can't or won't use Replit-style tools: for compliance, customer reputation, or because they want to understand what is running in production.
- **Consultants and smaller boutiques** that deliver to clients and refuse to ship vibe-coded output with their name on it.
- **Serious founders** with enough technical background to know that more prompting won't give better quality, looking for the discipline that turns AI velocity into shippable products.

**Curriculum audience, typically in larger organizations, learning the discipline rather than running the tool day-to-day:**

- **Business Analysts and Requirements Engineers** looking to bring requirements discipline back into AI-coded projects: what to demand of specs, what to verify, what to reject.
- **Solution Architects** learning to recognize when AI-coded systems honor the architecture, and when they quietly drift away from it.
- **Tech Leaders** who want to understand how the current SDLC needs to evolve into a model that is AI-native.
- **Practitioners** who have already invested heavily in Claude Code and are looking for the next step: moving from "I can prompt it" to "I understand what else is possible and needed with it."

### Not for

- Hobbyists building toys without external accountability.
- Vibe-coding workflows where discipline feels like overhead.
- No-code founders without engineering judgment.
- Classical SAFe / Waterfall veterans looking for tooling around *their* existing process.

### An AI Software Factory That You Control

Shipwright positions itself as an **AI software factory that you control**, not a stack framework. You do two things: you set the **intent**, and you **control the output**. Everything in between (plan, build, test, security, review) runs in the factory without a person standing in it. A full *dark factory* (Dan Shapiro's level 5) would also hand the output check to machines; that still needs scenarios with realistic data kept away from the builder, machine review against them, and stand-ins for third-party services. Shipwright is built for the step from level 3 to level 4 and covers part of what level 5 depends on.

What holds the factory to what you decided is its discipline layer, the harness. The six stack profiles (`supabase-nextjs`, `vite-hono`, `python-plugin-monorepo`, `claude-plugin`, `chat-first-json`, `skill-companion-app`) and the Jelastic deploy target are reference implementations, not the product. The product is the discipline: IREB-aligned specs, ADRs, RTM, phase-gates, living traceability, compliance artifacts.

> **Sidenote.** What Shipwright builds, the wider AI engineering field is starting to call *harness engineering* (Martin Fowler, 2026). The harness is the surrounding system of guides (Specs, Conventions, Architecture docs) and sensors (Linters, Tests, Reviews, Scanners) that steers and corrects AI output before and after generation.

**Honest limit.** Shipwright takes the supervision overhead off Maintainability and Architecture-Fitness. **Behavior correctness (does this actually do what users need) remains your call.** We make that judgment cheaper, not unnecessary. The "behavior harness" is unsolved across the industry; do not expect Shipwright (or any tool) to remove the human from that loop.

> **First time seeing IREB, RTM, ADR, SBOM, or Harness?** Jump to the [Plain-Language Index in Appendix A](#plain-language-index): every industry term in this guide has a one-sentence plain-language equivalent.

### What You Get

- **IREB-aligned specs** from a structured requirements interview - testable acceptance criteria from day one
- **HTML design mockups** with visual guidelines, design tokens, and a browser-based review viewer
- **Test-Driven Development** with automated unit, integration (real DB), pgTAP (RLS), smoke, E2E, and design fidelity testing
- **Design fidelity verification** - code-level comparison of implementation vs mockup HTML catches UI drift automatically
- **Compliance documentation** generated automatically: traceability matrix, test evidence, change history, SBOM
- **Architecture docs** (`architecture.md`, `conventions.md`, `decision_log.md`) kept in sync by every phase
- **A constitution** with mechanical enforcement - hooks block dangerous actions, not advisory prose
- **Full artifact traceability** - every requirement traces to build events, test results, and commits
- **Daily iteration** with `/shipwright-iterate` - complexity-adaptive changes that keep all artifacts in sync

### How It Works

```
User Description
      |
      v
  SHIPWRIGHT-RUN ........... Infer scope, profile, autonomy --> dispatch
      |
      v
  SHIPWRIGHT-PROJECT ....... Interview --> Split --> IREB Specs --> CLAUDE.md
      |
      v
  SHIPWRIGHT-DESIGN ........ Specs --> HTML Mockups --> Review Viewer --> Feedback Loop
      |
      v  (per split)
  SHIPWRIGHT-PLAN .......... Research --> Plan --> External LLM Review --> Sections
      |
      v  (per section)
  SHIPWRIGHT-BUILD ......... TDD --> Code Review --> Conventional Commit
      |                        ↑
      |              /shipwright-preview (local browser preview, available after first split)
      v
  SHIPWRIGHT-TEST .......... Unit --> Integration (real DB) --> pgTAP --> Smoke --> E2E --> Visual
      |
      v
  SHIPWRIGHT-CHANGELOG ..... Parse Commits --> Changelog --> Version Tag --> PR
      |
      v
  SHIPWRIGHT-DEPLOY ........ Profile-driven deploy (Jelastic ref.) --> Smoke Test --> Rollback

  After initial build, ongoing changes use /shipwright-iterate:
  SHIPWRIGHT-ITERATE ....... Classify Intent --> Assess Complexity --> Adaptive Pipeline

  Out-of-band (not part of the orchestrator pipeline):
  /shipwright-security ..... OSS (Semgrep/Trivy/Gitleaks) | Aikido | CI workflow — run manually after test
  /shipwright-compliance ... Auto-background doc update after every phase + on-demand detective audit
  /shipwright-grade ........ Read-only Control Grade (A–F) for any repo — no adoption required
```

The orchestrator runs **7 phases** (project → design → plan → build → test → changelog → deploy). Security, compliance, and grading are **separate skills, not pipeline phases**: security is invoked manually after test (or scheduled via `.github/workflows/security.yml`), compliance fires as a non-blocking auto-background side-effect after every completed phase plus an on-demand `/shipwright-compliance` detective audit, and `/shipwright-grade` is a standalone, read-only assessment you can run against any repository at any time (see Appendix B).

Each phase is a standalone Claude Code plugin. `/shipwright-run` orchestrates the full pipeline for the initial build, `/shipwright-iterate` drives daily changes afterwards, and every single skill can be invoked on its own. Pick the entry point that matches your moment: the terminal or VS Code Extension directly for single-project flow, or the Command Center WebUI when you're tracking multiple projects at once and want one board that says where everything stands.

### Design Principles

Shipwright follows nine design principles that shape every decision in the pipeline:

1. **Describe, don't configure.** You describe what you want to build in plain language. Shipwright infers the stack profile, scope, and settings automatically.
2. **DEV auto, PROD manual.** Development deploys happen automatically for fast feedback. Production deploys always require explicit confirmation.
3. **Every skill works standalone.** The orchestrator coordinates the pipeline, but each skill (project, plan, build, test, etc.) can be invoked independently.
4. **Test-first.** Shipwright follows TDD with IREB acceptance criteria, producing testable specifications from day one.
5. **Initial build is the exception, iteration is the rule.** Build sections and iterate changes are events in the same append-only log (`shipwright_events.jsonl`). The initial build is just the first batch of events. `/shipwright-iterate` is designed for daily workflow after the initial build -- quick changes with minimal overhead.
6. **Resume anywhere.** All pipeline state is file-based. The event log is the single source of truth for what happened, when, and with what test results. You can interrupt a run, close your session, and resume exactly where you left off.
7. **Migration safety.** Destructive database changes (DROP TABLE, DROP COLUMN) always require explicit confirmation before execution.
8. **Linters over instructions.** Mechanical enforcement through hooks beats advisory prose. Hooks block dangerous actions deterministically rather than relying on the agent to follow written rules.
9. **Progressive disclosure.** CLAUDE.md stays lean (around 200 lines). Detailed architecture docs, conventions, and decision logs live in `.shipwright/agent_docs/`.

### Integrated Learnings

Shipwright's architecture and quality practices were shaped by three external sources.

#### Claude Code Source Code Leak

When Claude Code's source code was exposed, it revealed the internal rules Anthropic uses to govern their own AI coding agent. Shipwright adopted the most impactful ones into its constitution.

**Rules added from the leak:**

- **Never claim "all tests pass" when output shows failures.** Report actual numbers honestly. This was learned the hard way during real Shipwright builds.
- **Re-read files before editing in long sessions.** After 10+ messages or context compaction, cached file content may be stale. Always re-read before modifying.
- **State explicitly when search results may be truncated.** Tool results can be silently cut off. Never work with incomplete data without flagging it.
- **Verification after edits should include linting and type-checking**, not just tests. Run `tsc --noEmit`, `npm run lint`, or equivalent project tools before reporting success.
- **Quality calibration.** When the user asks for production-grade work, ask: "What would a senior, perfectionist developer reject in code review?" -- and fix all of it.

**Rules Shipwright already enforced before the leak:**

- "Run tests before committing" -- Shipwright's constitution required this from day one.
- "Keep files under 300 lines" -- covers Claude Code's file read strategy (2,000-line cap) indirectly.
- "Fix the code, not the test" -- aligns with Claude Code's quality calibration philosophy.

#### Addy Osmani's Agent Skills

Shipwright integrated patterns from Osmani's [agent-skills](https://github.com/addyosmani/agent-skills) repository into its review and build infrastructure:

- **5-axis code review framework** -- correctness, readability, architecture, security, performance. Adopted into the code-reviewer subagent and the self-review checklist that runs on every section.
- **Anti-rationalization tables** -- structured prompts that prevent agents from explaining away test failures or rationalizing skipped checks. Applied to code review, self-review, and test result interpretation.
- **Performance and simplification patterns** -- reference docs for the build phase covering Core Web Vitals, bundle optimization, and code simplification heuristics.

#### Anthropic Claude Architect Certification

Aligned with the five domains of Anthropic's [Claude Certified Architect](https://www.anthropic.com/certification) exam guide:

- **Constitution-driven boundaries** -- the ALWAYS / ASK FIRST / NEVER tiers that govern agent behavior (see Chapter 7.5).
- **Structured error propagation** -- errors classified into 4 error categories (transient, validation, business, permission) with specific recovery strategies.
- **Compliance enforcement hooks** -- `PreToolUse` hooks that soft-block (exit code 2) when RTM coverage drops or security scans are stale. Overrides are logged to `compliance_overrides.log`.
- **Path-specific rules** -- `.claude/rules/` templates for tests, API routes, migrations, components, and config files, so the agent gets context-appropriate guidance per file type.
- **Few-shot examples in subagent definitions** -- code-reviewer, section-writer, opus-plan-reviewer, and architecture-internal-reviewer include worked examples so agents produce consistent output.
- **Progressive disclosure** -- CLAUDE.md stays lean (~200 lines), detailed docs live in `.shipwright/agent_docs/`.

#### Superpowers — Anti-Slop Framing

Patterns from [`obra/superpowers`](https://github.com/obra/superpowers) (MIT, © Jesse Vincent) drive the parts of Shipwright that say "no" to drive-by AI output:

- **Iron-Law verification language:** the "NO X WITHOUT Y FIRST" framing in the bloat Stop-gate (`shared/scripts/hooks/bloat_gate_on_stop.py`) and in the PR template's Human Authorization / Duplicate Search / Verification sections (`.github/PULL_REQUEST_TEMPLATE.md`).
- **Two-stage review pattern:** a `spec-reviewer` spec-compliance HARD-GATE runs first, then the `code-reviewer` quality stage (`plugins/shipwright-build/agents/spec-reviewer.md`; build Step 6 / `references/code-review.md`). An optional third `doubt-reviewer` (fresh-context, disprove-biased, addyosmani/agent-skills OS3) runs after for non-trivial diffs. When Codex CLI itself is driving (no Claude Agent tool), the cascade runs through `review_via_codex.py` instead; a Claude Code session, including one redirected through Codextender, spawns the Agent-tool subagents as normal — see `shared/prompts/codex_review_dispatch.md`.
- **Anti-slop PR-template framing:** the "most AI-generated PRs are rejected because process is skipped" banner, the explicit "If you are an AI agent" rules, and the empirical-verification-before-checkbox stance, all citing Superpowers attribution in the template footer.

#### Karpathy — Four Pre-Phase Principles

Patterns from [`multica-ai/andrej-karpathy-skills`](https://github.com/multica-ai/andrej-karpathy-skills) (MIT, © 2025 multica-ai) live at two surfaces:

- **`shared/constitution.md`:** the Pre-Phase Principles header cites *Think Before Coding · Simplicity First · Surgical Changes · Goal-Driven Execution* verbatim. Constitution is always loaded into Claude's context, so this is enforcement, not reference.
- **`shared/glossary.md`:** same four principles listed as reference vocabulary, on-demand loaded.
- **`plugins/shipwright-build/agents/code-reviewer.md`:** applied post-hoc as review-rejection criteria.

#### Multica — Architectural Patterns (no code or text copied)

[`multica-ai/multica`](https://github.com/multica-ai/multica) is Apache-2.0 *modified* with a hosting restriction (Clause 1a), incompatible with our public-launch strategy. We deliberately copy **no code and no text** from it, and instead borrow the following architectural patterns:

- WebSocket transcript streaming (replaces 1 s JSONL polling) for the Shipwright Command Center.
- Multi-workspace isolation for multi-tenant Command Center installs.
- Runtime registry abstraction (Claude Code, Codex CLI, Copilot CLI, Gemini CLI as pluggable adapters).
- "Parse, don't cast": Pydantic schemas for cross-plugin `shipwright_*_config.json` reads.

The shipwright-webui repo carries its own Acknowledgments block referencing the same Multica patterns; the shipwright monorepo carries the constitution and code-reviewer adoptions. Both repos stay MIT.

#### SkillSpector — Skill-Surface Check Categories

[`NVIDIA/SkillSpector`](https://github.com/NVIDIA/SkillSpector) (Apache-2.0, © 2026 NVIDIA CORPORATION & AFFILIATES) is a scanner for third-party agent skills. We ran its static mode over Shipwright's own skills (118 findings, none real) and kept only the *categories* of check that Semgrep, Trivy and Gitleaks do not cover. They are re-implemented from scratch in `plugins/shipwright-security/scripts/tools/skill_surface_*.py`, with **no code or text copied** (the module header carries the attribution):

- Package-source redirection (`.npmrc`, `pip.conf`, `uv.toml`, `.yarnrc`, uv index tables in `pyproject.toml`).
- Hook and settings analysis (hooks that post to a remote host; `apiKeyHelper`, `statusLine`, `fileSuggestion` shell-command keys).
- Whitespace padding in any Markdown file; anti-refusal and safety-nullifying instructions only in agent configuration (`SKILL.md`, `CLAUDE.md`, `AGENTS.md`, files under `agents/`, `commands/`, `skills/`, `.claude/`, `.cursor/`), because ordinary product prose is full of look-alikes.
- Tool-grant wildcards (`allowed-tools` / `tools`) in those same agent configuration files.
- Executables disguised under a documentation extension.

Deliberately **not** adopted: Python AST/taint/deserialization/SSRF rules (Semgrep), dependency CVEs (Trivy), container/Kubernetes rules (Semgrep), secrets (Gitleaks), YARA signatures, and the prose-heuristic rules, which measured as false-positive-heavy on our own docs. The new findings are **advisory**: clamped to `medium` (below the `high` level that remediation and CONTRIBUTING treat as must-fix), so the critical gate in `security.yml` never blocks on them. The in-file `shipwright-prompt-scan: allow` marker silences them in documentation only; it is deliberately ignored for `SKILL.md`, files under `agents/`, `skills/`, `commands/` and `.claude/`, and for JSON, registry and binary files, because those are the files under suspicion and must not clear themselves. Expect a few false positives in other projects (an internal package mirror in `.npmrc`, a hook that posts to the team's own server): fix the file or record an accepted risk; the rules were tuned on this repository only, so treat the first runs elsewhere as calibration.

---

## 2. Prerequisites and Installation

### 2.1 Fresh-machine baseline

Pick the block matching your OS, paste it into a terminal, then continue with §2.3 (installing Shipwright). Each block installs the runtimes Shipwright needs and points you at Anthropic's installer for Claude Code itself.

**Windows 11 (PowerShell, no admin needed):**

```powershell
winget install OpenJS.NodeJS.LTS
winget install Python.Python.3.13
winget install astral-sh.uv
winget install GitHub.cli            # optional, for /shipwright-changelog
# Install Claude Code from https://docs.anthropic.com/en/docs/claude-code
# (Anthropic's installer drops claude.exe in ~/.local/bin/ — not on PATH yet.)

# Add ~/.local/bin (claude) and ~/AppData/Roaming/npm (npm-global) to User PATH:
[Environment]::SetEnvironmentVariable(
  'Path',
  ([Environment]::GetEnvironmentVariable('Path','User').TrimEnd(';') +
   ";$env:USERPROFILE\.local\bin;$env:APPDATA\npm"),
  'User'
)
# Restart your terminal so PATH takes effect, then verify:
node --version; python --version; uv --version; claude --version
```

Claude Code itself runs natively under PowerShell; Git Bash is no longer required. If you prefer a Linux-style shell on Windows, WSL2 also works (use the Linux block below from inside the WSL distro).

**Heavy local F0 runs on Windows:** use WSL2 with a Linux-native checkout when possible. The per-block pool requires cgroup v2 and a running systemd user manager. Native Windows remains useful for Windows-specific checks; it cannot share slots with WSL. Let older F0 runs finish before switching runner versions or moving heavy runs between Windows and WSL. See [F0 host resources](hooks-and-pipeline.md#host-resources-and-heavy-runs).

**Maintainer tooling (this repository and its sibling repos only — not shipped, not a product feature):** `scripts/f0.py` is the one entry point for a local F0 run: `uv run <shipwright checkout>/scripts/f0.py --repo <worktree> --run-id <id> [--full] [--collect <report>]... [-- <test command>]`. It tries WSL2 first (`scripts/f0_wsl.py`, same arguments) and, when WSL is not usable (exit `75`, nothing written), runs F0 natively on Windows, so callers never branch on the exit code. In WSL it hands the exact commit to a Linux mirror (`~/.shipwright-f0/<repo>/`) by git, installs dependencies there, runs the repository's own test command (this repository: `run_test_suite.py`, so it gets the fair pool; Node repos such as shipwright-webui and leadwright: `npm test` per package or the `-- <cmd>` you give, inside one slot of the same per-user pool via `scripts/f0_wsl_slot.py`) and copies the artefacts back to the same relative paths. A Windows-flavoured `-- <cmd>` is translated (`npm.cmd` becomes `npm`, backslashes become slashes, the Windows worktree path becomes the Linux one). `--collect <path-or-glob>` (repeatable, repo-relative) brings report files back even when git ignores them (vitest or playwright JSON, lcov, cobertura) and rewrites the Linux worktree prefix inside them, which F11's cross-layer and diff-coverage readers need; a pattern that matches no fresh file is an error. Every run holds a per-run lock and its own scratch directory, so a WSL restart or a killed window leaves nothing that blocks later runs: the next start removes the leftovers of every run whose lock is free (`--keep` opts one run out). Exit codes: `0` green, `1` tests red, `75` run natively, `76` refused (uncommitted tracked changes), `77` setup error or WSL ended mid-run. The result file `.shipwright/runs/f0-wsl/<run-id>.json` records `executor`, `status` (`green`, `red`, `setup-error`, `wsl-ended`, `copy-error`), `certified` and the certified commit; compare `certified_commit` with `HEAD`, and use `--full` for a certification. WSL needs `uv` (plus Node 22 for Node repos), cgroup v2, a systemd user manager and a disk-backed scratch directory (WSL `/tmp` is a RAM disk and overflows); machine-specific paths are one block in `scripts/f0_wsl_io.py`, overridable with `F0_WSL_DIR`, `F0_WSL_NODE_BIN` and `F0_WSL_USER_BIN`. Without a `.wslconfig` in your Windows user folder WSL keeps cached memory and its disk never shrinks; the tool prints a hint (suggested: `[wsl2] memory=24GB`, `[experimental] autoMemoryReclaim=gradual` and `sparseVhd=true`, effective after `wsl --shutdown`). Only the F0 test step moves; the leak guard, `verify_local.py` and every later phase still run natively.

**F0 in an iterate worktree:** after the Build tests pass, stage the intended files individually and pass `--iterate-checkpoint` to `scripts/f0.py`. On exit `76` it commits only the staged files locally and retries once; unstaged tracked changes or non-ignored untracked files still stop the run rather than being silently dropped. The finalization commit follows the full test run, and delivery squash-merges the branch into one commit. Without this option `f0.py` never commits.

**Running the Linux-only tests from Windows (WSL2).** Some test roots (for example the changelog golden traces) run in CI on Linux only, so run them once locally the same way before pushing: install Ubuntu with `wsl --install -d Ubuntu`, then inside it install `uv` (`curl -LsSf https://astral.sh/uv/install.sh | sh`), clone the repository **into the Linux file system** (`~/shipwright`, not `/mnt/c/...`, which is many times slower) and run one test root per command from the repository root,: `uv run --with pytest --with pytest-mock pytest plugins/shipwright-changelog/tests/golden -q`. The first run builds the compliance plugin's virtual environment; if that first run shows red `evidence` or `producer_failed` steps, run `uv sync --project plugins/shipwright-compliance` once and re-run (it only builds the environment and writes nothing into any repository). Git Bash and WSL have separate `/tmp` folders; use `/mnt/c/...` paths to hand files across.

**macOS:**

```bash
brew install git gh node python uv
# Install Claude Code from https://docs.anthropic.com/en/docs/claude-code
```

Xcode Command Line Tools are needed for git on a fresh macOS install: `xcode-select --install`.

**Linux:**

```bash
sudo apt install nodejs npm python3 git           # adapt to your distro
curl -LsSf https://astral.sh/uv/install.sh | sh
# Install Claude Code from https://docs.anthropic.com/en/docs/claude-code
```

Some distros ship Python older than 3.11; check `python3 --version` and use your distro's deadsnakes/`pyenv`/`uv python install 3.13` path if needed. uv manages per-project venvs, but it does not install system Python on Linux.

### 2.2 Required tools reference

The baseline above already installed everything in this table. It stays here as a "what and why" reference if you are auditing an existing machine.

| Tool | Version | Purpose |
|------|---------|---------|
| Claude Code | 2.1.132+ | AI agent runtime (CLI or VSCode Extension) |
| Python | 3.11+ | Plugin scripts (run via uv) |
| uv | Latest | Python package manager + venv |
| Node.js | 20+ | Command Center WebUI; required for `npm install -g <claude>` if you went the npm route |
| Git | 2.x+ | Version control |

| Optional | Needed for |
|----------|------------|
| GitHub CLI (`gh`) | PR creation, changelog |
| Supabase CLI | Supabase migrations |
| Mermaid Preview (VSCode) | Rendering compliance Mermaid diagrams |

### 2.3 Installing Shipwright: npx (recommended) or Marketplace (plugins only)

**Want the plugins *and* the [Command Center WebUI](#13-command-center-webui)?** Run one command — it verifies prerequisites, installs/updates every plugin from the marketplace manifest (and syncs the plugin cache so hooks resolve), then boots the Command Center and opens it, first run and every run after:

```bash
npx @svenroth-ai/shipwright@latest
```

Always include `@latest` — a bare `npx` can silently reuse a stale cached copy. Flags: `--plugins-only` (skip the Command Center), `--webui-only` (skip the plugin phase), `--no-open`, `--port <n>`. If this is your path, skip ahead to [§2.9](#29-connect-github) — the rest of this chapter (Options B-D, verification) covers the plugins-only Marketplace/manual routes below.

**Plugins only, no Command Center — Marketplace via `claude plugin` CLI:** works identically on Windows PowerShell, macOS, Linux, and inside the VSCode Extension's terminal.

```bash
# End-users: install from GitHub
claude plugin marketplace add svenroth-ai/shipwright

# OR — developers / offline / pinned-version: install from a local clone
git clone https://github.com/svenroth-ai/shipwright.git ~/shipwright
claude plugin marketplace add ~/shipwright
```

Install all 14 plugins. Use the snippet for your shell:

**bash / zsh / Git Bash:**

```bash
for p in shipwright-run shipwright-project shipwright-design shipwright-plan \
         shipwright-build shipwright-test shipwright-deploy shipwright-changelog \
         shipwright-compliance shipwright-security shipwright-iterate \
         shipwright-preview shipwright-adopt shipwright-grade; do
  claude plugin install "${p}@shipwright"
done
```

**PowerShell:**

```powershell
foreach ($p in @('shipwright-run','shipwright-project','shipwright-design',
                 'shipwright-plan','shipwright-build','shipwright-test',
                 'shipwright-deploy','shipwright-changelog','shipwright-compliance',
                 'shipwright-security','shipwright-iterate','shipwright-preview',
                 'shipwright-adopt','shipwright-grade')) {
  claude plugin install "$($p)@shipwright"
}
```

Verify:

```bash
claude plugin list
```

All entries should show `✔ enabled`. If any show `✘ failed to load` with `expected record, received undefined at path ["hooks"]`, you have an outdated `hooks.json` schema. File an issue at [github.com/svenroth-ai/shipwright](https://github.com/svenroth-ai/shipwright).

> **Important, restart Claude Code.** Freshly installed plugins only activate in a NEW Claude Code session. Close and reopen the VSCode Extension or restart the CLI before invoking `/shipwright-*` commands.

### 2.4 Plugin install — Option B: `scripts/install.sh` (macOS, Linux, Git Bash on Windows)

> **PowerShell users on Windows:** this script is bash-only and modifies `~/.bashrc` / `~/.zshrc`. Use Option A (Marketplace via `claude plugin` CLI) instead; it works natively in PowerShell.

The all-in-one bash installer: one script installs Python deps, WebUI deps, a shell alias, and runs verification.

```bash
git clone https://github.com/svenroth-ai/shipwright.git ~/shipwright
cd ~/shipwright
./scripts/install.sh
```

`install.sh` handles:

- Prerequisite checks (Claude Code, Python 3.11+, uv, git, Node.js)
- `uv sync` for Python dependencies
- A `shipwright` shell alias that loads all plugins with a single command
- `scripts/verify-setup.sh` to confirm the install

Once done, type `shipwright` in any terminal and go.

### 2.5 Plugin install — Option C: Manual `--plugin-dir` shell alias (CLI-only)

If you prefer not to register a marketplace, define a shell alias that loads all plugins from a local clone.

**bash / zsh:** add to `~/.bashrc` or `~/.zshrc`:

```bash
shipwright() {
  claude \
    --plugin-dir ~/shipwright/plugins/shipwright-run \
    --plugin-dir ~/shipwright/plugins/shipwright-project \
    --plugin-dir ~/shipwright/plugins/shipwright-design \
    --plugin-dir ~/shipwright/plugins/shipwright-iterate \
    --plugin-dir ~/shipwright/plugins/shipwright-plan \
    --plugin-dir ~/shipwright/plugins/shipwright-build \
    --plugin-dir ~/shipwright/plugins/shipwright-test \
    --plugin-dir ~/shipwright/plugins/shipwright-security \
    --plugin-dir ~/shipwright/plugins/shipwright-deploy \
    --plugin-dir ~/shipwright/plugins/shipwright-changelog \
    --plugin-dir ~/shipwright/plugins/shipwright-compliance \
    --plugin-dir ~/shipwright/plugins/shipwright-preview \
    --plugin-dir ~/shipwright/plugins/shipwright-adopt \
    --plugin-dir ~/shipwright/plugins/shipwright-grade \
    "$@"
}
```

**PowerShell:** add to `$PROFILE`:

```powershell
function shipwright {
  claude `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-run `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-project `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-design `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-iterate `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-plan `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-build `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-test `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-security `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-deploy `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-changelog `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-compliance `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-preview `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-adopt `
    --plugin-dir $env:USERPROFILE\shipwright\plugins\shipwright-grade `
    @args
}
```

### 2.6 Plugin install — Option D: Manual `settings.json` edit (advanced)

> Most users should prefer Option A (CLI). This manual approach is useful if you cannot run the `claude` CLI for some reason (e.g. you only use the VSCode Extension and never open a terminal), or if you are scripting a `settings.json` deployment across many machines.

Add the following to `~/.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "shipwright": {
      "source": {
        "source": "github",
        "repo": "svenroth-ai/shipwright"
      }
    }
  },
  "enabledPlugins": {
    "shipwright-run@shipwright": true,
    "shipwright-project@shipwright": true,
    "shipwright-design@shipwright": true,
    "shipwright-plan@shipwright": true,
    "shipwright-build@shipwright": true,
    "shipwright-test@shipwright": true,
    "shipwright-security@shipwright": true,
    "shipwright-deploy@shipwright": true,
    "shipwright-changelog@shipwright": true,
    "shipwright-compliance@shipwright": true,
    "shipwright-iterate@shipwright": true,
    "shipwright-preview@shipwright": true,
    "shipwright-adopt@shipwright": true,
    "shipwright-grade@shipwright": true
  }
}
```

If you already have content in `settings.json`, merge these two keys into your existing file. Alternatively, in the VSCode Extension, type `/plugins`, open the Marketplaces tab, and add `svenroth-ai/shipwright`.

Then clone and install Python dependencies:

```bash
git clone https://github.com/svenroth-ai/shipwright.git ~/shipwright
cd ~/shipwright && uv sync
```

### 2.7 Verification

```bash
claude plugin list
```

All 14 shipwright plugins should show `✔ enabled`. Then in Claude Code (NEW session, restart if you just installed):

```
/shipwright-run
```

You should see the SHIPWRIGHT-RUN banner.

**Common failure modes:**

- **"Plugin not found" / `/shipwright-*` autocomplete missing** → you are still in the pre-install Claude Code session. Restart it.
- **`✘ failed to load: expected record, received undefined at path ["hooks"]`** → outdated `hooks.json` schema. Open an issue.
- **"command not found: claude" in PowerShell** → `~/.local/bin` is not on User-PATH. See the PATH-fix snippet in §2.1.

### 2.8 Command Center WebUI

The Command Center WebUI lives in its own repo: [shipwright-webui](https://github.com/svenroth-ai/shipwright-webui). If you didn't already install it via §2.3's `npx @svenroth-ai/shipwright@latest`, that same command installs and boots it (add `--webui-only` to skip re-checking the plugins).

Building from source instead (contributors, or an unpublished checkout)?

```bash
git clone https://github.com/svenroth-ai/shipwright-webui.git ~/shipwright-webui
cd ~/shipwright-webui && make install
make dev-server    # Terminal 1 — Hono :3847
make dev-client    # Terminal 2 — Vite :5173
```

Autostart on Windows, port overrides for parallel worktrees, and the `SHIPWRIGHT_PROFILES_DIR` / `SHIPWRIGHT_MONOREPO_PATH` profile cascade are documented in the new repo's README + CLAUDE.md.

### 2.9 Connect GitHub

Shipwright works fully offline on a local repo, but several features come alive only once your project is on GitHub:

- **`/shipwright-changelog`** opens a release PR (`gh pr create`).
- **`/shipwright-iterate`** finalization pushes its branch and opens a PR per change, and gets that PR merged -- by asking GitHub to when it can, or by merging it itself when GitHub cannot (see §2.10).
- **`/shipwright-security`** in CI mode (and the GitHub-findings → triage producer) reads results from GitHub Actions / code scanning.

You need the **GitHub CLI** (`gh`), authenticated once:

```bash
gh --version          # installed in the §2.1 baseline; if missing, see §2.2
gh auth login         # choose GitHub.com → HTTPS → log in via browser
gh auth status        # confirm you are authenticated
```

Then create the remote and push your project (run from the project root, not the Shipwright clone):

```bash
git init -b main                       # if the repo is not under git yet
git add -A && git commit -m "chore: initial commit"
gh repo create <name> --private --source=. --remote=origin --push
```

For an existing remote, a plain `git push -u origin main` is enough. Once the repo is on GitHub with at least one PR, you can turn on auto-merge.

### 2.10 Enable auto-merge (optional)

With branch protection in place, `/shipwright-iterate` PRs can merge themselves the moment every Required Check is green: no bot to run the merge, just GitHub-native auto-merge. (The run still watches the PR afterwards to confirm it *actually* merged -- see step 13 of [Chapter 8's Finalization](#8-ongoing-development-with-shipwright-iterate). Arming is not delivering.) `/shipwright-adopt` writes an **`AUTOMERGE_SETUP.md`** into your repo listing the exact Required-Check names *your* workflows produce; the steps below are the general flow.

> **You do not have to set this up to get your changes merged.** GitHub can only be *asked* to merge a PR automatically when the branch it merges into is protected -- and a private repo on the free plan cannot have branch protection at all. Where GitHub refuses, Shipwright waits until every check that exists has passed and then merges the PR itself, so a change still ends up in your main branch without you doing anything. It always tells you which of the two happened, and how many checks the code host actually ran -- if that number is zero, the tests that ran on your own machine are the only evidence, and the report says so rather than implying GitHub confirmed anything. Prefer nothing ever merged on your behalf? Set `SHIPWRIGHT_ITERATE_SELF_MERGE=0` and Shipwright will only ever ask GitHub; a change it cannot get merged is then reported as not delivered straight away, for you to merge by hand. Setting the protection up anyway is still worth it: it is what makes the checks *required* rather than merely present.

**1. Know your Required-Check names.** Branch protection matches on the **rendered GitHub check name** (the job name shown on a PR), **not** the workflow file name. Open a throwaway PR and copy the names from its checks list.

> **The dormant trap.** Shipwright scaffolds `ci.yml` / `security.yml` / `codeql.yml` *dormant* (only `workflow_dispatch:` active) so they don't fire before you've reviewed them. A dormant workflow's check **never reports**, so requiring it would block *every* PR forever. Uncomment each workflow's `pull_request:` trigger and confirm the check goes green on a test PR **before** you require it.

**2. Configure branch protection.** GitHub → **Settings → Branches → Add branch ruleset** for `main`:

- ☑ **Require a pull request before merging.** Required approvals: **0** (a solo maintainer has no second approver; Shipwright's local review + the checks are the gate).
- ☑ **Require status checks to pass before merging** → add each Required-Check name you activated in step 1 (type it exactly).
- ☑ **Require branches to be up to date before merging**.

> Do **not** enable *Require signed commits*: `/shipwright-iterate` commits headless without a signing key, so requiring signatures leaves every iterate PR permanently `BLOCKED` and silently kills auto-merge. (The squash commit GitHub writes to `main` is verified on its own.)

**3. Allow auto-merge.** GitHub → **Settings → General → Pull Requests → ☑ Allow auto-merge.**

**4. Arm it on a PR.**

```bash
gh pr merge --auto --squash --delete-branch <pr-number>
```

GitHub merges automatically once all Required Checks pass; if a check goes red, the PR waits until you push a fix. `/shipwright-iterate`'s finalization arms this for you on `iterate/*` branches, so day-to-day changes merge hands-free once green.

**5. Check the list again later.** The must-pass set lives in GitHub's settings, not in your repo, so nothing keeps the two in step. Add a workflow and its check runs on every PR while blocking nothing; rename a job and the old name stays required, so every PR waits forever on a result that can no longer arrive. Neither is visible from inside the repo. This reports both:

```bash
uv run shared/scripts/tools/check_required_checks.py --project-root .
```

It needs your own `gh` login (the Actions token cannot read a repo's protection settings), which is why it runs beside you rather than as a check in CI. It prints what it found and files a triage item on divergence; `--json` prints the raw comparison, and `--branch` checks a branch other than your default one.

**You do not have to remember it.** Since iterate-2026-08-05-wire-local-guard-scripts it also runs by itself, as a session is opening, whenever `/shipwright-iterate` is installed — at most once every 6 hours, because the answer only changes when you add or rename a workflow or edit the rules on GitHub. It files the same triage item, never blocks, and says nothing at all in the normal course, including when `gh` is missing or you are not logged in. The one thing that will speak up is the check itself misbehaving, which prints a single `[required-checks] …` line so a quietly broken check cannot masquerade as a healthy one. Set `SHIPWRIGHT_REQUIRED_CHECKS_THROTTLE_HOURS` to change the interval. Running it by hand is for when you want the answer right now.

A repo that requires **nothing** is a result, not an error: every check expected on every PR is listed as gating nothing, which is the most useful thing this can tell you. A job guarded by a condition is not misreported as a check that can never arrive: GitHub reports even a skipped job as a successful check. Only checks that provably run on every PR can be called "gating nothing"; conditions, branch globs and path filters it cannot prove stay possible-only, and a posted review status is not inspected for whether its script really posts. A matching list does not prove each requirement protects every PR — review those policies separately. Only a configuration it could not read at all makes it stop and say so — "I could not look" is never reported as "everything matches", and never as "nothing is required" either.

See the generated `AUTOMERGE_SETUP.md` for your repo's specific check names, and §4.7 / `docs/security-ci-setup.md` for activating the security workflow.

---

## 3. Your First Project

> **Already have a codebase?** Skip to [Chapter 3.5: Adopting an existing repo](#35-adopting-an-existing-repo) below. `/shipwright-project` and `/shipwright-run` are optimized for greenfield starts; brownfield repos use `/shipwright-adopt` instead.

### Step by Step

Create a new project directory, initialize Git, and launch Shipwright:

```bash
mkdir ~/my-first-app && cd ~/my-first-app
git init
```

If you installed via marketplace, open Claude Code in this directory and type:

```
/shipwright-run "A simple todo list app with Supabase and Next.js"
```

If you installed via shell alias, start with `shipwright` and then type the command above.

### What to Expect

Your first run kicks off with a short confirmation of stack, scope, and autonomy. Then Shipwright asks 5-10 requirements questions and generates interactive HTML mockups you review in the browser. After that, planning, build, test, changelog, and deploy run largely unattended -- guided mode pauses at each phase transition so you stay in control, autonomous mode runs straight through. Deployment to DEV is automatic if configured; production always needs explicit confirmation. Security scanning is **out-of-band**: invoke `/shipwright-security` manually after test (or activate the GitHub Actions workflow); it's not part of the orchestrator pipeline.

Estimated time for a small app: 15-30 minutes. See Chapter 4 for the full phase-by-phase breakdown.

### Guided vs Autonomous Mode

Shipwright defaults to **guided mode**. At each phase transition, you are asked whether to continue, review artifacts first, or stop. This gives you full control over the process.

In **autonomous mode**, the pipeline runs without pausing between phases. The interactive phases (requirements interview, design review) still require your input, but build, test, and changelog run unattended. Production deployment always requires confirmation regardless of mode.

You choose your mode during the settings confirmation step at the start of each run.

### Alternative Invocations

You are not limited to a single command. Shipwright supports several input methods:

```bash
# Start from a requirements file instead of a description
/shipwright-run @requirements.md

# Quick iteration on an existing project (minimal questions, fast pipeline)
/shipwright-iterate "Add dark mode toggle"

# Use individual skills directly
/shipwright-project "Build a dashboard"
/shipwright-plan @01-auth/spec.md
/shipwright-build @sections/01-models.md
/shipwright-test
/shipwright-changelog
```

Every skill works standalone. You can run `/shipwright-test` without having used the rest of the pipeline, or invoke `/shipwright-plan` on a spec you wrote manually. The full pipeline is convenient, not mandatory.

## 3.5 Adopting an existing repo

If your repo already has code (commits, dependencies, routes, conventions), use **`/shipwright-adopt`**. It onboards the codebase into Shipwright without asking you to re-describe what the code already tells us, and it leaves the repo in a state where `/shipwright-iterate`, `/shipwright-test`, and `/shipwright-compliance` work as if the project had been built with Shipwright from day one.

### When to use it

- The repo has `package.json`, `pyproject.toml`, `go.mod`, `Cargo.toml`, or similar, not empty.
- There's a git history with prior commits.
- No `shipwright_run_config.json` exists yet.

If those are true, `/shipwright-adopt` is the right entry point. `/shipwright-project` and `/shipwright-run` are greenfield-optimized and will waste effort asking you to describe code that's already there.

### What it does

1. **Layer 1, deterministic analysis.** Scans manifests, tsconfig/eslint/prettier, folder layout, test frameworks, CI, and git log. Produces `.shipwright/adopt/snapshot.json`.
2. **Layer 1.5, Playwright route crawl (if web app).** Starts the dev-server, crawls the running app BFS-style, captures route + h1 + CTAs + screenshots into `.shipwright/adopt/routes.json`. Falls back to AST-based route inference if no dev-server is available.
3. **Layer 2, Claude Code semantic enrichment.** Inline with the skill, Claude reads the snapshot + sample files + screenshots and writes `enrichment.json` with a product description, FR labels, architecture prose, conventions prose, and retroactive ADR drafts.
4. **Artifact generation.** Writes `CLAUDE.md`, `.shipwright/agent_docs/{architecture,conventions,decision_log,build_dashboard}.md`, `.shipwright/planning/01-adopted/spec.md`, the six `shipwright_*_config.json` files, `shipwright_events.jsonl`, and `e2e/flows/adopted-baseline.spec.ts` (regression guard from the crawl). It also merges a managed `.gitattributes` fragment: `merge=union` keeps concurrent append-log updates (`shipwright_events.jsonl`, `.shipwright/triage.jsonl`), while `merge=text` makes two edits of one sentence in `architecture.md` / `conventions.md` conflict, and `-text` preserves immutable per-run test-result bytes during staging (an existing `.gitattributes` is preserved; only missing rules are appended).
5. **Traceability baseline.** Scaffolds the `@FR` test-tag convention into `.claude/rules/`, runs the shared backfill engine to tag the repo's existing tests, and takes a repo-wide inventory of every pre-existing skipped/focused/quarantined test. Orphan candidates (a test tagged with a requirement that no longer exists), untagged/unmapped tests, and standing skips are filed as triage items so they land in the Inbox rather than being lost — an unmapped test is flagged as a review candidate, never accused of being stale. Requirements whose layer coverage the scan cannot infer are asked about interactively (or resolved from a predeclared answer set in an unattended run, which never stalls). A repo with no tests still onboards cleanly.
5b. **An honest baseline — what was derived, and what was inherited.** The requirements catalogue Adopt writes was read out of your code; **nobody has confirmed it**. So the generated `spec.md` opens its requirements section by saying exactly that, with the count, and the same facts land machine-readably in `.shipwright/adopt/derived-catalogue.json` — because traceability, coverage and drift all measure against that catalogue, and a catalogue nobody has confirmed must not look like one somebody did. The adoption commit and the handoff banner report the number too, and Adopt files a follow-up in your Inbox asking you to work through the requirements **with a person** (following the shared questioning method in `shared/requirement-elicitation.md`): reading the code is a start, and it is not enough on its own. Alongside it, `shipwright_known_failures.json` records what your codebase *arrived* with — tests that were already failing, requirements with no test, and tests that are switched off — as **inherited**, so they are never counted as your project's own failures. Those gaps become tracked follow-ups instead of blocking a run. A baseline test run that was never made is recorded as *not measured*, never as "zero failures". When the code supports an honest answer, Adopt also writes what the product seems to be for, what it is not, its capabilities and its key scenarios to `.shipwright/planning/intent.md` — every line marked as an **assumption** (what the code does, not what is wanted), each requirement naming its capability — and prepares one plain question per line, "is it meant to be like this?", which you answer later in the confirmation dialogs; an `intent.md` you already have is never rewritten.
6. **Compliance seeding.** Generates `.shipwright/compliance/{sbom,change-history,traceability-matrix,test-evidence,dashboard}.md` plus the requirement→test manifest (`test-traceability.json`, layer-aware, populated from the baseline tags) via the existing compliance infrastructure.
7. **Workflow scaffolding + automerge guide (CI + Security + CodeQL).** Lands dormant GitHub Actions workflows in `.github/workflows/`: profile-specific `ci.yml` (with the cross-platform OS matrix `ubuntu-latest` + `windows-latest` as the default), `security.yml` (Semgrep + Trivy + Gitleaks scanner chain), and `codeql.yml` (GitHub-native SAST; the `language:` matrix is rendered per detected stack profile, and `continue-on-error` on the analyze step keeps the `Analyze (<language>)` check green on a private repo without GitHub Advanced Security). All are byte-equal idempotent: pre-existing workflow files are preserved bit-for-bit. All three ship dormant (`workflow_dispatch:` only). Adopt scaffolds no PR-review workflow — the independent review runs inside each iterate. Adopt also writes a repo-root **`AUTOMERGE_SETUP.md`**, a profile-aware branch-protection / auto-merge guide whose Required-Check job names are *derived by parsing the actually-deployed workflows* (matrix-expanded; conditional `if:`-gated deploy jobs are flagged, not listed as requireable), so a brownfield repo can be wired for GitHub auto-merge without trial-and-error. (Anti-ratchet `bloat-check.yml` is a deferred follow-up.) See [docs/security-ci-setup.md](security-ci-setup.md) for the free Path-A scanner chain vs. CodeQL/GHAS Path-B trade-off.
8. **Layer 3, external LLM review.** Runs `llm_review.py` over the generated artifacts to flag hallucinations or contradictions (skipped gracefully if no API key is set). Under a Codex-driven session (`CODEXTENDER_ACTIVE`) the OpenAI-family reviewer is swapped for the cross-vendor Opus reviewer, so the review is never same-vendor (the review still needs an API key or gateway configured to run at all).
9. **Validation + commit.** Runs `validate_adoption.py`, then a single Conventional Commit `chore(shipwright): adopt repository into Shipwright SDLC`.

### Usage

```bash
# Dry-run first to see what would happen
/shipwright-adopt --dry-run

# Apply
/shipwright-adopt
# With explicit profile / scope
/shipwright-adopt --profile supabase-nextjs --scope full_app

# Monorepo with a nested sub-project (e.g. webui/)
/shipwright-adopt --exclude-path webui
# Adopt nested sub-project too (instead of excluding it)
/shipwright-adopt --include-nested

# Skip Playwright crawl (no dev-server, auth wall, or deliberate opt-out)
/shipwright-adopt --skip-crawl
# Or: crawl from a custom URL with auth + tighter limits
/shipwright-adopt --crawl-base-url http://localhost:5173 --crawl-auth-token "$TOKEN" \
                  --crawl-max-depth 2 --crawl-max-pages 25

# Skip historical event backfill or sync-config generation
/shipwright-adopt --no-backfill-events --no-sync

# Override the default planning split name (default: 01-adopted)
/shipwright-adopt --planning-split 01-legacy-monolith
```

See Appendix B for the full reference of all 13 flags with arguments and types.

### Nested sub-projects

If Adopt finds a directory with its own `.git/`, `shipwright_run_config.json`, or `CLAUDE.md` + `.shipwright/agent_docs/`, it asks you whether to include, exclude, or adopt it separately. Default: exclude (the sub-project keeps its own pipeline state and can be adopted independently later). See `plugins/shipwright-adopt/skills/adopt/references/nested-project-policy.md` for details.

### After adoption

Everything afterward is identical to a natively-built Shipwright project:

- **Confirm the requirements with a person.** Adopt leaves this in your Inbox as `adopt-derived-catalogue-confirmation`, and it is the highest-value thing you can do next. Every requirement in the catalogue was derived by reading code: plausible, and unconfirmed. Until someone who knows the product works through them, every traceability and coverage number describes the catalogue rather than the product. Shipwright's own repository is the cautionary tale: its catalogue came from onboarding, and a whole campaign later existed to repair it.
- `/shipwright-iterate "add a profile page"`: all future changes go through this
- `/shipwright-test`: first real test run populates test-evidence compliance
- `/shipwright-compliance`: on-demand detective audit of artifacts

**The audit evidence adoption seeds does not keep itself current — plan for that on day one.** The five markdown evidence documents are stamped at onboarding with the commit your repository was at when adopt read it, so each one states which snapshot of the code it describes rather than implying it is live. From then on they are refreshed **at releases and on request, not continuously**: a `/shipwright-changelog` release recomputes them and checks them in, and `/shipwright-compliance --refresh-pr` opens a documents-only pull request in between. Ordinary `/shipwright-iterate` work deliberately does *not* carry them, because a branch computes them from its own history and gets them wrong for the default branch (§ 10, ["How current are these documents?"](#how-current-are-these-documents)). Nothing about this needs branch-protection changes, a bot account, or a deploy key in your repository. If your onboarded repository has no commits yet, the documents simply name no snapshot rather than an invented one.

Do **not** run `/shipwright-project`, `/shipwright-plan`, or `/shipwright-build` on an adopted repo: adoption replaces those phases, and iterate covers ongoing work.

## 4. The Pipeline: Phase by Phase

Shipwright's orchestrator pipeline consists of **7 phases** (project, design, plan, build, test, changelog, deploy), each handling a distinct step in the software delivery lifecycle. The phases run in sequence when you invoke the full pipeline via `/shipwright-run`, but every phase can also run as a standalone command. Two additional skills (`/shipwright-security`, Section 4.7, and `/shipwright-compliance`, Section 4.10) are documented in this chapter for completeness but **run out-of-band**, not as orchestrator phases: security is manual or CI-triggered; compliance fires as an auto-background side-effect after every completed phase plus an on-demand audit.

**Phase finalization canon.** Every decision-taking phase runs a five-step finalization sequence at the end of its work, the **Minimum Phase Completion Canon** (C1–C5): record a `phase_completed` event, update the build dashboard, regenerate `session_handoff.md` with a canon marker, write an ADR (where applicable), and append a CHANGELOG bullet (where applicable). The unified verifier `verify_phase.py` enforces these cross-artifact invariants and runs automatically through `phase_validators.py` between phases. See [Chapter 9: Pipeline Verifier and Phase Completion Canon](#pipeline-verifier-and-phase-completion-canon) for the full mechanics and skip criteria per phase.

---

### 4.1 Orchestration -- /shipwright-run

**Purpose.** `/shipwright-run` is the **Pipeline Initializer & Phase Coordinator**, your single entry point. It takes a project description, infers settings, writes the pipeline spec to `shipwright_run_config.json`, and then **drives** the pipeline: it runs each phase as a phase-runner subagent inside its own conversation, applying each phase's result and planning the next, until the run is terminal. Because a phase is a subagent rather than a separate process, the pipeline advances on **every surface** — CLI, WebUI, VS Code extension, desktop app. Keep the session open while it runs; closing it merely pauses the run, and re-invoking `/shipwright-run` resumes it. (Schema v2; see [Pipeline Lifecycle](hooks-and-pipeline.md#pipeline-lifecycle-v2-single-session).)

**Command and Arguments**

```
/shipwright-run "Build a SaaS time tracker with Supabase"
/shipwright-run                          (interactive -- asks what to build)
/shipwright-run @requirements.md         (from a file)
```

| Flag / Argument | Description |
|-----------------|-------------|
| `"description"` | Inline project description |
| `@file.md` | Path to a requirements file |
| *(no argument)* | Interactive mode -- Shipwright asks you what to build |

**What it needs.** Nothing beyond a project idea. For ongoing changes to existing projects, use `/shipwright-iterate` instead.

**What it produces**

- `shipwright_run_config.json` (schema v2): `runId`, frozen `runConditions`, `splits_frozen[]`, and the authoritative `phase_tasks[]` array (one entry per phase, each with a pre-bound `sessionUuid` and a `status` of `awaiting_launch | in_progress | done | failed | skipped`).
- A running banner, then the pipeline itself. There is no launch card to paste and no second session to open — the master drives every phase from this one conversation.
- Orchestration is in-conversation: the master alternates `single-session-next` (resolve + claim the frontier phase) and `single-session-apply` (validate + complete the phase-runner's result), which calls `complete-phase-task` → `plan_next_phase` to materialise the next `phase_tasks[]` entry. Completing the deploy phase flips `run.status = "complete"`. Before completing a phase, apply runs that phase's own checks (the same validators `update-step` runs, plus their canon checks) — always, there is no switch to turn this off. A phase whose output fails them is not completed: the master sends the findings back to the phase for another try, at most twice, and then asks you (guided run) or stops the run with the phase marked failed (autonomous run; `single-session-recover` re-opens it once the problem is fixed). A phase can also report that it is **waiting** for something outside the run — today only the release phase, whose release pull request still has to be merged. The phase then counts as neither finished nor failed, nothing after it starts, and the master stops with the pull request's link and what to do: merge it, re-invoke `/shipwright-run` and choose Resume, and the same phase runs again and finishes.

> **Have an older run config?** `/shipwright-run` used to hand each phase off to its own separate Claude session, which you launched yourself by pasting a command. That mode is gone — the master runs the phases for you now. If you have a run config from back then, `/shipwright-run` will tell you exactly what to change (one line: set the mode to `single_session`) and pick the run back up where it left off. No phase work is lost. See [the migration note](migrations/multi-session-to-single-session.md).

**Which decisions the pipeline makes without asking you**

A driven run answers many of the questions a phase would otherwise put to you, so it can keep going while you are away. Which ones it may answer is not left to the agent's judgement — every interactive checkpoint in the `project`, `design`, `plan`, `build`, `test`, `changelog` and `deploy` phases is listed in advance with one of three settings:

| Setting | What happens in a driven run |
|---|---|
| **Answer it and continue** (`auto-default`) | The phase proceeds with a documented default that is recorded as an assumption. Used where the answer is derivable from what you already supplied — the requirements interview, the proposed screen list, the split manifest. |
| **Stop and ask a human** (`orchestrator-approve`) | The phase halts and surfaces the question. Used where the answer cannot be invented: an external project reference, a secret, or a judgement call such as approving the first screens you see. |
| **Always stop, no exceptions** (`hard-stop`) | No autonomy setting can bypass it. Reserved for production deploys, destructive SQL, a failed migration apply, and rollbacks. |

Two guarantees hold regardless of how autonomous you set the run. A checkpoint marked as constitution-locked — a secret, a production deploy, skipping a test layer — is **never** answered automatically. And the whole mechanism is inert outside a driven run: a standalone or adopted project keeps every one of its ordinary interactive prompts.

The complete list of checkpoints, with each one's setting and its default answer, is `shared/config/gate_catalog.json` in the Shipwright repository (`gate_catalog.md` beside it is the same content as a readable table).

The third autonomy level, `unattended` (only from an approved Brief package), behaves like autonomous everywhere and adds one rule: a stop-and-ask checkpoint will be answered automatically (from the unattended-mode work, U3) only if the catalog carries a reviewed answer for it (today three design approvals); every other one, and every constitution-locked or denylisted one, escalates instead.

**How it works**

- Detects your input (file, inline text, or interactive chat) and asks 1-3 clarifying questions if the description is vague.
- Infers settings automatically: scope (new project vs. extension), technology profile (e.g., `supabase-nextjs`), and autonomy level (guided or autonomous).
- Presents inferred settings for your confirmation before starting.
- Writes `shipwright_run_config.json` with `phase_tasks[0]` for the project phase, then **runs the pipeline** — it claims each phase, hands it to a phase-runner subagent, applies the result, and plans the next, until the run is terminal. (The `suggest_iterate.py` post-pipeline router needs no install step; it is registered in shipwright-iterate's own `hooks.json`.)
- Each phase runs as a subagent of this conversation, so there is nothing to paste and no second session to open — and the pipeline works the same in the CLI, the WebUI, the VS Code extension, and the desktop app. Within a phase, `guided` vs `autonomous` autonomy controls whether destructive actions ask for confirmation.

**Standalone usage.** Individual phase commands (`/shipwright-project`, `/shipwright-build`, …) still run standalone, useful for re-running or debugging a single phase without an active pipeline. A standalone run keeps its ordinary interactive prompts — the pipeline's automatic gate answers only apply inside a driven run.

**Resume support.** The master *is* the driver, so closing it simply pauses the run. Re-invoking `/shipwright-run` on the existing `shipwright_run_config.json` prints a resume card and continues from the current phase. A phase left `in_progress` (the master died mid-phase) is re-dispatched automatically: its runner was a subagent of the dead master, so it died too and cannot race the resume. A genuinely wedged task is released with `recover-phase-task`; skipping it (`--force-status skipped`) needs `--reason "<why>"`, which is kept on the task and in the event log. If deploy already finished while other phases were still open, skipping the last of them finishes the run. Each re-dispatch of a phase hands out a new version, so a late answer from an earlier attempt is refused instead of completing the phase. A phase that passed its checks keeps a small record of that check on its entry in `shipwright_run_config.json`.

---

### 4.2 Project Decomposition -- /shipwright-project

**Purpose.** Transforms your project requirements into well-scoped planning units called "splits." Each split gets its own spec file that downstream phases consume. For new projects, this phase also scaffolds `CLAUDE.md` and the `.shipwright/agent_docs/` directory.

**Command and Arguments**

```
/shipwright-project @path/to/requirements.md   (from file)
/shipwright-project "Build a SaaS app..."       (inline description)
/shipwright-project                              (interactive chat)
```

| Input Mode | Description |
|------------|-------------|
| `@file.md` | Reads and summarizes the file, then interviews you to fill gaps |
| `"description"` | Uses the text as starting context for the interview |
| *(no argument)* | Full interactive interview from scratch |

**What it needs.** A project idea -- either as a file, an inline description, or nothing at all (the interview will discover everything). For extensions to existing projects, it reads the existing `CLAUDE.md` and `.shipwright/agent_docs/architecture.md` for context.

**What it produces**

- `.shipwright/planning/` directory with numbered split subdirectories (`01-auth/`, `02-dashboard/`, etc.)
- `spec.md` inside each split directory -- an IREB-style specification with functional requirements, non-functional requirements, and scope boundaries. Each functional requirement carries a `Layers` column declaring the test layers it must be covered at (from `{unit, integration, e2e}`) -- a UI/flow requirement gets `unit, e2e`, a CRUD/persistence requirement gets `unit, integration`, and every requirement gets `unit`. Authors override the defaults; a requirement authored without the column still parses (a UI-worded one defaults to `e2e`, everything else to `unit`). This declared set is what compliance checks per-layer coverage against, so "a UI requirement needs an E2E" becomes machine-checkable rather than tribal knowledge. `/shipwright-adopt` infers the same column from a reverse-engineered FR's detected surface (route/page ⇒ `e2e`, migration/schema/RLS-policy ⇒ `integration`).
- `.shipwright/planning/project-manifest.md` -- execution order, dependencies between splits, and overview
- `.shipwright/planning/requirements.md` -- consolidated requirements (generated for inline/chat modes)
- `.shipwright/planning/shipwright_project_interview.md` -- full interview transcript
- `CLAUDE.md` and `.shipwright/agent_docs/` (architecture, conventions, decision log, session handoff) for new projects
- `.claude/rules/*.md` -- path-specific rules derived from the technology profile

**How it works**

- Detects scope: new project (no `CLAUDE.md`) triggers full decomposition; existing project triggers a lighter extension flow
- Conducts an adaptive interview (5-15 questions for new projects, 1-3 for extensions) to surface your mental model
- **For a new product, asks about the intent first** -- what the product is for, what it must not be, what a user would name as a reason to use it (its *capabilities*) and the key scenarios -- and writes `.shipwright/planning/intent.md` BEFORE any requirement. You read it once on a page (the summary at the end of the phase links to it) and decide its text in two short dialogs; code, not the agent, records and applies your answers, and an element you did not accept stays an `assumption`. Every requirement then names the one capability it serves, and `/shipwright-design` tags each flow with the scenario it realises
- Analyzes the interview to determine whether the project needs multiple splits or is a single unit
- Writes `project-manifest.md` with the proposed structure and presents it for your approval
- Creates split directories and generates `spec.md` for each split
- Spec writing is **blocked per requirement** until it names one function: each group of acceptance criteria must pass the capability test (one plain sentence without "and") and the code form checks (`shared/scripts/tools/fr_scope_check.py`) before the phase may finish (`shared/fr-authoring.md` §3c).
- For new projects: lists the built-in and your own stack profiles (see [Stack Profiles](stack-profiles.md)), proposes the one that fits (or `generic` when none does, and you can name a custom one), scaffolds `CLAUDE.md`, `.shipwright/agent_docs/`, and path-specific Claude rules
- Logs all project-level decisions (auth strategy, third-party services, naming conventions) to `.shipwright/agent_docs/decision_log.md`

**Standalone usage.** Yes. Run `/shipwright-project` independently whenever you want to decompose requirements without running the full pipeline. The output feeds directly into `/shipwright-plan`.

**Where the planning artifacts live.** The planning directory is `.shipwright/planning/`, under the hidden project-state folder, alongside `securityreports/`, `adopt/`, `runs/`, and `tmp/`. The same hidden home also covers `.shipwright/designs/`, `.shipwright/agent_docs/`, and `.shipwright/compliance/`. The only Shipwright-owned top-level directory is `e2e/`.

If a session start finds a legacy top-level `planning/` directory, the drift detector writes `.shipwright/stale-folders.md` with a `git mv planning .shipwright/planning` remediation hint and exits non-zero so you see it. Run `uv run shared/scripts/tools/migrate_artifact_dir.py --artifact planning` to do the move automatically. <!-- artifact-path-canon: legacy -->

---

### 4.3 UI Design -- /shipwright-design

**Purpose.** Generates interactive HTML mockups from your specs before a single line of production code is written. This lets you validate the look, feel, and user flows early -- when changes are cheap.

**Command and Arguments**

```
/shipwright-design                                       (analyze all specs, generate all screens)
/shipwright-design @.shipwright/designs/screens/02-dashboard.html    (iterate on one screen)
/shipwright-design @.shipwright/designs/design-feedback-round2.md    (process exported feedback)
/shipwright-design --upload                              (integrate uploaded designs)
```

| Flag / Argument | Description |
|-----------------|-------------|
| *(no argument)* | Full generation from specs |
| `@screen.html` | Iterate on a single existing screen |
| `@feedback.md` | Process a feedback file exported from the review viewer |
| `--upload` | Integrate existing designs from `.shipwright/designs/uploads/` |

**What it needs.** Completed specs from `/shipwright-project`: `shipwright_project_config.json`, `.shipwright/planning/project-manifest.md`, and `.shipwright/planning/*/spec.md`. Optionally, existing designs or brand guidelines in `.shipwright/designs/uploads/`.

**What it produces**

- `.shipwright/designs/screens/*.html` -- standalone HTML mockups for each screen (self-contained, responsive, realistic data)
- `.shipwright/designs/flows/*.html` -- multi-screen user flow mockups (e.g., auth flow, CRUD flow)
- `.shipwright/designs/index.html` -- a review viewer with grid view, fullscreen mode, keyboard navigation, and an integrated feedback panel
- `.shipwright/designs/design-manifest.md` -- screen registry mapping each screen to its functional requirements
- `.shipwright/designs/visual-guidelines.md` -- design tokens (colors, fonts, spacing, radii) for the build phase to consume

**How it works**

- Reads all specs and maps functional requirements to screen types (auth, dashboard, list, form, settings, detail, etc.)
- If you have an existing website, extracts brand tokens (fonts, colors, card style) automatically
- Conducts a short design interview (3-5 questions): design system flavor (Untitled UI or Material Design 3), brand character (warm, clean, or bold), layout preference, and special UX needs
- Generates 3 preview screens first for you to validate the palette and style before committing to all screens
- Assembles screens from a snippet library (layouts, components, CSS variables) for consistency and speed
- Generates multi-screen user flows and a review viewer (`.shipwright/designs/index.html`) with built-in feedback collection
- Enters a review loop: you review in the browser, export feedback, and Shipwright applies changes iteratively until you finalize
- **With an approved Brief package** (the run records a `brief_dir`), Design does not interview you or re-ask for mockups: it takes the package's mockups and `screen-map.json`, places them under `.shipwright/designs/` (uploads byte-identical, screens linked to the functional requirements Project already created) and then recomposes the placed screens from the Untitled UI kit and the package's colour/font tokens (what each screen shows is kept; the look comes from the kit; a skill-backed app's board is never given a chat layout) before the flows and the normal gates. If anything does not fit the package, it stops and tells you what; it never invents screens or requirement ids (an FR the screen map does not cover is reported to the operator, not designed or waived by the agent)

**Feedback that changes what a flow *does* is written back into the requirement.** Design is where flows are rightly rethought, so each round is classified: did the feedback change **behaviour** (a step added, an option removed, a path reordered), or only **appearance** (colour, spacing, type, layout that leaves the same steps in the same order)?

Behaviour means the requirement it belongs to is corrected — description and acceptance criteria — before the design can be approved. Every round then records a one-line **requirement-impact declaration**. Declaring "appearance only" is a perfectly good answer; saying nothing is not, and finalizing is blocked while any round stays silent.

A round claiming it changed a requirement is refused unless a requirements file genuinely differs from what it said when that round started — each round takes a snapshot before it revises anything, which is what makes "this round corrected it" checkable rather than merely asserted. Judging behaviour-versus-appearance is a human read; the declaration and the check are not.

**Backend-only requirements need no screen.** An FR that will genuinely never have a UI (a background job, a webhook handler) is listed under a hand-authored `## Non-UI FRs` section in `design-manifest.md`, each line citing the ADR that decided it has no UI -- an entry with no `ADR-NNN` reference is ignored, not exempted. Compliance's Group C1 (`check_design_fr_coverage`) then treats that FR as satisfied instead of reporting it as an orphan, and the section round-trips verbatim through regeneration as long as it keeps its `## Non-UI FRs` header + list-lines shape -- a hand-edit that breaks that shape is not recovered. A Brief package makes a run autonomous whatever its autonomy setting, for as long as the run is not `complete` (a hand session in a finished project is interactive again). In an autonomous run with a Brief package the Design phase writes the entries itself (`record-non-ui-frs.py`) for capabilities whose `brief.md` section says `UI: none` on a line of its own (the brief format's marker for a capability without a screen), citing one decision-log entry, and asks about every other capability without a screen, including one whose section merely names no mockup. Two more Design questions are settled by rule in such a run: an external link the approved mockups already carry (an "Open thread" link) stays in the screens and is logged once as a design decision, instead of failing the `standalone` gate and asking (the links are taken from the package itself, never from the editable copy, and only after the package is checked against the fingerprint recorded when it was approved; if the package changed since, nothing is kept and the run asks); and a brief requirement no approved mockup shows ("the header shows the mode") is left out of the screens, which stay as approved, and recorded for Build to add from the brief, as a known difference in `.shipwright/designs/known-differences.md`. An interactive run still asks both, with the same options as before.

**Standalone usage.** Yes. `/shipwright-design` works independently as long as specs exist. You can also iterate on individual screens or process feedback files at any time. The review viewer at `.shipwright/designs/index.html` is your primary tool for reviewing and providing feedback.

---

### 4.4 Planning -- /shipwright-plan

**Purpose.** Creates a detailed, section-based implementation plan from a single spec file. The plan follows a TDD approach (tests defined before code) and is **always independently reviewed first by two internal reviewers, in order** — a plan reviewer (`opus-plan-reviewer`) checking the plan against the spec, then a separate fresh-context reviewer (`architecture-internal-reviewer`) asking whether the change should be built at all, shown only a short brief + the spec, never the plan (model for both resolved from `plan_review` in `shipwright_model_config.json` — inherit unless a project configures it) — then **by external LLMs by default on top of that** (ZDR-routed GLM 5.3 + GPT-6.2 Sol). If no API key is set in `.env.local`, the skill **asks you interactively** whether to add one or skip and rely on the internal reviews, which already ran (`opus-plan-reviewer` carries the gate); a mandatory self-review ("2x denken") pass remains only as a last-resort fallback for the rare case the plan reviewer (`opus-plan-reviewer`) itself could not run (the architecture pass does not count toward that checkpoint either way). It no longer silently skips review.

**Command and Arguments**

```
/shipwright-plan @path/to/01-auth/spec.md
```

| Argument | Description |
|----------|-------------|
| `@spec.md` | Path to a spec file from `/shipwright-project` (required) |

**What it needs.** A `spec.md` file generated by `/shipwright-project`. Recommended: `OPENROUTER_API_KEY` in `.env.local` at the repo root (one key covers both review models). A direct `OPENAI_API_KEY` can run the GPT arm only; GLM always requires the approved OpenRouter ZDR route. If no key is set, the skill will prompt you at Step 5.

**What it produces**

- `plan.md` -- the implementation plan with a `SECTION_MANIFEST` block that lists all sections in build order. A section that needs what another produces names it (`03-api: 01-auth, 02-database`), which is what makes the order checkable rather than merely intended
- `sections/01-name.md`, `sections/02-name.md`, etc. -- self-contained section files, each describing one unit of work for `/shipwright-build`. Each names the requirements it serves on a `Requirements:` line, says what it is for, lists at least two implementation steps, and states how it will be tested
- `shipwright_plan_interview.md` -- interview transcript with architecture and design decisions
- `claude-plan-e2e.md` -- Playwright E2E test plan (optional, if enabled in config)

**How it works**

- Reads the spec file and researches the codebase (existing patterns, structure, dependencies) or best practices for new projects
- Conducts an adaptive interview about architecture, data model, and UX preferences -- clarifying ambiguities from the spec
- Summarizes research if the context window is growing large
- Writes `plan.md` with a TDD-oriented approach: for each section, it defines goals, implementation steps, and the test strategy
- First has an internal reviewer (`opus-plan-reviewer`) independently check the plan against the spec, then a second, separate fresh-context internal reviewer (`architecture-internal-reviewer`) ask whether the change should be built at all -- shown only a short brief and the spec, never the plan, so it cannot just confirm reasoning the plan already wrote down. Every finding from either is fixed, disclosed as a known limitation, or declined with a reason, and a declined or disclosed high-severity finding is put to you before the plan moves on. Then sends the plan to GLM and OpenAI in parallel for external review by default, presents findings, and lets you accept or reject each. If no API key is available, the skill stops and asks whether to add one or rely on the internal reviews that already ran; the mandatory self-review ("2x denken") pass is a last-resort fallback only for the rare case the plan reviewer (`opus-plan-reviewer`) itself could not run (the architecture pass does not count toward that checkpoint either way). The outcome is written to `external_review_state.json` so the compliance dashboard can show it
- **If the two reviewers disagree about the plan as a whole** -- one endorsing it while the other says the approach is wrong -- that is recorded as its own outcome and put to you to decide, and splitting the plan into sections refuses to start until your decision is on record. The same applies when a reviewer's conclusion could not be read, or when only one of the two answered: neither is agreement. Two reviewers exist so a disagreement gets noticed, which a single count of findings cannot show
- Splits the plan into individual section files under `sections/`, each containing everything `/shipwright-build` needs to implement that unit
- Validates, as a command rather than a checklist (`check-plan-gates.py`), that every functional requirement is covered by at least one section, that every section traces back to a requirement it serves (so a plan cannot quietly add work nobody asked for), that each section states purpose/steps/tests, and that no prerequisite is numbered after the section that needs it. The same four gates run again when the phase is marked complete
- Checks that the planning session itself wrote no production code. Only the changes made since the plan session started count: files the Project and Design phases (or an earlier split's Build) left uncommitted are recorded when the session starts and never trip this check, so no run stops to ask whether to commit them first
- Logs all planning decisions to `.shipwright/agent_docs/decision_log.md`

**Standalone usage.** Yes. Run `/shipwright-plan @path/to/spec.md` for any spec file. This is useful when you want to re-plan a single split without re-running the entire pipeline. The output section files feed directly into `/shipwright-build`.

---

### 4.5 Implementation -- /shipwright-build

**Purpose.** Implements code from a single plan section using test-driven development. Each section goes through a full cycle: write failing tests, implement until they pass, review the code, commit with Conventional Commits, and update the project documentation.

**Command and Arguments**

```
/shipwright-build @sections/01-auth.md
```

| Argument | Description |
|----------|-------------|
| `@section.md` | Path to a section file from `/shipwright-plan` (required) |

**What it needs.** A section file generated by `/shipwright-plan`. The project must be a git repository. Environment variables required by the technology profile should be configured in `.env.local` (the phase validates this and prompts you if anything is missing).

**What it produces**

- Production code and test files as specified in the section plan
- A git commit on a feature branch (`build/{slug}-{session-id}`, e.g. `build/my-app-20260411-120000`) using Conventional Commits format
- A `work_completed` event in `shipwright_events.jsonl` (commit hash, test results, affected FRs, review data)
- Updated `.shipwright/agent_docs/decision_log.md` with implementation decisions
- Updated `.shipwright/agent_docs/build_dashboard.md` with progress tracking
- `.shipwright/agent_docs/session_handoff.md` (generated at the end of a session or on phase completion)
- Updated `.shipwright/agent_docs/conventions.md` with implementation learnings (when new patterns or gotchas discovered)
- SQL migration files with both `up.sql` and `down.sql` (when applicable)

**How it works**

- Reads the section spec and identifies prerequisites, files to create or modify, and the test strategy
- Creates a feature branch (or checks out an existing one for resumed sessions)
- Validates environment variables against the technology profile and prompts you to fill in any missing values
- Installs dependencies listed in the section spec
- Writes tests first (TDD red phase) -- tests should fail for the right reasons
- Implements code until all tests pass (green phase), running tests after each significant change
- For UI projects, performs a design fidelity check:
  - **Code-level fidelity** -- runs `design_fidelity_check.py` to extract structural summaries from mockup HTML and implementation TSX, then compares layout structure, component hierarchy, component types, card patterns, and shadcn/ui rules
  - Auto-checks provide quick pass/fail signals; screens that fail auto-checks get deeper agent analysis where the agent reads both source files side-by-side
- Design fidelity results are tracked in `design-fidelity-report.json` -- this artifact feeds into the test phase for regression detection
- Optionally refactors for cleanliness without changing behavior
- Runs a multi-stage reviewer cascade: a quick self-review checklist (always); then a `spec-reviewer` spec-compliance HARD-GATE (must PASS before the next stage) and a full `code-reviewer` quality review, both triggered for large diffs (>100 lines), high-risk sections, or security-sensitive files; plus a conditional adversarial `doubt-reviewer` pass for non-trivial touches (migrations, async/concurrency, cross-plugin imports, irreversible operations)
- Optionally cascades an external LLM code review (Step 6c) unless `external_code_review.enabled: false` is set in `shipwright_build_config.json`. Default on, same as iterate. Reuses the diff from the internal subagent and writes its outcome to `external_code_review_state.json`. See `External LLM Review` in Chapter 6 for the diff-exposure caveat.
- Applies accepted review fixes, re-runs tests to confirm no regressions
- Commits with Conventional Commits format (e.g., `feat(auth): implement magic link authentication`)
- Logs decisions and updates the build dashboard

**In an autonomous run the plan settles such disagreements itself.** When a brief package with approved mockups governs the run (or autonomy is autonomous/unattended, while the run is not yet `complete`), the Plan phase compares each section with the approved screens and applies a fixed rule: the approved screen wins over the section text, and a value the brief states in its own words wins over both, also when no screen shows it ("the cap is shown" means visible, not only in a tooltip). The outcome is written into the section as a `Design decision:` line and into the decision log, and Build accepts it without asking; Build and its spec reviewer apply the same order when they find such a conflict later. When two stated constraints cannot both hold ("the controls add no height" and "show the mode and the count" in a narrow width band), the hard requirement (nothing moves, no height change) is kept, the visible extra gives way where it does not fit, and the measured result is recorded as a known difference. Installing test tooling the project already declares (`npm install --ignore-scripts` of its `package.json`, so no package runs its own install scripts, and `npx playwright install chromium` when Playwright is declared) is recorded as an ADR instead of asked, but only while the files that decide what gets installed (`package.json`, lockfiles, `.npmrc`, `pyproject.toml` and similar) are unchanged since the section started: a section that edited one of them cannot approve its own install. Only a case the rule cannot decide (the brief silent or contradicting itself with no screen covering it, two hard requirements in conflict, or tooling the project does not declare) still stops with a question. The same holds for a section's soft size target ("keep it under ~250 lines"): when the required behaviour does not fit, an autonomous run splits it into further modules (each within the 300-line guideline) and records the decision, instead of asking whether to cut behaviour or raise the limit; the spec reviewer passes the split. Interactive runs behave as described next.

**When the mockup and the section description disagree (interactive run, or an undecidable case), building stops.** A section is held to two rules — implement exactly what it specified, and never ignore the mockup — and when the two contradict each other, neither can be satisfied, so whichever one the builder happened to follow would win silently. Instead the phase stops and puts the contradiction to you, quoting both sides. The expected resolution is that **the requirement is corrected to match the mockup**, because the mockup is the thing a person looked at and judged against real use; you can decide otherwise, and either way the decision is recorded. Spotting the contradiction is a human read — comparing prose against rendered markup has no automatic check — but the record of who decided, and the correction actually reaching the spec, are both verified.

**A section may touch shared code when it genuinely needs to.** "Nothing outside the section's scope" is aimed at unrequested extra work; read literally it would make a section that cannot function without a shared helper unbuildable. So:

- the change is allowed, provided it is the **smallest** one the section needs;
- it must be **recorded as belonging to that section**, with a reason;
- after the section commit, `/shipwright-build` checks that every file the section changed, created **or deleted** is either in its own file list or recorded as an attributed extra;
- a section that records no declaration at all fails the same check.

**Standalone usage.** Yes. Run `/shipwright-build @sections/01-auth.md` for any section file. When used standalone, you manage the section order yourself. When used within the pipeline, the orchestrator feeds sections in dependency order and handles split transitions automatically.
### 4.6 Testing -- /shipwright-test

**Purpose:** Runs your project's full test suite across multiple layers -- unit tests, integration tests (real DB), pgTAP database tests, smoke tests, end-to-end (E2E) browser tests, cross-page UI consistency checks, design fidelity verification, and performance budgets -- to catch bugs before deployment. It is profile-aware, meaning it automatically picks the right test runners and URLs based on your stack.

**Command & Arguments:**

```
/shipwright-test
/shipwright-test --fix          # auto-fix failures (max 3 retries per test)
/shipwright-test --e2e-only     # only run Playwright E2E tests
```

**What it needs:**

- `.shipwright/config/shipwright_project_config.json` (for profile detection). Since release 0.38.0 Shipwright keeps all its `shipwright_*` settings, baselines and registers in `.shipwright/config/`; a project that still has them at the root stops with `root_after_flip` until you migrate it (`docs/migrations/root-files-into-config.md`)
- A unit test setup matching your profile (e.g., Vitest for Next.js, pytest for Python)
- For smoke tests: a running dev server or a configured `SHIPWRIGHT_DEV_URL`
- For E2E: Playwright installed and a `playwright.config.ts` in the project

**What it produces:**

- Unit test results (pass/fail counts, duration)
- Integration test results (real DB CRUD + RLS verification, pass/fail counts)
- pgTAP test results (schema-level RLS/constraint verification)
- Smoke test result (HTTP status against your dev URL)
- E2E test results (pass/fail/skip counts, plus how many passed only after a retry)
- Auto-generated E2E specs in `e2e/flows/` and `e2e/pages/` if test plans exist but specs do not
- A per-journey coverage report: every user journey your plan describes is reported as covered or not, so a journey added to the plan later cannot slip through because some other journey already has a test
- `playwright-report/index.html` -- interactive HTML report with screenshots, linked from compliance reports
- Design fidelity verification results (code-level comparison of implementation vs mockup HTML)
- Design fidelity triage results in `shipwright_test_results.json` (regressions, persistent failures, resolved screens)
- **Screenshot check (blocking, Brief-package projects only)** -- screenshots each built screen and its approved design screen in Chromium and compares them (grid metric, tolerance 0.15, both recorded as `screenshot_check` in `shipwright_test_results.json`); `fail` or `error` stops the test phase. Other projects skip it and keep the non-blocking fidelity step. Each screen is compared at its own viewport: 1280x800 by default, or the width its package screen-map entry or the mockup itself declares (a phone screen is compared phone to phone); the viewport used is recorded per screen. In an autonomous run (a brief package, or autonomy autonomous/unattended) the test phase fixes plain CSS deviations and seed-data differences itself instead of asking; a `fail` that remains afterwards still stops for you, because a check result is never waved through on evidence the run produced itself.
- Performance budget results in `shipwright_test_results.json.performance` (Lighthouse score + LCP, gzipped bundle size, pass/warn/fail per budget) -- when the profile or `shipwright_test_config.json` opts in
- Updated `.shipwright/agent_docs/conventions.md` with test learnings (when flaky patterns or infra quirks discovered)
- A summary report printed to the terminal

**How it works:**

1. Detects your stack profile and determines which test runners and URLs to use.
2. Runs unit tests (e.g., `npx vitest run`). In autonomous mode, failures trigger auto-fix automatically; in guided mode, you need the `--fix` flag.
3. Runs integration tests against a real (localhost) Supabase instance (`npx vitest run --config vitest.integration.config.ts`). These verify CRUD operations, RLS policies, and complex queries with no mocks. Uses cascade-delete cleanup via test users. Fast-fails on infrastructure errors (ECONNREFUSED). Skipped if profile has no `testing.integration` config or `tests/integration/` directory does not exist.
4. Runs pgTAP database tests (`supabase test db`) if `supabase/tests/database/` exists. These verify RLS policies and constraints at the schema level.
5. Runs a smoke test against your dev URL (checking for HTTP 200 on `/api/health`). If the server is not running, it attempts to diagnose and fix the issue before skipping.
6. Checks browser-test coverage **for each planned user journey**, and generates Playwright specs from the plans (Page Object Model pattern) when none have been written yet. On a project built from scratch, a journey with no test stops the phase; on a project onboarded from an existing codebase it becomes a tracked follow-up for `/shipwright-adopt` instead. Whether a test really exercises its journey is offered as an indication (the names line up), never as proof.
7. Runs Playwright E2E tests (starts and stops the dev server automatically). Failed tests can be debugged with a browser-fixer subagent that reads screenshots and error messages.
8. Runs design fidelity verification as a **regressions-only safety net**. Reads `design-fidelity-report.json` (what the build phase already verified) and triages each screen: regressions (was passing in build, now failing), persistent failures (build gave up), and unchecked screens (never verified). Only fixes regressions and persistent failures -- resolved screens are skipped. Uses code-level structural comparison (no screenshots) with agent deep analysis for flagged screens.
9. Runs a performance budget check when the stack profile or `shipwright_test_config.json` opts in: a Lighthouse score + LCP measurement (through the project's existing Playwright Chromium -- no extra browser install) and a gzipped bundle-size budget. The `warn` gate (default) logs missed budgets without blocking; the opt-in `block` gate fails the phase.
10. Runs an E2E results verification step: compares `shipwright_test_results.json` against Playwright's authoritative `e2e-results.json` to catch count discrepancies (e.g., setup project tests being counted as E2E tests). If numbers diverge, the pipeline corrects `shipwright_test_results.json` and documents the reason. Each test counts once no matter how many attempts it took, and a test that failed and then passed on a retry is counted separately -- it is still a pass and stops nothing, but you can see it before it fails for good.
11. Files a tracked follow-up for anything a non-blocking layer found, so it outlives the session (see below), and produces a structured results summary with explicit status for every layer.

**The eight test layers and enforcement rules** are central to how the pipeline decides whether to continue:

| Layer | On Failure | Leaves behind | Rationale |
|-------|-----------|---------------|-----------|
| Unit tests | Pipeline stops (blocking) | -- (the run stops) | Unit tests are deterministic -- failure means a real bug |
| Integration tests | Autofix (3 retries, fast-fail for infra errors), then blocking | -- (the run stops) | Deterministic against real DB -- failure means a real schema/RLS bug |
| pgTAP DB tests | Autofix (3 retries), then blocking | -- (the run stops) | Schema-level RLS/constraint verification |
| Smoke test | Pipeline stops (blocking) | -- (the run stops) | If the app is not running, deployment is pointless |
| E2E tests | Warning only (non-blocking) | a follow-up per failing spec file | E2E tests can be flaky; failures are logged but do not block |
| Cross-page consistency | Warning only (advisory) | a follow-up per inconsistent category | Cross-page UI inconsistencies are logged but do not block deployment |
| Design fidelity | Warning only (advisory) | a follow-up per diverging screen | Fidelity mismatches are logged but do not block deployment |
| Performance budget | Warning only by default; blocking under the opt-in `block` gate | a follow-up per missed budget | Lighthouse score / LCP + gzipped bundle budget; `warn` ships an honest signal without breaking flow, `block` once budgets are calibrated |

Every layer must report an explicit result (`pass`, `fail`, or `skipped: {reason}`) before the phase is considered complete. If any layer has no result, the phase stays in `incomplete` status.

**A failure that does not stop the run still leaves a follow-up.** A warning printed to your terminal is gone when the session ends -- and then a suite that has been failing for six weeks looks exactly like one that broke this morning. Every non-blocking layer files a tracked item you can see in the Triage Inbox, deduplicated on the finding itself, so a long-standing failure stays one item rather than multiplying with every commit.

**Failures you already accepted are reported separately.** If your project has a `shipwright_known_failures.json` listing failures that predate onboarding, the test phase reads that same list the audit phase reads, and reports those failures as known-and-accepted rather than as fresh breakage. Without this, an onboarded project reports a permanently red run while the audit calls the same run fine -- and the real cost is not the disagreement, it is that you learn to ignore red.

**Tag your tests so they count as coverage.** A test only shows up in the traceability matrix (Section 4.10) if it carries the canonical `@FR-XX.YY` token -- `@FR-`, two digits, a dot, two digits -- in the form idiomatic to its runner: `@pytest.mark.covers("FR-01.03")` in Python, a `// @covers FR-01.03` comment on the line immediately before a JS/TS test, a Playwright `tag: ['@FR-01.03']`, or a `@FR-01.03` suffix on a Vitest title. Tagged-but-skipped tests close nothing -- coverage requires the tag on a test that is enabled **and** executed-passing. `/shipwright-compliance` regenerates `.shipwright/compliance/test-traceability.json` (per-FR, per-layer coverage) from these tags; a spec clean-up can fold a fine-grained FR into a broader one via a `## FR-Fold-Map` table without having to rewrite existing tags.

**Bash tests (opt-in).** Set `traceability.shell_tests: true` in `shipwright_compliance_config.json`, then put `# @covers FR-01.03` (or `FR-01.03/AC07`) on the line directly above `check 'label' ...` in a `.sh` file under a scanned test root. The link is `<file>::<label>`, so your runner must report that pair as `file` and `name` in its JUnit report. `check` can be any command of yours except built-ins that only take a string (`echo`, `cd`, `source` ...). The label must be literal text, not built from a variable, and unique within its file. Untagged shell checks are not listed as untested, but removing a requirement still fails while a check that lost its tag runs on. Switching `shell_tests` off takes effect for the gates one merge later.

**Committing a skipped or `.only`/`fit` test is a hygiene gate, not a style note.** A silently skipped test (no CI guard), an unconditional `.only`/`fit`, or a quarantined test past its stated expiry fails the mechanical test-hygiene probe (`scan_test_hygiene.py`), enforced at `/shipwright-iterate`'s F0.5 (and, at trivial and small, Self-Review item 8) on the diff you're about to commit -- not retroactively on the whole suite.

**Standalone usage:** Yes. You can run `/shipwright-test` at any time against any project with a recognized profile. It works independently of the pipeline. The `--fix` flag and `--e2e-only` flag give you targeted control outside the pipeline.

---

### 4.7 Security Scanning -- /shipwright-security

> **Out-of-band skill, not part of `PIPELINE_STEPS`.** Run `/shipwright-security` manually after `/shipwright-test`, or activate `.github/workflows/security.yml` triggers for CI-driven scans. The orchestrator does not auto-insert a security phase.

**Purpose:** Scans your project for security vulnerabilities -- static analysis (SAST), dependency vulnerabilities (SCA), and leaked secrets. Supports two scanner backends: **OSS** (local CLI tools, default) and **Aikido** (cloud SaaS, legacy). When invoked manually or via CI, findings are automatically routed to a subagent for remediation.

**Scanner Backends:**

| Backend | Tools | Runs where | Status |
|---------|-------|-----------|--------|
| **OSS** (default) | Semgrep + Trivy + Gitleaks | Local (CLI binaries) | Actively maintained |
| **Aikido** (optional) | Aikido Security API | Cloud (SaaS) | Legacy: see note below |

> **Plus a prompt-injection scanner.** Beyond the SAST/SCA/secrets chain above, the plugin ships `prompt_injection_scan.py`, a Claude-Code-specific scanner for malicious patterns in skill, hook, and agent files. It runs as its own step in `.github/workflows/security.yml` (diff-scoped on PRs, full on push), emits `prompt_risks.json`, and is merged into the combined report via `generate_security_report.py --prompt-risks`. It is a **separate finding class** from the local Semgrep + Trivy + Gitleaks scan chain and surfaces in triage via the `gh-prompt:{owner}/{repo}` action-unit (§4.11.1). It also runs a small set of **advisory skill-surface checks** (`skill_surface_*.py`: package-source redirection, hook/settings shell and remote-sink entries, whitespace padding, anti-refusal wording, `allowed-tools` wildcards, concealed executables). Their rule ids start with `SURFACE_` and are capped at `medium`, so they are reported but never block the critical gate.

**Command & Arguments:**

```
/shipwright-security                          # full scan (pipeline or standalone)
/shipwright-security issues --repo owner/repo # list open issues (Aikido only)
/shipwright-security summary                  # severity dashboard (Aikido only)
/shipwright-security report --repo owner/repo # generate Markdown report (Aikido only)
```

**What it needs (OSS backend):**

- At least one of: `semgrep`, `trivy`, `gitleaks` installed and on PATH
- See `references/oss-scanners.md` for installation instructions
- No account or API key required

**What it needs (Aikido backend):**

- An Aikido Security account with API credentials (`AIKIDO_CLIENT_ID` and `AIKIDO_CLIENT_SECRET` in your environment)
- Your GitHub repository connected in Aikido's dashboard

**Backend selection:** Auto-detected. **OSS is the default and actively maintained path.** Aikido is selected if `AIKIDO_CLIENT_ID` is set, but its API path has not been re-verified end-to-end (see note below). Override with `SHIPWRIGHT_SCANNER_BACKEND=oss|aikido` or the profile's `testing.security.provider` field.

**What it produces:**

- A table of findings with severity, type, rule, file, and line number
- A **coverage manifest** naming every class of weakness and whether it was actually checked
- One `security-scan:{repo}` triage card carrying the per-severity split and the scope question
- A classification summary (auto-fixable / agent-fixable / needs-review / informational)
- A Markdown security report written to the project root
- `shipwright_security_config.json` with scan results (consumed by `/shipwright-compliance`)

**How it works:**

1. Detects and selects the scanner backend (OSS or Aikido). If neither is configured, prints setup instructions and stops.
2. Runs the scan -- locally via CLI tools (OSS) or via API call (Aikido).
3. Records what it could not check. A tool that crashes already fails the run; a tool that was never installed used to be invisible, so a machine with one scanner produced a report that read clean for every class. Each class is now marked checked, failed, not requested, or not available -- and the report says the unchecked ones are unexamined, not clean.
4. **Asks how far to go before fixing anything.** It states the counts per severity ("2 critical, 3 high, 17 below") and offers the real tiers, so the tool never silently decides that the less severe findings do not matter. Non-interactive runs default to critical and high and say so in the report.
5. In pipeline mode, classifies each finding into four categories: auto-fixable (e.g., dependency updates with known patches), agent-fixable (e.g., hardcoded credentials), needs-review (architecture issues), and informational (low-severity best practices).
4. Auto-fixable issues are patched directly, then tests are re-run to verify the fix.
5. Agent-fixable issues are handed to a `security-fixer` subagent with full context (file, line, CWE, remediation hint). Each finding gets up to 3 fix attempts.
6. Needs-review findings are presented to you with options to fix, decline, or defer.
7. Generates a Markdown report summarizing all findings and their remediation status (fixed, declined, deferred, open).

**Usage:** Always standalone (security is no longer a pipeline phase; see banner above). Runs when any scanner backend is available. With OSS tools installed, it works without any cloud account. With Aikido, the standalone commands (`issues`, `summary`, `report`, `repos`) work against any connected repository.

> **Aikido backend -- legacy / not re-verified:** The current scanner flow (report persistence, iterate handoff, orchestrator decouple) was built and verified against the OSS backend only. The Aikido path in SKILL.md Step 6 is preserved and should continue to function via `aikido_client.py report`, but has not been re-run end-to-end against it. New deployments are encouraged to use the OSS backend; if you use Aikido, please report any regressions in GitHub issues.

**Accepted-risk register.** A finding you deliberately keep (a `.trivyignore` suppression, a dismissed GitHub code-scanning alert) is recorded in `shipwright_accepted_risks.yaml` -- human-authored, with a reason and a re-review date -- so the suppression and its justification can't drift apart silently. `accepted_risks_cli.py check` verifies both directions offline (a suppression with no register entry, or a register entry with no suppression); `expire` fails once a re-review date has passed; `converge` (not wired into CI by design) reconciles GitHub-dismissal entries against live code-scanning state when you choose to run it.

**CI integration:** `.github/workflows/security.yml` is shipped DORMANT -- only `workflow_dispatch` is active out of the box. The workflow is fully wired (SARIF upload to GitHub Security tab, PR-comment, fork-PR guards, weekly cron) but the auto-triggers are commented out so consumers activate them deliberately at Phase B / Go-Live. `/shipwright-adopt` Step E.13 scaffolds the same template into brownfield repos that don't already have a security workflow. **Operational details (Phase-B activation, fork-PR semantics, the `actions: read` permissions footgun, and the convention lock) live at [docs/security-ci-setup.md](security-ci-setup.md).**

---

### 4.8 Release Management -- /shipwright-changelog

**Purpose:** Analyzes your git history, generates a structured changelog from Conventional Commits, determines the appropriate version bump, creates a git tag, and optionally opens a pull request. It turns your commit discipline into a publish-ready release artifact.

**Command & Arguments:**

```
/shipwright-changelog
```

There is no "start from version X" option: a release always starts from the last tag.

**Who decides whether the release merges itself (U11).** The switch belongs to the call, like iterate's `--autonomous`, never to the project. `release.py prepare` (and so `/shipwright-changelog`) asks before it merges by default; `release.py prepare --autonomous` runs this one hand-invoked release without questions and merges its own PR. A release the pipeline dispatches takes the switch of the pipeline run that started it. The `autonomy` key in `shipwright_run_config.json` is the last pipeline run's setting; a hand-invoked release no longer reads it. A re-run of an unfinished release states `--autonomous` again.

**A stale trunk is never released silently (U11).** On the trunk, `prepare` first fetches `origin/<trunk>` and stops with `trunk_behind_origin` when the local branch lacks commits origin has (it names how many and what to do); a project with no origin remote gets a notice, an origin without that branch gets a notice too, but an origin that cannot be reached stops it (`trunk_fetch_failed`; `trunk_compare_failed` when the count after a good fetch fails), because releasing then could cover only part of the range. A release branch is not judged this way. `release.py sync` leaves `.shipwright/compliance/audit-report.md`, the detective audit's own file, exactly as it found it, so a project that tracks it is not blocked at the commit step.

**A much shorter evidence document needs your yes.** `release.py sync` stops with `content_floor` when a regenerated compliance document is under half the committed one, for example the first release after an upgrade changed a report's format. The skill shows you each such document with its reason; only for the ones you approve it runs `sync --allow-shrink "<document>"` (repeatable). A document that came out empty cannot be approved.

**Shipwright's own release is gated on its key scenarios (U8c).** In the Shipwright repository, `release.py prepare` first runs one test per key scenario of the product intent (describe a product and get a running app, install on a fresh machine, adopt, release, compliance cross-check and so on), offline and without any secret, and stops before anything is written when one is red, ran past the 30-minute deadline or the scenarios and their tests disagree; the message names every scenario that is not green. To release anyway, say so with a reason: `release.py prepare --skip-release-suite "<reason>"` (recorded in the run state). Your own projects are not affected: they have no such suite.

**One release at a time.** A release you start by hand (`release.py prepare`) is refused while a release that a pipeline run or an autonomous run started is still going: it waits for its PR merge, its PR was closed without a merge and the release is still in the checkout, or it was started less than 48 hours ago and has not closed. The refusal names the release (version, branch, PR, run, start time) and changes nothing. `release.py prepare --take-over-release` starts your release over it; the run state records the take-over (`took_over`). A finished or cancelled automatic release does not block, and neither does a hand release re-run. The check reads this checkout's run state (best-effort, no lock): another worktree of the same repository is not seen. The take-over is an operator's decision, never an agent's: the other release will not resume at its tag push (a new dispatch of that run can still start a release of its own).

**What it needs:**

- A git repository with commits following the Conventional Commits format (e.g., `feat:`, `fix:`, `refactor:`)
- The `gh` CLI installed (for PR creation)
- A remote repository configured (for pushing tags and PRs)

**What it produces:**

- An updated `CHANGELOG.md` in Keep-a-Changelog format
- A semver git tag (e.g., `v0.2.0`)
- Every published package manifest you've declared (e.g. `bootstrapper/package.json`), updated to the released version in the same commit — see below
- A pull request on GitHub (if you are on a feature branch), opened against the repository's default branch as the remote reports it (`main`, `master` or any other name; never assumed)
- The tag pushed to origin (on the default branch, the branch and the tag together)
- A GitHub Release with a short, readable, LLM-condensed summary of what changed, linking back to the full `CHANGELOG.md` section (best-effort — never blocks the release; see step 8)

**How it works:**

1. Runs a setup script that detects the last version tag and collects all commits since then. If there are no unreleased changes, it stops early.
2. Parses each commit message into type and scope using Conventional Commits conventions. Types map to changelog sections: `feat` becomes "Added", `fix` becomes "Fixed", `refactor` becomes "Changed", and so on.
3. Determines the version bump: any `BREAKING CHANGE` triggers a major bump (before 1.0, a minor bump instead: nothing has been promised as stable yet), any `feat` triggers a minor bump, and everything else triggers a patch bump. If no previous tag exists, it suggests `v0.1.0`. A version you type yourself may start with `v` (it is cut off); anything that is not a SemVer number (`1.2`, `01.2.0`) or not above the last release tag on this branch (pre-release tags are not compared) is refused with a clear message, never guessed.
4. Previews the release first, without writing anything (a dry run), then aggregates the `CHANGELOG-unreleased.d/<category>/` drop files that iterate F4 has been writing since the last release, renders a Keep-a-Changelog versioned section, and inserts it at the structural point in `CHANGELOG.md` (above the first existing `## [version]` heading, NOT blindly at the top, which would corrupt the `# Changelog` title). Hand-written entries under `## [Unreleased]` move into the release, under the same category heading (`### Added`, `### Fixed`, ...), and the preview marks each one "hand-written"; an entry under no such heading stays where it is and is named in a warning. A drop marked breaking on purpose (`--breaking`) raises the suggested version (a patch release becomes the next major) and is listed first, under `### Breaking Changes`. A bullet for a commit that did not come through an iterate (e.g. a cherry-pick) is handed to the release as a fallback entry and written as a drop file, so it lands in this release.
5. In guided mode, shows you the previewed entry **before anything is written**, with options to accept, edit, or cancel: Accept writes `CHANGELOG.md` and uses up the pending drop files; Edit means you change the pending drop file the text comes from, and the preview runs again; Cancel ends the release and leaves your files and the pending drops exactly as they were (a drop file you changed with Edit is put back as it was; a drop file added since the release started is kept and named to you). In autonomous mode, it proceeds without prompting.
6. If your project declares published package manifests in `shipwright_changelog_config.json`, writes the released version into each one, in the same commit as the changelog. A published manifest is otherwise easy to forget — a release can tag `v0.24.0` while the manifest a registry actually receives still says `v0.23.0` — so this is checked twice: once after writing, and again against the commit itself right before the tag is created. Either check failing stops the release before it tags. No manifests declared means this step does nothing.
7. Commits the changelog (and any synced manifests), creates an annotated git tag, and pushes both to origin. From a feature branch only the tag is pushed, and only after the release PR is merged (step 9).
8. Publishes a GitHub Release for the tag: extracts the just-released `CHANGELOG.md` section, condenses it into a short human-readable body (a single, tool-less LLM call — it can only return text, never take an action), and runs the result through a deterministic gate (fixed section headings, size cap, no raw HTML or off-repo links) before publishing. This step is best-effort and forward-only — a failure never blocks the release, and pre-existing tags from before this feature are not backfilled.
9. If you are on a feature branch (any branch but the default branch, `main` and `develop`), it pushes the branch, then creates a GitHub PR titled `Release vX.Y.Z` whose body (`## Changelog` and the new version's section) is passed from a file, so its line breaks are real. Who merges it is one rule: a release you start by hand in autonomous or unattended mode merges the PR immediately, with the method your repository allows (a merge commit when allowed, else squash, else rebase; your repository settings are read, never changed) and pinned to the PR head the release was checked for. If your default branch got new commits after the release branch was made, a squash or rebase merge would ship that code without its changelog entry, so the release stops before merging and tells you to restart it by hand; one you start by hand in guided mode leaves it open for your review (merge it while the branch is up to date with the default branch); a release run by `/shipwright-run` never merges it either, and waits for a person to: the run stops as waiting with the PR's link (the tag stays local, no release page yet). Merge the PR, then re-invoke `/shipwright-run` and choose Resume: the changelog phase runs again, pushes the tag (on the merge commit after a squash or rebase merge), publishes the release page and finishes. A PR closed without a merge ends the release; the run's stop message shows the command that ends the run as failed, and the next run's changelog phase stops and names what the abandoned release left behind (its local tag, release commit and run state) until you remove them.

**Standalone usage:** Yes. You can run `/shipwright-changelog` on any git repository with Conventional Commits, whether or not it was built with Shipwright. It is a self-contained release tool.

---

### 4.9 Deployment -- /shipwright-deploy

**Purpose:** Deploys your application with automatic smoke test verification and rollback support, and applies Supabase database migrations when applicable. Deployment is **profile-driven** -- a *deploy profile* declares the target's shape (auth, environments, smoke test, rollback mechanic) so the same deploy discipline holds across mechanically different platforms.

**Deploy targets -- honest status.** Three deploy profiles ship today, and they are **not** equal in maturity:

| Target | Profile | Status |
|--------|---------|--------|
| **Jelastic** (Infomaniak, Switzerland) | `jelastic` | **Verified** (`confidence: verified`) -- the full end-to-end implementation, and the only target the `/shipwright-deploy` flow is actually exercised against. |
| **Vercel** | `vercel` | **Declarative stub** (`confidence: documented`) -- the profile captures the atomic-immutable deploy + deploy-ID rollback mechanic, but the executable flow is not implemented. |
| **Compose-VPS** | `compose-vps` | **Declarative stub** (`confidence: documented`) -- captures the image-tag rollback mechanic; executable flow not implemented. |

The two stubs exist to keep the deploy-profile schema honest across genuinely different rollback mechanics -- they are a design contract, not a shippable path. **In practice, deploying today means deploying to Jelastic.** Adding a real target means implementing the executable flow behind its profile (3-step checklist in `plugins/shipwright-deploy/skills/deploy/references/rollback-discipline.md`). The rest of this section describes the **Jelastic reference flow**.

**Command & Arguments:**

```
/shipwright-deploy                  # deploy to DEV (automatic, no confirmation)
/shipwright-deploy --prod           # deploy to PROD (requires confirmation)
/shipwright-deploy --rollback       # restore PROD from last backup clone
```

**What it needs (Jelastic):**

- `JELASTIC_TOKEN` environment variable (Jelastic API access)
- Optionally: `SUPABASE_ACCESS_TOKEN` (if your project uses Supabase migrations)
- A git repository with a configured remote
- Stack profile environment variables validated by the deploy phase

**What it produces:**

- A deployed application at `dev-{project}.jpc.infomaniak.com` (DEV) or `{project}.jpc.infomaniak.com` (PROD)
- Smoke test verification confirming the deployment is live
- For PROD: a backup clone of the environment before deployment (rollback point)
- Applied database migrations (if Supabase migration files exist)
- Updated `.shipwright/agent_docs/conventions.md` with deployment learnings (when infra gotchas or config quirks discovered)

**How it works (the Jelastic reference flow):**

1. Validates credentials and required environment variables. Missing variables are flagged, and you are prompted to set them before continuing.
2. If Supabase migration files exist in `supabase/migrations/`, they are applied. For DEV, this happens automatically. For PROD, a dry-run is shown first and you must explicitly confirm before applying. Destructive changes always require confirmation regardless of target.
3. For PROD deployments, a full clone of the production environment is created as a safety net before any changes are made. You must confirm the deployment explicitly.
4. Deploys via the Jelastic VCS Update API, pulling the latest code from your git remote.
5. Runs a smoke test against the deployed URL. It keeps asking until the app answers or until the deadline runs out, and **the deadline belongs to the target** -- it comes from that target's deploy profile (`poll_interval_seconds` / `max_wait_seconds`; 5s and 60s for Jelastic). An application that needs fifteen seconds to start is not a failed release.
6. If the smoke test passes, the phase is marked complete. If it fails, automatic rollback kicks in.

**DEV vs. PROD -- the key difference:** DEV deployments are fully automatic with no confirmation required and use git-based rollback on failure (reverting to the last known good tag). PROD deployments require explicit user confirmation, create a backup clone beforehand, and restore from that clone if anything goes wrong. You can also trigger a manual rollback at any time with `--rollback`, which lists available backup clones and lets you choose which one to restore.

**What a rollback promises.** Going back to a named version actually sends that version to the target -- it does not simply redeploy whatever is currently at the top of your branch -- and it reports success only for a version the request really carried. Where the target can be asked which version it is now running, the answer is passed on: confirmed, or *unconfirmed* in those words, never a confident claim the target never made.

Before restoring old code, it checks whether your **stored data has already moved on**. If database migrations exist that the older version does not know about, the rollback stops and tells you which ones, along with what that target's profile says about data (for Jelastic: down-migrations). Restoring code into a database it was never written for is a worse outcome than a paused rollback, so continuing is a deliberate choice you make, not a default.

And if the rollback itself fails after it has begun changing the target, it says so in plain words -- that neither the new nor the old version is confirmed running, what it last tried, what that returned, and what it had already changed -- then stops rather than continuing unattended. This is deliberately distinct from a rollback that was refused before the target was touched, which changes nothing and says that too. The worst case is not that a rollback fails; it is that nobody notices.

**Universal rollback discipline.** Whatever the target, three patterns hold -- revertable deploys, recorded provenance, documented procedure. They are encoded in the deploy-profile schema (`shared/profiles/deploy-profile.schema.json`; the profiles themselves live in `shared/profiles/deploy/`), so any new target is forced to declare how it satisfies each one. `validate_deploy_profile.py` enforces both the JSON-Schema structure and a layer of cross-field semantic checks. See `plugins/shipwright-deploy/skills/deploy/references/rollback-discipline.md` for the per-pattern mapping across Jelastic / Vercel / Compose-VPS and the 3-step checklist to add a new target.

**Standalone usage:** Yes. You can run `/shipwright-deploy` independently to deploy any project configured for Jelastic. It validates its own prerequisites and does not depend on prior pipeline phases, though it works best after testing has passed.

---

### 4.10 Compliance -- /shipwright-compliance

> **Out-of-band skill, not a pipeline phase.** Compliance is **not** part of `PIPELINE_STEPS`. Instead, it has two surfaces (below), both run **outside** the orchestrator state machine.

**Purpose.** `/shipwright-compliance` has two surfaces:

1. **Auto-background compliance-doc generation** (non-blocking side-effect after every phase completion). The orchestrator calls `update_compliance.py --phase <name>` after each pipeline phase as a fire-and-forget subprocess; no user interaction, no blocking. Produces the same five reports (dashboard, RTM, test-evidence, change-history, SBOM) described below.
2. **On-demand detective audit** (new). `/shipwright-compliance` invoked by a user runs `run_audit.py`, a cross-artifact consistency scan that catches drift the preventive Canon gate and reactive Phase-Quality Stop hook don't see (config ↔ event coherence, content rot in compliance docs, reverse-direction git-log scans, scope-to-doc heuristics, FR-vs-event evidence checks).

Together with preventive Canon and reactive Phase-Quality, it's a three-layer quality net; see `docs/hooks-and-pipeline.md → shipwright-compliance` for the table.

**Command & Arguments:**

```
/shipwright-compliance                          # full detective audit + report
/shipwright-compliance --fix                    # also regenerate stale compliance docs (Group E)
/shipwright-compliance --only C,F,E             # restrict to specific check groups
/shipwright-compliance --format json            # JSON output only
```

**What the detective audit checks** (10 groups):

- **A:** Artifact presence + path integrity. `npm run`, `uv run`, `make` commands in READMEs resolve; markdown links resolve; config path fields point to real files. The composite handler also runs **A5** (CI security-workflow integrity) so `.github/workflows/security.yml` parity drift surfaces here.
- **B:** Config ↔ config ↔ event-log coherence. `project_config.splits[]` matches `.shipwright/planning/NN-*/`; build section test files exist; commits on main have matching `work_completed` events; **B7** reverse-direction git-log scan catches commits without events.
- **C:** Planning internal coherence (preventive re-run): every spec FR appears in a plan section, plan section IDs valid, section manifest ↔ files.
- **D:** Implementation evidence. Every FR has at least one `work_completed` event (D5 flags a feature/change with neither an FR nor `spec_impact=none` — advisory: it shows a suggested fix command but does not fail the audit), every built section has `test_count > 0`. **D-orphan** flags a `@FR` test tag that names a removed/unresolvable FR (MEDIUM hygiene once confirmed orphaned; a merely possible orphan or an invalid tag is LOW; a `## FR-Fold-Map` entry can rescue it — see Section 4.6). **D-layer** flags an FR still missing an executed-passing test in a layer its spec requires.
- **E:** Compliance-doc content staleness. Regenerate each doc in memory, strip volatile `Generated:` header, byte-compare against disk. Strictly deeper than Phase-Quality's mtime checks. A **snapshot-provenance audit** widens coverage to the 8 tracked compliance + agent-doc MDs and walks worktree branch lineage via `find_snapshot_commit` so post-merge state stays clean.
- **F:** ADR structural integrity (preventive re-run F1–F3): unique sequential IDs, valid status enum, supersession refs exist. **F4–F7 doc-hygiene detectors** on top: F4 flags ADRs > 60 lines without a `**Details:** [spec-folder link](...)`; F5 reconciles every decision-drop declaring `architecture_impact` against the *text* of `architecture.md` (the same content oracle the F11 `check_architecture_documented` finalize gate uses); F6 caps `CLAUDE.md` at 200 lines; F7 flags > 5 inline `Iterate X (ADR-N)` annotations leaking into CLAUDE.md.
- **G:** Agent-docs freshness vs. git activity. Conventional-commit scope ↔ architecture.md substring match (with stoplist/alias map), ADR-ID references in commit bodies vs. decision_log.
- **H:** Bloat-policy detective audit. Walks the codebase against `shipwright_bloat_baseline.json`, flags new crossings of the 300-line source / 400-line runtime-prompt budgets, and surfaces ratchets (existing entries that grew past their frozen `current` value). New crossings render as `info` triage items; ratchets, and files a change newly pushes over the limit without a baseline entry, are blocked at commit by the pre-commit hook (see Chapter 9 → Bloat anti-ratchet), so what H still finds as unlisted predates the rule or went past the hook.
- **I:** Requirement hygiene vs `shared/fr-authoring.md`. Flags FR names and descriptions carrying implementation detail (file paths, ADR numbers, HTTP verbs, code symbols), rows that only describe a change to another FR (fold candidates), duplicate/reused FR IDs, criteria that exist but are not in the prescribed `(E) Given ... when ... then ...` shape (**I7**, §3b), a `/shipwright-adopt` `TBD` acceptance-criteria placeholder open 90+ days (**I8**, read from git history, no stamped state), and a requirement whose recorded changes never co-occur with a decision-drop / ADR run_id (**I9**, "Rewritability" — REQ3.04c M7; a proxy, not a text link, since neither the FR catalog nor the decision-drop schema carries a direct field for it — see `shared/scripts/lib/rewritability_links.py`), and a requirement whose criteria fall into two or more groups (of at least three criteria each) that share no test, file or wording, i.e. one that can still be split (**I10**, §3c, with the evidence behind each group; it also reports how many FRs have "no evidence" or could not be read, rather than guess or read clean; the same list from `shared/scripts/tools/fr_cluster_report.py`; the cut itself is `shared/scripts/tools/fr_split.py`, a dry run first, which moves the criteria, re-points their test tags, records each move in a `## AC-Move-Map` table and refuses on any lost, doubled or reworded criterion). I1-I3, I6-I10 are **advisory** — reported with counts but never changing the audit verdict, so a spec with legacy prose can clean up gradually without reddening CI. I4 (duplicate FR ID) and I5 (malformed `Basis`) fail for real. **A row a running iterate itself adds or edits is held to I1/I2/I7 for real**, though: the non-dodgeable F11 gate `check_fr_hygiene_on_touched_rows` recomputes which FR rows a run's diff touched and blocks finalization on a hit — narrower than making the advisory checks blocking everywhere, and it does not reach untouched legacy rows (`docs/hooks-and-pipeline.md`). **I11** (advisory) routes an FR whose acceptance criteria drift away from it, found by wording alone: a group of criteria that repeat terms the requirement's own name and description never use. One I11 entry per FR (an FR that I10 also names carries both evidences; I10 still lists its own); information for a reader, never a verdict. A model then reads what the criteria of the requirements a change touches are about: `uv run shared/scripts/tools/ac_drift_review.py --project-root . --changed-since <base> [--fr FR-xx] [--emit-triage]` makes two isolated Sonnet calls per reading (the criteria alone, then a comparison with the requirement, its capability and the non-goals), checks every answer in code and files one low-severity information card per requirement only when a second, independent reading names the same theme. `/shipwright-iterate` runs it at F1 on every change (advisory, never blocks).
- **P:** Intent pyramid coherence (advisory, never fails the audit). Reads `.shipwright/planning/intent.md` (the human-owned purpose, capabilities and key scenarios) against the AI side: every live FR names exactly one existing capability (**P1**), every capability has at least one FR (**P2**) and at least one scenario through the `## Scenario paths` table (**P3**), and every path names real FRs (**P4**) and real scenarios (**P5**). **P6** only reports counts and the longest sentence; there is no size rule. A repo without `intent.md` reports "not applicable". Whether a human really confirmed an element is a separate rule: the iterate F11 gate `check_intent_confirmation` reds any `confirmed` element that has no hook-written record from an AskUserQuestion dialog (`.shipwright/intent-confirmations.d/`), and the constitution rule `never-intent-self-confirm` is enforced by that hook. It is tamper-evident, not tamper-proof, and it is unavailable under Codex (elements stay `assumption`).

> **Detective-only tagging.** Every Group F4–F7, Group H and Group I finding is tagged `SOURCE_DETECTIVE_ONLY` so the audit report distinguishes them from preventive re-runs of F1–F3 / C / B3 / B6. An on-demand run (`/shipwright-compliance`, `run_audit.py`) reports and writes its own local audit record only; backlog convergence into `.shipwright/triage.jsonl` (source `compliance`, auto-dismiss when drift resolves) happens solely under delivered-merge or verified-release authority — see "Compliance backlog lifecycle authority" in `docs/hooks-and-pipeline.md`.

**What it needs (detective audit):**
- `shipwright_events.jsonl`: primary event source.
- `.shipwright/planning/*/spec.md` and `.shipwright/planning/*/plan.md`: FR definitions + section manifests.
- `.shipwright/agent_docs/decision_log.md`: ADRs.
- `.shipwright/compliance/` docs (for Group E staleness comparison).
- A git repo (Group B7 reverse-direction scan, Group G git-log activity).

**What it produces (detective audit):**
- `.shipwright/compliance/audit-report.md`: human-readable report that opens with one result sentence and the plain questions the audit asks (one row per group), then the failures as found / why it matters / fix (the suggested `/shipwright-iterate` command), advisories with their fix, the passes folded, and everything that did not run as one folded line. A failed check is never folded.
- `.shipwright/compliance/audit-report.json`: structured payload (also emitted on stdout); every finding carries a `source` field (`detective-only` or `preventive-rerun`). Both reports are transient/gitignored, so the gitignore canon covers them in every adopted repo.
- `shipwright_compliance_config.json` → `last_audit`: the audit's own run record (`ran_at`, `verdict`, `scope`, `checks`). Unlike the two reports it is **tracked**, which is what lets every compliance document say when the cross-check last happened — see *Freshness disclosure* below. A `--only` run records its group letters as the scope, so a partial audit can never be read as a full cross-check. Recording is best-effort: it never changes the audit's exit code, and a config it cannot parse is reported and left untouched rather than overwritten.

**Freshness disclosure — "when was this last checked?"** The detective audit is deliberately **on demand**: it has no schedule, no CI trigger and no hook, because a check nobody asked for produces warnings nobody wants. The cost of that choice is that in a project where nobody thinks of it for months, divergence accumulates while the evidence documents look unchanged and trustworthy the whole time. So the documents disclose the date instead of hiding it. Every evidence document carries the answer as the third line of its provenance header — beside *when* it was generated and *which state* it describes (card `trg-4d5b6a56`), the `Consistency-audit:` line says whether anything ever checked that the state named there matches reality: `Consistency-audit: last run 2026-07-15 (12 days earlier) — PASS`, or simply `Consistency-audit: never run`. Once a release has run its own audit, that record leads instead: `Consistency-audit: Audit for release v0.38.0 (base abc1234), ran 2026-12-04: 3 open findings` (`, unverified` is added when the audit did not run, did not complete or found different findings than expected), with the on-demand runs as a second clause (`; on demand: …`). A release audit never stops the release: a failed or unfinished one leaves a triage card and the unverified marker. The release audit runs before the release commit, so a release's own documents name its own audit. The record is committed with the release in `.shipwright/compliance/release-audit.json`. After the commit the audit runs again and compares its findings with the first run. A difference does not stop the tag. It marks the record unverified, and the next release's documents say "previous release audit unverified". The post-commit record is carried into the committed file by the next release or the next documents-only refresh PR. The record exists only in the checkout that cut the release and only if that release's tag proves the audited commit is the release and the tag's commit is on the default branch (a release still in an open or closed PR never counts). The check reads `origin/<default>` as this clone last saw it, so fetch first; a repository whose default branch is not `main` needs `git remote set-head origin -a`; a skipped record is lost (the next release's own record overwrites it), not delayed: the tag is on it, or it was moved onto the merge commit and the tag's own message (`Release vN (squash merge of the release commit …)`) names the audited commit, which survives a deleted worktree. A repository that signs its tags (`tag.gpgSign` / `forceSignAnnotated`) gets the signature block appended to the tag message, so that proof does not match and the record is skipped (fail-safe); the other two proofs still apply. A machine other than the one that cut the release carries nothing, an aborted or re-cut release is not carried, and a failed local write only prints `release audit record not written`. The dashboard's **Consistency Audit** section then states it in full; the check counts appear for the on-demand runs. Ages are measured against the document's own event-pinned generation reference, never the wall clock, so regenerating a document twice yields byte-identical output. A partial (`--only`) run never displaces the last whole-project check — the documents lead with "last full run …" and report the partial one alongside it — and a record that is present but damaged reads as *unknown*, never as "never run", because that would assert something the project cannot know. After every audit `/shipwright-compliance` regenerates all five markdown documents (Step 2b) so the answer it just recorded is visible immediately. The point is not to nag: it turns *possibly-never-checked* into *visibly-not-checked-since*, so a reader can weigh the evidence for themselves.

**What the auto-background generator produces:**
- `.shipwright/compliance/dashboard.md` -- Start-here overview. It **opens with a Control Verdict + Control Grade (A--F) block**: a plain-language verdict plus a deterministic, importance-weighted control-posture grade computed by `lib/control_grade.py`. The scoring follows **OpenSSF Scorecard's** published methodology -- a weighted average over the *measurable* dimensions, where a not-applicable dimension is **excluded from the denominator** (Scorecard's `-1` "inconclusive" convention) rather than scored 0, and an all-N/A repo renders **"Not Gradeable"** instead of an unearned `F`. Each of the seven dimensions names -- in its **Anchor** column -- the recognized **open** standard it follows (no commercial-vendor tool is cited; the plain-language map of *what each dimension checks* and *what each standard is* lives in the table below), and a `Verified from:` line stamps the event log + commit range so the grade is reproducible (the same scorer later powers the public repo-grader). **The headline can never outrun the weakest control:** the verdict is held below "A — full control" whenever a load-bearing pillar is *expected but unmeasured* (e.g. the CI security gate isn't running) or outright broken — so a green headline can never mask a control that has gone dark, while the per-dimension table keeps the full detail. **Workload composition is deliberately grade-neutral:** the *mix* of feature vs. maintenance/hardening work does not affect the grade — a repo doing correct, honest maintenance (few new FR tags) is fully in control. "Control" is *is every requirement's state known and current, and is every change honestly attributed*, not *what fraction of recent work happened to be features*; that traceability control is carried by requirement coverage and change reconciliation (both composition-independent) and enforced structurally by the fail-closed FR-gate at write time, never by the recent FR-tagging *rate*. The **change-reconciliation** dimension is measurable from the per-FR impact map (`fr_impact`, documented under the traceability matrix below): it scores the share of behavior-affected requirements that have been re-verified since they were last touched, and is age-neutral -- an old but re-verified change is fully reconciled, while a behavior change left unverified is the gap it surfaces. The **security** dimension is lit from the **CI gate**, not a local re-scan: a producer (`refresh_ci_security.py`) pulls the latest `security.yml` run's `findings.json` and writes a tracked, **public-safe** summary (`.shipwright/compliance/ci-security.json` -- scan date, findings-by-severity, critical-gate pass/fail, and the accepted-via-`.trivyignore` register with expiry; counts + verdict only, no finding detail), rendered as a **CI Security** section below the grade block. Open high/critical from that summary feed the dimension; when no trustworthy CI summary has been ingested it stays **n/a** rather than reading the stale, FP-laden local `securityreports/` as a false CRITICAL (this is also what surfaces security on repos -- e.g. the WebUI -- that keep no local scan reports). The block renders for both adopted and greenfield projects. Then quality indicators, project velocity, and links. Two readability fixes ride along: the **"All unit tests passing" headline reads the latest *full* suite** (not the last event -- often a doc commit -- so a real suite total like `3473/3473` is shown, never a misleading `0/0`), and a **Consistency Audit summary is inlined** rather than linking the gitignored `audit-report.md` (which 404s on public GitHub) — rendered from the tracked `last_audit` record, so it reads identically on a developer's machine, in CI and on the public repo, and names when the cross-check last ran or states plainly that it never has. Mode-aware: adopted projects (`run_config.adoption` set) render `Pipeline phases completed: n/a (adopted)` instead of a fake `1/7 WARN` and hide the structurally-N/A `Work events (build)` + `All sections reviewed` rows. Every WARN row carries a 4th `Why warn?` column with a one-line diagnostic pointer (`"X failing — see test-evidence.md"`, `"see sbom.md"`, ...). A `Triage open` indicator surfaces the count of open items in `.shipwright/triage.jsonl` (signal severities prominent, info-severity shown in parens, `"3 open (1 info)"`) so the inbox status lives on the compliance home page. A **`Recent changes traced to an FR`** indicator shows the share of the most recent changes that carry an FR tag -- **informational only**: it makes the feature-vs-maintenance mix visible but never WARNs and never affects the grade (composition is work type, not control). (This measures genuine FR-linkage; the requirement-traceability grade dimension credits both FR-linked and explicitly-classified no-FR work -- see below.) **Bloat column:** the per-phase quality matrix carries a Bloat indicator sourced from `shipwright_bloat_baseline.json`: green when no entry's measured LOC exceeds its frozen `current`, WARN when any file ratcheted past its limit, with a one-click pointer to the Group H detective audit.

  **The seven Control-Grade dimensions — in plain language.** Each row's *Anchor* in the dashboard names the open standard in parentheses; this table says what the dimension checks and what that standard actually is (so a non-expert knows exactly what to search for):

  | Dimension (weight) | What it checks — in plain words | Open standard it follows |
  |---|---|---|
  | Requirement traceability (25%) | Every requirement is linked to the work and tests that implement & verify it | **ISO/IEC/IEEE 29148** — the requirements-engineering standard that mandates bidirectional requirement→verification traceability |
  | Test health (20%) | The latest *full* test suite is green (high pass-rate), moderated by **diff-coverage** — when the *changed* lines are under-tested (below the 80% threshold) the dimension takes a WARN and a moderate score reduction, so a green-but-untested change still counts against you (it never hard-caps the grade to F — that stays a suite collapse) | **OpenSSF Scorecard** — the Linux-Foundation open project-health scorer this whole grade is modeled on (its automated-tests check) |
  | Change traceability (15%) | Every change links back to a commit, ADR or test run — you can see where it came from | **SLSA** — tamper-evident build & change provenance |
  | Change reconciliation (15%) | When a requirement's behaviour changes, it gets re-verified — *age is never penalised* | **ISO/IEC/IEEE 12207** — the software-life-cycle standard that requires changed items to be re-verified |
  | Security (10%) | No open high/critical vulnerabilities (read from the CI security gate) | **NIST SSDF** (SP 800-218) — secure-development practices, incl. addressing known vulnerabilities |
  | Size / maintainability (10%) | Code isn't growing unchecked (size / bloat discipline) | **ISO/IEC 25010** — the software-product-quality model that defines *maintainability* |
  | Dependency hygiene (5%) | Dependency licences are resolved and there are no copyleft surprises | **OWASP** — vulnerable/outdated-components risk (Top-10 A06) |

- `.shipwright/compliance/traceability-matrix.md` -- Every requirement mapped to the work events that verify it, on one short page. The first line is a plain verdict ("18 of 24 requirements are tested and current; 6 need attention: ..."); gaps come first under **Needs attention**; then ONE table grouped by capability (the CAP of the FR table's `Capability` column, named from `intent.md`) with each requirement as a title only (its `Name`, at most 80 characters) and four columns: **Status** (one plain phrase: *Tested*, *Tested, but no end-to-end test tagged to it*, *Needs re-verification*, *Never verified*, *Work recorded, no test run*, or *Open finding* with a link to the inbox card), **Tests passing** (`passed/total` of the latest run that executed tests), **Last verified** (that run's date -- age is informational, *not* a penalty; the `iter` token links to the event's row) and **Scenario** (the key scenarios whose `## Scenario paths` row names the requirement). There is no second "covered" signal next to a layer glyph: the traceability manifest's layer coverage is folded into the status (a required layer with no tagged test is named; tagged tests that merely have no recorded run are not a gap). The **Verification Timeline** below is folded per requirement into a `<details>` block with its newest 10 events (older ones stay in the event log); commits link to their diff on the repository host. An open triage card carrying `frId == row.fr_id` overrides the tested state with `Open finding → [trg-XXX](../agent_docs/triage_inbox.md#trg-XXX)`; "needs re-verification" is reconciliation-driven (behavior changed without a later test run), never age-based. **FR-mapping discipline:** every iterate change is *traced* -- it either names the FR(s) it touches (`affected_frs`) or is classified as an explicit no-FR change (a recognized `change_type` of `docs`/`tooling`/`compliance`/`infra` plus a one-line reason). The fail-closed finalize verifier blocks a **behavior-affecting** change (one that declares `spec_impact` of add/modify/remove) that names no FR -- the no-FR path is reserved for behavior-preserving work, so a real behavior change can never dodge requirement linkage. **A behavior-affecting, FR-linked change must also carry test evidence** (`tests.total > 0`) **or state why it cannot** (a one-line `no_tests_reason`) -- the same fail-closed gate closes the write-time hole where an FR was linked but never actually re-verified; minting a new requirement (`new_frs`) is always held to this, even inside an otherwise behavior-preserving event. The requirement-traceability grade dimension credits both forms (FR-linked and satisfied no-FR), since each represents a change consciously mapped to a requirement decision; FR coverage itself is all-time (a requirement untouched recently is under control, not a gap -- re-verification under change is the separate reconciliation signal). **Per-FR impact (`fr_impact`):** a `work_completed` event may carry an `fr_impact` map (`{FR-id: add|modify|remove|none}`) recording how each FR it touches was affected -- `add`/`modify`/`remove` are behavior-affecting, `none` is referenced-but-preserving. The change-reconciliation grade dimension reads it: a requirement whose behavior was changed counts as *reconciled* once a later-or-same test run re-verifies it, and as needing re-verification otherwise. Events that predate the map fall back to the event-level `spec_impact` applied to their `affected_frs`. The RTM's **"Needs re-verification"** status reads the *same* `_reconciliation` helper this grade dimension consumes, so the matrix and the grade can never disagree -- and both are **age-neutral**: an old change that was re-verified stays reconciled forever, while only an unverified behavior change is surfaced as a gap.
- `.shipwright/compliance/test-evidence.md` -- Test results across unit / integration / pgTAP / smoke / E2E / consistency / visual, with pass/fail counts and skip reasons. **Since intent pyramid U6a2** the per-event `## Test Progression` table is gone (the RTM carries the folded per-requirement history): the report holds `## Summary`, `## Per-Requirement Drill-down` (one row per requirement: the RTM's own status, tests passing, a skip-aware Result, the unit / integration / e2e layer state from the traceability manifest, the event count linking to the requirement's row in the RTM, and a Last verified link; shown only when work events are recorded), `## Full Suite Runs` (Integration + pgTAP alongside Unit + E2E, sourced from the `layers.integration` and `layers.pgtap` keys on test_run events) and the code-review evidence. When no `test_run` events exist, `## Full Suite Runs` is synthesized from the per-iterate **unit** results of **real full suites only** (runs reaching half of the largest run seen; subset runs and zero-test events are left out) and notes that the other layer columns are unavailable (breakdown absent, not tests failing). The file keeps its path and its provenance header on purpose: the Command Center WebUI lists it and several verifiers read the header. **Triage producer:** one `source="test-evidence"` triage item per failing layer in the latest test_run event, dedupKey `test-fail:<layer>`, severity layer-based (high for e2e/integration/pgtap, low for unit), `eventId` cross-link to the originating test_run, `launchPayload` carries `/shipwright-iterate --type bug`. Auto-dismisses layers that go green.
- `.shipwright/compliance/change-history.md` -- A short pointer: total commits and the AI attribution rows. The change history itself is the dashboard block "Change activity" (changes per capability, last 30 days and all time, and the AI share) and `CHANGELOG.md`.
- `.shipwright/compliance/sbom.md` -- Software Bill of Materials: a summary of at most 10 lines (package and license counts, the unresolved and copyleft licenses as action items) and the full package table folded below; every package appears once per version. `sbom.cdx.json` beside it is the same inventory as CycloneDX JSON (local, not committed). **Triage producer:** when a workspace manifest (`package.json` / `pyproject.toml`) carries packages whose licenses can't be resolved from `package-lock.json` / `importlib.metadata`, one `source="sbom"` triage item per workspace lands in `.shipwright/triage.jsonl` with `dedupKey="sbom:undeclared:<manifest-rel-path>"`, the top-20 offenders in the body, and a copy-pasteable `launchPayload` (`cd <workspace> && npm install` / `uv sync`, then re-run `update_compliance.py`). Auto-resolves on the next clean run.

**How the detective audit works:**
1. `run_audit.py` loads `audit_config.json` (G2 scope stoplist, alias map, A4 path-field allowlist, B7 exclusions) and `ComplianceData`.
2. Version gate probes every symbol the audit imports. On drift, the audit aborts with exit code 3 and a single message naming every missing / reshaped symbol: no silent coverage loss.
3. Each registered group runs; failures in one group don't take down the others.
4. Group E (per-doc staleness) optionally auto-regenerates the specific stale doc when `--fix` is passed. Other groups never write to the working tree.
5. `audit_report.py` renders Markdown + JSON. stdout always carries the JSON payload with a `written` map pointing at the on-disk artifacts.

**Auto-background mode:** Fires after every `/shipwright-run` phase. If the compliance plugin is missing, the orchestrator **loud-fails** (stderr JSON warning + `compliance_update_failed` event) so a broken install is visible rather than silently skipped.

**Standalone usage:** Yes. You can run `/shipwright-compliance` at any point during or after the pipeline. The detective audit works against whatever data is present: missing inputs surface as skipped findings with a concrete reason rather than fabricating passes.

### 4.11 Triage Inbox (cross-cutting intake)

Pre-backlog buffer for findings emitted by hooks, scans, and audits. Triage and the backlog (`ExternalTask` in [shipwright-webui](https://github.com/svenroth-ai/shipwright-webui)) are separate stores; **promote** is the explicit bridge between them. The inbox is a **launch-surface**, not a finding-mirror; see § 4.11.1 below.

- **Store:** `.shipwright/triage.jsonl`, the **git-tracked SSoT** backlog (per project, append-only with history events). It is committed like `shipwright_events.jsonl`: an explicit `!/.shipwright/triage.jsonl` negation in the canonical gitignore makes it trackable inside the otherwise-ignored `.shipwright/` subtree (only the `.lock` / `.bak` siblings stay ignored). Producers append **per-tree**; iterate finalize **F6** stages it so deltas ship in that iterate's PR; concurrent cross-worktree appends reconcile automatically via the churn resolver (`resolve_churn_conflicts._reconcile_triage` → `churn_merge.dedup_triage_lines` + `validate_triage_text`, with `TRIAGE_LOG` in `CHURN_ALLOWLIST`): a union + exact-line dedup that preserves the intentional `append`+`status` shared `id` without a false dedup warning. The committed `.shipwright/agent_docs/triage_inbox.md` is a pure **derived view** of this log (regenerated by `aggregate_triage.py`), not an independent store. Keys are camelCase because the wire format is shared with the [shipwright-webui](https://github.com/svenroth-ai/shipwright-webui) `ExternalTask` schema; status resolution is last-status-wins by file order, and lines that fail JSON-decode are skipped with a stderr warning. Status enum: `triage` (new) → `promoted` (turned into ExternalTask) / `dismissed` (operator decision) / `snoozed` (defer).
- **Producers:** `audit_phase_quality_on_stop` (Tier-1 FAILs, 24h dedup), `audit_detector.mirror_findings_to_triage` (only from an authoritative delivered-merge or verified-release lifecycle audit; the Stop hook reports branch-local compliance diagnostics but never writes the rolling backlog), `generate_security_report._emit_findings_to_triage` (security-report runs), `performance_check._emit_failures_to_triage` (perf-gate runs), `check_drift._emit_drift_to_triage` and `artifact_sync._emit_drift_to_triage` (drift hooks), and the throttled SessionStart hook `import_github_findings.py` (GitHub action-units, see § 4.11.1 below).
- **Consumer:** the Stop hook `aggregate_triage_on_stop` regenerates `.shipwright/agent_docs/triage_inbox.md`, a local view that is gitignored and never committed, after every iterate finalize. Every open item carries an optional `launchPayload` field; when present, the aggregator renders it inside a fenced markdown code block under the item header, and operators copy that fence into a new Claude session to start the matching run (§ 4.11.1). Rendered output is capped at 50 items per source, sorted by `(severity, originalTs DESC)`.
- **Operate from CLI** (first-class, parallel to the WebUI Triage tab):
  - `uv run shared/scripts/tools/triage_cli.py list`: list open items + their `launchPayload`, followed by any **deferred** items in their own section (id, severity, revisit date, reason, title — no payload fence, since a parked item is explicitly not the one to launch). `--json` emits a versioned v2 envelope — complete `open` and `deferred` arrays (the display cap above is a property of the human surfaces only), plus capped `undeliveredDecisions` / `undeliveredAmends` blocks. Every row always carries `pendingDelivery`, `pendingStatusDelivery`, and `pendingAmendDelivery`: the latter is true only when at least one whole-event-valid amend for a tracked append lacks a canonically equivalent tracked amend. Status and amend delivery remain independent. Version 2 replaced a bare array of open items in iterate-2026-08-01-triage-defer-lifecycle; the later fields are additive and deliberately retain v2 so the existing Command Center consumer stays compatible. The WebUI handoff is to consume the always-present amend boolean and `{count, truncated, ids}` block without overloading the status signal. It is a machine contract, but an unenforced one: the Command Center deep-equals its projection against a **committed snapshot** (`server/src/test/fixtures/triage-union-cli-list.json`) that only a human refreshes via `server/scripts/regen-triage-fixtures.py`. No CI job in either repository re-runs this command, so **any** drift — formatting or a renamed field — is silent until someone regenerates. Treat the contract as a convention, not a gate.
  - `uv run shared/scripts/tools/triage_cli.py show trg-XXXXXXXX [--json]`: fetch one fully resolved card without parsing the whole list.
  - `promote`, `dismiss`, `defer`, `unpark`, `snooze`, and `amend` keep their existing human output by default; adding `--json` emits `{"operation": "…", "item": {…}}` on stdout, including the resolved resulting card state. This is the supported machine-write contract for the Command Center follow-up.
  - Machine failures have stable exit codes: `2` invalid usage/input, `3` status precondition (including a stale CAS decision), `4` unknown item id, `5` uninitialised store, and `6` lock timeout. Error detail remains on stderr.
  - `uv run shared/scripts/tools/triage_cli.py promote trg-XXXXXXXX --task-ref "EXT:linear-ENG-7"`: promote to backlog.
  - `uv run shared/scripts/tools/triage_cli.py dismiss trg-XXXXXXXX --reason notRelevant`: dismiss as false-positive / won't-fix. The human command requires a reason; its Command Center `--json` route also accepts the WebUI's absent/blank reason and records no invented rationale.
  - `uv run shared/scripts/tools/triage_cli.py resolve trg-XXXXXXXX --fixed-by "PR #12" [--reason "note"]`: close a card because its fix shipped. `--fixed-by` names the commit, PR or run that fixed it (stored as `fixRef`, shown by `show`). Works on open and deferred cards. Unlike a dismissal it does not silence the finding: if a producer reports it again on a later commit, a new card is filed. Many producers send no commit, so resolve only once the fix is on the branch they read; otherwise their next run files one new card.
  - `uv run shared/scripts/tools/triage_cli.py defer trg-XXXXXXXX --reason "waiting on upstream" --revisit 2026-09-01`: defer — decided, but deliberately not now (`snoozed`). A reason **and** a revisit date are required. From 00:00 UTC on that date the item is back on the open list by itself, with nothing written to the log; until then the same finding is not recorded a second time, and it still closes automatically if the finding disappears. Already-parked items can be deferred again to correct the date.
  - `uv run shared/scripts/tools/triage_cli.py snooze trg-XXXXXXXX [--reason "waiting on upstream"] [--revisit 2026-09-01] --json`: Command Center-compatible snooze. Its reason and date are optional because the existing WebUI route permits both to be omitted; when a date is supplied it must be a future UTC calendar day, so a successful snooze always remains snoozed. It is intentionally distinct from the stricter human `defer` command.
  - `uv run shared/scripts/tools/triage_cli.py unpark trg-XXXXXXXX --reason "parked by mistake"`: reverse a deferral — back on the open list, revisit date cleared. Refused for anything not currently parked (including a park whose date has already passed, which is open again anyway). Never hand-edit `triage.jsonl`.
  - `uv run shared/scripts/tools/triage_cli.py amend trg-XXXXXXXX [--title T] [--detail D] [--severity S] [--kind K]`: correct an open card's title/detail/severity/kind IN PLACE — the id, status, and audit history are untouched; at least one field is required. A stale or already-decided card is refused atomically (exit 3). Use this instead of dismiss-and-refile when a card's *content* was wrong, not its disposition.
  - The pre-existing `triage_promote.py --id …` tool is unchanged for back-compat; the new `triage_cli.py promote` subcommand delegates to the same library helper (`triage_promote.promote`), so audit-trail shape is byte-identical (only the `by` field differs: `"cli"` vs `"manualPromote"`).
- **Reminders** (`reminders-core`; operator-requested only, never auto-created): `uv run shared/scripts/tools/reminder_cli.py add "Title" --due YYYY-MM-DD --why "..." [--decided D] [--open O] [--command C] [--link LABEL=KIND=REF]`, `list [--all] [--json]`, `show <id> [--json]`, `done <id>`, `snooze <id> --until YYYY-MM-DD`. The store is `.shipwright/reminders.jsonl` (git-ignored, local, always at the main repo root). Text that looks like a secret (keys, tokens, URLs with credentials) is refused. `--json` is never capped. The WebUI must call this CLI and never write the file itself. `due [--on YYYY-MM-DD] [--json]` is the one read for the WebUI: it returns the reminders that are due AND the parked triage entries whose revisit day has come, as `{contractVersion: 1, on, sourceRoot, reminderStore, reminderCorruptLines, triageError, items: [...]}` (`triageError` is null unless the triage side could not be read; the reminders are still returned; `--on D` evaluates today's stored state as of D) where every item has the same fields (`kind`, `id`, `title`, `due`, `why`, `decided`, `open`, `command`, `links`, `severity`; `null` where empty). "Today" is the UTC day. Triage text is redacted in this output because it is mailed. Read-only; an expired park shows every day until acted on. Cross-repo contract: the WebUI (`shipwright-webui`) consumes this JSON, so a shape change needs a WebUI change and a version bump.

Mapping is mechanical: `critical→P0 / high→P1 / medium→P2 / low→P3 / info→P3` for severity; `compliance→compliance / else→engineering` for source domain. Both values are recorded on the triage record as `suggestedPriority` + `suggestedDomain` so the promote step doesn't have to recompute them; the mapping matches the `leadwright` ExternalTask extension (see [`leadwright/docs/specs/phase-1-external-task-extension.md`](https://github.com/svenroth-ai/leadwright)). The full table lives in `shared/scripts/triage.py` (`PRIORITY_FROM_SEVERITY`, `DOMAIN_FROM_SOURCE`) and is exported as the SSoT; tests assert against the imports, not duplicated literals.

#### 4.11.1 Triage as Launch-Surface

A triage item represents **one handling**, not one finding. GitHub already has a per-finding store (Security tab, Dependabot tab, secret-scanning tab); mirroring it 1:1 would flood the operator. Instead, the GitHub producer collapses findings into a small set of **action-units**:

| Source                                | Action-unit dedup key             | Maps to                                                       |
|---------------------------------------|-----------------------------------|---------------------------------------------------------------|
| code-scanning + Dependabot (combined) | `gh-security:{owner}/{repo}`      | `/shipwright-security`                                        |
| secret-scanning                       | `gh-secrets:{owner}/{repo}`       | Manual rotation (no slash command, secret rotation is manual)|
| failed default-branch CI per workflow | `gh-ci:{workflow_id}`             | `/shipwright-iterate --type bug`                              |
| failed hard-gates on an open PR       | `gh-pr-ci:{pr_number}`            | `/shipwright-iterate --type bug` (automerge loop-closing)     |
| shipwright-security prompt-injection (artifact) | `gh-prompt:{owner}/{repo}` | `/shipwright-security` (parallels `gh-security`; separately dismissable, GHAS-independent, sourced from `prompt_risks.json`) |

**Per-finding cards (high/critical).** Besides the roll-up, each critical/high code-scanning (or, without GitHub code scanning, security-scan) finding becomes its own card, `gh-security:{owner}/{repo}:{cs|art}:{rule}:{path}`. It closes itself when the finding is gone and reopens if the finding returns; a card you dismissed by hand stays dismissed. A newer security scan on main triggers the import at the next session start, not only every 6 hours.

**Two ingestion paths for the `gh-security` action-unit:**

- **GHAS API path** (preferred when available): `import_github_findings.py` calls the `code-scanning/alerts` + `dependabot/alerts` GitHub APIs. Requires GitHub Advanced Security on private repos.
- **shipwright-security artifact path** (fallback, fires when `cs_alerts is None`): the importer downloads the latest successful run's `security-scan-results` artifact via `gh run download` and parses `findings.json`. Gated by a freshness window (`SHIPWRIGHT_GITHUB_ARTIFACT_MAX_AGE_DAYS`, default 14d) and only attempted on the default branch. This makes Shipwright work on private repos without paying for GHAS.

Both paths produce the SAME dedup key and `launchPayload` contract; `by_source["gh-security:artifact"]` distinguishes the ingestion path for telemetry. See **[docs/security-ci-setup.md](security-ci-setup.md)** for the choice between paths and the activation procedure.

**Loop-closing for auto-merge (`gh-pr-ci:{pr_number}`).** The `gh-ci` source only watches the **default branch**. Once GitHub-native auto-merge is armed, a hard-gate that goes red on the **open PR** would leave it "armed but waiting" with no visibility. The `gh-pr-ci` source closes that loop: for each non-draft open PR carrying ≥1 failing check (`failure`/`timed_out`/`startup_failure`/`cancelled`/`action_required`), the importer emits one action-unit whose `launchPayload` starts `/shipwright-iterate --type bug`. Draft PRs are excluded (a draft can't be auto-merge-armed). Auto-resolve is **differentiated** (`prChecksResolved` for PR still open with checks green, `prMerged`, or `prClosed`) and is gated by the same symmetry rule as the other sources: if the open-PR list **or any** per-PR check-runs fetch fails, the whole PR-CI source is skipped this run (no emit, no resolve) so a transient network failure never mass-resolves open items.

Each action-unit carries a `launchPayload`: a ready-to-paste block containing the slash command + context + the relevant GitHub URL. The payload is **frozen at first append** (subsequent imports with the same key are deduplicated and the persisted payload is unchanged); live counts in `detail` are best-effort, so operators click through the GitHub URL for current state.

Operator flow has five verbs:

- **Fix now:** open `.shipwright/agent_docs/triage_inbox.md` (or run `triage_cli.py list`), copy the `launchPayload` fence into a new Claude session. The matching slash command auto-fires and the run resolves the item via the existing lifecycle hooks.
- **Promote:** `triage_cli.py promote <id> --task-ref EXT:<ref>` names a backlog task that already exists; the item flips to `promoted`. (Creating the task is the Command Center's job — from the terminal the operator references work that exists.)
- **Fixed:** `triage_cli.py resolve <id> --fixed-by <ref>` once the fix has shipped; records which change fixed it.
- **Dismiss:** `triage_cli.py dismiss <id> --reason <reason>` for false-positives / won't-fix. (Per-finding false-positives are dismissed on GitHub at SARIF level, not in the triage inbox.)
- **Defer:** `triage_cli.py defer <id> --reason <reason> --revisit YYYY-MM-DD` for work that is real but not now; the item flips to `snoozed`, moves into each surface's deferred section instead of disappearing, and returns to the open list by itself on the named day. `triage_cli.py unpark <id> --reason <reason>` reverses it.
- **Amend:** `triage_cli.py amend <id> [--title T] [--detail D] [--severity S] [--kind K]` corrects a card's content in place — id and disposition unchanged — for when the card itself was wrong, not the decision about it.

Legacy producers (phase-quality, drift, compliance, security, performance, F0.5) stay finding-granular; they MAY emit `launch_payload=None` and the renderer falls back to the historical bullet layout. Only the GitHub action-unit emitter populates `launchPayload` today; the WebUI Triage-tab in `shipwright-webui` is a separate implementation in a separate repository that mirrors these helpers' semantics rather than sharing their code, and the two are known to diverge (it permits a defer with neither a reason nor a revisit date, both of which the CLI requires; such a park resolves as parked-but-never-due rather than being silently re-opened). Treat the CLI as the reference, not as a guarantee that both surfaces validate alike.

#### 4.11.2 Triage Producer Contract

Codified in `shared/schemas/triage_item.schema.json`. The schema is
the SSoT for the JSONL wire shape: three
event kinds share `.shipwright/triage.jsonl`: the file header (line 1),
`append` events (one per new triage item), and `status` events (one
per Promote / Dismiss / Park / Un-park).

Required `append` fields: `event`, `id`, `ts`, `originalTs`, `source`,
`severity`, `kind`, `title`, `detail`, `status`, `suggestedPriority`,
`suggestedDomain`.

Optional `append` fields (always persisted, `null` when omitted so
consumers can read without `.get(..., default)`):

| Field           | Purpose                                                                    |
|-----------------|-----------------------------------------------------------------------------|
| `evidencePath`  | Scanner output / log / report backing the item                              |
| `runId`         | Iterate / pipeline run that emitted it                                      |
| `commit`        | Commit SHA observed                                                         |
| `dedupKey`      | Producer-stable id for idempotent re-emit (convention `<producer>:<key>`)   |
| `launchPayload` | Ready-to-paste Fix-now block (§ 4.11.1)                                     |
| `frId`          | FR id this item is rooted in (e.g. `FR-01.05`)                              |
| `suiteId`       | Test-suite identifier, lets the RTM cross-link failing rows                |
| `eventId`       | Back-ref into `shipwright_events.jsonl`                                     |

The three FR / suite / event refs are populated opportunistically by
producers that have the context (the test-evidence emitter does; the
generic drift / phase-quality producers don't). When present, the
compliance RTM renderer links `trg-XXX` to the tracked backlog file
`.shipwright/triage.jsonl`; the aggregator also stamps an HTML anchor
`<a id="trg-XXX"></a>` above each card so the link resolves in plain
markdown (VS Code preview, CommonMark, GitHub) without any WebUI
dependency.

**Inbox render layout.** The aggregator (`aggregate_triage.py`)
partitions open items by severity: `critical / high / medium / low`
render in the existing top section, severity-sorted; `info` items
collapse into a `<details>` block at the end of `triage_inbox.md` so
the surface stays signal-first.

## 5. Stack Profiles

A **stack profile** is a JSON file that defines everything about your technology stack in one place: runtime versions, frontend and backend libraries, UI component library, testing frameworks, deployment target, folder structure, CI pipeline, and architecture rules. The built-in profiles are stored in the Shipwright install (`shared/profiles/`); your own profiles live in `<project>/.shipwright/profiles/` or `~/.shipwright/profiles/` (see below).

When you run `/shipwright-run`, Shipwright infers the correct profile from your project description (or asks you to confirm). Every downstream skill -- project decomposition, planning, build, test, deploy -- reads the profile to make consistent decisions without you repeating configuration.

Six profiles ship out-of-the-box:

| Profile | Layout | When to use |
|---------|--------|-------------|
| `supabase-nextjs` (default) | Single-service Next.js + Supabase | Standard SaaS: Next.js full-stack with Supabase as backend |
| `vite-hono` | Multi-service: Vite (frontend) + Hono (backend) | Split frontend/backend with a separate API server (or any project that wants the Vite dev-experience) |
| `chat-first-json` | Chat on one side, a served pane on the other; Python (FastAPI) + local JSON files; pytest + Playwright; no deploy | Chat-first apps whose data is local JSON (`ux_shape: chat-first`); declares its own dev server (port 3900, `/api/health`) so preview, smoke test and Browser Verify need no npm default |
| `skill-companion-app` | A Claude skill/plugin (desktop app or terminal) with a served HTML board and Python backend as companion, JSON data in a user-owned folder; pytest + Playwright; no deploy | Skill-backed apps; replaces `chat-first-json` for this class; declares its own dev server (port 3911, `/api/health`); see `docs/stack-profiles.md` |
| `python-plugin-monorepo` | Generic Python `uv` project, no web server | Libraries, frameworks and CLIs with no deployable frontend (pytest + ruff, no dev server, no deploy target); the default for any Python-only repo |
| `claude-plugin` | Same Python toolchain, plus architecture rules for plugin projects | Claude Code plugin repositories whose code is Python; adopt picks it when the repo has a `.claude-plugin/` folder |

**Your own profile.** If none of them fits, write one. Shipwright looks for `<name>.json` in `<project>/.shipwright/profiles/` (commit it, so every checkout and iterate worktree sees it), then `~/.shipwright/profiles/` (all your projects), then the built-in ones; the first file found wins, and a broken file is an error, never a silent fallback to another stack. The `/shipwright-project` interview offers custom profiles next to the built-in ones, `/shipwright-adopt --profile <name>` selects one, and results report where the profile came from (`project`, `user` or `bundled`). A profile with the name of a built-in one replaces it and triggers a prominent warning. Locations, how to start from a copy, minimum fields, `schema_version`, and the trust note: [docs/stack-profiles.md](stack-profiles.md).

The `vite-hono` profile uses the multi-service `services: [...]` declaration documented in Section 7.3 (topo-ordered start, `depends_on` between services, partial-failure rollback). Legacy single-service profiles continue to use `dev_server: {...}`. The `python-plugin-monorepo` profile sets `dev_server: null` and `deploy: null`, so `/shipwright-preview` and `/shipwright-deploy` skip cleanly for projects that have nothing to serve or ship. (The `claude-plugin` profile carries the same data. The Shipwright monorepo itself uses `shipwright-monorepo`, a project profile in `.shipwright/profiles/`: a copy of `claude-plugin` plus the rules that name mechanisms found only in that repository. A copy is a custom profile, so it carries no bundled CI or CodeQL defaults.)

**Sibling concept -- Deploy Profiles.** Where stack profiles describe the build-and-run shape of a project, **deploy profiles** describe the deploy-target shape (auth, environments, smoke test, rollback discipline). They live at `shared/profiles/deploy/<target_id>.json`, are validated against `shared/profiles/deploy-profile.schema.json`, and are introduced in Section 4.9. Three reference deploy profiles ship today: `jelastic` (full implementation), `vercel` (declarative stub), `compose-vps` (declarative stub). The validator at `shared/scripts/tools/validate_deploy_profile.py --all` enforces both JSON-Schema structure and a layer of cross-field semantic checks.

### The supabase-nextjs Profile

The default profile ships a modern full-stack setup:

| Layer | Technology | Version |
|-------|-----------|---------|
| Runtime | Node.js, TypeScript | 22.x, ^5.9.3 |
| Frontend | Next.js (App Router), React, Tailwind CSS | ^16.2.0, ^19.2.4, ^4.2.0 |
| State | Zustand | ^5.0.12 |
| UI Components | shadcn/ui (react-hook-form + zod for forms) | ^4.0.0 |
| Backend | Supabase (JS client, CLI, Edge Functions) | ^2.99.3, ^2.82.0 |
| Auth | Supabase Auth (email + OAuth) | Built-in |
| Storage / Realtime | Supabase Storage, Supabase Realtime | Built-in |
| Design System | Untitled UI (for mockups) | -- |
| Unit Testing | Vitest | ^4.1.0 |
| E2E Testing | Playwright | ^1.58.2 |
| Security Scanning | OSS (Semgrep, Trivy, Gitleaks); Aikido optional/legacy | Local CLI; Aikido via Cloud API |
| Linting | ESLint (flat config), typescript-eslint, Prettier | ^10.0.3, ^8.56.0, ^3.8.1 |
| Error Tracking | Sentry | ^10.45.0 (free tier) |
| CI | GitHub Actions | On push + PR |
| Deploy | Jelastic (Infomaniak), standalone output | -- |

### Project Folder Structure

```
src/app/                    Next.js App Router pages
src/components/             React components
src/lib/                    Utility functions
src/hooks/                  Custom React hooks
supabase/migrations/        SQL forward migrations
supabase/migrations/_rollback/  SQL rollback migrations (down.sql)
supabase/functions/         Edge Functions
tests/                      Vitest unit tests
e2e/                        Playwright E2E tests
public/                     Static assets
```

### Key Architecture Rules

The profile enforces these conventions across all pipeline phases:

- Feature modules must not import from other feature modules.
- Supabase clients are created only in `src/lib/supabase/` -- other code imports those helpers (lint rule).
- External API calls go through `lib/api/` -- no `fetch()` in components (lint rule).
- Server Components by default -- `'use client'` only when needed.
- No business logic in API routes -- use Edge Functions.
- All database changes via migrations in `supabase/migrations/`.

### Required Environment Variables

| Variable | Purpose | Required For |
|----------|---------|-------------|
| `NEXT_PUBLIC_SUPABASE_URL` | Supabase project URL | Build |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Supabase anonymous key | Build |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service role key (admin ops) | Build |
| `JELASTIC_TOKEN` | Infomaniak Jelastic API token | Deploy |
| `SUPABASE_ACCESS_TOKEN` | Supabase CLI token for migrations | Deploy (optional) |
| `OPENROUTER_API_KEY` | OpenRouter key for GLM + GPT external review | Plugin (optional) |
| `OPENAI_API_KEY` | Direct OpenAI key for the GPT review arm only | Plugin (optional) |
| `SHIPWRIGHT_REVIEW_GATEWAY_BASE_URL` | https:// base URL of an OpenAI-compatible gateway; when set, external review runs **only** through it (see Option E) | Plugin (optional) |
| `SHIPWRIGHT_REVIEW_GATEWAY_MODEL_1` / `_2`, `SHIPWRIGHT_REVIEW_GATEWAY_KEY_MODEL_1` / `_2` | Model or virtual-key alias and API key for each of the two gateway reviewer slots | Plugin (optional) |
| `SHIPWRIGHT_REVIEW_GATEWAY_HEADER_<NAME>` | Any extra request header, e.g. `..._HEADER_CF_ACCESS_CLIENT_ID` for a WAF (`_` becomes `-`) | Plugin (optional) |
| `AIKIDO_CLIENT_ID` | Aikido Security API client ID | Plugin (optional, legacy; OSS preferred) |
| `AIKIDO_CLIENT_SECRET` | Aikido Security API client secret | Plugin (optional, legacy; OSS preferred) |

### Generated-App DX (Vite-based profiles)

Vite-based profiles (e.g. `vite-hono`) get three drop-in templates from `shared/templates/` baked into newly built projects:

- `vite.config.ts.template`: `defineConfig(({ mode }) => …)` form with a mode-gated slot for dev-only Vite plugins, sensible defaults (sourcemaps, `host: true` for tunnels), and `minify` switched off in dev so the runtime-error overlay shows usable stacks.
- `dev-error-overlay.tsx.template`: React component that listens for `window.error` + `unhandledrejection` and renders a modal in dev mode with the error and stack. Renders `null` in production via `import.meta.env.DEV`.
- `dev-banner.tsx.template`: small fixed-position pill so a dev tab cannot be confused with a prod tab. Customizable label (`<DevBanner label="DEV — staging" />`).

`/shipwright-build` writes these into newly generated apps automatically. `/shipwright-adopt` lists them as opt-in offers in the adoption handoff but never overwrites an existing `vite.config.ts`. Both components are self-contained, with no extra npm dependency beyond React itself.

---

## 6. Configuration

Shipwright works out of the box for the core cycle (project, plan, build). Configuration is only needed for optional features: deployment, external plan review, and security scanning.

### Environment Variables (.env.local)

All environment variables go in your **project's** `.env.local` file. This file is never committed to version control. Variables already set in your OS environment take precedence.

To generate a template with all required and optional variables:

```bash
uv run shared/scripts/validate_env.py --project-root /path/to/your-project --phase all --init
```

This creates `.env.local` with placeholders for build, deploy, and plugin variables. Fill in only the values you need.

### Deployment Setup (Jelastic)

Required for `/shipwright-deploy`. Obtain your token from the Infomaniak Jelastic Dashboard under Settings > Access Tokens, then add to `.env.local`:

```
JELASTIC_TOKEN=your-jelastic-api-token
```

The profile configures two deployment environments: **DEV** (auto-deploy on push to `develop` or `feature/*` branches) and **PROD** (manual deploy from `main`, requires confirmation and pre-deploy snapshot).

### External LLM Review

Shipwright can send artifacts to external LLMs for an independent second opinion, GLM 5.3 always paired with a second identity chosen by `--driver` (required, no default): `claude` pairs it with GPT-6.2 Sol, `codex` pairs it with Opus 5.6 (local Claude CLI, OpenRouter fallback) -- Codex CLI already drives its own subagents, so a second Codex-launched OpenAI call would be a same-vendor rubber stamp. `--driver codex` also applies under Codextender mode (`CODEXTENDER_ACTIVE` set) even though the driving binary is `claude` -- the diff was still authored by a Codex-backed model, so the roster swaps for the same reason. The same CLI -- `shared/scripts/tools/external_review.py` -- runs four review modes; which one fires depends on the phase that triggers it.

| Mode | Trigger | Reviews | Marker file |
|---|---|---|---|
| `--mode plan` | `/shipwright-plan` Step 5 | full implementation plan vs project spec | `external_review_state.json` |
| `--mode iterate` | `/shipwright-iterate` medium+ pre-build | mini-plan vs iterate spec | `external_review_state.json` |
| `--mode architecture` | second call in the same step: `/shipwright-plan` Step 5a, `/shipwright-iterate` Step 3.5 -- both pre-build | architecture brief vs spec | none |
| `--mode code` | `/shipwright-build` Step 6c (default on) and `/shipwright-iterate` medium+ post-build cascade | code diff vs section/iterate spec | `external_code_review_state.json` |

Plan and iterate modes share the same marker file; code mode writes a distinct one so the two gates stay independent. Architecture mode writes none: its verdicts and findings go into the iterate spec's `## Architecture Review` section and the iterate ADR (plan side: `plan.md`'s section plus `decision_log.md`). Not the plan review's row -- that row takes one payload, the first call already fills it, and a second write is silently treated as a marker repair, so findings sent there are discarded. (A separate, internal-only pass asking the same question now runs first -- see below.)

#### The architecture pass: "should this be built at all?"

Every other review judges a change **within** the frame its plan set -- does the diff fulfil the spec, is the plan internally sound, do the claims hold. None asks whether the thing should be built. Measured: an iterate that added roughly 5000 lines of delivery machinery passed three review rounds and 25+ findings without one asking that question; the same two models, given a brief instead of a plan, both rejected it and both independently named a simpler alternative the plan had already discarded.

So the architecture pass is **a second call inside the same review step, not a second step** -- and what makes it work is the **input**, not the prompt wording. A plan carries its own `Alternative approach -- rejected because X`; a reviewer handed that document has been handed the answer. This call reads a short **brief** instead (template: `shared/templates/architecture_brief.md`) listing the options **without** the reasons any were rejected. The CLI refuses `--plan-file` in this mode so the anchoring cannot creep back in unnoticed.

**It runs on every medium+ Branch A of a standalone iterate, on every `/shipwright-plan` Branch A, and in every campaign sub-iterate that reaches Branch A** -- no trigger, no declaration. (The autonomous sub-iterate runner cannot stop to ask an operator, so a `reject` from either reviewer **halts that unit** instead: the run records both verdicts and the recommended alternative in its result, and the campaign prints them at the end for you to decide.) That is deliberate: a trigger the author sets fails first on exactly the changes that most need the question asked. The cost stays low because a change that adds nothing permanent gets a **three-line brief** ("Nothing. This changes machinery that already exists: ..."), which the reviewers confirm in a sentence.

**On a `reject`, the run stops and asks you** -- take the alternative, keep the plan with the reason recorded, or rework and re-review. The reconciliation against the plan's own rejection rationale is written down at that point, which is where the withheld reasoning re-enters the record.

**An internal reviewer asks the same question first, before this external pass.** At medium+ (`/shipwright-iterate` Step 0b) and on every `/shipwright-plan` run (Step 5-int-arch), a separate fresh-context agent (`architecture-internal-reviewer` -- not an extension of `opus-plan-reviewer`) reads the same brief + spec, before Branch A/B/C, and authors the brief this external pass then re-reads rather than writing fresh. Same triage rule, same STOP-and-ask on a declined or disclosed high-severity finding, its own review-record row (`architecture_internal`) on the iterate side. Under a real Codex CLI driver it runs through `codex exec` as its own `architecture_internal` role (high reasoning effort; a Codextender session spawns it normally). In a campaign the sub-iterate runner spawns it (and the internal plan reviewer) itself with `model=opus`; if the spawn is impossible the row is recorded `not_run` and only the external pass runs.

**Provider configuration (same for all four modes):**

**Option A -- OpenRouter (recommended):** One key covers both review models. GLM requests are fail-closed to the configured, code-verified zero-retention endpoint allowlist. The shipped policy permits only `novita` and `together` in the US, sends `provider.only` and `provider.order` in that order, disables fallbacks, denies data collection, and requires ZDR. Reasoning effort is capped to `low` to keep GLM from exhausting its output-token budget on invisible reasoning on large diffs. If neither endpoint is available, the GLM arm is reported unavailable/degraded; Shipwright never widens routing or falls back to Gemini.

```
OPENROUTER_API_KEY=sk-or-your-key
```

**Option B -- Direct OpenAI:** Run only the GPT review arm directly.

```
OPENAI_API_KEY=sk-your-key
```

**Option C -- Skip external review, rely on the internal reviewers:** Leave keys unset. `/shipwright-plan` and medium+ `/shipwright-iterate` will prompt you at Step 5. Both now run the same two internal reviewers first -- `opus-plan-reviewer`, then the separate `architecture-internal-reviewer` (both resolved from `plan_review`) -- before the prompt, so skipping external review still leaves independent passes on record. For `/shipwright-plan`, the mandatory self-review ("2x denken") pass only runs as a last resort if the plan reviewer itself could not run (the architecture pass does not count toward that checkpoint either way). For `/shipwright-iterate`, self-review is unconditional at every complexity regardless of either internal pass's outcome -- both internal arms are additional independent layers, not a trigger or a replacement for it. Either way, the opt-out decision is logged in the decision log / iterate ADR and `external_review_state.json`, so audits still see it. Silent skipping is no longer possible.

**Option D -- Codex CLI instead of a metered GPT key:** If you have a ChatGPT/Codex subscription, the GPT ("openai") reviewer leg can run through the `codex` CLI instead of OpenRouter/direct OpenAI -- flat-cost under your subscription rather than metered per review. Opt in with `external_review.gpt_leg.provider: "codex"` in `shipwright_iterate_config.json` (shared default stays `"api"`, so nothing changes unless you set this). Requires `codex` installed and authenticated (`codex login`); if it's unavailable when a review runs, that pass falls back to Option A/B automatically (and says so in the recorded reason) rather than failing. `codex exec` sends its Codex home's global `AGENTS.md` (your private instructions) along with every question, so this leg never runs in a home that holds one: it uses, in this order, `SHIPWRIGHT_PANEL_CODEX_HOME`, `CODEX_HOME`, a `~/.codex-panel` directory if it exists, else `~/.codex`. If that home has an `AGENTS.md` (or `AGENTS.override.md`) the leg is reported unavailable and the fallback above applies; fix it once by logging in (`codex login` with `CODEX_HOME` pointing at a new, empty directory such as `~/.codex-panel`). Without a private `AGENTS.md` nothing changes. GLM's leg is unaffected either way -- it has no Codex-CLI equivalent and always answers via OpenRouter.

**Option E2 -- an ordered route list that survives a runtime failure:** `provider: "codex"` only falls back when Codex is unavailable *before* the call; if `codex exec` then fails while running (for example the subscription quota is used up), the GPT leg ends in `error`. Set `external_review.gpt_leg.routes` to an ordered list instead, e.g. `["codex", "openrouter"]` (allowed entries: `codex`, `openrouter`, `direct`). The leg tries the routes in order and moves on both when a route is unavailable (not installed, no key) and when it fails while running (nonzero exit, timeout, quota, empty reply). Every skipped or failed route is listed under the leg's `attempts` in the review JSON (with `fallback_reason` when a later route answered), so you can see when a metered route had to step in for the flat-cost one. Without `routes`, `provider` decides exactly as before. The list applies to the GPT leg only (`--driver claude`; `--driver codex` runs the Codex CLI itself and ignores it) and to the `external_review.py` command that every Shipwright skill uses; the onboarding review of `/shipwright-adopt` still follows `provider`.

**Option E -- Your own gateway (Portkey, LiteLLM proxy, Helicone, Azure AI Foundry, ...):** For an org whose LLM traffic must go through a gateway. Set `SHIPWRIGHT_REVIEW_GATEWAY_BASE_URL` (https only; `localhost` is allowed for testing), the two slots' `SHIPWRIGHT_REVIEW_GATEWAY_MODEL_1` / `_KEY_MODEL_1` and `_MODEL_2` / `_KEY_MODEL_2`, and any number of `SHIPWRIGHT_REVIEW_GATEWAY_HEADER_<NAME>` headers (e.g. WAF credentials).

```
SHIPWRIGHT_REVIEW_GATEWAY_BASE_URL=https://gateway.example.com/v1
SHIPWRIGHT_REVIEW_GATEWAY_MODEL_1=reviewer-a
SHIPWRIGHT_REVIEW_GATEWAY_KEY_MODEL_1=vk-...
SHIPWRIGHT_REVIEW_GATEWAY_MODEL_2=reviewer-b
SHIPWRIGHT_REVIEW_GATEWAY_KEY_MODEL_2=vk-...
SHIPWRIGHT_REVIEW_GATEWAY_HEADER_CF_ACCESS_CLIENT_ID=...
```

Your gateway decides which model answers: no model-identity lock and no zero-retention check apply on this route. It is **exclusive and fail-closed** -- once configured, a failing gateway is reported as failed and never falls back to OpenRouter or OpenAI, even when those keys are set. It serves every external-review path (plan, iterate, code, architecture, Adopt's Layer-3 review). The two reviewers are recorded as `model-1` / `model-2` (never as `glm` / `openai`), together with the model the gateway reports as having answered and non-secret route evidence: the gateway scheme and host (never the path), the *names* (never values) of the headers sent, and which token-limit parameter was accepted (`max_completion_tokens`, falling back to `max_tokens` when the gateway rejects it). The result carries `reviewed: false` whenever no reviewer actually answered, so a pass that reviewed nothing is never mistaken for a clean one.

**Code-review-mode defaults (per phase):**

- `/shipwright-build` -- default **on**, running after the internal spec/code/doubt cascade (same as iterate). Opt out per project or per section in `shipwright_build_config.json`:
  ```json
  { "external_code_review": { "enabled": false } }
  ```
- `/shipwright-iterate` -- default **on** for medium+ runs, evaluated on its **own** thresholds (diff > 100 lines, security-sensitive files, or medium+ complexity). It is *not* conditional on the internal `code-reviewer` having fired: chaining the two put both reviews behind a single point of failure, so a run where the internal pass could not happen was excused from the external one too. The two are independent routes to the same guarantee, and at medium+ the F11 gate requires at least one of them to have actually run. Same Branch A/B/C interactive opt-out flow as the mini-plan review. To opt out at the project level: `shipwright_iterate_config.json` -> `external_code_review.enabled: false`. This flag is independent of `external_review.feedback_iterations` -- you can disable plan/iterate-mode reviews while keeping the code-review cascade on, and vice versa.

**Diff exposure warning:** Code-review mode transmits the staged diff to whichever LLM provider is configured. Diffs can contain secrets, customer data, or code under restrictive license/NDA terms more often than markdown plans do. If those risks apply to your project, set `external_code_review.enabled: false` (build and iterate). The diff is written to a private, run-scoped scratch path (outside the repo, resolved by `shared/scripts/tools/review_scratch.py` and removed afterward) -- the same file the internal subagent uses. Earlier versions used a fixed `/tmp/shipwright-review-diff.txt`, which bash and native Python resolve to different files on Windows; this file is what closed that.

**Empty-diff short-circuit:** Code mode skips the API call entirely if the diff file is empty or whitespace-only. The marker records `status: skipped_user_opt_out` with `reason: "empty_diff"`.

**Model identity lock:** The review arms are fixed to `z-ai/glm-5.3` and `openai/gpt-6.2-sol` (or `gpt-6.2-sol` direct). A differing config value or `SHIPWRIGHT_REVIEW_MODEL_<KEY>` override fails before client creation, preventing a model from travelling under the wrong reviewer identity or routing policy.

### Security Scanning

`/shipwright-security` runs **out-of-band** (not as a pipeline phase; see Section 4.7). It supports two backends:

**Option A -- OSS Backend (recommended; local, free, actively maintained):** Install one or more CLI tools on your machine:

- **Semgrep** (SAST): `pip install semgrep` or `brew install semgrep`
- **Trivy** (SCA): `brew install trivy` or download from [GitHub releases](https://github.com/aquasecurity/trivy/releases)
- **Gitleaks** (Secrets): `brew install gitleaks` or download from [GitHub releases](https://github.com/gitleaks/gitleaks/releases)

Each tool is optional -- install at least one to enable the OSS backend. Semgrep and Trivy auto-update their rules/vulnerability databases on every scan.

**Option B -- Aikido Backend (optional, legacy, see Section 4.7 note):** Add your API credentials:

```
AIKIDO_CLIENT_ID=your-client-id
AIKIDO_CLIENT_SECRET=your-client-secret
```

**Backend selection** is automatic, but auto-detection probes **Aikido first**: if `AIKIDO_CLIENT_ID` is set, Aikido is chosen; otherwise it falls back to the OSS tools on PATH. So OSS is the recommended, actively-maintained path and the effective default *when no Aikido credentials are present*: a repo that has both configured will get Aikido (whose API path has not been re-verified end-to-end). To force OSS even with Aikido creds set, use `SHIPWRIGHT_SCANNER_BACKEND=oss` (or the profile's `testing.security.provider`).

`/shipwright-security` only runs when at least one backend is available; if neither is configured it prints setup instructions and stops.

### Performance Budgets

`/shipwright-test` runs a performance budget check when the stack profile sets `testing.performance.enabled: true`, or when the project opts in through `shipwright_test_config.json`. It measures two things:

- **Lighthouse** -- performance score and Largest Contentful Paint (LCP), run through the project's existing Playwright Chromium (no extra browser install).
- **Bundle size** -- total gzipped `*.js` / `*.css` under the build output directory.

Opt in and tune the budgets in `shipwright_test_config.json`:

```json
{
  "performance": {
    "enabled": true,
    "gate": "block",
    "lighthouse": { "min_score": 90, "lcp_max_ms": 2500 },
    "bundle": { "max_kb_gz": 300, "build_output_dir": "dist" }
  }
}
```

Override precedence, most specific wins: `--gate` CLI flag -> `shipwright_test_config.json` -> stack profile -> built-in defaults (`min_score` 85, `lcp_max_ms` 2500, `max_kb_gz` 250, `gate` `warn`). Settings are deep-merged, so a project can override one budget and inherit the rest.

The `gate` decides what a missed budget does: `warn` (default) logs it without blocking the test phase; `block` fails the phase. Start on `warn` and switch to `block` once your budgets are calibrated. The bundle sub-check needs `build_output_dir` set plus a prior production build -- without it the bundle check is skipped while Lighthouse still runs.

### Validating Your Setup

Run the verification script to check that prerequisites and configuration are correct:

```bash
~/shipwright/scripts/verify-setup.sh
```

For per-phase validation (checking only the variables needed for a specific phase):

```bash
uv run shared/scripts/validate_env.py --project-root . --phase build
uv run shared/scripts/validate_env.py --project-root . --phase deploy
uv run shared/scripts/validate_env.py --project-root . --phase all
```

---

## 7. Working with Shipwright

### 7.1 Multi-Split Projects

Large projects are automatically decomposed into **splits** -- independent, shippable chunks of functionality. The `/shipwright-project` phase interviews you about requirements, then groups related features into splits. Each split gets its own spec, plan, and build cycle.

The pipeline loops through splits sequentially: plan split 1, build all its sections, then plan split 2, build its sections, and so on. Testing, changelog, and deployment only run after all splits are complete. Compliance docs are updated as an auto-background side effect of every phase completion, not as an explicit pipeline phase (see Chapter 4.10).

For example, a SaaS app might decompose into:
- **Split 1:** Authentication and user management
- **Split 2:** Core domain features (dashboard, CRUD)
- **Split 3:** Billing and subscription management

Each split is further divided into **sections** -- the smallest unit of implementation. A section maps to a single Conventional Commit.

### 7.2 Iteration Mode

Once your project exists, use `/shipwright-iterate` for fast changes:

```
/shipwright-iterate "Add dark mode toggle"
```

`/shipwright-iterate` reads your existing `CLAUDE.md` and project structure, auto-detects intent (feature, change, or bug), assesses complexity and risk, then runs an adaptive pipeline -- from a quick fix for trivial changes to a structured mini-SDLC with planning, external review, and full testing for medium-complexity work. Large changes get an escape hatch to the full pipeline. This is the intended daily workflow after the initial build. See [Chapter 8](#8-ongoing-development-with-shipwright-iterate) for details.

### 7.3 Using Skills Individually

Every skill works standalone -- you do not always need the full pipeline:

| Command | Use Case |
|---------|----------|
| `/shipwright-project "Build a dashboard"` | Just decompose requirements into specs |
| `/shipwright-plan @spec.md` | Just plan one split from a spec file |
| `/shipwright-build @sections/01-models.md` | Just implement one section |
| `/shipwright-test` | Just run the test suite |
| `/shipwright-preview` | Start local dev server and open in browser |
| `/shipwright-test --design-fidelity` | Run design fidelity check only (code-level mockup vs implementation) |
| `/shipwright-deploy` | Just deploy to Jelastic |
| `/shipwright-changelog` | Just generate changelog and create a PR |
| `/shipwright-security` | Run security scan (out-of-band, not a pipeline phase). OSS backend by default; Aikido optional. |
| `/shipwright-compliance` | Detective cross-artifact audit (flags: `--fix` regenerate stale compliance docs, `--only C,F` restrict to groups, `--format md\|json\|both`). Out-of-band; also fires as auto-background side-effect after every pipeline phase. |

When using skills individually, provide the input artifact (spec file, section file) as an argument. The skill reads what it needs from the project's config files.

> **Note.** `/shipwright-security` and `/shipwright-compliance` are **not** part of the orchestrator pipeline (`PIPELINE_STEPS`). Security runs purely on demand or via CI. Compliance has two surfaces: a non-blocking auto-background doc update after every completed phase **and** an on-demand detective audit you trigger explicitly. See Sections 4.7 and 4.10 for the full mechanics.

**Local Preview.** `/shipwright-preview` starts the development server and shows the URL (e.g., `http://localhost:3000`). Available after at least one build split is complete. The preview uses the `dev_server` configuration from the stack profile -- new stack profiles must define `dev_server.command`, `dev_server.port`, and `dev_server.ready_path` in their profile JSON.

**Multi-service profiles.** Stack profiles can declare a `services: [...]` array instead of `dev_server: {...}` to manage projects with split frontend + backend (Vite+Hono, Next.js+separate API, Rails+Vue, …). Each entry: `{name, command, port, host?, scheme?, ready_path?, ready_timeout_seconds?, depends_on?, primary?}`. Topo order is enforced via `depends_on`; partial-failure rollback kills every started service in reverse. The `primary` flag (or first-declared) determines which service's URL appears as top-level `url` in the dev_server JSON output. See `shared/profiles/vite-hono.json` for a working example. Legacy single-service `dev_server: {...}` profiles continue to work via internal normalization. For projects without a matching profile, `/shipwright-adopt` can also pass an inline `--services-json '<array>'` to `dev_server.py`, derived from the multi-service detector's snapshot output.

### 7.4 Session Recovery and Handoff

Claude Code has a finite context window. Shipwright generates a **session handoff** document (`.shipwright/agent_docs/session_handoff.md`) containing the current phase, split, section, completed work, and next steps.

To resume after a pause or context limit:

1. Start a new Claude Code session (or type `/clear`).
2. Shipwright reads `shipwright_run_config.json` and `.shipwright/agent_docs/session_handoff.md`.
3. The pipeline resumes from where it left off.

All state is file-based -- nothing lives only in memory. You can interrupt at any point, close your editor, and come back later.

### 7.5 The Constitution

The **constitution** (`shared/constitution.md`) defines behavioral boundaries for all Shipwright agents and subagents. It is organized into three tiers:

**ALWAYS (do without asking):**
- Run tests before committing -- tests must pass.
- Generate `down.sql` rollback for every migration.
- Use Conventional Commits (`feat:`, `fix:`, `refactor:`, etc.).
- Use parameterized queries -- never interpolate user input into SQL.
- Validate input at system boundaries.
- Run the self-review checklist before committing (in `/shipwright-iterate` only at trivial and small size).
- Log deviating decisions in `.shipwright/agent_docs/decision_log.md`.
- Keep files under **300 lines (source / tests) / 400 lines (runtime-prompts: `SKILL.md`, `CLAUDE.md`, plugin agents, shared prompts)**, split if larger. The bloat anti-ratchet hard-blocks commits and pull requests that grow an allowlisted entry past its frozen `current`, or that newly push a file over the limit without a baseline entry; files already over and unlisted are advisory and surfaced by the Group H detective audit. Exceptions go through `.shipwright/planning/adr/_template-bloat-exception.md` with mandatory Ousterhout / YAGNI / Chesterton-Fence / Re-Review-Date / Incident-Reference fields. Allowlist / Ratchet / Anti-Ratchet vocabulary lives in `shared/glossary.md`.
- Fix the code, not the test -- never weaken assertions to pass.
- Before trusting a test written for a defect, see it fail without the fix (put the defect back, or remove the call that applies the fix), then restore the fix and see it pass.
- Review before done, in stages: spec-compliance first (a mismatch blocks the rest and is fixed before quality review), then code quality, then -- for changes touching risky ground (stored-data migrations, concurrency, anything hard to undo) -- an adversarial pass that tries to disprove the change. Every finding is fixed, or recorded with the reason it was declined.
- When frontend files change, verify the running UI in a real browser (console errors + a screenshot) before calling the work done -- a missing browser setup is to fix, not grounds to skip the check.
- Test every acceptance criterion at the layer that can actually falsify it: a promise about what a user can do needs an end-to-end test, one about a calculation a unit test, one about who may read a row a database test, one about reachability a smoke test. Testing one layer too low looks like coverage and proves nothing. A criterion with no test is unfinished work -- blocking in a planned project, a tracked follow-up in an adopted one.
- Read state from where it is authoritative, not from the copy nearest to hand. The triage log, the plugin cache and the compliance snapshots are kept per tree or per clone, so a worktree's copy can be behind `main`, ahead of what anyone else sees, or both. When you report such state, say which tree you read it from.
- Check a claim taken from a triage item, decision record or document at its source before relying on it: a suggested fix is a hypothesis and a cited id may not exist.
- Say that something was filed or fixed only after seeing it: a deferral is a triage item that exists before a record names it, and a finding is fixed only when the change is in the diff.

> **The enforcement table in the constitution is a seed; the register is the full answer.**
> `shared/config/constitution_register.md` (generated from `shared/config/conventions.json`)
> says per rule whether a hook, a phase validator, a test or the prose alone enforces it.
> Most rules are instruction only, and the register says so rather than implying otherwise;
> a rule added to the constitution without a register entry fails CI.

**ASK FIRST (require user confirmation):**
- Destructive database operations (`DROP TABLE`, `DROP COLUMN`, `TRUNCATE`).
- Production deployments (always confirm + backup).
- Skipping test layers (must provide a valid reason).
- Overriding phase validation gates (`update-step --force`, which requires `--force-reason "<why>"`, or, in a pipeline run driven by `/shipwright-run`, `single-session-apply --override-reason "<why>"`; the check still runs and its findings plus your reason are recorded in `validation_overrides[]`, so an overridden phase stays distinguishable from one that passed). The agent overrides only on your explicit answer, never because its retries ran out; only a `guided` or `autonomous` run can override — a run with nobody to ask (`unattended`, or no autonomy set) cannot, and a phase's own runner never overrides its own work.
- Continuing after 3 failed fix attempts.
- Phrase questions to the user in plain, functional language a non-senior developer understands -- no unexplained jargon.

**NEVER (hard stops):**
- `rm -rf` on root or home directories (no Shipwright hook checks this; Claude Code's own [critical-path check](https://code.claude.com/docs/en/permission-modes#critical-paths) does, and other agents may not).
- `git push --force` to main/master.
- `git reset --hard`.
- `--no-verify` to bypass pre-commit hooks.
- Never set `confirmed` on an intent element yourself, and never change or remove the status or text of a `confirmed` element in `.shipwright/planning/intent.md` outside the recorded flow; `assumption` elements may be added and reworded freely (they need no record), and an unrecorded `confirmed` is read as `assumption` and reported, never edited (tamper-evident, not tamper-proof).
- `DROP DATABASE`.
- Skip or weaken tests to make them pass.
- Hide a flaky test by skipping it, adding fixed sleeps, or adding or raising retries until it goes green -- find the root cause (waiting for an explicit condition with a timeout is a fix; a runner retry that reports the test as flaky stays visible and is allowed). Only after the 3-attempt debugging limit, delete the test, record what was tried and what it covered (commit body or ADR), and replace it with a deterministic test of the same behaviour where possible.
- Add features beyond spec (YAGNI).
- Hardcode secrets in source code.
- Commit `.env` files.

The most critical rules are also enforced programmatically by hooks (see Chapter 9).

---

## 8. Ongoing Development with /shipwright-iterate

After the initial pipeline completes, ongoing changes use `/shipwright-iterate` -- a complexity-adaptive process that scales from quick fix to structured mini-SDLC, keeping all artifacts in sync.

### Trigger

- **Automatic:** A `UserPromptSubmit` hook detects change intent from user messages and suggests `/shipwright-iterate`
- **Manual:** User calls `/shipwright-iterate` directly with `--type feature|change|bug`

### Complexity-Adaptive Phases

`/shipwright-iterate` assesses each change's complexity and runs only the phases that change needs. This happens in two stages:

1. **Quick Estimate** -- A classifier script analyzes your prompt for scope keywords and risk signals, producing an initial estimate with confidence score. When no scope keyword matches, the default is history-calibrated: the median final complexity of your last finalized iterates instead of a blanket "trivial", so the estimate adapts to each project's reality (`signals.prior_source` reports `keyword`, `history`, or `default`). **That default is capped at `small`.** Reaching `medium` — the first level that asks you for a spec, a mini-plan, an approval and an external review — takes a positive signal: a scope word in your request, a risk flag, a change spanning two planning splits, or the repo scan in step 2. Not simply the absence of one. Without the cap the estimate fed on itself: a change with no scope word was called `medium`, that run then became part of the history the next estimate averaged, and the average never came back down — measured on this repo, 84% of the recorded runs sat at `medium`.

**What you give up when a change lands `small` instead of `medium`:** no written spec, no mini-plan, no approval step, no confidence calibration, no external review by default; and the internal code review is checked at F11 only for a `small` run with a risk flag or a diff over 100 lines (that row may be closed `not_run` with `unavailable`, `delegated-to-orchestrator` or `user-opt-out`; see `verifiers/cascade_trigger.py`); tests run for related files rather than the whole suite; end-to-end checks become conditional instead of automatic; and two finalization checks on this list (surface verification, cross-layer coverage) report "skipped" rather than running. **Integration coverage is the one on this list you do not get out of:** if the change touches shared cross-component machinery, that check recomputes from the actual diff and blocks at every level, including `small` and `trivial` (iterate-2026-08-01-coverage-gate-recompute-order). Clearing it does not require escalating — record the one integration behaviour in the run's own entry. Two other checks likewise never stand down by level: the CI supply-chain acknowledgement, and removal coverage, which from the same change reports an **error** rather than a skip when it cannot run at all (no `--commit`, no resolvable base, collector unavailable) — a removal is never trivial, so a check that cannot answer must say so instead of passing quietly. That is the point of the change — but it is a real reduction, not a free one. The safety net is that anything genuinely large still reaches `medium` through a different door: a scope word in your request, a risk flag, a change spanning two planning splits, or step 2's repo scan — which now inspects the actual changed files, so a change to shared machinery is caught even when your wording never mentions it.
2. **Repo Scout** -- The agent scans the repository (affected files, FRs, split boundaries) to confirm or upgrade the estimate. After this, complexity is locked.

The result is one of four levels:

| Complexity | Criteria | What Runs |
|------------|----------|-----------|
| **Trivial** | 1 FR, 1-2 files, no risk flags | spec update → build → self-review → unit test (`--related`) → finalize |
| **Small** | 1-2 FRs, 3-5 files, or risk flags present | + confirmation question, design text (if UI), mini-plan (features), conditional full review (risk flag or >100 changed lines) |
| **Medium** | 2-4 FRs, 5-10 files, or cross-split | + scoping interview (2-3 Qs), no self-review (independent reviewers replace it), iterate spec file, mini-plan with work breakdown, user approval gate, external LLM review (mini-plan), full code review, **external LLM code-review cascade** (default on, Branch A/B/C opt-out), full test suite, **E2E Verification (author + execute)** |
| **Large** | 4+ FRs, 10+ files, cross-split + risk flags | **Escape hatch** -- recommends switching to the full pipeline |

Users can override complexity (`--complexity medium`) and adjust phases before execution ("skip design", "make it small"). However, safety floors enforced by risk flags cannot be bypassed without explicit acknowledgment.

**Visible web changes require visual approval at every size.** Shipwright captures each affected screen at desktop and phone widths, checks the running browser for console errors, and asks an independent reviewer to judge layout and usability. No visible effect means no layout approval is needed; changed frontend files still need browser evidence. A referenced local HTML mockup, Shipwright screen or Claude Artifact is compared at both widths. An external local file can stay where it is: the session copies the authorized mockup and its assets into the ignored worktree staging area before rendering. Claude Artifacts likewise use an authorized local HTML rendition, without publishing the Artifact. Missing or stale evidence prevents Shipwright from merging; a passing functional test or image similarity score does not replace the review. The advisory GitHub status `Shipwright Visual Review` validates the receipt on each PR head and succeeds without a receipt for nonvisual changes. It checks structure and freshness, not the identity of the reviewer. Auto-Merge stays unchanged. The checked-in workflow pilots only the monorepo. Before piloting WebUI or Leadwright, provision the same verifier and its dependencies at a trusted pinned revision in that repository's base workflow; copying the workflow alone is not enough. Pilot a nonvisual PR and a visibly changed PR with missing and then valid evidence. Before making visual approval required, also establish a trusted reviewer channel whose decision on the exact candidate cannot be supplied by the PR author. Then require the status from its trusted GitHub App and require up-to-date branches, separately in each repository.

### Spec Impact Classification

Every FEATURE, CHANGE and BUG iterate must classify how it changes the requirement spec -- this is the "spec update" step the complexity table lists, and it is **enforced**, not advisory:

- **ADD** -- a new endpoint, page, or user-visible function: a new FR row is appended to `spec.md`.
- **MODIFY** -- an existing FR's behavior changed: its row + acceptance criteria are updated.
- **REMOVE** -- a function was deleted: the FR row moves into a `### Removed Requirements` section (never silently dropped).
- **NONE** -- a behavior-preserving internal refactor: recorded with a one-line justification. A NONE iterate (or one explicitly classified `simplify`) runs the **Simplify sub-mode** below, which guards the "behavior-preserving" claim mechanically.

Two layers enforce it. At finalization both write paths (`record_event.py` and F5b's `finalize_iterate.py`) refuse a feature, change or bug iterate that names no FR and gives no `spec_impact=none` justification plus a closed `spec_impact_reason_code`, and check a no-FR `change_type` label against the files the iterate actually changed; and the F11 verifier fails the run if the iterate's own work touched no `spec.md` without a recorded `spec_impact=none` (measured across the iterate's work up to the recorded commit rather than just the tip commit, so an integration merge at HEAD normally does not hide it; where no trunk base can be corroborated the check falls back to the single commit). The on-demand `/shipwright-compliance` detective audit (Group D, check D5) additionally surfaces any historical feature/change events that landed with no FR linkage. Fixes are not exempt: a fix that restores what the spec already says records `spec_impact=none` with `restores-specified-behavior`. F5b takes the intent from the run's own iterate entry when the event leaves it out, so the rule cannot be skipped by omitting `intent`. The closed codes are `behavior-preserving`, `restores-specified-behavior`, `docs-only`, `tests-only`, `tooling-only`, `infra-only` and `compliance-only`; a `*-only` code next to a no-FR `change_type` must name the same label (`docs-only` with `docs`, and so on).

**FR-linkage gate.** A second, broader gate fires *before* the spec-impact gate: every `work_completed` event with `source=iterate` -- **including BUG iterates** -- must record either `--affected-frs` / `--new-frs` OR `--change-type ∈ {docs, tooling, compliance, infra}` paired with `--none-reason '<one-line>'`. Hard-rejects otherwise (exit 1, nothing written). Before this gate BUG iterates were exempt from classification, so internal fixes could ship unclassified; the spec-impact gate also covers BUG since U6; it forces a categorical answer ("this fix is tied to FR-X, or it's classified as `tooling`, …"). It runs fail-closed at both write-paths -- the `record_event.py` CLI boundary and the worktree finalize write-path inside `finalize_iterate._record_event` (F5b) -- so unclassified iterate events are rejected at write rather than flagged post-merge.

### Pre-build AC: the promise is written down first

Shipwright rejects a new or changed acceptance criterion before it is frozen unless it follows `Given ... when ... then ...`. Older records with the wrong form can be corrected without a separate approval when the operator has enabled independent wording review (`SHIPWRIGHT_AC_SHAPE_REVIEW=1`) and the reviewer confirms the promise is unchanged. This review sends only the original and proposed sentences to the Claude CLI reviewer. The original text stays in the record history. Changing what a frozen criterion promises still requires operator approval, even in `auto` mode.

Before any code, every iterate (bug fixes included) records what it promises: the exact acceptance-criterion text, or the AC a fix restores (which must exist in the catalog, otherwise the missing promise gets an AC). Whether anything a user or operator can observe changes is **computed from the diff** (scripts, hooks, prompts, schemas, templates, config defaults and CLI output count; docs, tests-only, comment, whitespace and rename-only changes do not) -- it is never a label an agent can assert. AC text must read as an outcome: a file path, a name from the changed code, a code-shaped token or an ADR/AC number is refused and the agent rewrites it. You are asked in only three cases: an existing acceptance criterion is changed or removed, no single requirement of the spec owns a new one, or a new requirement is needed. The question has one fixed shape: a fixed intro paragraph, then why you are asked ("Finding:"), the part of the product ("Part:", taken from the spec's own grouping or the changed directories as bare names such as `shipwright-build` - shared code and docs are no part - and left out when unknown), the agent's acceptance-criterion wording exactly as written, and the requirement's NAME from the spec (a new requirement shows its drafted name and one purpose sentence). A "Does this fit?" line leads into the numbered options and "Don't understand, need help" is always last: the agent then explains in everyday words and asks again as a new question. "No" sends the work back to the chat. For a new criterion a small model, when an external review key is set, proposes which one requirement fits (or that none does), one short plain line about it (at most 12 words) and a draft name and sentence for a new requirement; code checks the id exists, drops any line that is long, quoted or code-like, and shows the name from the spec; without a key the best match by shared words is used. "No requirement fits, create a new one" shows the drafted requirement for one more Yes. **What goes to an outside model, and how to stop it.** When a new acceptance criterion has no single owning requirement and an `OPENROUTER_API_KEY` is set, one short call goes to the OpenRouter provider (model `anthropic/claude-haiku-5.5`) to suggest which requirement fits. It sends only the criterion sentence the agent wrote and, for each requirement, its id and title - no code, no diff, no file paths and no requirement text. Without a key nothing is sent. Turn it off with `"ac_decision": {"model_suggest": false}` in `shipwright_iterate_config.json` or `SHIPWRIGHT_AC_MODEL_SUGGEST=0`; Shipwright then picks by shared words and nothing leaves the machine. Nothing is glossed. Three modes decide whether you are asked at all, set per project (`ac_decision.mode` in `shipwright_iterate_config.json`), per campaign (the orchestrator passes the campaign's own setting as `--ac-mode`; `SHIPWRIGHT_AC_MODE` is the same thing as a variable) or per run: **ask** (you confirm each question, the default for an interactive iterate), **auto** (nothing is asked: Shipwright takes the model's pick, else the best match by shared words, else drafts a new requirement itself; every decision is recorded `auto-assigned, unconfirmed` and an end-of-run list "assignments made without you" shows them, changed or removed existing criteria first; the DEFAULT in a hands-off run, so a question never stops a unit, unless you set `ask` explicitly) and **off** (the check does nothing). Auto still refuses unusable wording, and the finalization check against the committed diff stays a warning. Each recorded item says who decided it (`decided_by`: operator when you answered, auto when Shipwright assigned it, code when a plain rule decided with no question) and whether it was confirmed (`confirmed`, true only for your answers); an `unchanged` item (a refactor that keeps every promise) lists all observable files of the diff, because it says the whole diff changes no behaviour. Nothing is sent with no key, with `SHIPWRIGHT_AC_SUGGEST=0`, the key `external_review.ac_suggest: false` (or `external_review.feedback_iterations: 0`) in `shipwright_iterate_config.json`, an operator gateway (`SHIPWRIGHT_REVIEW_GATEWAY_BASE_URL`), or a config that cannot be read (fail-closed); the criterion text and the requirement list go to the external review provider, as plan reviews do. Everything else is decided alone, counted (auto, asked, exempt, restore, unchanged) and listed in the PR body. Be clear about what is live and what is only checked later. Live when the agent runs: the declaration is validated (wording, ids, the ask rule), and in a hands-off run a question stops only that one unit while the rest goes on. Only a claim at that point: "nothing observable changes" (there is no diff yet). The finalization check is a warning and never holds the PR: it tests the exemption against the committed diff, the wording against names in the changed code, the frozen text against the catalog, any promise edited or removed that no item names, and, for the record, it warns when the record differs from the base in a removing way and when the record's commit is not earlier than the first code commit in the PR (in a one-commit iterate the order cannot be proven). A run counts as hands-off when the campaign's unit variable (`SHIPWRIGHT_LOOP_UNIT_ID`) is set or `--autonomous` is passed (a worktree's folder name proves nothing); the code reads the variable, not an agent's claim. Answers go through `ac_decision.py answer`, bound to the run (with the campaign's nonce), the item, the kind, the original promise and the options - not to the question's wording, and signed with a key in your user folder. `answered_via` and the hands-off flag are self-reported, and the signature is a guard against accident and casual forgery, not authentication: an agent with shell access can read the key. Finalization warns on an asked decision that is not operator-signed in a hands-off run; in an attended run, inline answers are only counted in one line of the PR body. FR numbers, like AC numbers, are refused in AC text.

### Risk Taxonomy

Eleven canonical risk flags trigger safety minimums regardless of complexity level:

| Risk Flag | Example Trigger Paths | Enforces |
|-----------|----------------------|----------|
| `touches_auth` | `src/middleware.ts`, `**/auth/**` | mandatory code review |
| `touches_rls` | `supabase/migrations/*rls*` | mandatory code review |
| `touches_middleware` | `src/middleware.ts`, `next.config.*` | mandatory code review |
| `touches_migrations` | `supabase/migrations/` | mandatory review + down.sql |
| `touches_billing` | `**/stripe/**`, `**/payment*/**` | mandatory code review |
| `touches_shared_infra` | `src/lib/`, `src/components/ui/` | full test suite |
| `cross_split` | changes span 2+ planning splits | full review + full test suite |
| `touches_public_api` | API route handlers, exported types | mandatory code review |
| `touches_build` | JS: `package.json`, `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`, `bun.lockb`, `npm-shrinkwrap.json`, `*.config.*`, `tsconfig.json` · Python: `uv.lock`, `poetry.lock`, `Pipfile`, `Pipfile.lock`, `pyproject.toml`, `setup.py`, `setup.cfg`, `requirements*.txt` | performance test layer (Lighthouse + bundle gate, /shipwright-test Step 3.8). On a Python change that layer mostly skips itself (no dev server → no Lighthouse, no bundle → no size gate); the working effect is the `small` floor plus the full-code-review trigger that any risk flag turns on at trivial/small |
| `touches_io_boundary` | `.env*`, `*_config.json`, `*_state.json`; or `json.dump/load`, `yaml.dump/safe_load`, `parse_env` | round-trip Boundary Probe in build TDD |
| `cross_component` | merge/churn/event-log resolvers, `hooks.json` / `**/hooks/*.py`, phase validators, campaign orchestration (`autonomous_loop`) | non-dodgeable integration coverage + full test suite |

### Context Loading

Before assessing intent or complexity, iterate reads all project context upfront: `CLAUDE.md`, coding conventions, the complete decision log (ADRs), architecture overview, all spec files across all planning splits, file-to-FR mappings, last test results, and the 20 most recent git commits. This ensures the agent knows what was already built, what decisions were made, and what was recently changed -- preventing regressions and duplicate work.

The append-only event log is the deliberate exception: Iterate no longer loads
the whole, ever-growing `shipwright_events.jsonl` before it knows the code area.
Repo Scout runs first. Then the shared event-context query uses Scout paths,
requirements and `.shipwright/agent_docs/area_catalog.json` to return at most
the configured event/token budget (15 events / 15,000 estimated tokens by
default), with provenance, explicit truncation and an untrusted-data warning.
If the catalog is absent or stale, selection visibly falls through to changed
path ownership and bounded recent/global safety events; an index failure uses a
visible bounded direct-log fallback. It never silently reads the full log and
never silently claims that no history exists.

`shipwright_iterate_config.json` controls diagnosis/rollback through
`events_context.mode`: `compact` is normal; `shadow` returns the same compact
prompt bundle while measuring the full cost; `full` is an explicit full-log
fallback. Every query records one temporary observation under
`.shipwright/compliance/context-cost/` and regenerates an operator report.
Those two files are not context inputs. After 5–10 ordinary compact iterates,
the operator may open a separate cleanup item; P1.15 does not pre-create it.

### Planned Run Summary

Before execution begins, iterate prints a summary of what will run:

```
SHIPWRIGHT-ITERATE: Session Plan
  Run ID:      iterate-2026-04-05-course-search
  Intent:      FEATURE
  Complexity:  Small (1 FR, ~4 files, risk: touches_migrations)
  Phases:      spec → design text → mini-plan → build (TDD) → self-review → scoped test → finalize
  Skipping:    iterate spec (small), external review (small)
  Safety floor: DB migration → mandatory down.sql
```

You can adjust before proceeding -- "make it medium", "skip design", "add review".

### Interview & Approval

Iterate replaces manual Plan Mode by building scoping questions directly into the workflow:

- **Small changes:** One confirmation question -- "Do I understand correctly: [restated intent]. Shall I proceed with this?" If you correct, iterate adjusts scope and may re-assess complexity.
- **Medium changes:** 2-3 scoping questions for features (what, out-of-scope, UI behavior) or 1-2 for changes (what changes, boundaries). Answers feed directly into the iterate spec and mini-plan. After the mini-plan is written, iterate presents a summary and waits for your approval before building.
- **Trivial and bugs:** No interview. Trivial changes proceed directly; bugs go through a structured debugging protocol (reproduce → localize → root cause → failing test).

This means you never need to manually trigger `/plan` -- iterate handles the right amount of upfront scoping automatically based on complexity.

### 3 Intent Paths

The three intent types still define the workflow shape, but each is now complexity-gated:

| Intent | Flow (brackets = complexity-dependent) | Key Difference |
|--------|---------------------------------------|----------------|
| **Feature** | [interview] → [spec] → [plan] → [approval] → [review] → [design] → build → test → finalize | Appends new FR to spec |
| **Change** | [interview] → [spec] → [plan] → [approval] → [review] → [design] → build → test → finalize | Updates existing FR in spec |
| **Bug** | [spec] → reproduce → [plan] → fix → test → finalize | Reproduces via failing test first, no interview |

Each path runs tests automatically, creates a conventional commit with FR references and a `Run-ID` trailer, records a `work_completed` event in the event log, and triggers incremental compliance report updates.

#### Simplify -- behavior-preserving sub-mode (OS1)

A fourth shape rides on **Change**: when you ask iterate to *simplify*, *clean up*, *declutter*, *streamline*, or *tidy* code -- or whenever a Change/Feature is classified Spec Impact **NONE** -- it runs a behavior-preserving wrap instead of a normal edit:

1. **Behavior-Snapshot** -- before touching anything, `behavior_snapshot.py snapshot` runs the test suite and stores the green state (collected test node-ids + counts + exit code + source LOC). It *refuses a red baseline* -- there is no behavior to preserve if the suite is not already green.
2. **Simplify** -- the edit follows five principles (Preserve Behavior, Follow Conventions, Clarity over Cleverness, Maintain Balance, Scope to What Changed) plus a Chesterton-Fence pre-flight: before removing any line, guard, or branch you must state *why it exists*. **Fewer lines is not the goal** -- clarity is.
3. **Behavior-Verify** -- `behavior_snapshot.py verify` re-runs the suite and **rejects** the change if any test flips green→red, a previously-collected test disappears (removed coverage), or source shrinks *while* coverage drops. A clean green→green with a large LOC drop is the win.

The gate is only as strong as the suite's coverage, so removed coverage is a hard reject and the five-principle reasoning is mandatory, not optional. Spec Impact is **NONE** by definition. The full protocol lives in the iterate skill's `references/F-simplify.md` (adapted, with attribution, from [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills), MIT).

The simplify gate and the **intelligent bloat/reducibility gate** are unified around one shared tool and one shared vocabulary: a simplify enumerates its changes with the same closed reducibility catalog (`D·A·X·C·S·M·P·T` + guardrails `G1–G6`, in `shared/reducibility-catalog.md`) the code reviewer bounces diffs back with, and the same `shared/scripts/tools/behavior_snapshot.py` snapshot/verify is the **mechanical proof** of the catalog's "keeps tests green" guardrail on every surface that can run tests (the self-contained CI reviewer, which cannot run tests, keeps its conservative LOC heuristic). A simplify is, in effect, the *apply* path for the reductions the reviewer proposes.

### Override Classes

Not all phases can be skipped. Iterate defines three categories:

| Category | Includes | User Can Skip? |
|----------|----------|----------------|
| **Mandatory** | Self-review (trivial and small only; from medium upwards independent reviewers replace it), unit test, commit, ADR, compliance, test results JSON, iterate entry (file-per-iterate), **Confidence Calibration at medium+**, **E2E Verification at medium+** (F0.5, author + execute), **Test Completeness Ledger** and **review record** at every complexity (F5 / reviews produce → F11 gate), **a requirement tag on every added or edited test** | Never |
| **Safety-enforced** | Full review (when risk flags), full test suite (when shared infra), down.sql (when migrations), **E2E Verification at small with `touches_io_boundary` or UI** | Only with explicit risk acknowledgment |
| **Advisory** | Design check, mini-plan, design fidelity, external LLM review | Freely skippable |

### Escape Hatch and Escalation

**Large scope:** When the Repo Scout determines complexity is large, iterate prints a recommendation with two options: (1) hand off to `/shipwright-project --extend` via a structured handoff file, or (2) continue with iterate under mandatory full review and full test suite.

**Mid-flight escalation:** If scope grows during implementation (more files than estimated, cascading test failures), iterate can upgrade complexity dynamically. For example, small → medium triggers retroactive creation of an iterate spec and mini-plan, plus external LLM review before further code changes.

### Campaign Mode (Autonomous Multi-Iterate)

A **campaign** batches several related sub-iterates under one goal and runs them autonomously, end to end, without manual gates between them. You decompose the goal into sub-iterates once (each trivial-to-medium), then `/shipwright-iterate --campaign <slug> --autonomous` works the list on its own.

Campaigns run **interleaved-serial** on the *merge* lane, and this is the *default* -- not a choice the agent re-decides each run. Within one **wave**, up to a bounded number of ready sub-iterates build **concurrently**, each in its own per-unit worktree, each opening its own PR left open once it finishes; but those PRs are then reviewed and merged **one at a time**, in a fixed order -- the merge lane never runs two merges at once, so there is only ever one sub-iterate PR *being merged* at a time, even though several may sit open together mid-wave. Once every PR from a wave has drained through the merge lane, the *next* wave's ready set is computed off the now-advanced `main` -- waves themselves never overlap. The merge is verified, never armed-and-forgotten: if a PR's CI fails, conflicts, or times out, the campaign strict-stops (already-merged sub-iterates stay durable) rather than charging ahead.

The merge lane is serial rather than "build all the PRs first, then merge them at the end" in order to avoid **merge theater**. Every sub-iterate regenerates the same *derived* artifacts -- the event log, triage, the compliance reports, the dashboard -- and sibling sub-iterates often edit the same shared source files. If they are all built before any merge, none of them sees the others, so every merge has to 3-way-resolve and regenerate those snapshots against an advancing `main`. Interleaved-serial merging sidesteps that ACROSS waves: because the next wave starts from a `main` that already contains every merge the drained wave just performed, shared-file and snapshot edits compose naturally there -- no end-stage drain and no regenerate-at-merge step between waves. **Known gap, WITHIN one wave:** two sibling units that both branched from the same pre-wave `main` and both touch a shared derived file can still hit that same 3-way problem once the later one merges -- narrowed to within a wave, not eliminated, and closed by a later sub-iterate (the serial merge lane's own review-pinning and staleness-cascade revision), not by this one.

This is encoded as `branch_strategy: serial` (the `campaign_init` default; base-freshness is enforced in code, not just documented). The full agent-facing protocol -- campaign setup, the autonomous loop, the sub-iterate-runner contract, and the release prompt -- lives in the iterate skill's `references/campaign-mode.md`.

### Finalization

For internal reviews, the record keeps the current result and the history of replaced rejections. After a rejection, commit the fix and pass the new reviewer's reply and verdict to the recorder. No forced correction is needed for a valid new round. A recorded pass cannot be replaced through the normal path. For a campaign recheck, Shipwright verifies the assigned specification against the reviewed commit, preserves the original pass, and saves the new reply separately. Above 100 diff lines, the campaign's recheck must include Stage 3 even for documentation-only changes. See [Review-record gate](hooks-and-pipeline.md#review-record-gate).

Every iterate run -- regardless of complexity -- ends with the same mandatory finalization sequence. All artifact producers run **before** the commit so a single atomic F6 stages everything and no `git commit --amend` is ever needed:

0. **Fresh verification (F0)** -- run the full canonical unit/type/integration suite, except that a slow test group the project names in `suite.diff_gated_markers` (`shipwright_test_config.json`) is left out locally when the change touches none of the files that could break it -- F0 says so, runs everything when it cannot tell, and CI still runs every test; sibling worktrees share weighted host CPU and uv warm-up leases, and a measured per-run request permits compatible siblings to overlap without oversubscription. The runner emits bounded queued/start/completion records and heartbeats, reaps the complete owned process tree on timeout/cancellation, and retains a redacted, untrusted failure tail under the canonical main repository's gitignored run directory. Linked worktrees resolve that stable store before writing, so a tracked race-card link does not disappear when its delivery worktree is removed. Diagnostic file shards are allowed only after an interrupted run and never count as F0 completion; the full canonical runner must still exit zero. Any non-zero exit means STOP, so do not enter F0.5.
0.5. **End-to-End Verification (F0.5; medium+)** -- run the surface runner (`web` / `native` for an Expo / React Native package / `cli` / `api`, or `none` with a justification and a closed reason code, refused at F11 when the diff touches a UI / API route / SSE-WS / message contract) against the user-erlebbare Surface via `shared/scripts/surface_verification.py`. A framework iterate changing the F0 host-resource lease must use `suite_host_resources.py --probe` as its recorded CLI runner; it acquires/releases uv and CPU leases, and non-zero is STOP. Produces the `surface_verification` block in `shipwright_test_results.json.iterate_latest`. Non-zero exit blocks the rest of finalization; the post-commit audit `check_surface_verification` (`verifiers/surface_check.py`) is the second layer and checks the block's numbers against this run's staged evidence.
0.6. **Test Completeness Ledger (F5 produce → F11 gate; every complexity)** -- enumerate every behavior the diff introduces and classify each as `tested` (evidence) or `untestable` (closed-vocabulary `reason_code`); the "could-test-but-didn't" disposition is forbidden. The ledger lands in `shipwright_test_results.json.iterate_latest.test_completeness`; the F11 audit `check_test_completeness_ledger` fails closed on any testable-but-untested behavior. This is the gate that makes a pre-merge "did you test everything testable?" question unnecessary. Trivial iterates record one default `n/a` row (`reason_code: trivial-auto`) instead of being skipped.
0.7. **Claim gates (F11)** -- finalization re-checks what the run claims instead of trusting it: every test the diff adds or edits names the requirement it proves (`check_test_tag_binding`; per-test exemptions need a closed reason code; a test that proves no requirement may instead declare a shipped class - Python `@pytest.mark.covers_none("tooling")` or `("infra")`, TS/JS `// @covers-none tooling` above the test - when its file is named exactly in the repo catalog `.shipwright/config/shipwright_test_classes.json` as it stood at the merge-base; the classes themselves ship with the plugin (`shared/config/test_classes.json`) - it then proves no requirement and never counts toward coverage); the review record is complete at every complexity (`check_review_record`); a `small` run with a risk flag or a diff over 100 lines answers for its code review (`check_cascade_trigger`); the F0.5 surface claim is re-derived from the diff and the staged evidence at medium+ (`check_surface_verification`); the requirement record (FR linkage, `spec_impact=none` reason code, `change_type` against the changed files) is enforced at write time (`record_event` / F5b), and F11 only warns on a justified `none` without a closed code; the exemption count is reported in the F12 summary and the PR body. Each gate is described once, with its ADR, in `docs/hooks-and-pipeline.md` (Finalization claim checks).
0.8. **Tests that prove no requirement (declared classes)** -- a test of a project's own tooling names no requirement; it declares a class instead of borrowing an unrelated tag. Three parts, each checked by code: (a) the **classes** ship with the plugin (`shared/config/test_classes.json`: `tooling`, `infra`; a class whose rule cannot be checked in Python and TypeScript/JavaScript is not offered); (b) the **catalog** `.shipwright/config/shipwright_test_classes.json` names the test files, exactly and without wildcards, that may declare a class - only the catalog as it stood at the merge-base counts, so a test file cannot approve itself in the change that adds it; (c) the **marker** in the test itself (pytest `@pytest.mark.covers_none("tooling")`, TS/JS `// @covers-none tooling` above the test). A classed test is listed under its class in `test-traceability.json` (`classed_tests`), under no requirement and no longer among the untagged tests. The set is a ratchet (`check_classed_set_ratchet`): `.shipwright/config/shipwright_classed_tests_baseline.json` records every classed test id (`file::test name`) with a written reason, a rename is a recorded move, a removal a recorded retirement, and a swap of one test for another is refused even though the count stays equal. Taking a tag away from a test that stays in the repo is the sibling rule: the reason code `tag-misfit` (scope `file::test::FR-xx.yy`) plus the code reviewer's accept; see `docs/hooks-and-pipeline.md` (`check_test_tag_binding`, `check_classed_set_ratchet`). A project adopts the markers together with the recorded set.
1. **Drift check** -- verify specs match implementation
2. **Architecture update** -- update `architecture.md` if structural changes were made
3. **ADR (decision-drop)** -- record the decision via `write_decision_drop.py`. Two answers are required and have no default: `--supersedes ADR-NNN[,ADR-NNN]` or `--supersedes none` (does it replace an earlier decision?), and `--kind decision` or `--kind finished-work` (a record of finished work keeps its text in the log but gets no line in the index of decisions in force). Without both, nothing is written. Each field (`--context`, `--decision`, `--consequences`, `--rationale`, `--rejected`) is hard-rejected at write time if it exceeds 500 characters (`decision_log.md` is always-loaded Layer-1 context and every verbose ADR pays for itself in tokens on every future run). Move long-form prose into the flat ADR spec folder `.shipwright/planning/adr/<run_id_sanitized>-<slug>.md` (named by run_id, never a hand-guessed number) and link it with `--spec-ref`; the aggregator emits a `**Details:** [...]` bullet under the ADR row. Writing the drop also refreshes `.shipwright/planning/adr/INDEX.md`, so the index row ships in the same commit as the ADR file (F6 stages the folder); the release pass refreshes it too. `--spec-ref` is also required whenever a decision needs a diagram, >3 alternatives, or non-trivial follow-up acceptance criteria.
4. **Reflection** -- capture learnings (patterns, gotchas, corrections) in `conventions.md` and/or Claude Code Memory
5. **CHANGELOG drop** -- write a drop file per bullet under `CHANGELOG-unreleased.d/<category>/<run_id>_NNN.md` via `write_changelog_drop.py`. Pass `--breaking` when the change breaks something the reader relies on: the drop is then named `<run_id>_NNN.breaking.md`, the next release suggests the next major version (the next minor before 1.0) and lists it under Breaking Changes. Nothing is guessed from the wording, so a bullet that merely says "BREAKING" does not count. Aggregated into `CHANGELOG.md` at release time by `/shipwright-changelog`. Replaces the legacy `[Unreleased]`-append pattern; eliminates the merge hotspot that blocked parallel iterates.
6. **Test results JSON** -- write structured test results to `shipwright_test_results.json`
7. **Update compliance** -- regenerate traceability and reports (pre-commit)
8. **Update build dashboard** -- refresh `build_dashboard.md` (pre-commit)
9. **Record iterate entry** -- `append_iterate_entry.py` writes `.shipwright/agent_docs/iterates/<run_id>.json` (last 200 entries retained; commit hash intentionally omitted, look it up in `shipwright_events.jsonl` by `run_id`). On first contact with a legacy `iterate_history` array, the tool migrates all valid rows under the same transaction lock; invalid / duplicate rows land in `.shipwright/agent_docs/iterates/_quarantine/` and the count surfaces in the handoff + verifier output.
10. **Conventional commit** -- single atomic commit with explicit `git add` list (never `-A`), `Run-ID` trailer and FR references
11. **Record event** -- the `work_completed` event is appended to **this worktree's** `shipwright_events.jsonl` at finalize (F5b, *before* the commit) and **staged in the same atomic commit** above (step 10), so it ships in the iterate PR and merges to `main` like every other artifact: a per-tree, PR-committed model. The main tree is never written, so there is no orphaned dirty line and **no separate `chore(events)` sealing commit**. The F11 verifier fails closed if a tracked log's event isn't in the commit. *(Legacy/out-of-band only: when an event is recorded into a tree it does NOT commit (replay, non-worktree phases), the **F7b** `commit_event_followup.py` seal still applies; it is a no-op for the normal worktree flow.)*
12. **Merge, push & verify** -- after F11's `ensure_current.py` refresh has integrated and regenerated, run the guarded `verify_local.py` CI-gate mirror on that actual pre-push tree. A failing local mirror blocks push. When it passes, push the authorized iterate branch and open the PR via `gh pr create`, without a local PR review. The required GitHub `PR Review` still governs merge after push; its verdict never requires operator approval for an otherwise authorized push. A failed local mirror is an accepted **late STOP** after F6 committed: F0 remains the cheap early check, but it cannot see finalization writes or the integration. Arming auto-merge is no longer a step of its own: it is the first rung of the delivery ladder in step 13, because whether anything will *ever* merge this PR is only answerable from how the arm turned out. Then verify event was recorded, regenerate session handoff via the **runtime/snapshot split**: Stop hooks write live state to `.shipwright/agent_docs/runtime/` (gitignored); iterate-finalize is the **sole producer** of the tracked `session_handoff.md`, `build_dashboard.md`, and `triage_inbox.md`. The repair pass refuses to run when the session→worktree pointer is invalid; stale-pointer sessions no longer poison main.
13. **Deliver it** -- arming auto-merge is not the same as having delivered. A Required Check can fail *after* the arm, leaving the PR sitting un-merged and red while the run walks away: shoot-and-forget. So finalization's last step runs `shared/scripts/tools/deliver_pr.py`, which holds one bar -- *delivered = the PR is merged and every check that exists is green* -- and decides **who merges** from what the code host can actually do. It arms auto-merge (`iterate/*` only; a manual human PR never self-arms). If the host refuses the arm, it asks why from two facts it can read without admin rights -- whether the repo allows auto-merge, and whether the target branch is protected. Either one missing means the host can *never* arm it, so Shipwright waits for green, brings the branch up to date, **re-runs the guarded local mirror before the refresh push**, re-checks it and merges the PR itself, pinned to the exact commit it verified. A red mirror is the same accepted late STOP and the refresh is not pushed. Any other refusal -- a draft, a conflict, a fact it could not read -- is treated as temporary and it keeps watching, exactly as before. While the PR is still open it reports **why it is not merging** -- conversations still unresolved, required checks that never reported at all, and the code host's own verdict that the merge is blocked -- rather than only how long it has waited; anything it could not check is reported as unchecked, never counted as clear. Exit codes: `0` merged, `2` a Required Check failed, `3` closed, `4` still pending when the watch timed out, `5` the host could not be read, `6` nothing can merge it and Shipwright may not (`SHIPWRIGHT_ITERATE_SELF_MERGE=0`) -- reported at once rather than waited on, because re-running changes nothing -- and `7` delivery refused (the re-check came back red, the PR was not this run's, or the host refused the merge). Only `0` means delivered, and the report always names who merged it and how many checks the host ran.

> **Autonomous delivery waits for a dependency, not a decision.** If an unrelated defect prevents delivery, file or reuse its triage card and record `blocked-by-dependency` with `record_hard_blocker.py --card <id>`; report that id and wait for the fix. A denied required action is `action-denied`. Continue any work the blocker does not prevent.

> **Two campaign commands only you can run** (in your own terminal; both ask you to type a confirmation and need a reason). A unit stopped as *large* that you know is smaller: `uv run shared/scripts/tools/confirm_unit_complexity.py --campaign-worktree <path> --unit <id> --spec <unit spec> --level small --operator <name> --reason "..."`; risk checks still apply. A unit you merged by hand: `uv run shared/scripts/tools/mark_unit_merged_by_operator.py --campaign-worktree <path> --unit <id> --pr <number> --operator <name> --reason "..."` checks the pull request is merged and records whether the spec and code reviews were completed. Both reopen the stopped campaign (units that never started become pending again) and clear its blocker; then run the campaign again. The prompt stops accidents; it is not a security boundary.

> **Branch-integration rule.** Use `git merge` (not `git rebase` / `gh pr merge --rebase`) for branches carrying `Run-ID:` commits. Rebase rewrites the Run-ID SHAs that the snapshot-provenance audit (Group E) follows via `git log --grep=Run-ID:` and can silently strip merge-bearing trailers. Recover an accidental rebase via `git reflog`.

### Degraded Mode

When metadata is incomplete, iterate degrades gracefully rather than failing:

- **No sync config:** defaults to medium complexity, runs full test suite
- **No visual-guidelines.md:** skips design check, notes in ADR
- **External review unavailable (medium+ only):** Branch B prompts the user; on opt-out, the internal review cascade carries the review and the decision is logged in `external_review_state.json`. Trivial/small iterate runs skip external review by default. An autonomous or campaign run cannot prompt: it records the pass as `not_run` with reason code `unavailable`, which F11 accepts only with the adapter's captured error committed alongside the record; the PR body and F12 summary name the pass, and the re-run triage card is filed by `review_unavailable_note.py --file-triage`.
- **Code reviewer unavailable:** at medium and above the external code review carries the pass; where neither can run, the self-review is recorded and the run is flagged "review-limited"
- **Browser verify fails:** falls back to test-only verification

All degraded conditions are recorded in `shipwright_test_results.json` and noted in the final summary.

### Drift Check

Shipwright runs a CLAUDE.md drift check automatically at every session start (via the `check_drift.py` hook). It compares each `CLAUDE.md` against the actual filesystem structure and `package.json` scripts, and surfaces obsolete directory listings or dead `npm run` references as an informational warning -- it never blocks. There is no manual command; the check is passive by design.

### vs. /shipwright-run

| | /shipwright-run | /shipwright-iterate |
|---|---|---|
| **When** | New project or major extension | Daily changes, bug fixes, features of any size |
| **Pipeline** | Full 7-phase SDLC | Complexity-adaptive (trivial → medium, or escape to full pipeline) |
| **Complexity** | Always full | Auto-assessed: trivial, small, medium, large |
| **Duration** | Hours | Minutes (trivial/small) to ~1 hour (medium) |
| **Risk detection** | Implicit in phase structure | Explicit: 11 canonical risk flags with safety floors |
| **Artifacts** | All created from scratch | Same event log, incrementally |

---

## 8.5 Parallel Development with Worktrees

**Worktree isolation is automatic and unconditional.** Every
`/shipwright-iterate` run executes in its own git worktree + branch + PR.
You do not set this up by hand, and there is no "parallel mode" to opt
into. Git worktrees give each run a second checkout of the same repo, on
its own branch, in a sibling directory: shared git history, isolated files.

The skill's B1a step (`setup_iterate_worktree.py`) creates the worktree;
the F0/F11 leak-guard (`check_iterate_isolation.py`) fails the run closed
if isolation is ever violated. On Claude Code a hook (`iterate_worktree_gate.py`)
also enforces B1a up front: once `/shipwright-iterate` starts, edits to the main
checkout and shell commands that could write are blocked until the worktree
exists, and the block message prints the exact setup command. It lifts by itself
as soon as the session is inside the worktree. If it ever gets in your way, set
`SHIPWRIGHT_ITERATE_WORKTREE_GATE=off`, or type exactly `iterate gate off` to
release the current session. This chapter is the model plus the few things you
still do manually.

### Mental model

- A worktree is a second working directory bound to the same `.git`.
  Commits, branches, tags, and remotes are shared; the checked-out files
  are isolated.
- Every iterate run lives in `.worktrees/<slug>/` on branch
  `iterate/<slug>` (the `.worktrees/` folder is `.gitignore`'d). B1a cuts
  the branch from a freshly-fetched `origin/<default>`, never local
  `main`, never another `iterate/*`.
- The session process stays in the main repo; only the skill's working
  paths point into the worktree, so webui session discovery is unaffected.
- One iterate = one worktree = one branch = one PR. The run finalizes by
  pushing the branch and opening a PR (F11); it never merges the default
  branch itself.

### Running iterates — including in parallel

There is nothing to set up. Run `/shipwright-iterate` and B1a creates the
worktree. To run a SECOND iterate in parallel, just open another Claude
Code session against the same repo and run `/shipwright-iterate` with the
new request; it gets its own worktree automatically. The two runs cannot
share a working tree, race a `git checkout`, or cross-write each other's
files.

The former "Parallel" menu option and the canonical/secondary
session-role machinery are gone; they were a workaround for isolation
that used to be conditional. Isolation is now structural.

A worktree carries tracked files only: neither `.env*` nor
`node_modules`/`.venv` transfer. Re-hydrate after creation: copy `.env*`
from the main repo and run the project's install command (`npm install`,
`uv sync`). This per-run overhead is accepted by design.

### When the shared branch is broken

Because every run builds on `origin/<default>`, a broken shared branch is
everyone's problem — and with branches no longer required to be up to date
before merging, two changes that were each fine can break it together. Nothing
conflicts; only the result is wrong.

So the iterate checks the shared branch twice: right after cutting its worktree,
and again before it arms its own merge. That check costs one API call when
everything is fine. When it is not, it answers with **which** change broke it —
which is only meaningful because every merge is now verified separately instead
of newer runs cancelling older ones — plus what failed and which other changes
that one had never been tested alongside.

From there the agent repairs it as its own small `fix(main): …` pull request
before continuing with your actual request. Three things are worth knowing about
that, because they are deliberate:

- **A repair may never make a test ask for less.** Removing an assertion,
  deleting a test, or switching one off is refused locally *and* on the code
  host, using a copy of the rule the proposed change cannot edit. Updating what
  a test expects *is* allowed — that is usually the whole fix — but the pull
  request has to say why the new expectation is the correct one.
- **Some failures are not repaired at all.** A security-scan finding, more
  changes implicated than one overlap explains, or two attempts already spent:
  those are filed for a decision, with the way back included, rather than
  guessed at.
- **Only one repair happens per breakage.** Several runs starting at once will
  not open several competing fixes; the first to claim it proceeds and the rest
  simply carry on with their own work.

Nothing repairs the branch while no iterate is running. That gap is known and
deliberate for now — see `references/main-repair.md` in the iterate skill.

#### Why parallel iterates no longer collide at merge time

Isolation solves the *working tree*. It does not, by itself, solve the
*merge*. Several artifacts are **derived views** — the compliance reports,
the build dashboard, the triage inbox, the session handoff, the test
results. They are computed from the event log, the triage log and git
history. If every iterate committed its own copy of them, then N iterates
open at once would collide N(N−1)/2 times on files that say nothing about
any of the changes.

So an iterate does **not** commit them. It still regenerates them locally —
everything that reads them during the run keeps working — but they stay out
of the pull request, and the tree is restored before the branch merges
`main`. What ships instead is the *truth* they derive from: the event log
and the triage log, both append-only and reconciled automatically.

This is also a correctness fix, not only a convenience one. A derived view
computed inside a worktree sees the *branch's* git history — including
commits that get squashed away on merge — and an event log missing every
branch merging alongside it. It is wrong for `main` by construction, and
which wrong version landed used to depend on merge order.

The consequence to know about: those views are refreshed from `main` after
merge, not by the branch. Until that refresh runs, they show the last state
`main` computed. A staleness audit reporting them as out of date is telling
the truth, not misfiring.

#### Merge queues

Removing the collisions removes the *conflicts*. It does not remove the
*re-runs*: if your repository requires branches to be up to date before
merging, every merge into `main` still invalidates every other open pull
request, and each one re-runs its full check suite. With a handful of
iterates open that is the dominant cost.

The standard remedy is a **merge queue** — the host merges approved pull
requests one at a time, testing each against `main` plus everything already
queued ahead of it, so the branch itself never has to be up to date. On
GitHub this needs two things: the merge-queue rule enabled on the protected
branch, and every required check's workflow extended to trigger on
`merge_group` as well as `pull_request`. A required check that does not fire
for the queue will never report, and the queue waits forever.

Order matters: a merge queue cannot rescue a pull request that is already
conflicted, because it merges server-side and hits the same conflict. Get
the derived views out of the branch first; enable the queue second.

### Resuming an interrupted iterate

If a previous run's worktree still exists, B1 detects it and offers
**Resume** / **Abandon** / **Complete**. Resume `cd`s back into that
worktree and continues; Abandon removes the worktree + branch. B1 also reads
the run's `reviews.json` directly (not the auto-generated handoff snapshot,
which a run killed mid-phase never gets written) to tell whether the review
cascade — the `self` row, spec/code/doubt-reviewer, external code review —
started and was interrupted, so a resumed run picks it back up instead of
silently skipping it.

### Cleanup

Worktree removal does **not** delete the branch. After a PR merges, run
both, from the main repo, not from inside the worktree:

```bash
git worktree remove .worktrees/<slug>
git branch -D iterate/<slug>
```

For an unmerged worktree you want to discard, add `--force` to the remove.
`git worktree prune` clears stale entries left behind by a deleted
worktree directory.

### Pitfalls

1. **Common artifacts are conflict-free by design.** Changelog entries
   (`CHANGELOG-unreleased.d/` drop files), `iterate_history`
   (file-per-iterate under `.shipwright/agent_docs/iterates/`), and ADRs
   (decision-drops under `.shipwright/agent_docs/decision-drops/`) are all
   per-run files; two parallel iterates never collide on them. A PR only
   conflicts if it touches the same SOURCE files; rebase the second PR
   onto the updated `origin/<default>` to resolve.
2. **`shipwright_run_config.json` is not multi-writer safe.** Several
   phase configs write to this file. Avoid concurrent *pipeline* writes on
   the same target project; iterate runs no longer touch
   `iterate_history` in it (file-per-iterate).
3. **Editor / VSCode.** Open the worktree as a separate workspace window,
   not as a subfolder of the main repo workspace; nested-worktree
   file-watching and project-wide search behave poorly.
4. **Stale iterate branches.** B1 calls
   `shared/scripts/tools/list_iterate_branches.py` to classify `iterate/*`
   branches as `active`, `stale`, or `locked`. The helper is read-only:
   it reports, the operator deletes. Limitations: (a) squash-merged
   branches stay `active` until manual `git branch -D iterate/<slug>`;
   (b) if both `main` AND `master` exist locally, pass `--main <name>`.
5. **Marketplace plugin cache is shared across worktrees.** Claude Code
   runs `~/.claude/plugins/cache/shipwright/`, a single directory shared
   by every worktree. Plugin-side edits (`plugins/*`, `shared/scripts/*`,
   any `SKILL.md`) do not reach runtime until
   `bash scripts/update-marketplace.sh` runs from main. See the repo-root
   `CLAUDE.md` "When editing plugin-side files" section.

### When to use which approach

| Situation | Approach |
|-----------|----------|
| Unrelated fix that blocks nothing | Second `/shipwright-iterate` session, its own worktree, automatically |
| Related follow-up on the same topic | Stay in the current iterate; add a sub-task |
| Conflicting change on the same files | Serialize; parallelize only disjoint file scopes |
| Quick one-line doc fix | Still goes through `/shipwright-iterate`; the worktree overhead is automatic now |

See also the skill-level enforcement in
`plugins/shipwright-iterate/skills/iterate/SKILL.md` section **B1a**.

---

## 9. Quality and Safety

Shipwright enforces quality through **mechanical enforcement** -- hooks that block or warn deterministically, not advisory prose that agents may ignore. This follows the "linters over instructions" principle.

### The Hooks System

Hooks are Python and shell scripts that fire on specific Claude Code events. They split into three groups: **safety guards** (block dangerous actions), **state hooks** (track session/phase lifecycle), and **drift detectors** (warn on inconsistency).

**Safety guards (PreToolUse / PostToolUse):**

| Hook | Trigger | What It Prevents |
|------|---------|-----------------|
| `validate_command.sh` | PreToolUse Bash, PowerShell | Blocks `git push --force` to main, `git reset --hard`, `--no-verify` (also `git commit -n` / `git am -n`), `DROP DATABASE`. The reset and no-verify guard can be switched off per project with `{"command_guard": {"enabled": false}}` in `.shipwright/config/shipwright_iterate_config.json` (the operator's decision; the other guards stay on). A PowerShell command is rewritten to the same reading first. It has no delete rule: Claude Code checks removals of critical paths itself. Not seen: calls made inside a script, git aliases or `core.hooksPath` overrides. |
| `check_secrets.sh` | PostToolUse Write/Edit | Detects API keys (`sk-...`, `AKIA...`, `ghp_...`), PEM keys, passwords, connection strings |
| `check_destructive_migration.sh` | PostToolUse Write/Edit on .sql | Soft-blocks (exit 2) on destructive SQL patterns (`DROP TABLE`, `DROP COLUMN`, `ALTER TYPE`, `TRUNCATE`, `DELETE FROM` without `WHERE`) in migration/supabase `.sql` files; requires explicit confirmation |
| `check_file_size.py` | PostToolUse Write/Edit | Non-blocking nudge when an edit pushes a source file past the line guideline (default 300); silent on edits to files already over the limit. Also records `.shipwright/locks/bloat_pending.<sid>.json` markers so the Stop-Gate fires in the same session that triggered the over-limit write. |

**Bloat anti-ratchet (pre-commit + Stop + CI):**

| Layer | Trigger | What It Prevents |
|-------|---------|-----------------|
| `scripts/hooks/pre-commit` | local `git commit` | **Hard-blocks** commits that raise the measured LOC of any allowlisted entry past its frozen `current` in `shipwright_bloat_baseline.json`. It also **hard-blocks** a file the commit newly pushes over its limit without an allowlist entry (a new file, a file that crosses, or a listed file whose entry did not follow a rename or was dropped). Only the commit's own files are judged: a file that was already over and unlisted is not held against it (Group H reports it). Bringing back a deleted over-long file (a revert or restore) counts as new. The local hook compares with `HEAD`, so after a commit made without the hook only the CI check, which compares with the pull request's base, is the real gate. Remedy: split the file, or add an entry with a bloat-exception ADR. Installed once per clone via `bash scripts/install-hooks.sh` (POSIX/Git-Bash) or `.\scripts\install-hooks.ps1` (PowerShell), which sets `git config core.hooksPath scripts/hooks` — idempotent, and it refuses to overwrite an existing different value without `--force` (sh) / `-Force` (ps1). The same hook then runs the requirement-coverage gate (`git_precommit_rtm_coverage.py`, same threshold and logged override as the `check_rtm_coverage` Claude Code hook; see `docs/hooks-and-pipeline.md`). Terminology: `shared/glossary.md` (Ratchet, Anti-Ratchet); the rule itself: `shared/scripts/lib/anti_ratchet.py`. |
| `scripts/hooks/commit-msg`, `pre-commit` | local `git commit` (this repository only) | Refuses a message that is not a Conventional Commit, a staged `.env` file (examples pass), and a new database migration without its `_rollback/<name>_down.sql`. On a pull request CI checks the one line that will land on `main`: the title, or the single commit's subject (`scripts/commit_checks.py`). |
| `bloat_gate_on_stop.py` | Stop | Reads the session bloat marker and refuses to finalize a turn while a ratchet is pending: the gate that catches in-session ratchets the same Claude that wrote them. |
| `.github/workflows/bloat-check.yml` | CI on PRs to main | Same two anti-ratchet rules on the merge gate (`--base`: the files changed since the merge-base), defense-in-depth against operators who skip the pre-commit install. |

In this repo the pre-commit hook and CI both pass `--require-baseline`: a baseline missing from **both** of its places (the root, or `.shipwright/` once the root files move) fails the check instead of skipping it, and CI reads the base commit's baseline wherever it lived **at that commit** (`shared/scripts/tools/shipwright_rel_at.py`). Pre-commit (`--staged`) reads the baseline a commit would carry, the **index**, so a staged deletion fails even when the file is still on disk; a baseline in both places (or an unfinished move) is a fix text and exit 1, never a traceback. A consumer project with no baseline yet still skips.

Exception path: write an ADR using `.shipwright/planning/adr/_template-bloat-exception.md` (mandatory Ousterhout / YAGNI / Chesterton-Fence / Re-Review-Date / Incident-Reference sections), bump the entry's `current` in the allowlist with `state="exception"` and `adr="ADR-NNN"`.

**Reducibility reviewer (the qualitative complement).** The anti-ratchet hook above is purely *quantitative*: it counts lines, which cannot tell long-but-coherent code from genuinely reducible code. The reducibility reviewer closes that gap: a line-count crossing is treated as a **router**, not a verdict (`LOC-as-Router`), escalating the file to a reviewer that blocks **only** on a concrete, falsifiable reduction from a closed catalog (`D` duplication · `A` needless-abstraction · `X` dead-code · `C` control-flow · `S` data-shape · `M` comment-restating-code · `P` dependency-footprint · `T` test-repetition), each citing what-to-remove + est-LOC-saved + keeps-tests-green. No concrete finding → PASS, so coherent long code is never churned (guardrails G1–G6). It runs at two enforcement surfaces (the local diff reviewer in `plugins/shipwright-build/agents/code-reviewer.md`, bounce-back cascade, and the CI Tier-3 reviewer in `shared/prompts/pr_reviewer/system`), plus an advisory plan-stage pre-emption in `shared/prompts/iterate_reviewer/system`. The rubric and per-language idiom-map live in `shared/reducibility-catalog.md` and `shared/profiles/reducibility-idioms.json`.

**Conversion check (operator tool, not a CI step).** `uv run shared/scripts/tools/check_plugin_conversion.py --plugin shipwright-changelog --junit <report.xml> --bundle` is the end-of-conversion test of a converted plugin (programme step Tz): the mechanics that moved into code are gone from the prose, the checks that replaced them exist, the Codex bundle holds the CLI and it starts there (the bundle builder rewrites the skill's own command line to the bundle layout; this check itself starts the CLI with `--help` only), and, read from the plugin test run's own JUnit report, every promise marked `passing` really ran and passed, the golden-freeze test ran, and every seeded regression was caught. The registry is `shared/config/plugin_conversion.json` (`shipwright-changelog` and `shipwright-grade`).

**Converted-skill ratchet (CI + `verify_local.py`).** A skill whose mechanics were moved into code is listed in `shared/config/converted_skills.json` (today: `/shipwright-changelog` and `/shipwright-grade`). `shared/scripts/tools/check_prompt_mechanics.py` then refuses, for those skills only, a fenced shell block that chains commands (`&&`, `||`, `|`, `;`), holds more than one command, or runs a shell command the registry does not list. It runs as the `Converted-skill prompt mechanics (gate)` step of the `python-checks` CI job and in `uv run scripts/verify_local.py`, so the logic cannot creep back into the prose unnoticed. A command is identified by the words before its first flag; a leading `uv run --project <dir>` is read through, so the script is still named. A multi-command block is allowed only when the registry names it, and the number of such escapes must equal `escape_budget` (zero today: the last one went when the preview and the real write of the release became two separate steps), so the cap only falls unless the registry itself is edited (a reviewed diff). It guards against accidents, not hand-crafted evasions; known misses (inline code, `references/`, everything after a command's first flag, quoting tricks, indented code blocks) are listed in the pilot FINDINGS D55 for a follow-up hardening unit.

**Pipeline lifecycle (orchestrator-driven phases):**

Phases are advanced by the master's in-conversation loop, not by hooks — the
orchestrator claims each phase task, dispatches a phase-runner subagent, and applies
its result. The only session-lifecycle hook left in this area is:

| Hook | Trigger | What It Does |
|------|---------|-----------------|
| `capture_session_id.py` | SessionStart | Records the Claude session ID for cross-session correlation |

**Drift, audit & handoff:**

| Hook | Trigger | What It Does |
|------|---------|-----------------|
| `check_drift.py` | SessionStart | CLAUDE.md vs filesystem drift (Structure block, package.json scripts) |
| `check_artifact_drift.py` | SessionStart | Cross-artifact drift detection (configs, planning, .shipwright/agent_docs) |
| `track_context_cost.py` | Stop | Recomputes the session's real, priced API cost from the transcript (dedup by `requestId`, priced per token type) and writes `.shipwright/compliance/context-cost/<session_id>.json` |
| `audit_phase_quality_on_stop.py` | Stop | Runs the 36-check Phase-Quality audit (see Section 9 below) |
| `generate_handoff_on_stop.py` | Stop | Writes the **gitignored runtime mirror** `.shipwright/agent_docs/runtime/session_handoff.md`; also the local `session_handoff.md` where git neither tracks nor sees it, and only when the file is absent or still the session end's own unedited output |
| `suggest_iterate.py` | UserPromptSubmit | Hints at `/shipwright-iterate` when a prompt asks for a code change (completed pipeline, or after the test phase); it names no other phase skill |
| `write_terminal_marker.py` | SessionStart | Writes a terminal marker the WebUI Command Center watches |

Hooks use **exit code 2 (soft-block)**: you can say "Continue anyway," but the override is logged to `.shipwright/agent_docs/compliance_overrides.log` and the entry stays in the log. For the coverage and security gates, the block message names the exact line to log; that entry lets the same hook's next blocked command through once, within 30 minutes (the whole command, however many commits it holds; the next command needs a new entry). The agent can write that line itself: the log records who released which block and why after the fact, it is not a human approval step. The log is a tracked file, so the override lines can be committed along with your changes (`git commit -a`). It is not `.shipwright/compliance/compliance_overrides.log`, which the security verifier reads.

**Viewing measured context cost.** `track_context_cost.py` writes the file above on every turn; a plugin cannot wire it into anything Claude Code shows you automatically (it can no more edit your personal `~/.claude/settings.json` than it can set `autoCompactWindow` for you), so these are opt-in, operator-run:

- `uv run shared/scripts/tools/context_cost_summary.py show --project-root . --session-id <id>` -- print the current session's totals and per-phase breakdown on demand.
- Point your own `statusLine.command` (in `~/.claude/settings.json` or the project's `.claude/settings.json`) at `shared/scripts/tools/context_cost_statusline.py` for a running `$cost (N calls)` in the prompt line.
- `uv run shared/scripts/tools/estimate_context_pressure.py` -- whether the current session is getting full, judged by its measured exchange count. On demand only; no skill pauses on it.
- `uv run shared/scripts/tools/context_cost_readiness.py [--model <id>] [--effort <level>]` -- a `verify_local.py`-shaped check for whether `autoCompactWindow` is set and sized for the model, plus an honest report of the effort level you passed (never fabricated when you don't pass one).

**Cost as a quality dimension.** Measuring context cost is one thing; keeping
it controllable as a project ages is another. **[docs/token-cost-controllable.md](token-cost-controllable.md)**
is a threshold-based how-to for that: look up your project's own decision-log
size, and it names the two or three things worth doing for that band -- when
to set an auto-compact window, when an index for always-loaded files starts
paying for itself, when a single file read has silently stopped covering the
whole file regardless of instructions, and how to spend reasoning effort and
model tier deliberately in long sessions.

### TDD Workflow

Shipwright follows a strict test-first approach:

1. **Red** -- Write a failing test based on the spec's acceptance criteria.
2. **Green** -- Write the minimum code to make the test pass.
3. **Refactor** -- Clean up while keeping tests green.

Tests must pass before every commit. The constitution rule "fix the code, not the test" means assertions are never weakened to make failing tests pass.

### Code Review

Every section goes through up to three review layers:

1. **Self-review checklist** -- The building agent checks spec compliance, error handling, security, test quality, and naming before committing.
2. **Subagent code review** -- A dedicated `spec-reviewer` -> `code-reviewer` -> `doubt-reviewer` cascade examines the diff against the spec and flags issues. Triggers on diffs > 100 lines, security-sensitive files, or medium+ complexity iterates. **A standalone iterate spawns this cascade itself** (iterate `SKILL.md` Step 8), before the commit. A project whose `CLAUDE.md` carries the **standing-request** section spawns the cascade without asking — that section is the request. Without it, the iterate **asks you for the go-ahead before it starts reviewing** rather than quietly recording the pass as "not run" at the end; such policies are conditional, and one sentence lifts them for the rest of the session. Dynamic workflows and deep-research are never covered by that grant and are asked for every time. If you decline, the run records that in the review record and the external review carries the pass. Under `--autonomous` it cannot pause to ask — so *unless the session already holds permission*, in which case the cascade runs normally, it records the gap honestly and names it in the closing run summary. The campaign sub-iterate-runner never can -- it is a subagent without the `Agent` tool, so its cascade is delegated to the orchestrator (ADR-029, campaign mode only), which runs it at campaign-loop step `3f-bis`: after the sub-iterate is built and recorded, but **before its PR is merged**, so a spec-compliance REJECT can still stop delivery. The runner writes those rows `not_run` -- true when it writes them -- and `3f-bis` promotes them once the passes have actually run, so the record names whoever performed each one. Read that delegation as campaign-specific: taken as a general rule it tells every iterate not to spawn reviewers, which is exactly how runs reached `main` with no internal review. Each of the three stages closes its own row in the run's review record, so a finished run can show *which* reviews happened rather than asserting that they did: recording the code review as done while the spec-compliance stage never passed is refused, and a "done" row that carries no trace of an actual review — no findings, no provider, no reviewer name — no longer counts as one.
3. **External LLM code review (cascade)** -- Optional second-opinion gate that sends the same diff to ZDR-routed GLM + OpenAI in parallel against the section/iterate spec. Build: default-on after the internal spec/code/doubt cascade, opt-out via `shipwright_build_config.json` -> `external_code_review.enabled: false`. Iterate: default-on for medium+ runs on its own thresholds, with Branch A/B/C interactive opt-out (same flow as the mini-plan review). See `External LLM Review` in Chapter 6 for provider setup and the diff-exposure caveat. **It does not substitute for layer 2:** the external route is a generic code-quality opinion, so the Stage-1 spec-compliance HARD-GATE and the Stage-3 adversarial pass have no external counterpart. When the F11 floor is carried by the external review alone, the gate says so in its own output.

### Migration Safety

Database migrations receive special protection:

- Every `up.sql` migration automatically gets a corresponding `down.sql` in `supabase/migrations/_rollback/`.
- Destructive patterns (`DROP TABLE`, `DROP COLUMN`, `ALTER TYPE`) trigger a hook warning and require user confirmation.
- Production migrations always run `--dry-run` first, with explicit user approval before applying.

### Secret Scanning

The secret scanner runs on every file write or edit and detects:

- AWS Access Keys (`AKIA...`)
- API keys (`sk-...`, `ghp_...`, `gho_...`, `glpat-...`)
- Slack tokens (`xoxb-...`, `xoxp-...`)
- PEM private keys
- Hardcoded passwords and connection strings with embedded credentials

It automatically skips `.env.example`, test fixtures, lock files, and vendor directories.

**Suppression syntax (`nosemgrep` adjacency rule).** A `# nosemgrep:<rule-id>` directive MUST sit on the matched line or immediately preceding it; an intervening justification comment breaks attribution and Semgrep flags the call anyway. For multi-line calls flagged on a kwarg, write the directive as an inline trailing comment on that kwarg line. Full reference: `plugins/shipwright-security/skills/security/references/suppression-syntax.md`.

**Inline suppressions are ratcheted, so adding one is a two-file change.** `shipwright_inline_suppressions.json` freezes a `max_sites` per rule with a `rationale_ref` naming a recorded decision; a rule that gains a site — or has no entry at all — blocks in CI (`shared/tests/test_inline_suppressions_repo_guard.py`), and removing a rule's *last* site means deleting its entry. This is deliberately **not** an accepted-risk register entry: an offline reconciler would have to mirror the scanner and would drift, and a re-review date does not fit a permanent false positive at a fixed source site. Reasoning and the operator commands: [docs/security-ci-setup.md](security-ci-setup.md).

### Plugin-cache drift check

After `git push` to the dev repo, plugin-side fixes (under `plugins/*`, `shared/scripts/`, any `SKILL.md`) do **not** auto-sync to the Claude Code runtime cache at `~/.claude/plugins/cache/shipwright/`. Without `bash scripts/update-marketplace.sh`, fixes land in the repo but never reach runtime. `scripts/check_plugin_cache_sync.py` compares the repo head against the cache via per-file SHA-256 and reports drift.

**What "the tree" means — and why the two sides are established differently.** The repo side is **what git tracks** (`git ls-files`); the cache side is a **filesystem walk** minus build artefacts. That asymmetry is deliberate: the cache is copied from `~/.claude/plugins/marketplaces/shipwright`, a `git reset --hard origin/main` clone that holds exactly the tracked files, so "what git tracks" is precisely "what can ever reach the cache" — while the cache itself is not a git tree and has nothing to ask.

Two measured failures forced it. A checkout you have worked in carries files the clone can never hold (`shared/.coverage`, four `.shipwright_toolcall_count`, one more — all gitignored); walking them made each a permanent phantom "missing from cache" and turned the mandatory `--strict` run permanently red, which is the surest way to get a detective check ignored. And no exclusion list stays correct as directories are added: a bare `build` component hid all 29 tracked files of `plugins/shipwright-build/skills/build/`, its `SKILL.md` included, from **both** sides — so the most-edited plugin-side file in the repo could never drift.

Neither side uses an allowlist of extensions. Until 2026-08-01 the check compared seven suffixes, which left 44 of 1005 cached `shared/` files invisible: `shared/templates/` was 3/37 verified and `shared/prompts/` 3/9, both read from the cache at runtime and both able to vanish entirely under a green. Text is detected by content (a NUL byte means binary), so `.template` and extensionless prompt files still get CRLF→LF normalization and a Windows checkout does not false-drift against a Linux-synced cache. The cache-side skip set is `__pycache__` / `.git` / `.venv` / `.pytest_cache` / `node_modules` / `.in_use`; since only one side applies it, a meta-test asserts nothing git tracks lives under any of those names.

A zero is never read as agreement. `git ls-files` exits 0 and prints nothing inside a repo that tracks nothing under the path, and a tree can list files of which none can be read (offline cloud placeholders, a disconnected mount). Both are reported as a refusal to establish a basis, not as "in sync".

**Which version directory gets compared — the sync's answer, not a second opinion.** `update-marketplace.sh` copies each plugin into the directory named by `~/.claude/plugins/installed_plugins.json`, so the check reads that same file rather than deciding for itself. It used to take the highest SemVer directory present, which agrees only because the sync's last step deletes every version dir that is not the installed one — let one survive (a `rm -rf` that lost to a Windows file lock, a `claude plugin install` that materialised the repo's newer version, an aborted run) and the two halves describe different trees: the sync reports "up to date" while `--strict` reports drift with every repo file missing. Measured 2026-08-01, all 14 plugins carried repo version 0.31.0 against installed 0.2.x, so a survivor always sorts *above* the live directory. When the manifest cannot be read the highest version is still used, but the run says so — see `version_basis` below. This is the same defect class as the `.python-version` exclusion the comparator had to be taught: one contract, two implementations, pinned to each other by `shared/tests/test_plugin_cache_version_pin.py`.

The cache carries three trees, and all three are gated — a green means all were read:

| Cache tree | Reached at runtime as | Holds | Gated |
|---|---|---|---|
| `<plugin>/<version>/` | `${CLAUDE_PLUGIN_ROOT}` | each installed plugin (the version dir `installed_plugins.json` names) | yes |
| `shared/` | `${CLAUDE_PLUGIN_ROOT}/../../shared` | the shared tools every phase runs, including the F11 finalization verifier | yes |
| `plugins/<plugin>/` | `${CLAUDE_PLUGIN_ROOT}/../../plugins/shipwright-X` | the cross-plugin mirror (a symlink on POSIX, a real copy on Windows) | yes — own basis (see below) |

The mirror joined last (P2.29), once the SessionStart self-heal hook (`ensure_shared_cache.py`) started comparing each mirror's file set against its own repair source instead of one whole-tree sentinel — a gate built on the older sentinel-based healer would have inherited its blind spot. Its basis is always the literal string `"cache"`, never `git` or a `walk (<why not git>)` fallback: its repair source is itself a prior sync's cache-side copy — the plugin's own newest cached version, never `installed_plugins.json` (the healer doesn't consult that manifest either) — so there is no git-vs-clone line-ending seam to name. `scripts/cache_mirror_compare.py` holds the primitives; the healer still answers a different question (ABSENCE, via a file-set diff) than this check does (STALENESS, via the same CRLF-normalized content hashes as the other two trees).

**Reading the verdict.** `--json` carries `verified` (which trees this result actually covers), `ungated` (which it knowingly does not — empty now that all three trees are gated, kept in the schema for stability), per record a `basis` of `git`, `walk (<why not git>)`, or `cache` (the mirror's own), and per plugin a `version_basis` of `installed_plugins` or `latest (<why the manifest was not used>)`. The `version_basis` note is printed on the `ok` line as well as the WARN line, because a green over a guessed directory is the more dangerous half: a fresh higher version dir that happens to match the repo reads as "in sync" while the tree runtime actually loads is the stale installed one. `status: ok` alone reads the same whether `shared/` was compared or skipped — that ambiguity was the original bug, and a machine consumer needs to be able to tell. The human lines say the same: the `ok` line now names the mirror's own coverage (plugin count and file count), and both the `ok` and the WARN line name any `plugins`/`shared` basis that is not `git` — the mirror's permanent `cache` basis is deliberately kept out of that note, since it is not a degraded fallback. That basis note matters on a drift: if git refuses (`safe.directory` on a UNC path or a container uid) the repo side reverts to walking, the gitignored generated files reappear as phantom missing-from-cache, and the printed remedy would send you re-syncing a cache that was never the problem. A `plugins/` directory that exists but cannot be listed is its own status rather than a green over zero plugins.

Three things are reported without failing the gate. `cache_only_count` counts files the cache still has after the repo dropped them — deletions the sync has not propagated, which stay importable at runtime because `shared/scripts` is on `sys.path`. `unhashable_count` counts files git listed that could not be read; git states the expectation, so without it `tracked_count` would silently shrink to fit and a partial checkout would report `ok` over a partial basis. And an `.orphaned_at` advisory names every **gated** directory the cache manager has flagged for reaping; it prints only alongside drift, to explain it. On a healthy machine those markers are permanently present — all 8 top-level `shared/` subdirs carried one on a fully intact cache, re-written by a recurring sweep — because the marker means "not recognised as an installed plugin", true of `shared/` by construction. A warning that is on 100% of the time is indistinguishable from an incident. The reap itself is not missed: since this change a reap *is* drift.

```bash
uv run scripts/check_plugin_cache_sync.py             # fail-soft WARN by default
uv run scripts/check_plugin_cache_sync.py --strict    # exit 1 on drift (CI use)
uv run scripts/check_plugin_cache_sync.py --json      # structured output for tooling
uv run scripts/check_plugin_cache_sync.py --installed-plugins <path>   # non-default manifest
```

`--installed-plugins` defaults to the real manifest only when `--cache-root` is also the real one: it describes *that* cache, so pointing the check at another tree without naming a manifest falls back to the highest cached version rather than silently reading this machine's state.

The check is no-op when `~/.claude/plugins/cache/shipwright/` does not exist (typical CI runners), so it slots cleanly into a sanity-check pipeline without false negatives. Scope: shipwright dev repo only; end-users consuming the plugins on their own projects run the installed cache versions and never need this step.

### Pipeline Verifier and Phase Completion Canon

Shipwright ships a **pipeline-wide finalization verifier** that runs after every phase to catch cross-artifact drift: the kind of failure mode where the code compiles, the tests pass, but `decision_log.md` is out of date, the `CHANGELOG` is missing a bullet, or the build dashboard still shows last week's state. The verifier lives at `shared/scripts/tools/verify_phase.py` and is dispatched automatically through `plugins/shipwright-run/scripts/lib/phase_validators.py` between phases; you can also invoke it manually.

**What it checks, the Minimum Phase Completion Canon (C1–C5):**

| Step | Invariant | Severity |
|------|-----------|----------|
| **C1** | `phase_completed` event exists in `shipwright_events.jsonl` for the phase | ERROR |
| **C2** | `.shipwright/agent_docs/build_dashboard.md` mentions the phase | WARNING |
| **C3** | `.shipwright/agent_docs/session_handoff.md` canon-marker frontmatter names THIS phase and its latest recorded completion, and is not older than it. When another phase owns the note, the two phases are ordered against each other: the later one owes a note, the earlier one is a named skip | WARNING |
| **C4** | `.shipwright/agent_docs/decision_log.md` has an ADR referencing the phase | ERROR (decision-taking phases only) |
| **C5** | `CHANGELOG.md [Unreleased]` has a bullet under the right category | ERROR (user-facing phases only) |

Plus per-phase preventive checks: build verifies every section's test files exist on disk (**B3**) and every recorded section commit SHA is reachable via git (**B6**); the latter catches history rewrites before they contaminate compliance. Plan verifies section manifest consistency, FR orphans, and section-id validity. Design verifies every screen in `design-manifest.md` exists and every FR is linked to at least one screen. Changelog runs two Sonder-Checks: the latest `## [vX.Y.Z]` in `CHANGELOG.md` must match an existing git tag, and the top version must match the latest `git tag --list v*`.

C4 is skipped for design (transformation, not decision), test (events, not decisions), changelog (process), deploy (execution) and compliance (derived). C5 is skipped for plan (internal), test (results live in `shipwright_test_results.json`), changelog (owns its own prepend) and compliance. Severity is fixed per-check; you cannot downgrade an ERROR without touching the code.

**Running it manually.** Against a Shipwright-managed project:

```bash
# All phases (omits iterate unless --run-id is given)
uv run shared/scripts/tools/verify_phase.py --project-root . --phase all

# Single phase
uv run shared/scripts/tools/verify_phase.py --project-root . --phase build
uv run shared/scripts/tools/verify_phase.py --project-root . --phase plan --strict

# Iterate finalization (requires --run-id + --commit)
uv run shared/scripts/tools/verify_iterate_finalization.py \
  --run-id iterate-2026-04-14-xxx --commit $(git rev-parse HEAD)
```

`--strict` treats warnings as errors. The exit code is 0 for green (or warnings-only without `--strict`) and 1 for any error.

> **`--commit` is required for the traceability gates.** The two enforcing F11 gates (`removal_coverage`, `cross_layer_coverage`) fail-closed: they need `--commit` to diff base→head, so a commit-less `verify_iterate_finalization.py` (or `verify_phase.py --phase iterate`) reports `cannot enforce … no --commit` as an **error**, not a green skip. `removal_coverage` does this at **every** complexity (a removal is never trivial, and gating the refusal on the run's own self-reported complexity label was the defect — iterate-2026-08-01-coverage-gate-recompute-order); `cross_layer_coverage` runs at medium+ only, by a deliberate cost decision about scope. `removal_coverage` establishes the git context first, so a project that is not a git repository skips rather than erroring on a commit it was never going to have; `cross_layer_coverage` keeps the original order and reports the missing `--commit` first, so on a non-git project at medium+ it errors. This is a diagnostic behavior change — a commit-less error is not a real gate failure; pass `--commit $(git rev-parse HEAD)`. The pipeline/SKILL invocations already do.

> **`cross_layer_coverage` reads acceptance criteria, not just the FR row.** It decides "did behaviour change?" from the difference between the base and head specs. Comparing only the requirement's *table row* (name, layers) made it blind to the authoring pattern [`shared/fr-authoring.md` §3](../shared/fr-authoring.md) actually recommends — **folding**: recording a change as a new acceptance criterion on an existing requirement instead of adding a row. A folded change left the row untouched, so the gate always answered "could not determine". It now also compares each requirement's own acceptance criteria, so a folded change is attributed to the requirement it belongs to and checked at that requirement's layers. A spec edit that touches neither a row nor any criteria — an abstract, a quality requirement, prose between sections — is still reported as could-not-determine for a human to judge, never quietly passed.

> **The keystone gate: a changed acceptance criterion must have re-run its tests, green.** `cross_layer_coverage` above answers *which requirement's layers a change should be tested at*. The **Keystone AC gate** answers the sharper question one level down, and it runs in **CI on every pull request**, not at F11: *this PR edited acceptance criterion `FR-01.11/AC17` — did the tests bound to **that criterion** actually run, in this very CI job, and pass?* It reads the criteria out of `spec.md` itself (each carries a permanent `[ACnn]` marker), diffs them against the merge base, and then requires **every** test bound to a changed criterion to have run and passed — not merely one of them. Three consequences worth knowing before you meet it: a PR that changes code but no acceptance criterion passes untouched (it enforces spec-to-test consistency, not code-to-spec consistency); editing prose, a heading, or a README never fires it; and editing a criterion while quietly deleting the `@covers("FR-xx/ACnn")` tag that bound it to a test is a **hard block**, because that is the same thing as deleting the check. Criteria with no test yet are **reported, not blocked** — the gate protects what is bound and grows as binding does. It runs after the traceability-manifest regeneration step for a reason: that step rewrites the evidence from the run's own test output first, so a hand-edited manifest claiming green cannot change the verdict.

> **Two feeder checks, deliberately asymmetric.** Alongside the keystone gate, two more CI-only checks close the same job. `AC coverage ratchet` answers *"AC without a test"* — this is **anti-ratcheted**, not hard: a real legacy backlog exists (most minted acceptance criteria have no test bound to them today), so it only blocks a *newly* unbound criterion that isn't already in the grandfathered baseline (`shipwright_ac_coverage_baseline.json`), never the pre-existing backlog. `Orphan AC binding` answers the opposite case — *"a test whose AC vanished"* — and is **hard from day one, with no baseline at all**, because nothing has ever checked whether a test's binding still points at a real criterion, so there is no backlog to forgive. It catches an outright-deleted or renumbered criterion that still has a test pointing at it, and — separately — a binding quietly dropped in a PR that never touches the criterion's own wording, detecting that first PR of a two-step way to defeat the keystone gate (drop the binding in one PR, edit the now-unbound criterion in a later one) whenever the base commit's own manifest record of the binding is trustworthy — not unconditionally, since that arm's only evidence is a stale-by-construction base artifact.

> **A third check, advisory-only, never a gate.** `Check-body suspects` flags an acceptance criterion whose own text is unchanged, that has a test bound to it whose *body* was edited in the same PR — a co-occurrence worth a human's attention (was the assertion refactored, or quietly weakened?), never a verdict the check renders itself. Its own CLI returns success unconditionally: a clean run, a flagged suspect, and an infrastructure fault are all reported in its JSON output, never through the process exit code, so it can never become a merge blocker even by accident.

Full canon definition, skip criteria, and per-plugin coverage matrix live in [docs/hooks-and-pipeline.md § Minimum Phase Completion Canon](hooks-and-pipeline.md#minimum-phase-completion-canon-c1c5).

### Phase-Quality Audit (Consolidated Stop-Hook)

Beyond the orchestrator-driven Canon, Shipwright runs a **consolidated Stop-Hook audit** at the end of every plugin session, orchestrated or standalone. It's observability, not a gate by default: the hook writes findings to `.shipwright/compliance/skill-compliance/` and regenerates three summary files but never blocks the session.

The audit covers six categories:

| Category | Count | Example checks |
|---|---|---|
| **Canon** | 5 (C1-C5) | phase_completed event, dashboard freshness, session handoff |
| **Workflow** | 13 (W1-W7, Sec1-Sec2, Cmp1-Cmp2, D1-D2) | TDD order, F11 external review, coverage threshold, smoke-test status, git tag existence |
| **Infrastructure** | 4 (I1-I4) | RTM/test-evidence/change-history/SBOM freshness vs phase events |
| **Traceability** | 2 (T1-T2) | every spec FR mapped in RTM, no orphan RTM rows |
| **Quality** | 2 (Q1-Q2) | ADR substance, planned sections ⊆ build completed |
| **Spec** | 10 (S1-S10) | spec.md + FR headings, iterate-spec for medium+, CLAUDE.md + README presence + freshness, FR coherence |

**Tier classification:** Of the 36 checks, 24 are Tier-1 (candidate for enforcement after burn-in) and 12 are Tier-2 (heuristic, never enforcement). Tier-2 ids are `W1`, `I4`, `T2`, `Q1`, `S3`, `S4`, `S5`, `S7`, `S9`, `S10`, `Cmp1`, `D2`; they always land as WARN/SKIP and carry `"tier": 2` so the dashboard can group them as low-signal.

**Artifacts** (deterministically regenerated, hard-capped). All four live under
the gitignored `skill-compliance` dir; the 3 `.md` roll-ups are transient derived
caches (never tracked → idle `main` stays clean):
- `.shipwright/compliance/skill-compliance/<phase>-<run_id>-<session>.json`: per-run finding (atomic, GC after 90 days)
- `.shipwright/compliance/skill-compliance/_report.md`: last 10 runs, markdown table
- `.shipwright/compliance/skill-compliance/_findings.md`: last 5 runs, source for SessionStart-Injection
- `.shipwright/compliance/skill-compliance/_dashboard.md`: phase × category matrix

**Enforcement rollout (staggered, default OFF in code):**

| Flag | Default | Effect |
|---|---|---|
| `SHIPWRIGHT_PHASE_QUALITY` | `1` (on) | `0` → hook disabled entirely (rollback lever) |
| `SHIPWRIGHT_PHASE_QUALITY_MODE` | `audit_inject` (on) | `audit_only` → disables SessionStart injection, findings only in dashboard files. Default injects ≤5 Tier-1 FAILs as `additionalContext` at next session start, as information only |
| `SHIPWRIGHT_ENFORCE_CRITICAL_GATES` | `0` | `1` → orchestrator blocks phase-transition on `W5`/`W6`/`W7` FAIL |
| `SHIPWRIGHT_SKIP_QUALITY_CHECK` | — | comma-separated check ids to mark as SKIP (e.g. `C4,S9`) |
| `SHIPWRIGHT_AUDIT_OVERRIDE_REASON` | — | required when using `SHIPWRIGHT_SKIP_QUALITY_CHECK` |

The audit hook is always greenfield-safe (silent no-op when neither `shipwright_*_config.json` nor `.shipwright/agent_docs/` is present) and non-blocking (exit 0 even on internal errors). Hook wiring, finding schema and the detailed check catalog live in [docs/hooks-and-pipeline.md § audit_phase_quality_on_stop.py](hooks-and-pipeline.md#shared-hook-audit_phase_quality_on_stoppy).

---

## 10. Generated Documentation

Shipwright generates and maintains documentation throughout the pipeline. You do not write these files manually -- they are created and updated as a side effect of each phase.

### .shipwright/agent_docs/ Directory

The `.shipwright/agent_docs/` directory is the project's knowledge base for AI agents. Its contents:

| File | Purpose | Updated By |
|------|---------|-----------|
| `architecture.md` | System overview, stack table, data flow, security model. Carries a `<!-- shipwright:architecture v=N last-sync=<sha> -->` marker that the Group F5 detective audit uses to detect diagram drift against architecture-impacting decision-drops | `/shipwright-project` |
| `conventions.md` | Code patterns, naming, git workflow, component examples | `/shipwright-project` |
| `decision_log.md` | Architecture Decision Records (ADR format). Compact one-row entries with mandatory 500-char field caps; long-form prose lives in the flat `.shipwright/planning/adr/<run_id_sanitized>-<slug>.md` spec folder | All phases |
| `session_handoff.md` | Recovery document: last events, git state, resume instructions. Local view, gitignored | Iterate finalization; runtime mirror at `.shipwright/agent_docs/runtime/session_handoff.md` (gitignored) |
| `build_dashboard.md` | Project activity: the 20 newest changes, test status, pipeline, build history. Committed at each release, naming the version (iterates do not commit it; pipeline phases still do) | Release (`/shipwright-changelog`); iterate finalization rewrites the local copy; runtime mirror at `runtime/build_dashboard.md` (gitignored) |
| `triage_inbox.md` | Aggregated Triage Inbox rendered from `.shipwright/triage.jsonl` (see § 4.11). Local view, gitignored | Iterate finalization via atomic `os.replace` from the runtime mirror; Stop hooks write `runtime/triage_inbox.md`, and this path too where git neither tracks nor sees it |
| `iterates/<run_id>.json` | Compact per-iterate record (one file per iterate; legacy `iterate_history` array is migration-only) | Iterate finalization (F5c, 200-entry retention) |
| `iterates/<run_id>.test-results.json` | Exact immutable test-results evidence for that run; validated against the embedded run id | Iterate finalization (F5c; tracked with the run, not pruned by summary retention) |
| `decision-drops/<run_id>.json` | Per-iterate ADR draft, aggregated at `/shipwright-changelog` release into sequentially-numbered `decision_log.md` entries (tracked in the writing iterate's own worktree/PR — only the local `INDEX.md` render stays gitignored) | Iterate F3 |
| `decision-drops/bullets/<target>--<run_id>--<wt8>--<nonce>.md` | The **doc inbox**: one architecture / convention / learning note per file (`write_doc_bullet.py`; iterate F2/F3a, build, test and deploy reflection). A release does not copy the notes into the documents. Independent reviewers without tools judge each waiting note (`judge_doc_notes.py`): Claude plus GPT and GLM over your configured review routes; a second Claude reviewer stands in for one that is not configured, and two Claude reviewers decide when neither is. With a review gateway configured nothing is decided until `doc_note_panel.external` is false. All say keep: the note's own words become a rule. All say delete: it is removed. Notes travel in batches of five; when a reviewer flags one, the others of its batch wait for the next release. Code keeps a note away from every reviewer and hands it to you when it holds a link, invisible characters, wording about reviewers, safeguards, the constitution or the other notes, one of a fixed list of destructive or remote-execution commands (for example `rm -rf`, `git push --force`, `reset --hard`, `Remove-Item -Recurse`, `DROP TABLE`, `sudo`, `| bash`), or, with an outside model, a secret or personal data. That list is a net, not a guarantee. Each applied note is recorded in `decision-drops/routing/decided.jsonl` (file name, answer, who decided, votes, text hash); to get a removed note back, run `git log -1 --diff-filter=D --format=%h -- <note path>` and then `git show <hash>^:<note path>`. A split, a constitution flag or a note code holds back comes to you (`uv run shared/scripts/tools/route_bullets.py --list --needs-me`, then `--answer <file> rule`); a missing answer leaves the note for the next release, and no release waits. **What leaves your machine:** each note's rule wording and the lines of the target document's rules sections go to the outside models you configured. In `.shipwright/config/shipwright_iterate_config.json`, `"doc_note_panel": {"external": false}` keeps them with Claude and `{"enabled": false}` switches the reviewers off. The iterate context load shows the 20 newest plus `N more pending` | Iterate F2 / F3a, build / test / deploy |
| `decision-drops/routing/<note name>.json` | Proposal, reviewer verdicts and answer for one waiting note. A release applies answered notes (by you or by agreeing reviewers, `answered_by`) in the release commit: `rule` adds one line under `## Rules`, `check` adds it marked `(pending check: card X)` and files a backlog card, `constitution` marks it the same way (the constitution file is never edited), `delete` removes the note | `/shipwright-changelog`, `route_bullets.py` |
| `compliance_overrides.log` | Override log and gate input: the operator or model appends `OVERRIDE` (attribution only, not proof of human approval); the hook appends only `CONSUMED` | The RTM and security-scan hooks read it |

**Runtime/tracked split.** Stop hooks write live mid-session state to `.shipwright/agent_docs/runtime/` (gitignored via re-exclude in the allowlist block); iterate-finalize writes the variants above, and for the two gitignored views the Stop hooks do too, only where the project no longer tracks them. The split closes the recurring "main is dirty after every session" regression class while preserving mid-session inspection: `cat .shipwright/agent_docs/runtime/triage_inbox.md` for fresh state; the other copy reflects the last iterate's snapshot.

**The handover note and the triage inbox are no longer committed.** If your project still tracks them, your next `/shipwright-iterate` stages their removal from git and tells you. Your files stay on disk and nothing is committed on its own: the removal is part of that iterate's pull request. When you later pull the merged change into your main checkout, git removes the two files there; a copy is kept in `.shipwright/runtime/untracked-views/` and each file is rebuilt when a session turn next ends in that checkout. A session end only replaces its own unedited output: a note written by someone else (you, a build or iterate step) stays until its writer rewrites it. Delete the file to let the session end take it over again. If the pull refuses because of local edits to one of them, run `git checkout -- <path>` and pull again. To keep one tracked for good, add the line `!/<path>` after the Shipwright block in `.gitignore` and commit it; `git restore --staged <path>` only holds for the current iterate.

### CLAUDE.md

The project master document, generated during `/shipwright-project`. It stays lean (approximately 200 lines) and follows a progressive disclosure pattern:

- **WHAT** -- Stack and purpose (2-3 lines).
- **HOW** -- Build, test, lint, deploy commands.
- **Structure** -- Folder layout.
- **Key Files** -- Important files with one-line descriptions.
- **Gotchas** -- Project-specific pitfalls.
- **Context** -- References to `@.shipwright/agent_docs/` files, loaded on demand.

**Keep-it-lean rule (enforced).** CLAUDE.md is orientation plus a terse invariant index -- it is loaded into every session, so every line costs context on every future change. A new invariant or DO-NOT rule is **one line + a pointer** to the ADR or conventions entry that carries the rationale; the full reasoning lives there, not in CLAUDE.md. Both producers (the greenfield template and `/shipwright-adopt`'s renderer) seed this rule into the generated file, and iterate finalization enforces it: a change that net-grows CLAUDE.md by more than **30 lines** fails the `check_agent_doc_budget` gate (deliberate exception: set `SHIPWRIGHT_CLAUDE_MD_GROWTH_OK=1` for that run -- the skip is reported visibly). The gate is forward-only: existing long files never block an iterate that does not grow them further.

### Decision Log (ADR Format)

Each decision record follows the ADR template: Status, Context, Decision, Consequences (including rejected alternatives). Profile-level decisions (stack, auth pattern, folder structure) are implicit in the stack profile. Only project-specific decisions go in the log.

**Per-field length budget (hard-enforced).** Every new ADR field (context / decision / consequences / rationale / rejected) must fit in **500 characters**. `decision_log.md` is always-loaded Layer-1 context; verbose entries inflate every future iterate's prompt. The writers (`write_decision_log.py`, `write_decision_drop.py`) exit non-zero on overflow with a message pointing at the spec folder. Existing ADRs are not rewritten; the gate is forward-only.

**Replacing a decision.** Pass `--supersedes ADR-NNN[,ADR-NNN]` to either writer when a new decision replaces earlier ones. The drop writer requires the answer (`--supersedes none` when it replaces nothing) and also `--kind decision|finished-work`; a `finished-work` drop is folded with its full text and `Status: deprecated`, and a drop written before these questions folds as a decision. A caller of your own that writes drops must pass both. The new entry gets a `Supersedes` line; each replaced entry gets `Status: superseded` and `Superseded-by`. A missing or already replaced target is refused and nothing is written (a drop with such a target at release time stays on disk and is reported). `decision_log_index.md`, which agents read first, lists only the decisions in force, one `ADR-NNN date title` row each; superseded, deprecated and rejected ones are listed in `decision_log_index_superseded.md` beside it.

**ADR spec folder:** `.shipwright/planning/adr/<run_id_sanitized>-<slug>.md`, flat, one file per ADR, named by `run_id` rather than a hand-guessed number — `run_id` is already globally unique, so nothing to coordinate across parallel iterates (a numeric `<NNN>-<slug>.md` convention preceded this and let branch-time guesses collide; existing files in that shape are grandfathered and reported, not renamed, by `iterate-2026-08-08-index-readers-adr-lock`). Drops opt in via `--spec-ref <path>`; aggregation renders a `**Details:** [filename](../planning/adr/...)` link. `INDEX.md` beside them is generated, never hand-edited — each row's label is that ADR file's own first `#` heading, so retitle the ADR rather than the index. It is refreshed both when a drop is written (iterate F3) and on every release pass; regenerate by hand with `uv run {shared_root}/scripts/tools/rebuild_adr_index.py --project-root .`. Schema lives at [shared/schemas/decision_drop.schema.json](../shared/schemas/decision_drop.schema.json).

### Event Log

`shipwright_events.jsonl` is an append-only JSONL file in the project root. Every build section, iterate change, test run, and phase transition is recorded as a JSON event. This is the single source of truth for all compliance reports and the activity dashboard. Events are never edited -- corrections use `event_amended` entries that reference the original event's ID.

**One file per run (optional).** A repo can store its events as one file per run in `.shipwright/events/drops/` instead of the single file, so parallel branches never conflict in the event log. A repo opts in with `events_layout` in `shipwright_sync_config.json`; a repo without the key keeps the single file. Before switching, every machine must run the current Shipwright plugin (an older plugin silently keeps writing to the single file) and the Command Center WebUI must be version 0.31.0 or newer. How to switch, check, fold and roll back is in the "Event-log layout: one file per run" section of `docs/hooks-and-pipeline.md`.

### Project Activity Dashboard

`.shipwright/agent_docs/build_dashboard.md` shows the project's current state, derived from the event log. The most recent changes appear at the top (newest first), followed by test status, pipeline progress, and build history grouped by split. This is the first file an agent reads to understand what has happened and what to do next.

### Compliance Reports

The `/shipwright-compliance` skill generates audit-ready documentation from the event log:

| Report | Contents |
|--------|----------|
| **Compliance Dashboard** | Page one (at most 40 lines): the grade line, which says what is not fine under the grade (for example "Grade A (92/100), but the cross-check is 121 days old and failed"), then a table of the capabilities, one row each as long as they fit (key scenarios proven, requirements covered, open gaps); when they do not all fit, the ones with the most gaps come first and the full table is folded just below. Control dimensions, security, quality indicators (bloat included) and the review table follow folded; links to all artifacts |
| **Requirements Traceability Matrix (RTM)** | Maps every requirement to work events that verify it, grouped by capability, with one plain status per requirement, the tests passing, the date it was last verified and the key scenarios it belongs to |
| **Test Evidence** | Per-requirement test drill-down and the real full-suite runs (the per-event history is in the RTM) |
| **Change History** | Conventional Commits mapped to requirements, with commit hashes and timestamps |
| **SBOM (Software Bill of Materials)** | Dependencies with versions, extracted from `package.json` / `package-lock.json` |
| **Test Traceability** (`test-traceability.json`) | Per-FR, per-layer test coverage derived from `@FR-XX.YY` test tags (Section 4.6) — the machine-readable index the RTM's coverage columns are rendered from |
| **Intent Report** (`intent-report.json`) | The same numbers as page one of the dashboard as data (written only when the project has an `intent.md`; gitignored, regenerated with every compliance run). Shape: `shared/schemas/intent_report.schema.json`; read it through `read_intent_report` in `shared/contracts/compliance.py` |
| **CI Security** (`ci-security.json`) | Public-safe summary pulled from the latest `security.yml` CI run: findings by severity, critical-gate pass/fail, accepted-risk register with expiry — no finding detail |

#### How current are these documents?

Two different answers, and the distinction matters if you are relying on them.

**In your working tree:** current. Compliance is regenerated incrementally after each pipeline phase and at every iterate finalization, so what you see locally reflects the state at that moment.

**Committed on the default branch:** current **as of the last release or documents-only refresh** — not continuously. That is a deliberate choice, and the seven files say which state they describe: each markdown document's `Source-State:` line carries `base=<commit>` (what it was computed from) and, when it shipped with a release, `release=<tag>`. For audit evidence a fixed point is a better claim than a moving one.

**Why not continuously?** Because a branch cannot compute them correctly. These documents are *derived* — every line is recomputable from `shipwright_events.jsonl`, `.shipwright/triage.jsonl` and git history, all of which already ship — but a branch-local derivation reads the *branch's* git history and an event log missing every branch merging alongside it. Measured on 2026-07-27: the default branch's committed change history over-counted commits by 11 and named a commit that had never been on it. Twenty-five parallel branches also all rewrite the same seven files regardless of what they changed, producing conflicts in series. So iterate branches do not carry them (`check_no_derived_snapshots_committed` enforces it), and the refresh happens where one branch, one human and one reviewed pull request make it correct.

**To refresh them between releases**, run `/shipwright-compliance --refresh-pr`. It recomputes the documents and opens an ordinary documents-only pull request — same checks, same visibility as any other change, under your own GitHub login. There is no bot with write access to the default branch, no deploy key, and no exception to the branch-protection rule anywhere in this path.

The moment you need current evidence is the moment to run it. The rest of the time a fixed, honestly-labelled point is enough.

**Two documents nearby are not in the set.** `.shipwright/agent_docs/build_dashboard.md` is rewritten by the release itself and committed in the release commit, with the version in its header; in a project driven by iterates, the committed copy shows the last release between releases. `.shipwright/agent_docs/triage_inbox.md` is a local, gitignored view of `.shipwright/triage.jsonl`: read the backlog itself (or the Command Center) on another machine.

**One exception inside the set.** `ci-security.json` is derived from the **latest completed CI security scan**, not from the repository, so its freshness is not a property of the commit it ships in. It states its own `source` and `scan_date`, and the refresh reports when that scan predates the code beside it. It never blocks a release: a release is not held for a scan that has not landed.

### Reading a Shipwright Project from Outside

If you inherited a Shipwright-generated repository (or are reviewing one without going through the pipeline yourself), this is the orientation guide. It explains **where each kind of fact lives** so you do not have to read every file to find one answer.

The framework deliberately does not aggregate this information into a single `PROJECT.md` per repo. An aggregate file becomes a view over other files and drifts the moment any of them changes. Instead, learn the structure once, then read source-of-truth files directly. The same approach is why a Replit-style `replit.md` is not generated: views drift, conventions do not.

#### Reading Order

Read these in order. Stop as soon as you have the answer you need; most reviews never need to go past step 3.

| # | File | What you learn | Time |
|---|------|----------------|------|
| 1 | `README.md` | What this project is, how to install, how to run | ~1 min |
| 2 | `CLAUDE.md` | Stack, build/test/deploy commands, structure, key files, gotchas | ~3 min |
| 3 | `.shipwright/agent_docs/conventions.md` | Code patterns, naming, git workflow, component examples | ~5 min |
| 4 | `.shipwright/agent_docs/architecture.md` | System overview, stack table, data flow, security model | ~5 min |
| 5 | `.shipwright/agent_docs/decision_log.md` | Architecture Decision Records: why each non-obvious choice was made | scan-based |
| 6 | `.shipwright/agent_docs/session_handoff.md` | Most recent state: last commit, last test status, last completed phase | ~1 min |
| 7 | `shipwright_*_config.json` | Pipeline state machine: current step, completed steps, project metadata. Several files (run, project, plan, build, test, deploy, security, sync); grep the one whose name matches your question | scan-based |
| 8 | `.shipwright/agent_docs/area_catalog.json` | Stable project-owned areas and their path patterns; produced by one shared tool from Project/Plan/Adopt/Build/Iterate evidence | scan-based |
| 9 | `shipwright_events.jsonl` | Append-only event log, single source of truth for what happened, when. Compliance reports and the activity dashboard derive from this | scan-based |

Files 1–4 are the primer. Files 5–9 are reference material: you grep them for a specific question, you do not read them cover to cover.

#### Single-Source-of-Truth Map

When you have a specific question, go directly to the file that owns the answer. Do not infer from `CLAUDE.md` if the canonical answer lives elsewhere; `CLAUDE.md` is a summary and may be a step behind on details.

| Question | Authoritative File | Why |
|----------|-------------------|-----|
| What stack / framework? | `shipwright_run_config.json` (`profile`) + `.shipwright/agent_docs/architecture.md` (Stack table) | Profile is normative; architecture.md expands it |
| What conventions / code style? | `.shipwright/agent_docs/conventions.md` | Single source, never duplicated |
| Why was X chosen over Y? | `.shipwright/agent_docs/decision_log.md` | ADR format with rejected alternatives |
| What did the last iterate do? | `shipwright_events.jsonl` (most recent `work_completed`) + `.shipwright/agent_docs/build_dashboard.md` | Event log is canonical; dashboard is a rendered view |
| What test status right now? | `shipwright_test_results.json` | Last test run, pass/fail counts per layer |
| What requirement maps to which file? | `shipwright_sync_config.json` (if present) | FR ↔ file mapping |
| Which stable area owns this path? | `.shipwright/agent_docs/area_catalog.json` | Canonical deterministic area/path-pattern contract; not an LLM startup input |
| What requirements does this project even have? | `.shipwright/planning/*/spec.md` | IREB-aligned FR/NFR specs |
| Where in the pipeline are we? | `shipwright_run_config.json` (`status`, `phase_tasks[]`) + `phase_history` for "which step ran when" | Pipeline state machine; `phase_tasks[]` (via `phase_tasks_progress`) is the live cursor, `phase_history` is the trail |
| What sections has build completed? | `shipwright_build_config.json` (`completed_sections`) | Per-section build state lives here, not in run config |
| What iterates have run? | `.shipwright/agent_docs/iterates/*.json` (one file per iterate); fall back to legacy `iterate_history` array in `shipwright_run_config.json` for older projects | One file per iterate; the run-config array is migration-only for older projects |
| What was the most recent decision? | `.shipwright/agent_docs/decision_log.md` (latest ADR) | Forward-only append |
| Did anyone override a hook? | `.shipwright/agent_docs/compliance_overrides.log` | Override log (attribution, not approval); an input to both gates |

#### Quickstart Pattern

Every Shipwright project follows the same three-command shape, regardless of stack. The actual commands come from `CLAUDE.md` (the `## HOW` section). The pattern:

```bash
# Setup — install dependencies
<package-manager> install        # e.g. npm install, uv sync, bun install

# Run — start the dev server (a Shipwright project has one canonical dev command)
<dev-command>                    # e.g. npm run dev, uv run dev, etc.

# Test — at minimum the unit tests; CLAUDE.md lists optional integration / E2E commands
<test-command>                   # e.g. npm test, uv run pytest, etc.
```

If `CLAUDE.md` does not show one of these, that path is not used in the project; there is no second-guessing.

#### When to Reach for Which Skill

Once oriented, common follow-up actions:

| You want to... | Skill | Notes |
|----------------|-------|-------|
| Make any code change (feature / fix / refactor) | `/shipwright-iterate "<description>"` | Adaptive complexity; runs the right amount of process |
| See the running app in a browser | `/shipwright-preview` | Starts the dev server, returns the URL |
| Run tests on demand | `/shipwright-test` | Auto-detects unit/integration/E2E from profile |
| Check that artifacts are still in sync | `/shipwright-compliance` | Cross-artifact detective audit (10 check groups, A–I and P) |
| Tag a release | `/shipwright-changelog` | Aggregates `[Unreleased]` entries, bumps semver, opens PR |
| Deploy to DEV/PROD | `/shipwright-deploy` | DEV auto, PROD manual (per design principle) |

Avoid editing files directly when the skill exists; the skill keeps `.shipwright/agent_docs/`, `shipwright_events.jsonl`, and compliance reports in sync. Hand-edits silently produce drift that `/shipwright-compliance` will flag later.

#### Why No Aggregated Project Summary File

Frameworks like Replit ship a single `replit.md` that aggregates setup, API, deployment, troubleshooting into one file. It looks hand-off-friendly on day one. Six iterates later, half of it is wrong: the aggregate is a view over files that have moved on, and nothing forced it to update.

Shipwright takes the opposite approach: each file owns one concern. `CLAUDE.md` is the entry point and stays lean (~200 lines). Detail lives in `.shipwright/agent_docs/`. Pipeline state lives in `shipwright_*_config.json`. Compliance evidence lives in `shipwright_events.jsonl`. There is no synthesized "everything" file because there is no way to keep one in sync without paying drift in tokens or operator attention every iterate.

The price is that you read 2–3 files to onboard instead of 1. The benefit is that what you read is current.

---

## 11. Troubleshooting

| Issue | Cause | Fix |
|-------|-------|-----|
| "Plugin not found" when typing `/shipwright-run` | Shell alias not loaded, or plugin paths wrong | Run `type shipwright` to check alias. Verify `~/shipwright/plugins/shipwright-run/.claude-plugin/plugin.json` exists. |
| `uv: command not found` | uv not in PATH after installation | Restart terminal, or add: `export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"` (the astral installer writes uv to `~/.local/bin`) |
| "Python version too old" | System Python is below 3.11 | Run `uv python install 3.11` -- uv manages Python versions for you. |
| Hooks fail with "permission denied" | Python/shell scripts not executable | Run `chmod +x ~/shipwright/plugins/*/scripts/**/*.py ~/shipwright/plugins/*/scripts/**/*.sh` |
| Context window exceeded during large project | Project too large for a single session | Type `/clear` in Claude Code. Shipwright saves state to config files and resumes from the handoff document. |
| External review prompt appears every run | No API key set for OpenRouter or OpenAI | The skill prompts in Step 5 Branch B rather than silently skipping. Fix: add `OPENROUTER_API_KEY=...` to `.env.local` at the repo root. To permanently opt out, set `external_review.feedback_iterations: 0` in `shipwright_iterate_config.json` (the only file the resolver reads for this setting -- a `shipwright_plan_config.json` copy of the key has no reader). Both `/shipwright-plan` and medium+ `/shipwright-iterate` then rely on the internal reviewers (`opus-plan-reviewer` and `architecture-internal-reviewer`), which already ran (`opus-plan-reviewer` carries the gate). `/shipwright-plan`'s self-review fallback only applies if `opus-plan-reviewer` itself could not run; `/shipwright-iterate` runs a self-review at trivial and small size only; from medium upwards the internal reviewers carry the review. |
| Git operations fail (PR creation, changelog) | GitHub CLI not authenticated | Run `gh auth login` and follow the prompts. |
| Deploy fails with auth error | Jelastic token expired or invalid | Generate a new token in the Infomaniak Jelastic Dashboard under Settings > Access Tokens. |
| `/shipwright-security` reports "no backend available" | No scanner installed | Install OSS tools (semgrep, trivy, gitleaks; recommended). Aikido credentials (`AIKIDO_CLIENT_ID`, `AIKIDO_CLIENT_SECRET`) work as a legacy fallback. |
| Build hangs after multiple fix attempts | Agent stuck in a debugging loop | The constitution limits retries to 3 attempts, then escalates. If it still loops, type "stop" and review the error manually. |
| Invalid JSON in `shipwright_events.jsonl` | Interrupted write or manual editing | Run `uv run shared/scripts/tools/validate_event_log.py --project-root .` -- the reader skips corrupt lines automatically, but the validator will identify them. |
| Commit exists but no event recorded | Agent crashed after commit but before event recording | Run `validate_event_log.py` -- it checks git history against events and reports unmatched commits. |
| Compliance reports empty after update | Event log missing or no events | Ensure `shipwright_events.jsonl` exists. For existing projects, run `uv run shared/scripts/tools/convert_configs_to_events.py --project-root .` to migrate from config files. |

---

## 12. Updating Shipwright

### Marketplace Installation (Recommended)

Run the update script from the Shipwright repo:

```bash
bash scripts/update-marketplace.sh
```

This fetches the latest code from GitHub (`claude plugin marketplace update`) and refreshes each plugin's local cache (`claude plugin update`). Restart your Claude Code session afterward.

**Manual alternative** (update individual plugins):

```bash
claude plugin marketplace update shipwright
claude plugin update shipwright-iterate@shipwright
claude plugin update shipwright-build@shipwright
# ... repeat for other installed plugins
```

### Shell Alias Installation

If you installed via shell alias instead of marketplace:

```bash
cd ~/shipwright && git pull && uv sync
```

`uv sync` re-installs Python dependencies if they changed. If nothing changed, it completes in under a second.

### What Takes Effect When

| Change Type | When It Takes Effect |
|-------------|---------------------|
| SKILL.md changes | After session restart |
| Python script changes | Immediately (scripts are loaded fresh each run via `uv run`) |
| Hook changes | Immediately (hooks are re-read each session) |
| Marketplace plugin updates | After `claude plugin update` + session restart |
| New plugins added | After updating your shell alias or marketplace config to include them |
| Profile changes | On next `/shipwright-run` (profile is read at pipeline start) |

### Checking What Changed

```bash
cd ~/shipwright && git log --oneline -10
```

Or read `CHANGELOG.md` in the repository root for release notes.

---

## 13. Command Center (WebUI)

Running more than one Shipwright project at once? The **Shipwright
Command Center** is an optional local web application that gives you
**one Kanban board across every project**, a live transcript per task,
and a global inbox for every "Claude needs permission to..." prompt,
so you stop hunting between VS Code windows to see where
everything stands.

The web server never spawns Claude itself. When you hit **Launch** on a
task, the `claude` command auto-runs in an embedded terminal pane on the
task detail page: the embedded terminal hosts a shell, Claude runs
inside it. The Command Center watches the resulting session transcript
live, fire and forget:
the dashboard updates while you keep coding.

The Command Center lives in its own repo:
**[shipwright-webui](https://github.com/svenroth-ai/shipwright-webui)**.

### Quick start

```bash
npx @svenroth-ai/shipwright@latest
```

One command installs/updates the `/shipwright-*` plugins **and** the Command Center, then boots it on **:3847** and opens it in your browser — re-running the same command later is how you update. Add `--webui-only` to boot the Command Center without touching the plugins.

<details>
<summary>Building from source instead (contributors, or an unpublished checkout)</summary>

```bash
git clone https://github.com/svenroth-ai/shipwright-webui.git ~/shipwright-webui
cd ~/shipwright-webui
make install       # npm install in server/ + client/
make dev-server    # Terminal 1 — backend on :3847
make dev-client    # Terminal 2 — frontend on :5173
```

Then open <http://localhost:5173>.
</details>

The full user guide (installation,
daily workflow, recommended terminal setup, custom actions for your
own slash skills, Windows autostart) lives at
**[docs/guide.md](https://github.com/svenroth-ai/shipwright-webui/blob/main/docs/guide.md)**
in the WebUI repo.

---

## Appendix A: Glossary

### Plain-Language Index

If you encountered an unfamiliar term in this guide, this is the fast way in. Each row leads with the plain-language description, then names the industry-standard term used in the rest of the doc. The full formal table below covers more.

| If you mean… | Official term |
|---|---|
| Description of what the app should do, who it's for, and what it must not do | **IREB-Spec** (a requirements specification written per IREB practice) |
| Log of architectural decisions with rationale (why this database, why this pattern) | **ADR** (Architecture Decision Record) |
| Coverage matrix where every requirement points at the test that proves it | **RTM** (Requirements Traceability Matrix) |
| Inventory of every third-party component in the app, for license and CVE tracking | **SBOM** (Software Bill of Materials) |
| Standardized commit-message format (`feat:`, `fix:`, etc.) so version history is machine-readable | **Conventional Commits** |
| A checkpoint between two pipeline steps where output is verified before the next step starts | **Phase Gate** / **Quality Gate** |
| The whole system of guides (Specs, Conventions) and sensors (Tests, Reviews, Scanners) that steers AI output before and after generation | **Harness** (Martin Fowler 2026: "harness engineering") |

### Formal Glossary

| Term | Definition |
|------|-----------|
| **Split** | A shippable chunk of functionality within a larger project. Shipwright decomposes projects into splits during the project phase. Each split gets its own spec, plan, and build cycle. |
| **Section** | The smallest unit of implementation within a split. Each section maps to a single Conventional Commit and produces a `work_completed` event in the event log. Sections are defined during the plan phase and built sequentially. |
| **Event Log** | An append-only JSONL file (`shipwright_events.jsonl`) recording every significant action in the project: section completions, iterate changes, test runs, and phase transitions. All compliance reports and the activity dashboard are derived from this log. |
| **Work Event** | A `work_completed` entry in the event log. Represents any unit of verified work -- whether a build section or an iterate change. Contains the commit hash, test results, affected requirements, and review data. |
| **Event Amendment** | A correction entry (`event_amended`) that references a previous event's ID and provides corrected field values. Preserves log immutability while allowing data fixes. |
| **Stack Profile** | A JSON file defining the complete technology stack: runtime versions, libraries, folder structure, deployment target, CI pipeline, and architecture rules. Stored in `shared/profiles/`. |
| **Hook** | A Python or shell script that fires on Claude Code events (session start, before/after tool use, session end). Hooks enforce safety rules programmatically -- blocking dangerous commands, scanning for secrets, detecting destructive migrations. |
| **Constitution** | The governing document (`shared/constitution.md`) defining ALWAYS, ASK FIRST, and NEVER rules for all Shipwright agents. Hooks enforce a subset; the constitution covers the complete set. |
| **Phase Validator** | A function that runs before marking a pipeline phase complete. Checks that required artifacts exist (specs, section files, test results). Returns issues with severity ASK (blocks until user confirms) or INFORM (logs and continues). |
| **RTM (Requirements Traceability Matrix)** | A compliance report mapping every requirement to work events that verify it, grouped by capability, with one plain status per requirement, the tests passing, the date it was last verified and the key scenarios it belongs to. Proves that all requirements were implemented and tested. |
| **SBOM (Software Bill of Materials)** | A compliance report listing all project dependencies with their versions, extracted from `package.json` and `package-lock.json`. Used for supply chain auditing. |
| **ADR (Architecture Decision Record)** | A structured log entry documenting an architecture decision: status, context, decision, and consequences (including rejected alternatives). Stored in `.shipwright/agent_docs/decision_log.md`. |
| **Conventional Commits** | A commit message format (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`) that enables automated changelog generation and semantic versioning. |
| **IREB** | International Requirements Engineering Board. Shipwright aligns its requirements specs with IREB practices: structured requirements with acceptance criteria that map directly to tests. |
| **Agent Docs** | The `.shipwright/agent_docs/` directory containing architecture, conventions, decision log, session handoff, and build dashboard documents. These files provide context for AI agents working on the project. |
| **Feature Branch** | A Git branch created during the build phase (`build/{slug}-{session-id}`, one per build session) or by an iterate (`iterate/<slug>`), merged to `main` via PR. |
| **Context Pressure** | A measure of how full Claude Code's context window is. Shipwright can report it on demand from the measured exchange count; it pauses nothing. |
| **Session Handoff** | An auto-generated document (`.shipwright/agent_docs/session_handoff.md`) containing current state, completed work, and next steps. Written before context compaction so a new session can resume seamlessly. |

---

## Appendix B: Command Reference

| Command | Arguments | Flags | Purpose |
|---------|-----------|-------|---------|
| `/shipwright-run` | `"description"` or `@requirements.md` | -- | Run the full pipeline. Writes `shipwright_run_config.json` (schema v2, `mode: single_session`) with `phase_tasks[]`, then **drives** every phase as a phase-runner subagent in this one conversation until the run is terminal. Works on every surface. Re-invoke on an existing config to resume a paused run. |
| `/shipwright-iterate` | `"description"` | `--type feature\|change\|bug`, `--complexity trivial\|small\|medium\|large`, `--review`, `--pause`, `--campaign <slug>`, `--sub-iterate-id <id>`, `--autonomous`, `--review-model opus\|sonnet\|haiku\|inherit\|fable`, `--finalization-model opus\|sonnet\|haiku\|inherit\|fable`, `--plan-review-model opus\|sonnet\|haiku\|inherit\|fable` | Complexity-adaptive SDLC for ongoing changes. Auto-detects intent and complexity, scales phases from quick fix to structured mini-pipeline with planning, review, and testing. Campaign mode (`--campaign`) groups related sub-iterates; `--autonomous` runs a bounded WAVE of ready sub-iterates **concurrently** -- each its own PR, opened and left open -- and merges them one at a time through a serial **merge lane**, in fixed order, before computing the next wave's ready set off the now-advanced `origin/main` (`branch_strategy: serial`, the default), so shared-file edits compose ACROSS waves with no end-stage merge drain. `--campaign <slug> --sub-iterate-id <id>` on a single hand-run sub-iterate stamps `campaign`/`sub_iterate_id` into its `work_completed` event (same self-identification the autonomous runner records). `--review-model`/`--finalization-model`/`--plan-review-model` override the Claude model tier the review cascade / `sub-iterate-runner` spawn / medium+ Internal Plan Review and Internal Architecture Review sub-steps (before Branch A/B/C, over the iterate spec + mini-plan, and over a brief + the iterate spec respectively) run on, for this run only. With no flag, the role falls back to whatever `shipwright_model_config.json` at the MAIN repo root (worktree-aware — a linked worktree's own copy is never read) sets for that role; with neither a flag nor a config entry, it defaults to `inherit` (today's behavior: follows the session's own model). |
| `/shipwright-intent-confirm` | (none) | (none) | Confirms the open elements of the product intent from any open session: shows only the elements still marked as assumptions, takes your answer (recorded by the confirmation hook), sets the confirmed mark and delivers it as a pull request of its own, with no separate iterate. Refuses to start while the session is inside another unfinished iterate. |
| `/shipwright-project` | `"description"` or `@requirements.md` | -- | Decompose requirements into splits and IREB-aligned specs. Generates `CLAUDE.md`, `.shipwright/agent_docs/`, and project config. Interviews you about requirements. |
| `/shipwright-design` | -- | -- | Generate HTML mockups from specs. Produces screens with review viewer, feedback loop, and spec backflow. Runs after project, before plan. |
| `/shipwright-plan` | `@spec.md` | -- | Create implementation plan for one split. Researches stack, interviews for clarification, generates section files. Always reviews the plan with an internal reviewer first (model tier resolved from the project's `shipwright_model_config.json` `plan_review` role — no invocation flag of its own, since `/shipwright-plan` takes no flags at all; unset resolves to `inherit`, i.e. the session's own model, same as the other three roles); optionally sends it to external LLMs (GLM + OpenAI) for review on top of that. |
| `/shipwright-build` | `@section.md` | `--autonomous`, `--from <section>`, `--review-model opus\|sonnet\|haiku\|inherit\|fable`, `--finalization-model opus\|sonnet\|haiku\|inherit\|fable`, `--execution-model opus\|sonnet\|haiku\|inherit\|fable` | Implement one section using TDD. Writes failing test, implements code, runs code review subagent, creates Conventional Commit on feature branch. With `--autonomous`, loops through all pending sections via subagents without manual gates. The three `--*-model` flags override the Claude model tier the review cascade / `section-builder` / `browser-fixer` spawn on, for this run only (same resolver `/shipwright-iterate` uses — see its entry above); unset defaults to `inherit`. |
| `/shipwright-test` | -- | `--fix` | Run test suite: unit tests (Vitest), integration tests (real DB), pgTAP (RLS), smoke test (HTTP), E2E (Playwright). The `--fix` flag enables auto-repair of failing tests. |
| `/shipwright-security` | -- | -- | **Out-of-band**, not part of `PIPELINE_STEPS`. Run security scan (OSS backend by default; Aikido optional/legacy). Classifies findings, runs remediation loop with security-fixer subagent, generates report. Runs when any scanner backend is available. CI activation steps and the GitHub Actions workflow shape live at [docs/security-ci-setup.md](security-ci-setup.md). |
| `/shipwright-changelog` | -- | `--autonomous`, `--take-over-release`, `--skip-release-suite REASON` (all are `release.py prepare` flags; the last matters only in the Shipwright repository, where `prepare` runs the key-scenario release suite first) | Parse Conventional Commits from git history, generate Keep-a-Changelog entries, suggest semver bump (a typed version may start with `v`; one that is not SemVer or not above the last release tag on this branch (pre-release tags are not compared) is refused), preview the entry before writing it, hand-written `[Unreleased]` entries marked (Cancel runs `release.py cancel`: it puts back any drop file an Edit changed and names any new one it kept), create version tag, and open a pull request against the default branch the remote reports, its body written to a file by `release.py pr-body`. No `--from` option. `release.py prepare` refuses while a pipeline or autonomous release is still going; `--take-over-release` starts the hand release over it and records that. `--autonomous` (a hand-invoked release only) merges the release PR without asking; the project's `autonomy` setting is not read. `prepare` stops `trunk_behind_origin` when a release on the trunk lacks commits origin has, `trunk_fetch_failed` when origin cannot be reached, and `trunk_compare_failed` when the comparison fails. Also **recomputes and checks in the seven compliance evidence documents** (Step 5.5) and, for any published package manifest declared in `shipwright_changelog_config.json`, **writes and verifies the released version into it in the same commit** (Step 5.4/6) — a manifest left at the previous version stops the release before it tags. |
| `/shipwright-deploy` | -- | `--prod`, `--rollback` | Deploy via the project's deploy profile (Jelastic is the verified reference target; Vercel / Compose-VPS ship as declarative stubs). DEV deploys automatically; PROD requires `--prod` and explicit confirmation. Runs a smoke test after deploy, rolls back on failure. |
| `/shipwright-compliance` | -- | `--fix`, `--only <groups>`, `--format md\|json\|both`, `--refresh-pr` | **Out-of-band** detective cross-artifact audit (Groups A–I and P). Also fires as auto-background subprocess after every completed pipeline phase via `update_compliance.py --phase <name>` (no manual flag needed). `--refresh-pr` skips the audit and instead opens an ordinary **documents-only pull request** bringing the seven committed evidence documents up to date between releases — the on-demand half of the release-time refresh (see § 10, "How current are these documents?"). Requires a clean checkout of an up-to-date default branch; uses your own `gh` login, no bot credential. |
| `/shipwright-adopt` | -- | `--dry-run`, `--profile <name>` (built-in or custom stack profile, see [Stack Profiles](stack-profiles.md)), `--scope full_app\|library\|cli`, `--include-nested`, `--exclude-path <p>`, `--skip-crawl`, `--crawl-base-url <url>`, `--crawl-auth-token <tok>`, `--crawl-max-depth <n>`, `--crawl-max-pages <n>`, `--no-backfill-events`, `--no-sync`, `--planning-split <name>` | Onboard an existing (brownfield) repo into Shipwright. Analyzes stack + routes + conventions + git history, writes CLAUDE.md + .shipwright/agent_docs + configs + compliance reports + an E2E baseline. Not a pipeline phase; runs once per repo. |
| `/shipwright-grade` | `<path\|url>` | `--format terminal\|markdown\|json\|html`, `--allow-network`, `--allow-network-private`, `--no-clone` | **Out-of-band**, read-only, not a pipeline phase. Grade any git repository against the Control Grade rubric (A–F) — the same `compute_grade` engine the compliance dashboard uses. A repo with a healthy, current `.shipwright/` (an event log, either `shipwright_events.jsonl` or the per-run files under `.shipwright/events/`, plus a traceability matrix) grades **authoritatively** (grader-grade == dashboard-grade for the committed state; files git ignores, such as a coverage report, count only on the dashboard); a log kept only as `.shipwright/events.jsonl` is not read, so such a repo is graded without any event and only when it declares requirements in its `spec.md` tables, otherwise as an estimate from the outside; every other repo, and any corrupt, partial or stale `.shipwright/`, is a labelled **heuristic** cold-repo projection from git history + structure, with underivable dimensions rendered honest `n/a`. Grades what the commit of a local path holds (uncommitted and untracked files do not count) or clones a web address written in full into a purged tempdir (`--no-clone` forbids); both read the same history. Without enrichment a folder and a fresh clone of one commit get the same grade, and the report names what stays with the machine (installed packages, a shallow copy). A **local path** is local-only by default (privacy-first, even with a public remote); a **github.com web address written in full** (`https://github.com/owner/repo` or an ssh form; the short form `owner/repo` is not accepted and nothing is fetched for it) defaults to network-on (its identity is already sent to clone it, and typing it counts as the first consent) — auto-disabling on a private/unverifiable remote and falling back to the honest local grade when `gh` is unavailable (never a false `F`). To know that, when enrichment is requested for a github.com remote, one question naming owner and repository asks github.com for the visibility, also for a repository that turns out private. `--allow-network` turns enrichment on for a local path with a github.com remote (a private or unverifiable one still needs `--allow-network-private`) and is the first consent there; a **github.com address typed as the target is itself that first consent**, so for a private one `--allow-network-private`, the second consent, is enough on its own. Only a **github.com** remote is ever enriched: a company GitHub server or any other host is graded locally, with or without the flag. The report lists what the run sent off the machine: the fetch of an address and every GitHub request, also one that brought nothing back. A grade made with enrichment on rests on what GitHub answered at that moment (CI runs, pull requests, alerts), so another run can differ, and the report says so; without enrichment nothing GitHub answers enters the score. Without enrichment, GitHub CI/SARIF and reviewed-PR-provenance dims (test-health, security, change-traceability) render honest `n/a`. The standalone CLI is `plugins/shipwright-grade/scripts/tools/grade.py` (the `npx`/`uvx` seed). `--format json` carries a `schema_version` (`major.minor`) — the Command Center WebUI renders this model field-for-field, so its shape is a versioned contract (major = breaking, the consumer refuses to render; minor = additive). |

### Verifier and Canon Helper Scripts

These are invoked automatically by the pipeline but can also run standalone for audit and debugging. Most live under `shared/scripts/tools/`; the exception is `mark-review-state.py`, which lives under `shared/scripts/checks/`.

| Script | Purpose | Key flags |
|--------|---------|-----------|
| `verify_phase.py` | Unified finalization verifier. Dispatches to the per-phase verifier module in `verifiers/`. Runs automatically through `phase_validators.py` between phases. | `--project-root <path>` · `--phase iterate\|project\|design\|plan\|build\|test\|changelog\|deploy\|all` · `--run-id <id>` (required for iterate) · `--commit <sha>` (iterate) · `--strict` (warnings → errors) |
| `verify_iterate_finalization.py` | Backwards-compatible wrapper around `verifiers/iterate_checks.py` for the iterate finalization gate. | `--run-id <id>` · `--commit <sha>` · `--project-root <path>` · `--strict` |
| `append_changelog_entry.py` | Atomic Keep-a-Changelog writer for canon step C5. Dedupes by entry body and holds `CHANGELOG.md.lock` via `file_lock.py` (cross-platform, 5 s timeout). | `--project-root <path>` · `--category Added\|Changed\|Fixed\|Deprecated\|Removed\|Security` · `--entry "..."` |
| `append_phase_history.py` | Atomic read-modify-write on `shipwright_run_config.json::phase_history[<phase>]`. 50-entry retention per phase, file-lock serialised. | `--project-root <path>` · `--phase <phase>` · `--entry-json '{...}'` · `--run-id <id>` |
| `generate_session_handoff.py` | Session-handoff writer. The `--canon-marker` flag lets phase finalization steps tag the handoff so the PostStop hook does not clobber it. | `--canon-marker` (emit YAML frontmatter with `canon_generated: true` + `run_id`) · `--phase <phase>` · `--preserve-canon-marker` (for a write that does NOT pass `--canon-marker`: keep the marker already on disk instead of dropping it, so a mid-phase handoff cannot erase a completed split's C3 evidence; ignored when `--canon-marker` is passed, including its degraded no-`SHIPWRIGHT_RUN_ID` path) · `--reason "..."` · `--project-root <path>`. Requires `SHIPWRIGHT_RUN_ID` env var when `--canon-marker` is set (degrades safely with a stderr warning otherwise). |
| `external_review.py` | External LLM review CLI. Runs GLM + a second identity (OpenAI, or Opus 5.6 under `--driver codex`) in parallel via OpenRouter (or GPT alone via direct OpenAI) and emits a unified `{success, provider, reviews, verdicts, statuses, contradiction}` JSON envelope. Each reviewer ends with a `SHIPWRIGHT_VERDICT:` line; the envelope carries both verdicts and whether they contradict each other, so a disagreement cannot be flattened into a finding count. Four modes share the same dispatch surface, each bound to exactly ONE input flag — a flag belonging to another mode is a usage error, never silently ignored, because `--mode architecture` earns its different answer only from reading a brief rather than the plan. The GPT ("openai") leg's route is resolved separately from `external_review.gpt_leg.provider` — `"api"` (default, this env-key chain) or `"codex"` (the Codex CLI, flat-cost under a subscription; falls back to `"api"` when unavailable) — that leg only exists under `--driver claude`. The envelope also carries `reviews_expected` (the configured roster size) next to `reviews_succeeded` and `missing_legs`; by default a pass where only some reviewers answered still exits 0 (`partially_degraded: true`), and `external_review.require_all_legs: true`, `--require-all-legs` or `--min-reviews N` turn that into `success: false`, `strict_failure: true` and exit 1. | `--mode plan\|iterate\|code\|architecture` · `--driver claude\|codex` (required, no default — `claude` for Claude Code plugins, `codex` when Codex CLI drives the run) · `--require-all-legs` · `--min-reviews N` · `--plan-file <path>` (plan/iterate) OR `--diff-file <path>` (code) OR `--brief-file <path>` (architecture) · `--spec-file <path>` · `--plugin-root <path>` · env: `OPENROUTER_API_KEY` or `OPENAI_API_KEY` · reviewer/model identities are fixed; differing `SHIPWRIGHT_REVIEW_MODEL_<KEY>` values fail closed |
| `resolve_profile.py` | Stack-profile resolver CLI (`shared/scripts/tools/`). `list` shows every profile with its source; `resolve` finds one by name (lookup order project > user > bundled); `validate` checks a profile file and reports architecture-rule problems without failing the profile. Provenance goes to stderr. Exit `0` ok · `2` not found · `3` invalid or too new · `4` usage. See [Stack Profiles](stack-profiles.md). | `list\|resolve\|validate` · `--project-root <path>` · `--name <name>` · `--file <path>` · `--json` · `--path-only` |
| `mark-review-state.py` | Writes the marker file that downstream phases and compliance read to confirm a review-step branch (A/B/C) ran to completion. Two filenames: `external_review_state.json` for plan/iterate, `external_code_review_state.json` for the code-review cascade. Markers use schema 4 with `glm`/`openai`, schema 5 with `glm`/`opus` (the `--driver codex` roster), or schema 6 with `model-1`/`model-2` (the operator gateway route); readers retain compatibility with historical schema-3 `deepseek`/`openai` markers, historical schema-2 `gemini`/`openai` markers, and older unversioned markers. The external-review JSON envelope separately emits `review_schema: 2`; its historical schema 1 was implicit. | `--planning-dir <path>` · `--status completed\|skipped_user_opt_out\|skipped_config_disabled` · `--review-type plan\|iterate\|code` (omitted = plan/iterate marker) · `--provider openrouter\|openai` · `--findings-count N` · `--reason "..."` · `--self-review-fallback-ran` · `--verdict reviewer=approve\|revise\|reject\|unknown\|unavailable` (repeatable, `glm`/`openai`, `glm`/`opus` or `model-1`/`model-2`; the contradiction between the two is derived, never asserted) · `--contradiction-resolution "..."` (required before a disagreement stops blocking) |

The per-phase verifier modules under `shared/scripts/tools/verifiers/` (`project_checks.py`, `design_checks.py`, `plan_checks.py`, `plan_gate_checks.py`, `build_checks.py`, `test_checks.py`, `changelog_checks.py`, `deploy_checks.py`, `iterate_checks.py`) share generic C1–C5 helpers and F1/F2/F3 ADR integrity checks from `common.py`. The full Canon Coverage matrix is in [docs/hooks-and-pipeline.md](hooks-and-pipeline.md#canon-coverage-per-phase).

### Context-Cost Meter and Readiness Commands

Opt-in, operator-run -- never invoked automatically by the pipeline. See
[docs/token-cost-controllable.md](token-cost-controllable.md) for when each of
these is worth reaching for.

| Command | Flags | Purpose |
|---------|-------|---------|
| `context_cost_summary.py show` | `--project-root <path>` · `--session-id <id>` | Print the current session's measured cost totals and per-phase breakdown, from the file `track_context_cost.py`'s Stop hook already wrote. |
| `context_cost_statusline.py` | -- | Point `statusLine.command` at this (in `~/.claude/settings.json` or the project's `.claude/settings.json`) for a running `$cost (N calls)` in the prompt line. |
| `estimate_context_pressure.py` | `--mode builder\|orchestrator` · `--threshold <n>` | On-demand checkpoint recommendation from the current session's measured exchange count. |
| `context_cost_readiness.py` | `--model <id>` · `--effort <level>` | `verify_local.py`-shaped readiness check: is `autoCompactWindow` set and sized for the model, and what effort level is in force. Never guesses a default for either -- omit a flag and it reports "unknown" for that check rather than fabricate one. |
