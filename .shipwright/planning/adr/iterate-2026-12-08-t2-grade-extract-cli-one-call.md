# The grade skill calls its one command (dfp-grade T2)

Run: `iterate-2026-12-08-t2-grade-extract-cli`

## What was built

The two sections of the grade skill that T0 marked `cli:grade` ("Usage" and "What it does, step by
step") are one call of `scripts/tools/grade.py` with its exit codes. Command tests were added for
exit 3, a usage error, `main()` and the consent flags of a local path. No runtime code changed.

## Rules that hold from here

- `grade.py` was already the whole mechanic. No second entry point and no second golden driver
  exists: the replay driver already runs this command, so traces and promise tests need no change.
- The frozen T0 inventory still lists the removed section and carries the older hash of "Usage". The
  coverage checks read the pinned copy of the skill, so nothing is red; the conversion check unit
  must read these two entries as moved, not as missing.

## Self-Review

All items pass; "Affected Boundaries" does not apply (no serialized format changed). Details:
`.shipwright/planning/iterate/iterate-2026-12-08-t2-grade-extract-cli/reviews.json`.

## Reviews

Spec, code and doubt reviews on the final code commit: pass. The first code review found the new
exit-code sentence incomplete and the finalization check found the new tests without a requirement tag;
both were fixed and all three reviews ran again on the rebased result. External plan and code review did
not run: 75 changed lines, small, no risk flag.

| Doubt (low) | Answer |
|---|---|
| The causes listed for exit 2 are not complete | rebutted: every other case exits 2 with its reason on stderr, which the sentence says to read |
| The three worked examples are gone | rebutted: the accepted target forms are stated in the scope section of the same file; the unit asks for one call |

## Confidence Calibration

Not required: small, no input/output boundary touched.
