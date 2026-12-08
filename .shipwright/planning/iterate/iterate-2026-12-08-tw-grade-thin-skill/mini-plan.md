# Mini-plan: thin SKILL.md of shipwright-grade (Tw)

Unit Tw of a 1:1 plugin conversion: what the tool does must not change; only where the instruction text lives.

## Changes
1. `plugins/shipwright-grade/skills/grade/SKILL.md` keeps: frontmatter (description word for word), purpose, the
   cross-repo contract section verbatim (ten shared tests read it), how the mode is resolved, the one command with
   exit codes and flags, accepted targets and what leaves the machine (verbatim bullets), the optional session
   questions (verbatim), links to the references.
2. New `references/how-it-grades.md` (verbatim: authoritative vs heuristic, scored dimensions, determinism and
   sampling) and `references/safety.md` (verbatim: git/gh hardening, untrusted input, clone hardening, caps).
3. The event-log name stays in `SKILL.md` (mode section), so the reference registry and the carrier-count
   fixture under `shared/` are unchanged.

## Not in scope
Stale statements (finding F-14) and the two optional questions (finding F-13) are fixed later, not here.
Traces, promise tests, promise list and promise lock stay byte-identical (the replay cites a pinned copy).

## Alternative considered
Moving the cross-repo contract section into a reference as well and moving the ten tests with it: rejected, the
contract must be visible where a maintainer skims, and the tests stay untouched.

## Test strategy
Existing: cross-repo contract tests, event-log reference guard, documented-command test, golden traces, promise tests.
No new runtime code, so no new tests.
