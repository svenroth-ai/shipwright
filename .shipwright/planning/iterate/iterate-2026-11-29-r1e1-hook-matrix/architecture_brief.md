# Architecture brief: R1e-1 (every hook survives the migrated layout)

**Problem.** The root-files campaign leaves a short text stub at the root `shipwright_run_config.json` (R3) and moves the real configs into `.shipwright/config/`. Older plugins keep running during the skew window, and new ones run hooks on every tool call, prompt and stop. A hook that exits 2 there blocks the operator's session; a hook that rewrites the stub, or writes a moved config back to its root name, destroys the migration or creates two copies (every later reader then raises `LayoutError`). The BRIEF (14.6) replaced a hand-written list of exit codes with one rule: an automated test runs every registered hook against a project in that state, at HEAD and at the minimum-supported plugin version, and it blocks R3 until it is green.

**Proposed change.** A small library enumerates every command hook from the 12 `hooks.json` files, collapses the 110 entries to the 34 distinct commands (the plugins register the same shared scripts), seeds a migrated fixture with this tree's resolver and stub renderer, runs each hook with event-shaped input, and reports violations: exit 2, a timeout, a changed or removed stub, a moved file reappearing under its root name, or `LayoutError` in the output. A pytest test runs it at HEAD on every change. A CLI tool runs it with the hooks of any other commit (a temporary detached worktree), which R3's cutover gate uses for each plugin version a consumer actually loads.

**Alternatives.**
1. Run all 110 entries. Rejected: the 76 extra runs execute the same scripts with only `CLAUDE_PLUGIN_ROOT` differing, at real F0 cost (F0 already runs long).
2. Run the old-version matrix inside the test on every PR (CI has full history). Rejected: it doubles the cost for a check that only matters at R3 cutover, and "minimum supported" is a per-consumer fact (the version they load) that only the cutover gate knows.
3. Extend the existing schema test instead of a new one. Rejected: different assertion, different fixture; the schema test only shares the discovery, which moves into the library.

**Constraints.** No hook, resolver or reader changes; no behaviour change. Files at or under 300 lines. The schema test (417 lines, grandfathered) must not grow.
