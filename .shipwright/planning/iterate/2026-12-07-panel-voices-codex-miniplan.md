# Mini-plan: panel-voices-codex

Run ID: iterate-2026-12-07-panel-voices-codex

## Measured facts (codex-cli 0.171.0, local fake provider, no model call)
- The requested `--disable` list alone still offers `exec` (code mode), `spawn_agent` and MCP resource tools, and sends the working directory
  path and the Codex home's global `AGENTS.md`.
- The tool set comes from the model catalog. A restricted catalog entry (`shell_type=disabled`, no apply_patch, no experimental tools,
  `tool_mode=direct`, no multi-agent version, no search) plus `web_search=disabled`, `agents.enabled=false` and the `include_*` switches leaves
  one tool, the inert `request_user_input` ("unavailable in Default mode"), and no path.
- A tool call Codex refuses leaves NO item in `--json`. The event check alone cannot see attempts; the tool surface has to be verified before
  sending. `codex debug prompt-input` renders tools and context locally.
- `--strict-config` and an unknown `--disable` name stop Codex before any request, so a renamed control fails closed.
- The global `AGENTS.md` of the Codex home is added by no switch; only another home avoids it.

## Files
1. `plugins/shipwright-iterate/agents/panel-voice.md` (edit): frontmatter, handback instruction.
2. `shared/scripts/lib/conversion_panel_codex_events.py` (new): pure parser of the event stream.
3. `shared/scripts/lib/conversion_panel_codex_preflight.py` (new): home, login, restricted catalog, tool-surface check.
4. `shared/scripts/lib/conversion_panel_codex.py` (new): argv, environment, one call.
5. `shared/scripts/lib/conversion_panel_voices.py` (edit): GPT through Codex, `preflight` on the transport, cause `tool_use`.
6. `shared/scripts/lib/conversion_panel_auth.py` (edit): routes gpt=codex, glm=openrouter.
7. `shared/scripts/lib/conversion_panel_record.py` (edit): cause `tool_use`.
8. `shared/scripts/tools/conversion_panel.py` (edit): preflight before the first reservation.
9. `plugins/shipwright-iterate/scripts/lib/conversion_campaign_units.py` + fixture (edit): unit text.
10. Docs: both conversion-rules files, G12 ADR amendment, campaign brief note, architecture note, spec AC122.

## Work breakdown (TDD, one test file per step)
1. Event parser, 2. preflight with a fake codex, 3. transport argv/env, 4. routes/cause/CLI refusal, 5. agent and unit text, 6. docs.

## Test strategy
Fake codex runner (a callable standing in for `subprocess.run`) and recorded event lines; never a real provider. The authorization test reads
the exact content of the file on main (a literal copy in the test, plus the checked-in file itself).

## Alternative approach
Keep GPT on OpenRouter (no local tools at all) and only fix the agent. Rejected: the operator instructed Codex for GPT.

## Open limit (known up front)
With global instructions in the default Codex home the GPT voice refuses. The operator logs in once into a separate home and names it in
`SHIPWRIGHT_PANEL_CODEX_HOME`.
