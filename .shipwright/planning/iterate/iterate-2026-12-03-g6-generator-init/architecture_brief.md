# Architecture brief: generated campaign start and the gate hold

## What is being decided
A plugin conversion campaign is started from a definition file. Only its first unit (the inventory) can exist at start, because the later units depend on the operator's answers to a document the first unit produces. The loop that runs a campaign today finishes (drains and finalizes) as soon as every unit is done, and a finished loop cannot take new units. So something must keep the loop open between the first unit and the operator's answers, and something must write the first unit without a hand-written brief.

## Options
1. Do nothing: the orchestrator writes the brief, unit spec and status by hand, and starts a second campaign after the operator's answers.
2. A generator that writes the first unit, plus a durable flag in the loop's state file that makes the batch command answer "gate open" (a new exit code) instead of "all done", cleared when the next units are appended.
3. A generator that writes all units up front, with the later units marked blocked until an approval file exists.
4. Hold the loop open with a session-level lock or a pseudo unit that stays pending until the gate is answered.
5. Let the finalized loop be reopened by the next-units command instead of holding it.

## Constraint
The files the loop and the campaign writer live in are at their size caps; new logic goes into new modules. The session lock is tied to one session and cannot span the wait.
