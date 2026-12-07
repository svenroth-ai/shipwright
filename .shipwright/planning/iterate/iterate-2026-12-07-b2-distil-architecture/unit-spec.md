# Unit B2: distil the Architecture Updates into current state

Source: campaign brief agent-docs, section 2, unit B2 (block B2-B4), decisions 6c.

## Scope
Deterministic pre-pass per history bullet of `.shipwright/agent_docs/architecture.md` (run id, age, does the
named file or symbol exist, does a decision cover it, duplicate body); a model judges only what remains and
proposes one of rule, check, delete, constitution; rewrite the structure sections to the current state; remove
the Architecture Updates list. Reaches customers: no. The disposition list is a committed ledger in the
iterate folder.

## Done when
- Every history bullet has exactly one disposition, checked by code.
- The document holds no dated bullet and is at most 80,000 bytes.
- Pointers to stubbed decisions still lead somewhere useful.
- Unaggregated decision drops with an architecture impact stay documented (compliance Group F and F11).
- The WebUI's doc-update reader shows folded history as absent without an error.

## Out of scope
Convention Updates and Learnings (units B3, B4), retiring the section gates (B4), waiting inbox notes
(answered at a release), constitution changes.
