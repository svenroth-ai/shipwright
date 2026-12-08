# Architecture Brief: command guard, delete rule and forced-push reading

## The problem

A plugin hook inspects every shell command an AI coding agent is about to run.
Its recursive-delete rule stops harmless deletes and misses dangerous spellings,
and its forced-push check does not see a push written as a command substitution
inside quotes.

## What already exists here

- The hook script with checks for forced push, hard reset, skipped git hooks,
  DROP DATABASE and recursive delete (Bash text match; parsed PowerShell rule).
- A shell reader that understands substitutions, used by one of the checks.
- The host application (Claude Code) has its own check on removals of critical
  paths (root, drives, their direct children, home, working folder and parents).
  A user can switch its prompt off in bypass mode. Other agent hosts differ; the
  plugin hook is not registered for Codex.

## What would newly, permanently exist

Nothing. This changes machinery that already exists.

## Options on the table

- **A:** Remove the hook's recursive-delete rule in both shells.
- **B:** Replace it with one parsed rule for both shells.
- **C:** Keep it as it is.

In every option the forced-push check learns to read substitutions.

## Constraints that are not negotiable

The plugin ships to end users on Windows, macOS and Linux.
