# Promise tests of the grade plugin

## What was built

One or more black-box tests per acceptance criterion of FR-01.18 (13 tests for 9 criteria) under
`plugins/shipwright-grade/tests/golden/`, a promise list and a promise lock. Only the consent criterion
is marked `oracle: trace`. No file the plugin runs changed. The replay launcher now also records any
program that is not git and git subcommands that contact a remote, refuses and records sockets and name
lookups, and installs those guards before the command is imported.

The trace freeze (`golden.lock.json`) is not written: only `promise.lock.json` is.

## Review findings and what was done with them

External plan review (both reviewers: revise).

- Launcher change could touch plugin runtime: rejected, it is a test-side file; the plugin is unchanged.
- Name the finding-affected promises explicitly (F-01, F-03, F-15): accepted, in docstrings and list notes.
- Map each criterion to its tests and name unproven parts: accepted (promise list).
- Show that the recorder catches an outgoing attempt: accepted (recorder test, seeded regressions).
- Share one run between assertions: rejected, a fresh world per test keeps tests independent.
- Canary repository reminder: carried in the unit report to the operator.

Architecture review: both approve.

External code review (both: revise).

- Unwrapped call in the recorder test: rejected, the call was already inside `pytest.raises(OSError)`.
- Datagram sends not refused: accepted and fixed.
- Require exactly one visibility question: rejected, a later fix of F-01 sends none.
- Scope of `promise_support.py` for the driver-only rule: rejected, it is the single seam by design.
- Score and evidence per dimension in the text forms: accepted and fixed.
- Pin dimension weights in AC03: rejected, the criterion promises sameness; the recorded traces pin values.
- Visibility question accepted any host: accepted and fixed.

Internal cascade (spec, code, doubt), all on the final code commit: pass.
Earlier rounds led to: the HTML grade element judged for a repository that cannot be graded, corrected
notes, recorder tests for all branches, guards installed before the import, remote git subcommands
recorded.

## Limits left open on purpose

- Reverse name lookup, `sendmsg` and the raw `_socket` module are not refused by the recorder.
- `git remote set-head --auto`, `fetch-pack`, `send-pack` and `maintenance prefetch` are not on the
  recorder's list; the test environment still blocks them from reaching a network.
- Any `git submodule` call counts as networked: the recorder over-reports rather than misses.
- Loopback is refused too.
