# Architecture Brief: recorded human confirmation of intent.md elements

## The problem
The product intent file (intent.md) holds elements an agent drafts and a human must confirm. Today nothing stops an agent from writing `confirmed` itself after a "yes" in chat, or from showing the human one text and committing another. A confirmation must be provable after the fact, and a forgery must at least be visible.

## What already exists here
- A parser for intent.md (read-only) and a schema; a constitution rule `never-intent-self-confirm` that is prose only.
- Shared hooks registered per plugin; F11 verifier with a registry of claim checks.
- Per-session drop files with tracked git folders (events, triage) so parallel branches never fork one file.

## What would newly, permanently exist
A hook on the AskUserQuestion tool (in the iterate plugin only) that writes one hash-chained record per confirmation question into a tracked per-session drop folder; a pre-tool guard that denies writes to that folder; an F11 check that reds a `confirmed` element without a matching, verified, accepted latest record. The hook plus the format must be kept correct whenever Claude Code's hook payload or the question builder changes.

## Options on the table
- **A:** PostToolUse hook that re-parses the file and records preview-vs-file verification, per-session chained drop files, F11 rule.
- **B:** Record only the answer and a file digest (no preview comparison).
- **C:** Trust the agent and a prose rule; detect by a periodic audit that compares git history of intent.md.
- **D:** Do nothing until a web confirm button exists.

## Constraints that are not negotiable
Hook payload contents are fixed by Claude Code; parallel worktrees must not conflict on one file; Codex has no equivalent dialog tool.
