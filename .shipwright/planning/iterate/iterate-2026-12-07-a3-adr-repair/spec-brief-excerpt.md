# Sub-Iterate: A3 — ADR repair: stub 009..016 and two later copies, mark chains

Complexity: medium

## Scope

Source: `.shipwright/planning/campaigns/2026-12-02-agent-docs-BRIEF.md`, section 2, unit A3 (read sections 0, 1 and 3 first; section 6c decisions are binding). The brief's scope text for A3 is the scope of this unit; do not restate it here.

## Acceptance Criteria

- [ ] The 'Done when' of unit A3 in the brief holds, each item as a test or a checkable fact
- [ ] Full iterate: ADR, recorded Opus review cascade, F11; `docs/hooks-and-pipeline.md` updated in the same diff where a hook, step, reader or writer changes

## Brief scope text of unit A3
### A3: ADR repair. Medium. Reaches customers: no (this repo's log).
- **Scope.** Keep ADR-001..008 (115 referencing files); replace ADR-009..016 (14 files) and the later copies of 077/088 and 309/311 by stubs `### ADR-NNN: duplicate of ADR-MMM` with `**Status:** superseded` and `**Superseded-by:**`, so G3, F3 and references still resolve. Mark the chains with A2's flag, starting with 397→400→403→507→523→731, then a model sweep by subject (§4a); every link cites its evidence; unsure links go to a list in the PR.
- **Done when.** A test finds no two entries with identical bodies; F2, F3, G3 green; the unsure list is in the PR.

