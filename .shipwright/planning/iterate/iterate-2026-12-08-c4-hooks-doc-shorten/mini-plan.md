# Mini-plan: C4 (first half of the hooks and pipeline reference)

1. Find history deterministically (run ids, dates, card and PR numbers, history phrases) per section.
2. Rewrite section by section from the start up to `## Codex Plugin Bundle`: keep what fires when, who reads and writes what, rules, limits, known gaps; drop how it came to be. Long paragraphs and table cells become short lists under headings that name their content.
3. Keep headings that other files link to or quote, and every phrase a test pins; run all tests that read the document.
4. Check for lost facts: list environment variables, file names, flags and status codes present in the old range and absent from the new document, judge each, restore what is in force; read sample sections side by side. Record in `deleted-text-sample.md`.
5. Add `shared/tests/test_hooks_reference_size_ceiling.py` (ceiling 620,000 bytes, about 5% above the measured result, with normalised line endings, plus a case proving an over-long document fails) bound to a new acceptance criterion.

Alternative considered: delete only the lines that carry run ids. Rejected: history here is mostly woven into sentences, so line deletion would leave fragments and remove rules.

Risk: a rule in force is shortened away. Mitigation: step 4 and the independent reviews before merge.

Out of scope: the second half (unit C4b), splitting the file, generating content.
