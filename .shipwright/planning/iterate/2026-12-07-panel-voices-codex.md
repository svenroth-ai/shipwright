# Iterate Spec: panel-voices-codex

- **Run ID:** iterate-2026-12-07-panel-voices-codex
- **Type:** bug + change
- **Complexity:** medium
- **Status:** implemented

## Goal
Make the two voices of the conversion panel (campaign dfp-binding, unit Tq) work before its first real run: the internal `panel-voice` agent
must start, and the GPT voice must go through the Codex CLI (operator instruction), without giving untrusted test source a tool.

## Root cause (bug part)
`panel-voice.md` allowed exactly one tool, `TodoWrite`. Current Claude Code has `TodoWrite` off by default on current models, so the list
resolves to nothing and the spawn is refused ("would be spawned with zero tools ... unrecognized [TodoWrite]"). The documented way to get no
tools is an empty `tools` list. Every panel row would have ended `later`.

## Acceptance Criteria
- [x] A1 `panel-voice.md` frontmatter: `tools: []`, a deny list of the file, shell, web, spawn, messaging, skill and tool-search tools plus
      `mcp__*`, `omitClaudeMd: true`, `model: inherit`; the body tells the agent to hand its JSON back through `SubagentHandback` when it has it.
- [x] A2 An authorization with `routes {"gpt": ["codex"], "glm": ["openrouter"]}` and `call_budget 2000` (the content on main) is accepted;
      any other route for either voice is refused.
- [x] B1 The GPT voice runs `codex exec` with `--json --strict-config --ignore-user-config --ignore-rules --ephemeral --sandbox read-only
      --skip-git-repo-check --cd <fresh empty directory>`, the prompt on stdin, the tool features disabled, web search disabled, sub-agents
      disabled, environment context off, a restricted model catalog, and a scrubbed environment.
- [x] B2 An event stream with any item other than `agent_message`/`reasoning`, any unknown event type, an unparsable line or no completed turn
      gives no verdict: the row stays `later`, the cause is recorded.
- [x] B3 Before anything is reserved or sent: when Codex is missing or not logged in, when this Codex version still offers a tool beyond the
      inert question tool or adds context of its own, when the Codex home holds global instructions (they would be sent), or when the GLM key
      is missing, `external` exits 2 with the reason and writes nothing.
- [x] B4 The effective GPT model id is checked as before.
- [x] C1 G12 ADR, `docs/plugin-conversion-rules.md`, `shared/prompts/plugin-conversion-rules.md`, the unit text and the architecture note say
      Codex for GPT and OpenRouter for GLM.

**Pre-build AC record (Step 2a):** restore FR-01.11.AC110; add FR-01.11.AC122 (`ac-record.jsonl`).

## Spec Impact
- **Classification:** modify
- **ADD** (new FR appended): none
- **MODIFY** (existing FR changed): FR-01.11 gains AC122
- **REMOVE:** none

## Out of Scope
- Any edit of `panel_authorization.json` (a branch may not change an authorization).
- The golden trace/lock files and the changelog freeze test.
- A real GPT or GLM panel run, and a push of the call ledger (known limit from G12).

## Design Notes
No UI.

## Affected Boundaries

| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `codex exec --json` stdout | `conversion_panel_codex_events.parse_events` | JSONL events |
| `codex debug models` / `debug prompt-input` | `conversion_panel_codex_preflight` | JSON |
| restricted catalog written by the preflight | `codex exec -c model_catalog_json=` | JSON |
| `panel_authorization.json` (operator, on main) | `conversion_panel_auth.authorization` | JSON |
| `panel-voice` reply file (written by the Tq runner) | `ingest_internal` | JSON object |

## Confidence Calibration
- **Boundaries touched:** `codex exec --json` stdout; `codex debug models` and `debug prompt-input` output; the restricted model catalog file; `panel_authorization.json`; the `panel-voice` reply file.
- **Empirical probes run:** (codex-cli 0.171.0, real program, local stand-in provider, no model call, a canary file next to the work directory)
  - Feature switches alone: code execution, messaging and sub-agent tools still offered, work-directory path and global instructions sent. Finding: switches are not enough.
  - Production check on an empty home: passes; with the catalog cut removed it refuses and names the four tools.
  - Production call, scripted hostile replies (shell, code, image, MCP, sub-agent, patch, unknown tool, question tool): every call refused by the program, canary never in a request, only `functions.request_user_input` offered, no path in the first request. A server-side web search shows as an item and the answer is thrown away.
  - Default Codex home on the build machine: refused (it holds a global instruction file).
- **Test Completeness Ledger:**

| Behavior | Disposition | Evidence |
|---|---|---|
| operator's authorization content accepted; any other route refused | tested | `test_conversion_panel_routes.py` |
| exec arguments, stdin prompt, fresh directory, scrubbed environment | tested | `test_conversion_panel_codex.py` |
| event stream: other item, unknown event, unreadable, failed or missing turn | tested | `test_conversion_panel_codex.py` |
| check refuses a tool, added context, global instructions, missing program/login/model | tested | `test_conversion_panel_codex_preflight.py` |
| check and call share one settings list | tested | `test_conversion_panel_codex_preflight.py` |
| setup problem: exit 2, nothing reserved or written (integration: CLI, ledger, record, git) | tested | `test_conversion_panel_routes.py` |
| `tool_use` row stays `later`, cause and reason recorded (integration) | tested | `test_conversion_panel_routes.py` |
| agent frontmatter has no tools and a deny list | tested | `test_conversion_panel_wiring.py` |
| a real spawn of the new agent definition | untestable: requires-interactive-tty | takes effect only after cache sync and a restart of the client |
| a real GPT answer through Codex | untestable: requires-prod-credential | needs the operator's login in a separate Codex home |

