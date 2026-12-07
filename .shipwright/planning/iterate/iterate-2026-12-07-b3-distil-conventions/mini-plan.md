# Mini plan B3

1. Reuse the B2 maintainer tool with `--section "Convention Updates"`: pre-pass in code, then judge the rest in
   batches of 40 (own model, one call per batch).
2. A bullet survives only as a rule someone changing this repository could break and that is not already stated by
   CLAUDE.md, the generated profile block, a skill reference or the check that enforces it. Several bullets share
   one rule line. Each rule is checked against the code before it is written.
3. Write the rules under `## Rules` (where a release appends answered notes), grouped by topic, before Learnings.
4. Strip the list with the tool; check the ledger against the base document.
5. Fix the one pointer outside the list that leads to a replaced decision.
6. `.gitattributes` of this repository: merge conventions.md normally, as B2 did for architecture.md, because
   nothing appends dated lines to it any more. The union line stays for the self-heal.
7. Tests: extend the repository tests of the B2 tool to conventions.md.

Risks: a real rule is deleted (ledger with a reason per bullet, reviewer sample); a rule states more than the code
does (reviewers check rules against code).
