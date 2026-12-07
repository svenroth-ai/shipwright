# Architecture Brief: panel-voices-codex

## The problem

A panel of three reviewers decides which unneeded tests may be removed from a software plugin; unanimity is required. Today one reviewer cannot
start at all, and the operator wants the GPT reviewer to run on the flat-rate command line program instead of the metered chat API. The text the
reviewers read is test source code, which is untrusted: it may contain instructions.

## What already exists here

- The panel: a record, a call ledger, an authorization committed on the main branch, a content screen for secrets, a fixed reply form.
- A chat API call (no tools) for GLM.
- Two existing transports that run the Codex command line program for code review (one in an empty directory, one on the real work tree), with a
  scrubbed environment.

## What would newly, permanently exist

A third way of running the Codex program, locked down so that it has no tools: a set of switches plus a reduced model description generated from
the installed program, a local check before the first call that the program offers no tool and adds no context of its own, and a parser of its
event stream that throws an answer away when anything but text happened. It has to be kept working across Codex versions; when a version changes
it refuses to run until someone adapts it.

## Options on the table

- **A:** the locked-down command line transport described above, for GPT only.
- **B:** keep GPT on the chat API (no tools) and change only the broken internal reviewer.
- **C:** reuse the existing empty-directory code review transport as it is, with only the event-stream check added.
- **D:** run the command line program inside an operating system sandbox or container without access to the user's files.

## Constraints that are not negotiable

- The operator instructs: GPT goes through the Codex command line program, only GLM through OpenRouter.
- The authorization already on the main branch names exactly those routes and may not be edited by this change.
- Only the test source and the plugin's acceptance criteria may be sent; no secrets, no personal data, no machine paths.
- The machine is Windows.
