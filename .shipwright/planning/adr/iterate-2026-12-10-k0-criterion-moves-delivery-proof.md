# Recorded criterion move proof

K0 implements the existing signed `FR-01.11.AC148` decision. The change neither splits a requirement nor adds a published manifest field. An unambiguous appended row and matching catalog bullets prove the criterion; the same test must name its destination. Read failures and ambiguous maps do not grant continuity.

## Architecture Review

The internal reviewer and both external architecture voices approved reuse of the existing proof and verifier boundary. A persistent registry or per-link exemptions would broaden the mechanism without improving the proof.

## Internal Plan Review

The fenced-example and same-requirement rename findings were accepted and fixed. Strict proof ignores fenced contents and uses only rows from the strict map, never the tolerant candidate scan. For a source affected by a split, a same-requirement rename can cover a bare tag only by retaining a bare tag. The ordinary matching rule is otherwise unchanged. Git-backed cases failed before the fix and passed after; the existing valid rename with an explicit tag remains a passing control.

## External Plan Review Findings

| Finding | Disposition | Basis |
|---|---|---|
| An explicit source tag could be absorbed by criterion credit | rejected-with-reason | The collector keeps it separately before aggregation. The two direct bare-tag cases and the rename case assert the exact loss even when another criterion retains the parent pair. |
| The publication and regeneration variants might share a cache | rejected-with-reason | The private flag is confined to in-memory gate builders. Publication calls the default collector and does not use either of the verifier's commit-keyed caches. The shape comparison checks that only the private field differs. |
| Malformed, conflicting, historical and fenced records need explicit checks | accepted-and-fixed | Git-backed cases cover those records, including unpaired backticks and both code-fence markers. An absent or unreadable source cannot serve as proof. |

## Confidence Calibration

The historical split replay checks the complete loss list twice. It conserves 679 bindings and reports precisely the independent bare loss in both approval states. Its existing approval resolves only that finding. The missing private evidence probe removed the field on each side in turn; both runs refused enforcement. The boundary controls also cover trailing prose, detached rows, live and retired siblings and well-formed cell quoting. No browser verification applies.
