# Mini-plan: b1b-note-panel

## Where it runs
`release.py aggregate` (real run only, never the preview) runs a new tool `shared/scripts/tools/judge_doc_notes.py`
before `aggregate_decisions.py`, only when `decision-drops/bullets/*.md` exists. The tool writes answers into B1's
routing records; B1's routing then applies them in the same release commit. No new apply path. The tool's exit code
never fails the release; its runner timeout is above its own time budget.

## Voices (code asks them; the release agent never reads a note)
- internal: the local Claude CLI through the existing `review_claude_cli` leg (`--tools ""`, empty strict MCP config,
  no settings sources, one turn, empty working directory). Probed: the init event reports `tools: []`.
- gpt: follows the project's configured GPT route. `codex`: `codex exec --json` with shell, exec, code-mode host,
  multi agent, apps, plugins and web search disabled, scrubbed environment, empty working directory; the answer is
  discarded when the event stream holds any item but agent_message/reasoning (plus the one known start-up notice) or
  stderr shows a tool-router line; never falls back to OpenRouter. `api`: the existing tool-less chat legs.
- glm: the existing OpenRouter leg with its zero-retention allowlist.
- No outside model configured (no key, no codex route, `feedback_iterations: 0`, `doc_note_panel.external: false`):
  two separate internal calls. Exactly one outside model: a second internal call joins (three votes; changed after the
  external code review). A configured review gateway cannot be called: that voice never answers, nothing is decided.
- A configured voice that errors, times out or answers off schema: the note stays undecided, retried next release.

## Request and answer
Notes go in batches of 30 with opaque ids n01..; data is JSON with `<` and `>` escaped inside a fixed frame. The
payload holds the note's own rule wording (`rule_text`, no anchor or pointer), the target document name and the
bullet lines of that document's `## …Rules` sections. Reply: exactly one JSON object
`{"verdicts":[{"id","verdict":"keep"|"delete","constitution":bool}]}`; unknown or duplicate id or key: the whole reply
is unusable; a missing id: that note is undecided. No model text is ever stored.

## Screening
With an outside voice configured, a note that matches the existing secret / personal-data screen
(`conversion_panel_dossier.screen`, with word-shaped identifiers such as run ids not counted as random strings) is
sent to nobody and marked for the operator; matching rule lines are left out of the payload.

## Resolution (code)
constitution flag from any voice, or split: operator. All keep: `answer: rule` (empty rule_text, so B1 writes the
note's own words); a note whose own words are not a valid rule line: operator. All delete: `answer: delete`.
Any voice missing (and no flag): undecided. Records carry `panel: {outcome, why, voices}`. Not judged again: answered
records and records marked operator for the same note text. Operator answers are never touched.

## Bounds
One time budget (default 480 s) for the whole run, so the release call fits one 600 s shell call; notes not reached
stay undecided. Records are written after each batch. Off switch: `doc_note_panel.enabled: false` in the project's
iterate config, or `SHIPWRIGHT_NOTE_PANEL=off`.

## Operator view
Release notices: counts of ruled, removed, needing the operator, not judged. `route_bullets.py --list --needs-me`
lists only notes marked for the operator, with each voice's verdict. The release never asks.

## Also
`doc_bullets.has_control` refuses U+E0000..U+E007F. SKILL.md (Step 4 sentence), references/bullet-folding.md, its
pin, golden.lock.json, approved_deltas.json (approved files only). docs/hooks-and-pipeline.md, docs/guide.md.
No golden trace changes: golden scenarios have no waiting notes, so no new command is recorded.

## Tests
Fake transport: all keep, all delete, split, flag, missing voice, off schema, no external model, screened note,
retry applies nothing twice, unattended release through `release_aggregate`, preview calls nothing, tag characters,
Codex event-stream rejection, roster per configuration.
