# Architecture brief: stop rules, wave checking and the closing report of a generated conversion campaign

## What is being decided
After the operator has answered the first gate, a generated conversion campaign runs on its own and its fix wave (units that fix a finding or remove a gate the operator approved) changes things that are frozen: recorded behaviour, lock files, the frozen harness files, and gates that guard the repository (required checks, local merge guards, hooks, constitution gates, protected paths). Today nothing says in one place when the campaign must stop and ask, nothing checks that a wave unit touches only what the operator approved, nothing refuses removing a guarding gate without proof that something else still guards it, and nothing renders the closing report or refuses to close with open findings or undecided gates.

## What already exists here
The findings reader (open findings per file), the gate document and the decisions file with W-nn and F-nn ids, the generator's extend step that creates the wave units, the weight inventory with anchors, the freeze test with its lock and approved-deltas files, the bloat baseline and its anti-ratchet hook.

## Options
1. Do nothing: each unit's spec and the orchestrator's judgement decide, and the operator reads every wave PR.
2. New small modules: one stop function over plain facts, one checker for a wave unit's change (read from git) against the operator's recorded answers, one closure check plus report renderer; a command that exposes them; the orchestrator and the units call it.
3. Make the freeze test and the bloat hook themselves aware of wave units, so the repository's own gates refuse.
4. Do nothing special for removals: remove approved gates and let CI show what broke.

## Constraint
No bloat-capped file may grow; each new file stays under 300 lines. The checker only reports; the operator's answers file stays the operator's. Removing a gate that guards the repository needs proof, and hooks are never removed from a single plugin's campaign.
