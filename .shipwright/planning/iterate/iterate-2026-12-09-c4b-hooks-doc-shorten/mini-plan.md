# Mini-plan: C4b (second half of the hooks and pipeline reference)

1. Rewrite everything from `## Codex Plugin Bundle` to the end: keep what fires when, who reads and writes what, rules, limits, known gaps; drop how it came to be and superseded behaviour. Long paragraphs and table cells become short lists and tables under headings that name their content. Statements are checked against the code where they are rewritten; wrong ones are corrected to what the code does.
2. Keep headings and phrases that other files or tests depend on; update the two links in `docs/guide.md` whose headings carried history, and the one pointer in the first half to a renamed bullet.
3. Sweep for lost facts over the whole range: (a) old sentences with a condition or limit word compared with the new text; (b) file names, environment variables, flags, identifiers, exit codes and backticked spans present before and absent after; judge each and restore what is in force. Counts in `deleted-text-sample.md`.
4. Lower the byte ceiling in `shared/tests/test_hooks_reference_size_ceiling.py` to a little above the result.

Alternative considered: delete only the lines that carry run ids. Rejected: history is woven into sentences, so line deletion leaves fragments and removes rules.

Risk: a rule in force is shortened away. Mitigation: step 3 and the independent reviews before merge.

Out of scope: splitting the file, an index, generating content, a section-printing script.
