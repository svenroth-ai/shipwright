# Iterate: the criteria reader reads plain bullets (#1349)

- **Run:** iterate-2026-12-24-ac-plain-bullets
- **Type:** bug
- **Complexity:** small
- **Status:** draft
- **Requirement:** FR-01.11/AC49 (criteria are recorded before building; the reader has to see them); behaviour restored, no new criterion.

## Problem
`/shipwright-adopt` writes each criterion as `- text`. `ac_catalog.parse_catalog` read only marked, `- (E)` and `- [ ]`
bullets, so an adopted project had requirements without criteria and every frozen criterion was reported as differing.

## Change
A `- text` bullet under an FR heading counts as a criterion, numbered by position. After an FR's first `[ACnn]` criterion it
is a note, so numbered specs read as before. A bullet that is only a placeholder (`- TBD`) does not satisfy the
"a Must requirement needs a criterion" gate.

## Acceptance Criteria
- [ ] A criterion added as a plain bullet matches its frozen record.
- [ ] A spec with numbered criteria yields the same catalog as before (this repo's spec: 510 before, 510 after).
- [ ] Plain bullets outside an FR's own section are not criteria: a later heading of the same or a higher level ends it,
      and after a bold `**FR-…**` line any heading does.

## Limits
In a foreign project a note written as a plain bullet before the first numbered criterion of an FR is counted as a
criterion, also by the gate above. In a list of `- [ ]` or `- (E)` criteria a plain note takes a position number and
shifts the ones after it, as the id minter would number it. A first numbered criterion placed above plain ones turns
those below it into notes, and the base-to-head comparison reports them as removed (a warning).
