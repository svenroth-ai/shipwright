# Architecture Brief: u4-project-design

## The problem
A product owner should be able to accept what a new product does without reading acceptance criteria, but the project phase today elicits requirements first and never records what the product is for, what it must not be, or which reasons a user has to use it. Nothing above the requirements exists to check them against, and a person asked to approve the project is shown the split structure as text.

## What already exists here
- `intent.md` (human-owned file, confirmed element by element), its parser and canonical writer, the confirmation question builder, the read page and capability map, the hook that records answers, group P of the audit (advisory), and the F11 confirmation rule.
- The project skill (interview, split analysis, manifest, spec writing, summary banner) and its completion checks; design flows are plain HTML files.

## What would newly, permanently exist
The project skill gains an intent-first step and a changed approval step; one small command writes a draft `intent.md` from plain input (every element `assumption`) and one flips an element to `confirmed` only where the hook's record accepts its current text; the phase ends with a short summary command; a project-phase check reports an intent that is missing or not linked to the requirements (warning). Design flows may name the key scenario they realise (warning when absent). Code owns the file and its statuses from now on.

## Options on the table
- **A:** Prompt-only: the skill tells the agent to write `intent.md` by hand and set statuses itself.
- **B:** Prompt plus two small commands (draft and confirm) and a summary renderer, a warning-level project check, a scenario tag on flows.
- **C:** Make group P (compliance) the project-phase gate, blocking, and write the intent inside the interview tooling.
- **D:** Do nothing in the project phase; intent is added later through the iterate change flow.

## Constraints that are not negotiable
An agent never sets `confirmed` outside the recorded confirmation flow; a project already under way must not be turned red by an upgrade; the project skill may not call another plugin's scripts.