- **Confidence-pattern check:** depth: the last probe round found nothing new (every hostile case refused or discarded). Breadth: both parts, the authorization, the command line and the documents. Composition: command line, transport, record and gate document are driven together in `test_conversion_panel_routes.py`; the real program was driven by the production check and call in the probe, not in CI.

## Verification (medium+)
- **Surface:** cli
- **Runner command:** `uv run pytest shared/tests/test_conversion_panel_codex.py shared/tests/test_conversion_panel_codex_preflight.py shared/tests/test_conversion_panel_cli.py -q`
- **Evidence path:** `.shipwright/runs/iterate-2026-12-07-panel-voices-codex/`

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium (two findings high)
- **Summary:** direction sound; verify the handback path with a real spawn and build check and call from one place.
- **Findings:**
  - completeness / high (real spawn of `panel-voice` not checked): disclose. The new frontmatter only takes effect after a cache sync and a restart; the operator said so in the task ("you cannot prove the spawn; say so"). Checked against the fresh docs instead: empty list launches without tools; `SubagentHandback` is given even when not listed or denied.
  - security / high (check and call built separately): fix. One `settings()` list feeds both; a test pins it.
  - security / medium (directory location, AGENTS.md walk): fix in effect. Temporary directory, `project_doc_max_bytes=0`, and the check refuses any message besides our two.
  - security / medium (environment allowlist): fix. The review transport's `scrubbed_env()` allowlist is reused, `CODEX_HOME` set explicitly.
  - architecture / medium (`.cmd` shim, grandchild on timeout): fix. Resolved binary, whole-tree kill.
  - completeness / medium (model id is the requested one): disclose, see Known limitations.
  - completeness / low (several messages, `tool_use` visibility): fix. Last message wins; `tool_use` is a named cause in the gate-1 document.
  - completeness / low (version tie): fix. Version read by the check and re-read before every call; unknown catalog shape refuses.
- **Known limitations:** no real spawn of the new agent definition; the GPT model id is the one requested, the event stream names none.
- **Status:** 6 fixed, 2 disclosed, 0 declined

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** something has to be built; take option A on the existing transport's helpers; re-check before every call.
- **Findings:** reuse existing transport (fix: binary resolution, login check and environment allowlist are reused; the code-review function itself is not bent to a second purpose) · re-check per call (fix: global instructions and version) · complete prompt as deciding check (fix) · fresh home holding only the login (decline: it would copy a credential; the operator logs into a separate home instead) · question tool call counted (disclose: a call Codex refuses leaves no event; the tool answers "unavailable") · clear version message (fix) · steered verdict (disclose: fixed reply form and unanimity are the defence).
- **Known limitations:** a refused tool call is invisible in the stream; instructions in a test can still try to steer the verdict itself.
- **Status:** 4 fixed, 2 disclosed, 1 declined

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-12-07-panel-voices-codex/architecture_brief.md`
- **Verdicts:** glm=revise · openai=revise
- **Smallest thing that would do (per reviewers):** openai: A as a profile of the existing launcher. glm: the existing empty-directory launcher plus the event check and two cheap checks, without the generated catalog and tool check.
- **Findings:** simpler launcher (both): accepted in part, helpers reused · drop catalog and tool check (glm): rejected, measured: with the feature switches alone Codex still offers code execution and sub-agents; only the cut-down catalog removes them; the event check runs after a tool has already run and does not see refused calls.
- **Reconciliation:** the plan had rejected "GPT stays on the chat API" because the operator instructed Codex; both reviewers accept that constraint.

## External Plan Review
glm=approve, openai=revise. Fixed: one settings builder, clean exit and one completed turn, `CODEX_HOME` explicit, a fresh directory per call, re-check per call, operator note in the docs. Disclosed: handback not proven by a real spawn. No ledger from the old route exists (the campaign has only its authorization), so no migration.

## Code Review Dispositions
- **spec-reviewer (opus):** PASS; both frozen criteria match.
- **code-reviewer (opus), 5 findings, all fixed:** one tree-killing launcher for every Codex call; the local check also renders in the home of the call, and the remaining gap (exec-only flags) is stated in the ADR; a GPT model id that is not `gpt-*` is refused before anything is paid; the setup check runs only while something is left to ask; the test no longer loads real env files.
- **External code review:** glm=approve, openai=revise. Fixed: check in the home of the call; a relative Codex home is made absolute; no setup check with nothing to ask; a non-text route entry is refused instead of crashing. Rejected: "ADR and AC record missing" (they are outside the code diff that was sent, and are in the commit). Declined: cause wording for an empty message (no verdict either way); GLM alone without a Codex model (no row can resolve without all three voices); skip of the checked-in authorization test once the campaign is gone (the inline copy stays).
- **doubt-reviewer (opus):** high fixed (program re-checked before each reservation; three failures of one voice in a row stop the run with exit 2); medium fixed (sandbox, approval and effort are in the shared settings); error item named an error, not tool use; wait after a kill bounded. Disclosed: the ledger's write-then-commit order is G12's and unchanged.
- **Local PR-review preflight (F11 gate, run early on the sanitized code diff):** BLOCK. Fixed: an opt-in test now checks the installed Codex program. Remaining blocker: the agent definition is a sensitive path that a maintainer has to confirm; it cannot be satisfied before a pull request.
