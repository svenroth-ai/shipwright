# Blocker reasons separate decisions from dependencies

## Acceptance

- The existing blocker recorder accepts `blocked-by-dependency` for an iterate or campaign only with an existing triage card and persists that id with the reason. The existing `--clear` path and guard mechanics are unchanged.
- The autonomous iterate and campaign routes distinguish a denied action, a separate dependency and the five operator-only decision kinds. In-scope CodeQL repairs and already-authorized PR Review handling do not require operator approval; explicit prohibitions remain in force.
- The first recording attempt and F11 recovery point to exact review payload names; a test compares the table with the recorder's constants. No change to the recorder's review validation.

Spec impact: none; this repairs the intended delivery procedure in FR-01.11 (AC43 and AC100), and exposes the existing review contract (AC11).

## Mini-plan

Keep the existing recording command and campaign lifetime rules; add the new code, validate and persist the card at the boundary, then correct the instructions where the flow routes failures. A new dependency state machine or automatic card watcher would widen the Stop guard rework and is not needed. The CLI rejects invalid card references without writing a blocker.

## Affected boundaries

- Hard-blocker CLI to triage store and existing Stop state JSON: one additive card field only on the new reason.
- Campaign workflow and F11 instructions to the existing delivery checks: remediation and waiting change, merge checks remain fail-closed.
- Review recording instructions to the enforced payload basename registry: pin the table to the registry.

## Confidence Calibration

- The CLI probe drives missing-card rejection and recording of an actual card in an isolated campaign fixture.
- Integration coverage exercises the recorder, persisted stop state and autonomous hook; campaign coverage exercises the dependency pause across a lookup.
- Compare the runtime frequency per 100 tool calls once the report tracked by `trg-7f77ef78` and new post-rollout sessions exist; do not reinterpret historical records as an observed drop.
