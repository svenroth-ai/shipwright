# Sub-Iterate: B1 — Inbox replaces the fold; release routing; no new dated bullets

Complexity: medium

## Scope

Source: `.shipwright/planning/campaigns/2026-12-02-agent-docs-BRIEF.md`, section 2, unit B1 (read sections 0, 1 and 3 first; section 6c decisions are binding). The brief's scope text for B1 is the scope of this unit; do not restate it here.

## Acceptance Criteria

- [ ] The 'Done when' of unit B1 in the brief holds, each item as a test or a checkable fact
- [ ] Full iterate: ADR, recorded Opus review cascade, F11; `docs/hooks-and-pipeline.md` updated in the same diff where a hook, step, reader or writer changes

## Scope text (brief, unit B1)
### B1: inbox and routing. Medium. Reaches customers: yes (their releases route bullets).
- **Scope.** Inventory: `doc_bullets.py`, `architecture_doc.py`, `gitattributes_union.py` + adopt `gitattributes_scaffolder.py`, `render_architecture_rules.py:60`, `agent_doc_budget(_check).py`, `agent_doc_shape(_check).py`, Group F, the fallback in `aggregate_decisions.py:221-229`, the direct append in `write_decision_log.py:232-260` (plan, build, deploy), iterate F2/F3a, test step-5, F-finalize-bundle, the four `references/reflection.md` (build, deploy, iterate, test), build Step 10a, section-builder 14a, WebUI `doc-updates.ts`, `doc-bullets.ts`, `shipslog-pending-docs.ts`. Change: Learnings go through `write_doc_bullet.py` like the other two targets; `doc_bullets.fold` is replaced by `route` at the same place (`aggregate_decisions.py:155`), which never writes bullets into the docs. Both `_append_architecture_update` paths route to the inbox instead (or are deleted where the drop already carries the bullet); `architecture_doc.run_id_documented_for_impact` accepts "disposed or pending in the inbox", so the fallback no longer fires for every architecture-impact drop. Per item a proposal `rule | check | delete | constitution`, written to a decisions file in the inbox. Answered items apply in the release commit (rule text edited; `check` keeps a one-line rule marked "pending check: card X" until the check exists; delete). Constitution items apply only on an operator answer. **Unattended or campaign release: no question, nothing waits; unanswered items stay in the inbox.** Retry: idempotent, applied items leave the inbox only with the release commit; cancel: nothing changes. Group F accepts "drop has a disposition or is pending in the inbox". From this unit on, a new dated bullet in the Updates/Learnings sections is rejected (shape check), so old plugin caches and union merges cannot regrow them.
- **Done when.** Fixture release routes one item of each kind; a fixture release with an architecture-impact drop, and a `write_decision_log.py` call with an impact, write nothing to `architecture.md`; unattended release finishes with items pending; re-run applies nothing twice; WebUI pending panel still lists inbox items; `hooks-and-pipeline.md` write matrix updated.

### B2-B4: distillation. Medium each. Reaches customers: B4 yes (section gates retired), B2/B3 no.
