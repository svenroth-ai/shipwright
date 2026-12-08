# Mini-plan: a lookup rule for the hooks and pipeline reference (attempt 1)

1. Root `CLAUDE.md` and `AGENTS.md`: replace "ALWAYS read it first" with a lookup rule. When: before any
   change under `plugins/`, `shared/`, `scripts/` or `.github/workflows/`. How: search the reference for the
   name of every changed file and read each section with a hit; use the headings for sections that name no
   file; page through large sections; read a very long matching line on its own under the nearest heading.
   The update duty stays and covers what a plugin reads or writes. `CLAUDE.md` stays at 200 lines.
   (Widened after the doubt review: the first wording missed sections.)
2. A test that pins the rule in both files.
3. The reference itself is unchanged: its own text never told the reader to read it whole.

Attempt 0 built a section script. Both external architecture reviewers called it unnecessary (openai
reject, glm revise, `a0-architecture-review-raw.json`); the operator decided on 2026-12-08 for text only.
