# Architecture Brief: f0-followups

## The problem
After F0 (the local pre-finish test gate) learned to run only the test roots a change can reach, five gaps remained:
it still reserved its full processor share before knowing how few roots it would run; two gates that read only what
F0 ran (changed-line coverage, the finishing check that every changed requirement has a passing test at each required
layer) could fail locally on tests F0 skipped, with no hint why; F0's own operator switches leaked into the tests it
runs; and `shared/tests` (about 25 minutes) is selected by almost every change. Separately, two timing tests flake on
Windows CI and a CI script parses uploaded XML reports with the plain standard-library parser (a high scanner finding).

## What already exists here
- The diff-driven selection (`suite.selection`, `suite_selection*.py`), the host CPU pool (`f0-cpu` lease), the
  retained run manifest with skipped units, the staged evidence provenance (`selection_local`).
- The pre-build acceptance-criteria record each iterate freezes (`ac-record.jsonl`), and `covers("FR-xx.yy/ACnn")`
  test tags.
- `suite.ci_groups` (every test root in exactly one CI job; CI runs everything).

## What would newly, permanently exist
- One more selection rule: per run, the roots holding tests tagged with that run's recorded acceptance criteria also
  run. Kept correct by the selection's own tests; it can only add roots.
- One note line on two existing failure messages naming the skipped roots.
- One new runtime dependency of the monorepo's root environment: `defusedxml`.

## Options on the table
- **A:** lease after selection; select roots by the run's recorded criteria AND name skipped roots in both messages;
  strip the switches centrally; keep `shared/tests` one root; event-driven test waits; `defusedxml`.
- **B:** same, but only name skipped roots (no criteria-based selection).
- **C:** same as A, but select by requirement rather than by criterion.
- **D:** split the repo-wide walker guards out of `shared/tests` into their own test root.
- **E:** parse the XML with the standard library after rejecting DTD/entity text, no new dependency.
- **F:** do nothing on the flakes beyond longer waits.

## Constraints that are not negotiable
One test root per pytest process (repo-root `conftest.py`, ADR-044); every root in exactly one CI group; CI keeps
running every test; no global timeout raised; operator rule "fix, don't suppress" for scanner findings (no nosemgrep).
