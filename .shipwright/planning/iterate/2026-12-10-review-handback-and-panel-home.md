# Review recovery and doc-note review isolation

Status: implemented
Run-ID: iterate-2026-12-10-review-handback-and-panel-home
Intent: BUG | Complexity: medium | Risk: cross_component
Spec impact: NONE (restores existing review recovery and protects the existing doc-note route; FR-01.11).

## Scope

- A1: With a pending review and a Claude Code SubagentStop event, the registered hook recovers the reviewer JSON from the agent transcript into the type's canonical reply file. The parent transcript does not supply that reply. Plain assistant JSON still works; malformed data does not block the stop.
- A2: Doc-note Codex availability and execution use the same checked Codex home. If that home is refused the voice returns unavailable before launching Codex, with no provider fallback. The subprocess keeps its environment allowlist and existing execution restrictions.

## Mini-plan

1. Drive the existing registered-hook integration test with separate parent and agent transcripts and a structurally representative, synthetic handback. Preserve the legacy text regression tests.
2. Both reviewer-stop hooks use one transcript reader. Current events use the agent transcript only, with the assistant handback's string (or ordinary assistant text); legacy events retain their transcript field. A truncated transcript cannot salvage an earlier reply, and the fallback never replaces an existing payload. Resolve the worktree from the existing session pointer when the session root has no run record, with Git registration as a check. Do not copy transcripts manually or move review recording into the hook.
3. Exercise the configured Codex voice with a selected home and a refused home. Reuse the existing resolver rather than adding another home policy. Resolve once per send, keep the environment allowlist, and supply both subprocesses with that same environment. Refusal precedes the login probe and the review request.

## Architecture Review

Internal architecture review and both independent external voices support repairing the existing mechanisms rather than adding policy or recording paths. The plan reviews identified shared parsing for the scratch hook, strict separation of parent and reviewer transcripts, and a check immediately before Codex dispatch; the plan now includes these.

## Verification

Run the registered hook through the test suite, and test the doc-note route at subprocess dispatch without calling the provider. No browser surface changes.

## Confidence Calibration

- **Boundaries touched:** hook input and transcripts; Codex process environment.
- **Empirical probes run:** harness transcript metadata only: nested assistant message and string handback input.
- **Test Completeness Ledger:** the registered-hook and matrix cases cover agent versus parent, both reply formats, malformed output, worktree selection, no replacement, and scratch retention. Dispatch tests cover the same selected home in both subprocesses, refusal before probing, and a home changed during probing. These cases passed in the certified WSL run.
- **Confidence-pattern check:** the registered hooks execute as real subprocesses; the outside model is replaced at the dispatch boundary with synthetic responses.
