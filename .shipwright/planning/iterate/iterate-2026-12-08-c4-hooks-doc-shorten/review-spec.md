# Sub-Iterate: C4 - shorten docs/hooks-and-pipeline.md and cap its size

Complexity: medium. Depends on K3 and A5, so no other unit edits the document meanwhile. Reaches customers: no.

## Approval

Approved by the operator: an extra unit that shortens the document and caps it; no split of the file; generating facts from code stays out.

## Why

About 775,000 characters on 2026-12-08, twice the size of 90 days before. Binding campaign decision: agents get current state, not history. Since C3 the document is a reference to look up, not to read first.

## Scope

- Remove history and rationale (run ids, how something came to be, superseded behaviour). What is in force stays: what fires when, who reads and writes what, rules and limits. Reasons live in the decision records and git.
- Break very long lines and paragraphs; make headings say what is under them, so a search finds the right section. Keep anchors that other files link to, or update those links in the same diff.
- Add a size ceiling that a test enforces, set a little above what remains after the cut. State the measured before and after.
- The tests that pin text of this document must stay meaningful: update a pinned phrase only when the fact it guards is still stated; never delete a test to get green.

## Done when

No dated or run-id history is left in the document, every section a test or another file points to still exists or the pointer is updated, the ceiling test is green and fails on an over-long document, and a review sample of the deleted text shows no rule in force was lost (record the sample and its result).

## Not in scope

Splitting the file, a separate index, generating content from code, a section-printing script.

If the cut does not fit one reviewable PR, stop and report a split into two units instead of pushing one huge diff.

## Split (2026-12-08, orchestrator, under the last line of "Not in scope")

Measured by the C4 runner: 784,334 bytes, about 70% must change, too large for one reviewable PR. Two units, same goal and rules.

- **C4 (this unit):** from the start of the document up to, not including, `## Codex Plugin Bundle`. It adds the size ceiling test, set a little above the size after this unit. "Done when" applies to this range.
- **C4b:** the rest, and it lowers the ceiling to the final value.

Keep the phrase "Folding, quarantine and integrity" verbatim (a changelog reference and its frozen pin quote it).
