# Sub-Iterate: B4b - three approved rules into the constitution

Complexity: small. Depends on B4. Added 2026-12-07 on the operator's answer.

## Approval

The brief collects constitution proposals for one operator answer at the end of B4. The question named the three rules and the file `shared/constitution.md`. Operator, 2026-12-07, chat: "ja bitte aufnehmen".

## Scope

- Add the three rules marked `(pending constitution answer, end of B4)` in `.shipwright/agent_docs/conventions.md` to `shared/constitution.md`, each in the section where it belongs, in the constitution's own style, keeping the meaning. The constitution ships to customer projects, so no wording that only holds in this repository.
- Remove the three lines from `conventions.md` (cross-cutting agent discipline is stated once, in the constitution).
- Update `docs/guide.md` chapter 7.5 and `docs/hooks-and-pipeline.md` where they restate the constitution.
- Respect the size limits that apply to the constitution.

## Done when

The three rules stand in the constitution, no pending marker for them is left, and the tests that guard the constitution and the agent docs are green.

## Not in scope

Any other constitution change. The pending-check line of the triage verb stays.
