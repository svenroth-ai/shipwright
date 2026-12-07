# Inventory of shipwright-grade recorded before its conversion

Run: `iterate-2026-12-07-t0-grade-inventory`. Campaign `dfp-grade`, unit T0. Date: 7 December 2026.

## Context

The conversion may change how the plugin works, never what it does, so today's behaviour is recorded first.

## Decision

Five tool outputs under `.shipwright/planning/campaigns/dfp-grade-t0/` and `dfp-grade-FINDINGS.md` with 16 findings. No plugin file, shared code or requirement text changed. All nine criteria of FR-01.18 are recorded `unchanged`.

## Consequences

The operator answers the findings at the first gate. The recorded pin count of 0 misses ten shared tests (F-11).

## Self-Review

| Item | Verdict | Note |
|---|---|---|
| Spec Compliance | pass | Five outputs by the named commands, one disposition line per finding, nine-line promise list, nine unchanged AC items, no plugin file changed. |
| Error Handling | pass | Coverage tool exit 1 is the five unnamed scenarios, recorded; all five outputs parse. |
| Security Basics | pass | No secrets, personal data or machine paths in the committed data; panel authorization untouched. |
| Test Quality | n/a | No test added or changed. |
| Performance Basics | n/a | No code changed. |
| Naming & Structure | pass | Files sit at the paths the unit spec names. |
| Affected Boundaries | pass | Tool formats unchanged; the findings file is read back by `check_findings_closed`. |
| Test Hygiene Probe | n/a | No test file in the diff. |

## Architecture Review

External pass: GLM approve, GPT approve. The internal arm is not applicable at this complexity.

## External-Plan-Review-Findings

GLM approve, GPT revise.

| Point | Disposition |
|---|---|
| Parse and verify the produced files | accepted, done |
| Record the measurement command | accepted and fixed |
| Refresh convergence and staging | already satisfied |
| Stop strictly instead of marking every finding `later` | rejected: the first gate is where the operator answers; nothing changes behaviour before it |
| Test-slot contention for the pins run | rejected: the run completed |

## External-Code-Review-Findings

Both reviewers said revise, only because `binding.json` was missing from the review diff.

| Point | Disposition |
|---|---|
| `binding.json` absent | rejected: left out of the review payload on purpose (size, tool output); it is committed |
| Pin count misses tests | covered by F-11 |

## Internal code review

Spec review passed. Code review: seven points (one medium: three local git calls missing from the program-call list), all fixed. The orchestrator's later doubt review found three gaps in the records; they are closed as F-15, F-16 and an addition to F-07.
