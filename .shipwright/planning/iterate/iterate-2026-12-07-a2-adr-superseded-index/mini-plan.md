# Mini-plan: ADR superseded status and in-force index

1. `lib/adr_supersede.py` (new, stdlib): `entry_spans(lines)` (fence-aware; `### ADR-N`, `### DR-N`, old
   `## ADR-N | date | section | Commit x`; an entry ends at the next heading of its own level or higher),
   `parse_targets`, `check_targets(content, targets)`, `mark_superseded(content, targets, successor, strict)`.
   Writes keep the text's own lines; only the target's `Status` and `Superseded-by` field lines move.
2. `lib/adr_headers.py`: `ADRHeader.superseded_by`, read from line-start bold field lines outside code fences.
   A field that names no `ADR-N` is returned as its raw text, so F3 reports it.
3. `verifiers/common.py` F3: iterate `supersedes` and `superseded_by` (the file is at its size cap: no new lines).
4. `write_decision_log.py`: `--supersedes`; `format_entry(supersedes=...)`; validate, render and mark in memory, then one
   write. Trim comments so the grandfathered file does not grow.
5. `write_decision_drop.py`: `--supersedes`, checked against the project's log; payload key only when non-empty
   (a drop without it stays byte-identical, so the retry de-duplication still matches).
6. `aggregate_decisions.py`: a drop with a bad or missing target is an invalid drop (kept, reported); after rendering,
   mark the targets in the same single write; "already replaced" is a warning that keeps the first successor.
7. `lib/decision_log_index.py`: two renders (in force, retired); rows without links; 85-byte title cap; second file
   written when it has rows or already exists. Update the drift test, `derived_indexes`, churn allowlist and
   regenerate-after-merge, release staging list, migration exempt list, mandated-reader prose, docs.
8. Tests: new `test_adr_supersede.py`, rewritten renderer tests, writer / drop / aggregate / F3 round trips, an
   installed-layout subprocess probe. Regenerate this repository's index (ADR-042 leaves it).

Alternative considered: keep one index file and mark superseded rows. Rejected: the marked rows still cost context and
the brief's decision 6c-7 wants the in-force list under the 80,000-byte ceiling.
Alternative considered: edit nothing on the target and derive supersession only from the new entry's field. Rejected:
a reader who greps `### ADR-NNN` (the documented way to read an entry) would not see that it is no longer in force.
