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

## Review disposition

The architecture and plan arms ran after implementation, not as pre-build approval. Both external architecture reviewers approved the additive design; the external plan recheck returned approve and revise. The revision items about mechanically classifying human intent or storing raw denials would expand scope and can retain sensitive tool feedback; the skill instructs the agent and the recorder checks only mechanically verifiable inputs. Card identity is an exact lookup at recording time, not proof of when a defect arose or that it remains unresolved. No polling, automatic clear, cross-tree status arbitration, or accumulation of holds is introduced. The CLI is the only production caller of the persistence helper, and rejects unknown or unreadable card references before writing.

The code recheck cleared the original findings without rewriting their record. The doubt review led to an explicit statement that the fallback durable unit hold preserves the real blocker reason, and requires a card only for a dependency. Both external code reviewers approved the narrowed implementation. Their residual error-message refinements are optional; the unknown-card rejection is covered by the standalone regression, and the campaign regression now drives the real recorder and guard together. Existing authorization still governs `--clear`.

## Confidence Calibration

- The CLI probe drives missing-card rejection and recording of an actual card in an isolated campaign fixture.
- Integration coverage exercises the recorder, persisted stop state and autonomous hook; campaign coverage exercises the dependency pause across a lookup.
- Compare the runtime frequency per 100 tool calls once the report tracked by `trg-7f77ef78` and new post-rollout sessions exist; do not reinterpret historical records as an observed drop.
