# Sub-Iterate: C4b - shorten the second half of docs/hooks-and-pipeline.md

Complexity: medium. Depends on C4. Reaches customers: no.

Second half of C4 (split because the cut did not fit one reviewable PR). The approval, rules, "Done when" and "Not in scope" of
`C4-hooks-doc-shorten.md` apply unchanged.

## Scope

- From `## Codex Plugin Bundle` to the end of the document.
- Lower the size ceiling test added by C4 to a little above the final size. State the measured before and after.
- "Done when" now holds for the whole document: no dated or run-id history is left anywhere in it.
- Update the link at `docs/guide.md` whose anchor contains a run id; if "Canon Coverage - Iterate 12 Final State" is renamed, update its
  link too. Keep the headings "CI test groups" and "Diff-driven unit selection" (named by CLAUDE.md and ci.yml).

## Rules carried from C4

### Scope

- Remove history and rationale (run ids, how something came to be, superseded behaviour). What is in force stays: what fires when, who reads and writes what, rules and limits. Reasons live in the decision records and git.
- Break very long lines and paragraphs; make headings say what is under them, so a search finds the right section. Keep anchors that other files link to, or update those links in the same diff.
- Add a size ceiling that a test enforces, set a little above what remains after the cut. State the measured before and after.
- The tests that pin text of this document must stay meaningful: update a pinned phrase only when the fact it guards is still stated; never delete a test to get green.

### Done when

No dated or run-id history is left in the document, every section a test or another file points to still exists or the pointer is updated, the ceiling test is green and fails on an over-long document, and a review sample of the deleted text shows no rule in force was lost (record the sample and its result).

### Not in scope

Splitting the file, a separate index, generating content from code, a section-printing script.

If the cut does not fit one reviewable PR, stop and report a split into two units instead of pushing one huge diff.

Keep the phrase "Folding, quarantine and integrity" verbatim (a changelog reference and its frozen pin quote it).
