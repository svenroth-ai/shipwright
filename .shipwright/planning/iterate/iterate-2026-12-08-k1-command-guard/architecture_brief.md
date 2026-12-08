# Architecture Brief: command guard for hard resets and skipped git checks

## The problem

An AI agent working in a project can throw away uncommitted work with a hard git reset, or skip the checks git runs before a commit or push. The shared rules forbid both, but only as prose: nothing stops an agent that forgets the rule. The loss of uncommitted work cannot be undone.

## What already exists here

- A pre-command hook of the build plugin that inspects every shell command and already stops a forced push to the main branch, recursive deletion of the root folder and dropping a database.
- A small tokeniser inside the forced-push check that reads only the arguments of the git subcommand.
- A register that records for each shared rule whether code enforces it.
- Per-project settings files that a project owns and commits.

## What would newly, permanently exist

Two more rules in the pre-command hook, active in every project that installs the build plugin, with a per-project off switch. It writes nothing. The Shipwright maintainers keep its command parsing correct.

## Options on the table

- **A:** A new check beside the forced-push check, called from the same hook, with its own command parser.
- **B:** Extend the forced-push check so one program judges all three git rules.
- **C:** A list of denied command patterns in the harness permission settings of each project.
- **D:** Do nothing; keep the prose rule.

## Constraints that are not negotiable

The operator has decided that the guard is active right after the update and that a project can switch it off by a setting. The two instructions of Shipwright that tell an agent to run a hard reset must keep working in some form.
