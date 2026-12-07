# The panel asks GPT through a Codex program that has no tool

## Context

The conversion panel (unit `Tq`) asks three voices about each candidate test. Two things stopped its first run:

- The internal voice's agent allowed one tool, `TodoWrite`, which current Claude Code has off by default. The spawn was refused, so every row would have ended `later`.
- The operator's instruction is that GPT goes through the Codex CLI and only GLM through OpenRouter, and the committed permission says so. G12's review had removed the Codex route, because `codex exec` is an agent with tools and the dossier holds test source, which is untrusted text.

## Decision

1. `panel-voice` has an empty `tools` list (documented: it launches without tools), a deny list as a backstop, no CLAUDE.md, and hands its JSON back through `SubagentHandback` where the harness gives it.
2. GPT is asked through `codex exec`, with the tool surface removed rather than merely sandboxed: the feature switches, web search and sub-agents off, and a model catalog entry cut down to text. The operator's config and rules are ignored, the directory is fresh and empty, the environment is an allowlist.
3. Before the first reservation, `codex debug prompt-input` (local, no model call; with an empty home and with the home of the call) must show no tool besides the inert question tool and no message besides our two. A version that behaves otherwise is refused.
4. The event stream is the backstop: any item but a message or reasoning throws the answer away.
5. A Codex home with a global `AGENTS.md` is refused, because Codex sends it with every question and the permission covers only test source and acceptance criteria.

## Measured (codex-cli 0.171.0, real program, local stand-in provider)

- The feature switches alone still leave code execution, messaging and sub-agent tools, because the tool set comes from the model catalog.
- With the cut-down catalog only `request_user_input` is offered; it answers "unavailable". Hostile tool calls are refused and never reach a file.
- A refused call leaves no event, so the event check alone would not be enough. A server-side web search does show as an item.

## Rejected

- GPT on the chat API (against the operator's instruction).
- The code-review Codex leg unchanged (it has tools).
- Event check without the catalog and tool check: it acts after a tool has run.
- A private Codex home built by copying the login: it copies a credential.

## Limits

- A voice that stops working in the middle of a run has spent at most three reservations before the run stops; those tests end `later`. A refused ledger commit leaves its reservation in the working tree (G12 behaviour, unchanged).
- The local check is not the call itself: it renders the same settings with an empty home and with the home of the call, but without the flags only `exec` takes (`--ignore-user-config`, `--ignore-rules`, `--ephemeral`, `--sandbox`), and without a model answering. The event stream is the backstop.
- The new agent definition takes effect only after a cache sync and a client restart; its spawn is not proven.
- The GPT model id is the one requested; the event stream names none.
- A Codex update can make the check refuse until the lock-down is adapted. That is the intended failure.
- A test's text can still try to steer the verdict; fixed reply form and unanimity are the defence.
