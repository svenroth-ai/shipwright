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
A `- text` bullet under an FR heading counts as a criterion, numbered by position. In an FR that carries `[ACnn]` criteria
it stays a note, so numbered specs read exactly as before.

## Acceptance Criteria
- [ ] A criterion added as a plain bullet matches its frozen record.
- [ ] A spec with numbered criteria yields the same catalog as before (this repo's spec: 510 before, 510 after).
- [ ] Plain bullets outside an FR's own section are not criteria: a later heading of the same or a higher level ends it,
      and after a bold `**FR-…**` line any heading does.

## Limits
In a foreign project a note written as a plain bullet under an unnumbered FR is counted as a criterion. An FR that mixes
old plain bullets with a later `[ACnn]` one reads only the numbered ones, as it did before this change.
