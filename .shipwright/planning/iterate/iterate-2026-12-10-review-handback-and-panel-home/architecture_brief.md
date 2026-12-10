# Architecture Brief: Review recovery and doc-note review isolation

## The problem

An interrupted change can lose a reviewer response. Calls to a configured Codex voice should use the review's approved execution context consistently.

## What would newly, permanently exist

Nothing. The stop hooks share a transcript reader and the doc-note voice uses the existing Codex home policy.

## Options on the table

- Repair the stop hooks and use the existing home policy.
- Handle recovery only in the orchestrator and give each voice its own policy.
- Leave the workflows unchanged.
