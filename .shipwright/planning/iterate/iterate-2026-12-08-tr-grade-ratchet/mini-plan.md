# Tr: ratchet registration and docs of shipwright-grade (dfp-grade)

Run-ID: iterate-2026-12-08-tr-grade-ratchet. Complexity: small. Intent: change.

## Work

1. Register `plugins/shipwright-grade/skills/grade/SKILL.md` in `shared/config/converted_skills.json`
   (one command, no escape, `escape_budget` stays 0).
2. The grade command block must pass the gate: its optional `--format` part was written as
   `terminal|markdown|json|html`, which the gate reads as a pipe. It becomes `<format>`; the four
   values are named directly below the block.
3. The gate keyed `uv run --project <dir> <script>` as `uv run`, which would have accepted any
   script. `command_key` reads `--project <dir>` through, so the key names the script. The key
   rule is otherwise unchanged: the registered grade key is the whole usage line, brackets included.
4. Guide, glossary and architecture rows in the same diff.
5. Bloat entry: no baseline entry exists for any grade file, so there is nothing to lower and the
   baseline is not touched.

## Alternative rejected

An `escapes` entry for the command block: it would raise `escape_budget`, which only falls.

## Not done here

F-17 (safety.md claims more than the code does) is handled later in the campaign.
