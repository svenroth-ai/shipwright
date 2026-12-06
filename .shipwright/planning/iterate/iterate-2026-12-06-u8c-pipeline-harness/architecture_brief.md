# Architecture Brief: u8c-pipeline-harness

## The problem
The product has ten key scenarios in its intent file. Seven have a deterministic test bound to them; the two that matter most for a new user, "describe a product and get a running app" and "install on a fresh machine", have none, and nothing stops a release while a key scenario is broken. The only full-pipeline check today is a 10 hour run with a real model that nobody runs per release.

## What already exists here
- A driven pipeline test that plays every phase with canned output through the real orchestrator and phase gates (two splits, one requirement each, no app).
- Static checks of the installer scripts (text patterns), no run of them.
- The scenario marker, the binding check, the measured minutes and the per-change selection (previous unit).
- A release command whose `prepare` step already runs one advisory tool (drift sweep) as a process.

## What would newly, permanently exist
Two harnesses in the shared test kit, three scenario tests, a suite runner that runs every bound scenario in full under a deadline, and a gate in the release command that stops the release of Shipwright itself when a scenario is red, too slow or unrunnable, with one recorded way around it.

## Options on the table
- **A:** Harnesses as above, the runner a tool, the gate in `prepare` (applicable only where the suite exists).
- **B:** Same harnesses, the suite only in CI, no gate in `prepare`.
- **C:** A gate that only warns.
- **D:** Do nothing; keep the 10 hour run on demand.

## Constraints that are not negotiable
The release must not depend on network or the real GitHub; whole suite under 30 minutes and deterministic; SCN-02 under 10 minutes; consumer projects are prepared exactly as before; a confirmed element of the intent file is never changed; frozen release-skill prose and golden traces do not move.
