# Two files stay over the 300-line limit as recorded exceptions

Run-ID: iterate-2026-12-08-compliance-g4-h1
Spec: `.shipwright/planning/iterate/2026-12-08-compliance-g4-h1.md`

## Context
Group H1 of the compliance audit found 13 oversize files missing from the bloat baseline. Eleven were split or
shortened. Two could not be changed without weakening something that protects them.

## Decision
Both get a baseline entry with `state: "exception"` at their measured size, so any further growth is blocked.

- `plugins/shipwright-changelog/tests/golden/driver_replay.py`: a frozen file of the changelog conversion
  (`golden.lock.json`). A split is a change to frozen harness code and needs an authority that existed before the
  run (brief decision or operator confirmation); an unattended run has neither.
- `shared/scripts/lib/shipwright_paths.py`: the one registry of Shipwright's root files, long but coherent. Guard
  tests allow only this file to spell those names, and several test trees copy it with its two siblings by name.
  A split would widen both allow-lists to gain 66 lines.

## Consequences
- Re-open the first when the changelog harness is next changed under an approved frozen-file delta.
- Re-open the second at R4 of the root-files campaign, which removes the legacy-layout fallback and shrinks the file.
