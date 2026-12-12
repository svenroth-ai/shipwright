Goal: Give decision records and curated agent guidance one requirement, conserving each existing promise and test link.
Reason: Decision records, active indexes and curated rules explain what changed and what is still in force; generated local views are a separate lifecycle.
Reference: K7 campaign specification

Use the existing split tool with no shared-test exception. Put the new requirement under CAP-04: the authoritative history and active guidance show what changed and which decisions still apply. CAP-05 is the alternative, but it describes handling a change, not preserving and curating evidence across changes and releases. Keep the existing intent and create no scenario.

| Candidates | Adjudication |
|---|---|
| AC111 | Move: measure the readability of the context documents agents actually load. |
| AC114, AC115, AC116 | Move: supersede decisions safely, render the active index and distinguish decisions from completed work. |
| AC117, AC118 | Move: protect curated documents from dated append lists and route notes to the waiting queue. |
| AC119, AC120 | Move: propose dispositions for waiting notes, then apply the operator's answer once at release. |
| AC122, AC123, AC124, AC125, AC126 | Move: judge waiting notes independently, defer disagreement and failure, protect sensitive notes, and retain a record of dispositions. |
| AC128 | Move: grandfather old dated lists and apply the note rules only to the waiting material. |
| AC130, AC131 | Keep: lifecycle and merge treatment of generated local handover and triage views, not the curation or merge policy of versioned architecture and conventions. |
| AC134, AC135, AC136 | Move: shared rules, the instructions for consulting the pipeline reference, and the shared rules' enforcement index. |
| AC138, AC139 | Move: require an explicit decision classification and preserve history without listing completed work as active decisions. |
| AC147 | Move the whole promise: conflict on competing edits to curated documents; its contrast with the existing append-only logs is part of the same merge rule. |

Compare exact Git trees, not the working-tree reports: full criterion blocks, ordered catalogue rows, headings and anchors, standalone review note, unchanged scenario table and intent, prior move rows, and all configured test roots using the production collector. Map only links of the 20 moved criterion IDs, using the actual base collector rows rather than assuming one link per criterion. Require exact equality of test identities, layers, marker sources and all bare links. Update only active citations and exact live catalogue expectations. Repeat the comparison if either product tree changes. Run the independent reviews, F0 and F11.

## Planning review dispositions and confidence checks

- Internal architecture and plan reviewers approved. The scope table resolves the brief's placeholder by adjudicating the full candidate list. The comparison pins the verified K6 base `b3d452099342f8915e84c4b17c6c9b7d1e18e61d` and K7 product `0d3fef4c0f857e1251a61ef23a3904ce86426982`; the scenario table and confirmed intent are unchanged.
- External architecture and plan: GLM and Opus approved both. The code allocated `FR-01.32`, `Curate decision records and agent guidance`, anchor `fr-0132`, with inherited Must priority. The 22 candidates comprise 20 moves and two explicit keeps. The split tool passed its shared-test detection without an exception. Previous move rows are immutable, not rewritten; the 20 new rows are ordered by criterion number and appended. FR-01.11's existing title and description do not promise the moved content, so they were not changed.
- The catalogue-to-collector boundary was tested in two ways: the split tool regenerated and checked the manifest transactionally; the production F11 collector then regenerated both exact Git trees. The latter preserves 497 full criterion blocks, 110 prior move rows, 238 remapped criterion links out of 6,273, and 3,999 unchanged bare links. Six active test docstring references were updated; historical records and synthetic parser inputs were not rewritten.
- No change to runtime, authorization, input format or architecture guidance is warranted. The only lasting edit is catalogue ownership and its test metadata.

AC item: {"confirmed": false, "decided_by": "code", "kind": "exempt"}
AC decisions: [{"ac": "none", "mode": "auto", "answer": "auto", "kind": "exempt", "outcome": "no-observable-change", "answered_via": "none", "decided_by": "code", "confirmed": false}]
