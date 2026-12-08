# Mini-plan: a lookup rule for the hooks and pipeline reference (attempt 1)

1. Root `CLAUDE.md` and `AGENTS.md`: replace "ALWAYS read it first" with a lookup rule that says when
   (before changing a hook, a pipeline phase, a phase validator or between-phase action, or what a plugin
   reads or writes) and how (list the headings with a search, read every section the change touches, search
   for the changed file's name when unclear, page through very large sections). The update duty stays.
   `CLAUDE.md` stays at 200 lines.
2. A test that pins the rule in both files.
3. The reference itself is unchanged: its own text never told the reader to read it whole.

Attempt 0 built a section script. Both external architecture reviewers called it unnecessary (openai
reject, glm revise, `a0-architecture-review-raw.json`); the operator decided on 2026-12-08 for text only.
