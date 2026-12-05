# Architecture Brief: model reading of routed requirements (drift check, AI half)

## The problem

Code can see that some acceptance criteria of a requirement repeat words the requirement never uses, but it cannot say what they are about or whether that fits what the product owner confirmed (capabilities, non-goals). A person has to read dozens of criteria to find out. The finding must stay information for a reader, not a verdict that edits anything.

## What already exists here

- The audit check I11 (code, wording statistics) routes a requirement and lists flagged criterion ids; it makes no model call.
- A confirmed `intent.md` with capability sentences, non-goals and a Capability column per requirement.
- A triage inbox with a `drift` producer (content drift) and an idempotent append.
- A Claude CLI leg used for the Opus review (no tools, empty directory).

## What would newly, permanently exist

A tool that, on request, makes two separate model calls per requirement (the first sees only the criteria, the second compares that summary with the requirement text and the intent), checks both answers in code, and can file one triage card per requirement. A plugin agent file holds the instructions. Nothing runs it automatically. The code in the repo keeps the answer shapes correct; the prompts are kept correct by the calibration run.

## Options on the table

- **A:** Two isolated calls (summary of the criteria alone, then comparison), answers validated by code, one information card.
- **B:** One call that sees criteria and requirement together.
- **C:** Nothing new: the existing I11 list only; a person reads the flagged criteria.

## Constraints that are not negotiable

The intent file's confirmed elements are never edited by this. Model calls for this check run on Sonnet. No Codex bundle extension.
