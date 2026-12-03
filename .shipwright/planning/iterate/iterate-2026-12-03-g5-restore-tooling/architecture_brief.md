# Architecture brief: G5 conversion tooling

## What is being decided
A conversion campaign needs (a) a list of which prose sections a plugin holds, (b) the tests that fail when the prompt text is replaced by a placeholder (pins), (c) which acceptance criteria and scenarios lack a test, and (d) a list of the plugin's gates, verifiers, checks and hooks with the promise each one serves. Today (a)-(c) exist only in git history (retired at the changelog pilot because they pinned line numbers by hand) and (d) does not exist.

## Options
1. Do nothing: each plugin conversion measures these by hand, as the pilot did (a throwaway worktree, a script, a spreadsheet).
2. Restore the retired changelog-specific scripts as they were, and copy them per plugin.
3. Generic modules driven by the one per-plugin definition file, one command-line tool, anchors without line numbers, one added list for gates.
4. Fold the checks into an existing gate (the conversion check or the verifier registry) instead of a separate tool.

## Constraint
Every conversion of every plugin will run these; the generator campaign reads the same definition.
