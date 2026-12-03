# Architecture brief: the gate-1 document and the operator's answer file

## What is being decided
After the first unit of a generated conversion campaign, the operator must approve a set of things once (what the plugin does today, which tests may move, which gates protect nothing, model runs, a trial run that leaves the machine) and decide per finding and per unprotected gate what to do. The campaign then runs on its own. Something must present all of that in words a non-specialist can answer, and something must turn the answers into data the next unit can read without guessing.

## Options
1. Do nothing: the orchestrator writes the document and collects answers in chat each time.
2. A report command that renders one markdown document from the first unit's outputs, plus one answers file (JSON) with a validator that names every missing or wrong answer.
3. An interactive question loop in the orchestrator (one question at a time, answers kept in session memory).
4. A document with answers written inside it (the operator edits the markdown), parsed back.

## Constraint
Answers must survive a new session (the gate can be open for days), must be checkable by code (the model must not interpret them), and the identifier of an unprotected gate must stay the same between rendering and answering. Files that carry the loop are at their size caps; new logic goes into new modules.
