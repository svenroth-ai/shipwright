# A recorded split preserves only the verified criterion binding

Decision detail for `iterate-2026-12-10-k0-recognise-criterion-moves`. ADR-679 still governs how a split is created. K0 changes finishing, not the catalog split tool's writer.

## Internal Architecture Review

Approve. Reuse the catalog and collector inside the existing gate rather than introducing a second test parser or exceptions. Prove only one criterion binding at a time; an independent bare requirement tag stays in scope.

## Internal Plan Review

Revise, addressed. Establish four catalog states explicitly. Pin prior-map and nonexistent-source cases and compare the exact historical findings with and without the already recorded approval.

## Architecture Review

Both external reviewers approved the existing collector-to-verifier seam. It avoids a new persisted manifest version and preserves the rename rule.

## External-Plan-Review-Findings

| Finding | Disposition | Resolution |
| --- | --- | --- |
| Keep unrelated drops visible | accepted-and-fixed | Conservation is per exact test and criterion; neither retained source criteria nor bare source links are suppressed. |
| Require unique source and destination endpoints | accepted-and-fixed | Strict map validation rejects duplicates on either side. |
| Prove the append rather than assuming it | accepted-and-fixed | The prefix equals the base rows in order and by content. Only a new direct row is eligible. |
| Document the boundary | accepted-and-fixed | The hooks reference distinguishes test renames, recorded criterion moves, and independent links. |
| Permit the first table | accepted-and-fixed | An absent base table means zero rows, not an exception to head validation. Git fixtures cover introduction and invalid table formats. |
| Pin the wording comparison | accepted-and-fixed | Compare the existing split reader's exact bullet bodies. The CRLF and non-ASCII probes show that line-ending normalization does not hide wording changes. |

## External-Code-Review-Findings

| Finding | Disposition | Resolution |
| --- | --- | --- |
| Renumbering could compare a different source body or crash | rejected-with-reason | `real_moves` returns only pairs with the same criterion number. Two Git fixtures independently refuse both a renumber to a sibling with the same wording and a number missing from the source. |
| Collector arguments could shift existing positional callers | rejected-with-reason | `build_manifest` made every argument after `project_root` keyword-only before this change. |
| Some base manifests might lack bare-tag data | rejected-with-reason | The gate uses `regenerate_base_head`; the caches are process-local and base and head are constructed by the same enriched `_build`. Absence of evidence cannot waive a loss. |

## Confidence Calibration

The Git-backed regressions reproduced the prior false acceptance when a source still existed or the table structure was missing, then turned green. The producer-to-reader table round-trip preserved UTF-8 characters and CRLF; changed wording, empty targets and trailing comments did not establish proof. The isolated historical split preserved 679 criterion links and exposed one independent bare-link loss, both with and without the original approval. No consumer-specific new report formats are involved.

## Delivery Review Boundary

The runner's internal cascade was deferred by its spawn-limit guard. The campaign orchestrator owns Step 3f-bis before merge; the external code review does not substitute for that cascade.
