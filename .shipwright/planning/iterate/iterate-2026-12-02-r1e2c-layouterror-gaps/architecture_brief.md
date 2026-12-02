# Architecture brief: R1e-2c (close the LayoutError gaps before R3)

**Problem.** R1e-2 made each module answer `LayoutError` by role, but left gaps: the adopt event seeder reads a faulty sync config as "not drops" (a write path guessing a layout); the orchestrator's best-effort event recorders drop a refused append silently and `_run_id_of` crashes on the error; the audit `--only` run executes on default config while the real config is in two places; SessionStart only checks the run config; teardown absorb/seal read two sync configs as a legacy log. No test stops the next module from re-introducing a swallow.

**Decision under review.** Same rule as R1e-2, applied to the gaps, plus one inventory test: every production caller of the resolver names `LayoutError` (or asks `layout_fault`) or is listed in `PROPAGATES` with a reason. The 91 listed files are verifiers, libraries and CLI tools whose propagating exception already carries the fix text.

**Alternatives.**
1. Leave the gaps as triage cards: rejected by the operator; the campaign moves files in R3 and an open gap is a live failure there.
2. Handle `LayoutError` in all ~90 callers: rejected, a propagating exception with the fix text is the right answer for non-gates and a wrapper would add noise.
3. A regex/substring inventory: rejected after review (a comment or `except LayoutError: pass` passed it); the shipped test is AST based. Limits, stated in its docstring: it sees calls through `_sp`/`shipwright_paths`/`sp` only, and proves someone looked, not that the answer is right (the per-module tests pin that).

**Question for the reviewer.** Is a name-based inventory (handles by naming the exception) strong enough, or does it let a bad handler pass?
