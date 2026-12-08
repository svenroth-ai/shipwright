# Mini-plan: test seams for shipwright-grade (campaign dfp-grade, unit Ts)

## Goal

The conversion scenarios must be able to run without the nine outward calls
(eight `gh` calls and one `git clone`). Behaviour stays the same when no seam
is set.

## Approach

All eight `gh` calls already receive an injected runner from the entry function;
only the entry function hard-wires the real one. So:

1. The entry function `run(argv)` gains two keyword-only parameters, `gh` and
   `clone_git`, both defaulting to unset (the real runners, looked up at call
   time).
2. `clone_git` is threaded to the one clone command only. The URL allowlist, the clone's
   protocol flags and the size cap still apply; the global hardening prefix
   belongs to the real runner and is replaced together with it.
3. The command-line entry point passes the argument list alone. No argument,
   environment variable or file can set a seam; a test harness sets one by
   calling `run()` from its own launcher.

## Alternative considered

An environment variable holding a replacement argv prefix for `gh`/`git` (the
shape used by the release scripts). Rejected: this tool grades untrusted
repositories, and an environment variable can arrive from a shell profile or a
project settings file, which would let a faked answer reach a report.

## Tests

One test per outward call: without the seam the exact command line starts; with
the seam the same arguments reach the injected runner, no real process of that
kind starts, and the report is identical. Plus one test that the command-line
entry point passes no seam. Existing plugin tests stay untouched.

## Out of scope

The trace harness, scenarios and the launcher (next unit). The open findings of
the plugin (later fix units).
