# Unit B3: distil the Convention Updates in conventions.md

Complexity: medium

Source: campaign brief agent-docs, section 2, unit B3 (block B2-B4), decisions 6c.

## Scope
Deterministic pre-pass per bullet of the `Convention Updates` list of `.shipwright/agent_docs/conventions.md`;
a model judges only what remains and proposes one of rule, check, delete, constitution; the surviving bullets are
merged into rules; the list is removed. Reaches customers: no. The disposition list is a committed ledger in the
iterate folder.

## Done when
- Every bullet of the list has exactly one disposition, checked by code.
- The document holds no `Convention Updates` list; every rule written is borne out by the code.
- The generated architecture-rules block renders in place and is unchanged.
- The Learnings list is unchanged (apart from a pointer that led to a replaced decision).
- No bullet that was the only written trace of an earlier delete is removed without another checked carrier.
- Unaggregated decision drops with a convention impact stay documented.
- Constitution changes are only collected, never applied.

## Out of scope
Learnings (unit B4), the 80,000-byte ceiling of this document (reached in B4), retiring the section gates (B4),
waiting inbox notes (answered at a release), the consumer merge template (B4).
