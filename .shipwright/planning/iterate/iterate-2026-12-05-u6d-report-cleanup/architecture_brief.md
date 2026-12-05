# Architecture Brief: three evidence reports reshaped (change history, dependency inventory, audit report)

## The problem
Three compliance documents answer questions nobody asks in the form they are given. The change history repeats the release notes in about 2000 lines. The dependency inventory lists one package once per dependency type, has no machine-readable form, and shows unknown licenses as a table row instead of an action. The audit report puts failed checks between passing ones, with a "Suggested" command on checks that are only switched off.

## What already exists here
- A dashboard that opens with a one-page capability view and folds everything else; a helper that renders folded blocks.
- A collector that already deduplicates dependencies by installed version, and a renderer that counts unresolved licenses once for every surface.
- A registry of derived snapshots with a decided "restorable or run-written" answer per path, and a precedent (the intent report) for adding a gitignored machine-readable twin by hand.
- An audit report whose header lines (`Generated:`, `Project:`) another module reads to stamp a staleness banner.
- A web UI in another repository that lists two of these documents by name and seeds them in its end-to-end tests.

## What would newly, permanently exist
A second generated file (the CycloneDX inventory, gitignored, derived), three small renderer modules, and a short pointer in place of the long change history. Kept correct by tests pinning the shapes, the dedup rule, the snapshot-list decisions and the reader inventory.

## Options on the table
- **A:** Keep both documents at their paths with short bodies; add the block to the dashboard and the CycloneDX file; restructure the audit report.
- **B:** Delete the change-history document and the markdown SBOM now.
- **C:** Do nothing.

## Constraints that are not negotiable
The web UI repository cannot be edited from this unit; the seven-file release refresh set is pinned by the operator; no reader of these paths may go red.
