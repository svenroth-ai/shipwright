# Iterate: bring the shared test suite's duration down

- **Run ID:** iterate-2026-11-30-shared-tests-duration
- **Intent:** CHANGE · **Complexity:** medium (scope keyword; risk flag `touches_ci_supplychain`)
- **Mode:** autonomous (operator brief: "wir müssen die dauer runterbringen" — target ~30 min from code-done to merged)
- **Closes:** trg-33f22251 (F0 critical path: shared/tests dominates every selection)

## Problem

`shared/tests` (15.9k tests, 1148 files) is selected for almost every change, so it is the local F0 critical path
(1170-1800 s measured by the f0-diff-selection iterate; 3428 s in this run's own before-profile on a host also running
another iterate's F0). On the code host, `windows-tests.yml` ("Shared tests (Windows)", not required) is ONE job of
32.7 min (main run 46362941698) and the CI critical path; ci.yml itself is ~8 min since PR #1144.

## Profile (measured before any change)

**Sources.** Linux: ci.yml shared-tests shard logs of main run 46362941751 (serial, `-v` timestamps, per-test deltas).
Windows: windows-tests.yml log of main run 46362941698 (`-n 4`, start/finish line per node id). Local: this worktree,
`pytest shared/tests -n 8 -m "not slow and not cross_plugin" --durations=150 --junit-xml` (same selection and worker
count as F0), JUnit summed per file. Local numbers are on a loaded host (another iterate's 8-worker F0 ran alongside):
compare them with each other, not with CI.

| File | Linux serial (s) | Windows worker-s | Local test-s (-n 8, loaded) | Where the time goes |
|---|---:|---:|---:|---|
| test_golden_trace.py | 9.2 | 197.0 | 944.8 | a fresh release scratch repo (~15 git processes) per test |
| test_gh_stub.py | 9.3 | 115.7 | 742.6 | the same scratch build per test |
| test_events_fold.py | 4.6 | 70.7 | 432.7 | one `git cat-file` process per drop (real-log test: hundreds) |
| test_events_fold_for_release.py | 3.8 | 102.6 | 422.9 | one `git cat-file` per drop (900-drop test: 284 s alone locally) |
| test_finalization_claims_scenario.py | 2.0 | 78.1 | 429.3 | git repo + every F11 gate per case (left: diffuse) |
| test_artifact_path_canon.py | 66.4 | 69.5 | ~60 | 4 full repo walks (read + parse every tracked file per migration); fnmatch per pattern was half the cost |
| test_shipwright_paths_guard.py | 67.6 | 46.2 | ~40 | 6 tests each re-walk and re-parse every production `.py` |
| test_stack_profile_py_guard.py | 22.1 | — | — | repo walker (left) |
| test_pytest_root_guard.py | 10.7 | 33.2 | — | child pytest collecting all of shared/tests (left) |
| test_release_scratch.py | 2.6 | 53.2 | 299.3 | tests the scratch builder itself (left by design) |
| **Total (shared/tests)** | **~660 test-s; 3 shards 4:04-6:47 wall** | **3781 worker-s; 22.6 min wall at -n 4** | **24008 test-s; 3428 s wall** | |

Where the time goes, in short: on Linux the repo-walking guards (paths guard + canon lint ≈ 134 of ~660 s); on
Windows and locally, process spawns (git, python) — git-repo builds per test and per-file git calls dominate. Per-test
fixture overhead is negligible (236 trivial tests: 3.8 s). Collection: 15 s locally.

## What changed

1. **Fold reads base blobs in one git process** (`events_fold_io.blobs`, product code): `plan_fold` and
   `plan_quarantine` ask `git cat-file --batch` once instead of `git cat-file blob` per drop. Same answers by
   construction (missing / non-blob → `None`; any path the batch does not answer falls back to the single reader).
   Benefits the real release fold too.
2. **Release-scratch template copies** in `test_golden_trace.py` and `test_gh_stub.py`: one `build_scratch` per module
   and process, a `copy_scratch` per test (the PR #1145 pattern; copy proven equal to a fresh build by
   `test_release_scratch.py`). The one test that compares two independent builds still builds one fresh.
3. **Canon lint: one pass for all migrations**, each tracked file read once and parsed once (multi-target AST walk);
   the allowlist globs compiled into one regex per list (exact `fnmatch.fnmatch` semantics: normcase + translate).
4. **Paths guard: scan cache** — `git ls-files` and each file's findings cached per process, keyed by repo and a digest of the content (index bytes / file bytes), never a timestamp.
5. **Windows job sharded from the map**: `suite.ci_groups.windows` (shared/tests in 3 file shards at `-n 4`,
   shared/scripts/tests and shared/scripts/tools/tests in legs of their own) → `ci_test_groups_windows.py matrix|run`;
   a Linux plan job, 5 Windows legs, and `Shared tests (Windows)` kept as the fail-closed aggregator, which also
   proves from the legs' shard records (`check-shards`) that the shards covered one collection exactly once.
   Triggers, permissions, concurrency and non-required status unchanged.

## Spec Impact
- **Classification:** none
- **ADD:** none · **MODIFY:** none · **REMOVE:** none
- **NONE justification:** test-infrastructure speed and CI job layout only; every test still runs with the same
  selection and assertions, and the fold's answers are unchanged (FR-01.11, FR-01.17/AC08 stay true as written).
  The one product-code edit (`events_fold_io.blobs`, used by the release fold) is behaviour-preserving: same answers
  as the single reader, fewer processes (`reason_code: behavior-preserving`).

**Pre-build AC record (Step 2a):** `unchanged` FR-01.17.AC08 (every test runs on the code host, spread over parallel
jobs; a root in no job or two fails) — files: windows-tests.yml, ci_test_groups(_windows).py, ci_groups(_windows).py,
shipwright_test_config.json.

## Out of Scope
- Deleting or weakening any test; raising timeouts; changing F0's selection (`suite.selection`, run_test_suite.py —
  PR #1147's area) or ci.yml's serial rule.
- The remaining diffuse git-heavy files (finalization_claims_scenario, events_integrity, surface_native_gates, …).

## Affected Boundaries

| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `shipwright_test_config.json` `suite.ci_groups.windows` | `lib/ci_groups_windows.py` parse/check | JSON |
| `ci_test_groups_windows.py matrix` (stdout) | windows-tests.yml `fromJSON(...)` | JSON matrix |
| `git cat-file --batch` stdout | `events_fold_io.blobs` | git batch protocol |

## Mini-Plan
1. Profile (done above). 2. Fold batching + equivalence tests. 3. Scratch template copies. 4. Canon one-pass +
glob regex; probe old vs new findings with every allowlist emptied. 5. Paths-guard cache. 6. Windows block + CLI +
workflow + tests. 7. Docs (`docs/hooks-and-pipeline.md` "The Windows job"). 8. Before/after measurement.
- **Alternative approach considered:** split shared/tests into a separate "walker guards" root (the triage card's
  first idea) — rejected because it adds a new test root to every map and selection rule while the walkers are not
  the local bottleneck (processes are).

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Sound, well-probed plan within the operator's constraints; main gap: Windows shards re-partition per runner with no cross-shard cover proof.
- **Findings:**
  - completeness, medium, fixed: each sharded leg writes a shard record (digest, collection, files) to `.ci-windows/`, uploaded per leg; the aggregator runs `ci_test_groups_windows.py check-shards` (missing shard, different collection, file in two shards or none → red). Tested.
  - architecture, low, fixed: `blobs` sends a non-UTF-8 path and every path under a revision with a line break to the single reader; a record cut short or missing its newline falls back. Tested.
  - architecture, low, fixed: the module-scoped template in test_golden_trace.py gets a teardown proving no test wrote to it (one test reads it directly).
  - architecture, low, fixed: both caches keyed on content digests (index / file bytes); a test proves a same-size, same-mtime edit is rescanned.
  - architecture, low, fixed: Windows worker set pinned by a test (`{shared/tests: 4}`), so a suite.xdist change for F0 cannot silently parallelise another Windows root.
  - completeness, low, disclosed: the `paths` filter (unchanged by operator rule) omits `shipwright_test_config.json`; documented in docs/hooks-and-pipeline.md "The Windows job".
  - performance, low, disclosed: per-leg setup is repeated (5×); recorded in Before / after with the PR run's leg times.
  - architecture, low, fixed: aggregator `if: !cancelled()` (a superseded run stays quiet; still fail-closed on skipped/failed legs).
  - completeness, low, fixed: Before / after filled from measured runs.
- **Known limitations:** config-only PRs not run on Windows pre-merge; repeated leg setup.
- **Status:** 7 fixed, 2 disclosed

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Building it is justified; option A, preferably as a platform key on the existing parser/CLI; pin shard cover, aggregator semantics, cache staleness.
- **Findings:**
  - necessity, low, fixed: PR body states why a non-required check matters (the operator's "done = merged + checks green").
  - smallest-option, medium, declined: a `--platform windows` flag on ci_groups.py / ci_test_groups.py — both sit at the 300-line bloat cap (298 / 254+); the Windows modules reuse `parse_group`, `matrix`, `partition`, `collection_digest`, `_collect`, `discover` and add only Windows rules (roots under shared/, no tasks/scanners, worker cap), so there is one parser of a group, not two.
  - completeness, medium, fixed: file-level shard cover proven in the aggregator (`check-shards`); aggregator runs on `!cancelled()`, checks every leg's result.
  - completeness, low, fixed: leg count vs concurrent-job limit recorded in the map's `_comment` and the PR.
  - security, low, fixed: cache invalidation test + index stamp; the fold change is named as product code in the spec and PR.
  - complexity-cost, low, fixed: template teardown check; the canon matcher equivalence stays exercised by the canon tests over the real repo (the one-off probe covered the emptied-allowlist case).
- **Known limitations:** none
- **Status:** 5 fixed, 1 declined

## External Plan Review
- **Provider:** openrouter (glm + openai), verdicts: glm=revise · openai=revise
- **Findings:** cache staleness (fixed, see above); product-code change under spec impact none (fixed: noted below — answers unchanged, `behavior-preserving`); batch truncation/broken pipe (fixed + tested); Windows shard balance (disclosed: same count-balanced deterministic split as ci.yml; PR leg times recorded); template mutation (fixed); `fromJSON` matrix input (already: values pass via `env`, `runs-on` fixed, matrix from committed config); canon equivalence in CI (the canon tests run on all legs incl. Windows); exactly-once node coverage (fixed: `check-shards`; the scripts and tools legs pass their own root directory, never the parent); loaded-host baseline (disclosed: before/after both measured on the same loaded host, process counts recorded).

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-11-30-shared-tests-duration/architecture_brief.md`
- **Verdicts:** glm=approve · openai=reject
- **Smallest thing that would do (per reviewers):** glm: as proposed. openai: option D — speed-ups only, revisit Windows sharding after measuring.
- **Findings:** glm: cache is the one silently-wrong part (fixed: index stamp + edit test). openai: proportionality — no evidence that the 33-min Windows job delays merges.
- **Reconciliation:** the operator's brief for this run explicitly ordered step 3, "Shard the Windows job like ci.yml, matrix from the same `suite.ci_groups` source", and names the Windows job (33-38 min) as the CI critical path; the operator's done-rule is "MERGED with green checks", so the non-required check is waited on. The speed-ups alone cannot close the gap: shared/tests at -n 4 was 22.6 min of the 32.7-min job, and the largest per-file savings (golden_trace, gh_stub, fold) are ≈ 400 of 3781 worker-seconds (≈ 2 min wall). Decision: keep the plan (option A), recorded here and reported to the operator as a reviewer dissent.

## External Code Review
- **Provider:** openrouter (glm + openai), verdicts: glm=approve-with-notes · openai=revise
- **Findings:**
  - openai, medium, fixed: one-pass AST scan dropped the left target of a division with two different targets and the second target of an f-string; now judged per target exactly as one migration's own walk (`test_one_walk_for_every_target_finds_what_one_walk_per_target_found`, fails on the previous version).
  - openai, medium, fixed: batch timeout / spawn failure now falls back to the single reader (tested with `TimeoutExpired` and `OSError`).
  - openai, medium, fixed: a revision that is not valid UTF-8 (or has a line break) is asked one path at a time (tested).
  - glm, low, fixed: a missing path whose echoed request ends in `<sha> blob <n>` was readable as a record; headers now must fullmatch `<40|64 hex> <type> <size>`, an unknown shape hands the rest to the single reader (tested).
  - glm, low, fixed: in a linked worktree the listing cache now stamps the real index (`gitdir:` of the `.git` file).
  - glm, low, verified: no `blob(` call left in events_fold.py after the import change.
  - glm, low, accepted: `test_a_red_root_makes_its_leg_red` is wiring-level; end-to-end evidence is the real Windows leg run (736 passed) and the PR's own Windows run.

## Self-Review
Self-Review:
  1. Spec Compliance:    pass — all five items; no test deleted/weakened, no timeout raised, ci.yml untouched.
  2. Error Handling:     pass — blobs falls back on every unanswered path; CLI exits 2 on map errors, 1 on red root or broken cover; malformed shard records are named problems.
  3. Security Basics:    pass — matrix values via env, argv lists, same action pins, contents:read, ack recorded.
  4. Test Quality:       pass — equivalence tests against the old reader and per-target scans, cover-check negatives, content-keyed cache test, template teardown guard.
  5. Performance Basics: pass — the purpose of the change (Before / after).
  6. Naming & Structure: pass — Windows rules beside ci_groups, reusing its parser/partition.
  7. Affected Boundaries:pass — each boundary has a round-trip test.
  8. Test Hygiene Probe: pass — no new skips; ruff clean.
Action: All clear, proceed to commit.

## Review Cascade (all opus)
- **spec-reviewer:** PASS (4 info notes).
- **code-reviewer:** pass; 1 medium (shard argv near the Windows command-line limit → pytest `@argsfile`, proven on this Windows host) and 5 low, all fixed or accepted (`code_review_reply.json`).
- **doubt-reviewer:** PASS_WITH_DOUBTS; 1 medium (timestamp-keyed cache, flaky proof test → caches keyed on content digests) and 2 low (golden event-drop test now spans a fresh build; @argsfile live proof = this PR's Windows run), all addressed (`doubt_review_reply.json`).

## Confidence Calibration
- **Boundaries touched:** the three above.
- **Empirical probes run:**
  - Canon lint old vs new, every allowlist emptied (so findings exist): planning 225/225, designs 38/38,
    agent_docs 103/103, compliance 374/374 identical; the allowlist matcher agreed on 74,200 (file, list) cases.
  - `blobs` vs `blob` on present / empty / missing / folder / space / line-break paths at HEAD, HEAD~1 and an
    unknown revision, and outside a repository: identical (`test_events_fold_batch.py`).
  - Windows leg run for real on this Windows host: `ci_test_groups_windows.py run --group shared-scripts` → 736
    passed, 3 skipped, exit 0 (159 s).
  - Build vs copy of a release scratch on this host: 7.2 s vs 1.3 s.
- **Test Completeness Ledger:** see F5 block; every behaviour tested (fold batching, Windows map parse/check/matrix,
  leg argv/workers/shards, workflow wiring), none untestable.
- **Confidence-pattern check:** depth — equivalence probes against the old implementations, not only green tests;
  breadth — the CI workflow itself is only provable on the PR run (recorded in the PR body).

## Before / after

**Local, shared/tests, `-n 8 -m "not slow and not cross_plugin"` (F0's selection and workers), same host.** Both runs
shared the host with another iterate's F0 (before: ~69 python processes; after: ~26-46), so read the trend, not the
exact ratio.

| | Before | After | Change |
|---|---:|---:|---:|
| Wall time | 3432 s | 2692 s | -22 % |
| Summed test time | 24008 s | 19683 s | -18 % |
| Result | 15830 passed, 56 skipped | 15833 passed, 56 skipped | +3 tests (new) |
| test_golden_trace.py | 944.8 s | 678.8 s | -28 % |
| test_gh_stub.py | 742.6 s | 323.2 s | -56 % |
| test_events_fold.py | 432.7 s | 96.8 s | -78 % |
| test_events_fold_for_release.py | 422.9 s | 160.4 s | -62 % |
| test_artifact_path_canon.py | 36.8 s | 14.0 s | -62 % |
| test_shipwright_paths_guard.py | 24.2 s | 5.2 s | -79 % |

(The after run started before the last review fixes — test additions only, no speed change.)

**CI.** Before: Windows one job, 32.7 min (main run 46362941698); Linux shared-tests shards 6:47 / 6:09 / 4:04.
After: measured on this PR's own run (recorded in the PR body and the run's final report).
