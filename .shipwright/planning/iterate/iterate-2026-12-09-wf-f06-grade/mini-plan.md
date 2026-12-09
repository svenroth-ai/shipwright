# Mini-plan: an enriched grade says what it rests on (finding F-06)

## Problem
A repository given as a web address is enriched from the code host by default. Test health, security and
change traceability then depend on CI runs, pull requests, alerts, login state and rate limits at that
moment, so the same commit can grade differently. The sameness criterion and the skill text promise otherwise.

## Change (scoring untouched)
1. The note of a run with enrichment on gets one sentence: the grade rests on what the code host answered at
   this moment, a later run can differ. It is the existing network note, so all four report forms carry it and
   the machine-readable shape gets no field.
2. The two text renderers cut that note at a length limit; raise it so the sentence survives the longest
   possible owner and repository name.
3. Narrow the sameness criterion to runs with enrichment off and state the enriched case; align the skill text,
   its scoring reference, the user guide, the promise list entry and the finding's disposition line.
4. Tests: every report form of an enriched run carries the sentence; the same commit grades differently when
   the host answers differently; runs without enrichment and grades from the project's own records do not
   carry it. Recorded comparison runs with enrichment on are re-recorded.

## Alternative considered
Keep enrichment out of the base grade and show it beside it. Rejected: changes what gets scored.

## Out of scope
Differences between a local checkout and a fresh clone, and file-time based routing (separate findings).
