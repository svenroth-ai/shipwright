# Mini-Plan: shared-tests-duration (iterate-2026-11-30-shared-tests-duration)

1. **Profile** shared/tests (Linux CI shard logs, Windows CI log, local `-n 8` JUnit) → table in the iterate spec.
2. **Fold batching (product code):** `events_fold_io.blobs(root, rev, paths)` via ONE `git cat-file --batch`;
   `plan_fold` / `plan_quarantine` use it. Fallback to the single `blob()` for any path the batch did not answer
   (batch failed, truncated output, path with a line break) → identical answers. Tests: equivalence vs `blob` across
   present/empty/missing/folder/space/newline/unknown-rev/non-repo; a plan spawns no per-drop reader.
3. **Scratch template copies:** `test_golden_trace.py`, `test_gh_stub.py` build one release scratch per module and
   process, copy per test (`copy_scratch`, PR #1145). Tests that compare two independent builds keep one real build.
4. **Canon lint one pass:** read + parse each tracked file once for all four migrations (multi-target AST finder);
   allowlist globs as one compiled regex per list with exact `fnmatch.fnmatch` semantics. Probe: old vs new findings
   with every allowlist emptied must be identical. Update the sibling manifest-allowlist test to the new signatures.
5. **Paths guard cache:** `git ls-files` and per-file scan findings cached per process, keyed by repo + mtime + size.
6. **Windows sharding:** `suite.ci_groups.windows` block (shared/tests ×3 shards at -n 4; shared/scripts/tests;
   shared/scripts/tools/tests) parsed by `lib/ci_groups_windows.py` (reuses `ci_groups.parse_group`; refuses tasks,
   scanners, unknown keys; every discovered `shared/` root in exactly one Windows group); CLI
   `tools/ci_test_groups_windows.py matrix|run`; workflow = Linux plan job → Windows matrix (fail-fast false) →
   `Shared tests (Windows)` fail-closed aggregator. Triggers/permissions/concurrency unchanged. Supply-chain ack.
7. **Docs:** `docs/hooks-and-pipeline.md` "The Windows job".
8. **Measure:** before/after local wall at -n 8; Linux shard times and Windows wall from the PR run.

- **Alternative approach considered:** split shared/tests into a separate "walker guards" root — rejected because it
  adds a new test root to every map and selection rule while the walkers are not the local bottleneck (processes are).
