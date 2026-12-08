# Unit K3: register update and backlog (campaign agent-docs)

Complexity: small

## Scope (from the campaign brief, unit K3)
The constitution section of the shared conventions file, within the closed vocabulary: the two command
rules of unit K1 as `hook` (the command hook and its guard); the commit checks of unit K2 as `validator`
with their hook and CI paths and the note `monorepo-only`. Backlog cards for the remaining mechanisable
rules. The generated register document is rendered again.

## Done when
- The register is regenerated and the drift test is green.
- No row claims enforcement for something the check does not guard (the rollback-file check has no
  migrations folder to guard here and ships to no project).

## Acceptance criteria
- FR-01.11 AC136: the enforcement register names the two command rules as checked and marks a check that
  holds only in the Shipwright repository as such.

## Spec Impact
- Classification: modify (FR-01.11, one criterion added)

## Out of Scope
- Any edit of the constitution or of a frozen file.
- The migrations rule template (filed as a card).
- Building any of the backlog checks.

## Affected Boundaries
The register JSON is written by hand and read by the drift check and the renderer. The shape is unchanged:
only values and notes of five existing rows change.
