# Mini-plan: the grade report names everything a run sent (finding F-04)

## Problem
The report listed a GitHub request only when it produced a score, never the visibility
question, never the clone of a web address, and nothing at all on a grade taken from the
repository's own records. The criterion promises that a reader can tell what was sent away.

## Plan
1. One recording wrapper around the single `gh` runner: every request is listed on the
   network policy at the moment it is made, answered or not (a failed one is marked
   "no answer"; a missing `gh` program is not listed because nothing was started).
2. The clone of a web address is listed first, without query string or fragment.
3. The authoritative path receives the same list.
4. Keep the existing wire field `network_enrichments` (its documented meaning is already
   "exactly what left the machine"); text renderers show the note and the list.
5. Remove the three per-signal "record on success" calls; each dimension's provenance
   already says what the grade rests on.
6. Extend acceptance criterion FR-01.18/AC08, update skill text, guide and golden traces.

## Alternative considered
A second wire field beside `network_enrichments` (a minor schema bump).

## Consequence
`network_enrichments` now holds request names and the clone instead of the names of the
signals that scored. The shape of the report is unchanged.
