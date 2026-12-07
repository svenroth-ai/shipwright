# Unit B4 of campaign agent-docs: distil the learnings, remove the dated lists, require the size ceiling

- **Type:** change (campaign `agent-docs`, unit B4)
- **Complexity:** medium (risk flag `touches_io_boundary`)
- **Reaches customers:** yes. The two finishing checks, the rules renderer and the iterate loader text ship with the plugins.
- **Source:** `.shipwright/planning/campaigns/2026-12-02-agent-docs-BRIEF.md`, section 2 (B2-B4 and C2), decisions 6c.

## Goal
Every agent reads the conventions and architecture documents before it works. This unit judges the 601 remaining learnings, keeps what is still a rule, removes the lists, stops the checks that judged the content of those lists, and makes the 80,000-byte ceiling required in this repository.

## Acceptance Criteria
- [ ] Every bullet of the learnings list has exactly one disposition (rule, check, delete, constitution) in the committed ledger.
- [ ] Both documents of this repository hold no dated bullet and are at most 80,000 bytes; the generated architecture-rules block stands in place.
- [ ] FR-01.11 AC128: a project whose documents still hold the old lists is never failed for an entry that was already there and nothing in the lists is removed or rewritten; only waiting notes are held to the length and form rules.
- [ ] FR-01.11 AC117 unchanged: a new dated line in one of the lists is still refused.
- [ ] A first placement of the rules block goes before the fixed `## Rules` heading (or before an old list a project still holds).
- [ ] The size ceiling is blocking in this repository's own iterate config; the shipped default stays report only.
- [ ] The one-time distillation tools and their tests are removed.

## Spec Impact
- **Classification:** add
- **ADD:** FR-01.11 AC128. **MODIFY / REMOVE:** none.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `write_doc_bullet.py` (inbox note files) | `check_agent_doc_budget.waiting_notes` | one `- ` line per file |
| a person or an old plugin (dated lines in a doc) | `check_agent_doc_shape` closed-list check | markdown bullets under three headings |
| this repository's iterate config | `lib/agent_doc_ceiling.resolve_blocking` | JSON `{"agent_doc_ceiling": {"blocking": true}}` |

## Out of Scope
Editing the constitution: three proposals wait for the operator, and until then their wording stays in the conventions document, marked pending. The `merge=union` driver of managed projects. The WebUI.

Accepted residual: a customer project that still holds the lists keeps its long documents. The product does not distil them there; the report-only ceiling row at each iterate is the signal that project gets.
