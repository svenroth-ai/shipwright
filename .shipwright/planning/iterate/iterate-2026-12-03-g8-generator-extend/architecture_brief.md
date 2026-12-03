# Architecture brief: extending a campaign loop that has already started

## What is being decided
A generated conversion campaign starts with one unit. The loop can only hold the units it was started with: starting the loop again answers "resumed" and adds nothing, even when every unit is finished, and a finished loop is closed for good. After the operator has answered the gate, about ten more units (and a variable number of fix units) must join the same loop, in the files the loop and the campaign board both read, without losing a concurrent status update and without leaving a half-added unit that could be claimed.

## Options
1. Do nothing: the orchestrator writes a second campaign for the later units and a second loop.
2. A new append command for the loop (new module, called from the existing claim command), which writes all three stores (unit specs and table, status file, loop state) under the loop's lock in a safe order, plus a generator command that builds the later units from the operator's answers and appends them.
3. Change the loop's start command so that starting again merges new units into an existing loop.
4. Put all units into the first start and let the operator's answer only mark some of them "skipped".

## Constraint
The gate answer decides which units exist (a seam unit only if needed, one extraction unit per block, one fix unit per approved finding), so they cannot all exist at the start. The loop start command and the claim command are at their size caps. A finished loop must stay unextendable. The operator's answers file must be read once and recorded, because the files it was checked against change after the gate.
