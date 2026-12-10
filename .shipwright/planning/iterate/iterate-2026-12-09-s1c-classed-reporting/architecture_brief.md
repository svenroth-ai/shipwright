# Architecture Brief: traceability reports declared-class tests, ratchet on the set of classed ids

## The problem

Since S1b a test can declare a shipped class ("proves no requirement"), and the F11 tag gate honours or refuses each declaration per diff. The traceability output does not know about classes: a classed test shows up among the untagged tests (a gap that is not one), nothing lists which tests are classed, and the number of classed tests can drift unseen. A count-based check would not notice one test being declassified while another is classed in the same change.

## What already exists here

- The gate's per-diff honoured result of each declaration (`InfraResult.classed`) and the shared marker reading (`ClassMarks`).
- The compliance `test_links` collector that writes `test-traceability.json` (schema v4, optional additive keys).
- The AC coverage ratchet and the bloat anti-ratchet baseline (a recorded set; growth needs a record).
- The F11 claim-check registry (one extension point for new gates).

## What would newly, permanently exist

A recorded set of classed test ids in a baseline file per repo (every change of the set names a written reason; a rename is a recorded move), one new F11 claim check that compares it with what the gate honours, an optional `classed_tests` key in the traceability manifest, and a thin shared entry point the collector loads to ask the gate's own pass which tests are honoured. The Shipwright maintainers keep the entry point and the check correct; each repo's owners keep their baseline current.

## Options on the table

- **A:** One shared decision (the gate's pass) read by the F11 ratchet and, through a loader, by the collector; a baseline file of ids with reasons; a new claim check.
- **B:** The collector parses markers and reads the catalog itself (a second reader in the plugin).
- **C:** Ratchet on a count of classed tests only, reusing the existing anti-ratchet numbers.
- **D:** Do nothing; classed tests stay in the untagged list and the set can drift.

## Constraints that are not negotiable

The class decision in F11 and in the report must be the same one; a test the gate refuses is never reported as classed; the compliance plugin imports no other plugin's internals; the baseline changes only with a written reason; no signature scheme (trust level is the 3f-bis attestation).
