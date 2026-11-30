# Changelog golden tests copy a per-process template scratch project

- **Run ID:** iterate-2026-11-30-changelog-template-repo
- **Spec:** `.shipwright/planning/iterate/iterate-2026-11-30-changelog-template-repo.md`

## Decision

The changelog golden fixtures (`make_scratch`, `make_project`, re-exported by the release end-to-end tests) build one
template scratch project per shape (resolved `build_scratch` arguments, scaffolded or not, UTC date) per pytest
process and hand each test a fresh copy made by `release_scratch.copy_scratch`. The copy gets its own environment
(`build_env` for its own stub dir), its own root-bound git settings (`core.hooksPath`, `remote.origin.pushurl`) and a
refreshed index; `CopyLeak` refuses a copy that still names its template anywhere (environment, files outside the
object stores, link targets). `warm_uv` now warms, in the scenario environment, every uv environment the offline
release steps resolve (audit `--with pyyaml`, the compliance project env, the release page script), after creating
the parent's uv cache dir and checking the scenario env resolves the same one (trg-15f0cc94).

## Measured

Changelog root at `-n 8`, idle 24-core Windows host, same tree before/after: 508 s -> 467 s wall, 3400 -> 3154
test-seconds (golden 2482 -> 2281); 28 template builds across 8 workers instead of one build per test.
CI serial changelog leg before (main 8684c434): 369 s, 367 test-seconds (golden 268).

## Reviews

- Internal plan review (opus): 9 fixed, 1 disclosed, 2 declined (low). Internal architecture review: approve, 7 fixed.
- External plan review: glm approve, openai revise (integrated). Architecture review: glm approve, openai approve.
- Spec review: PASS. Code review: REVISE (copy tests needed the catalogued infra file and per-test marks) -> fixed -> approve.
- Doubt review: 4 low doubts, 1 fixed (resolved-path spellings in the guard), 3 documented/verified.
- External code review: openai revise, glm revise; fixed: symlink-target guard, checked index refresh, hard error on a
  failed `uv cache dir`, precise object-store skip; AC6 CI numbers land after the PR's CI run.

Self-Review: all 8 items pass (spec compliance, error handling, security, test quality, performance, naming, affected
boundaries, test hygiene).

## Rejected

- A lock-guarded template shared by all xdist workers (needs a lock primitive and cross-process cleanup for one build
  per worker saved).
- Sharing one scenario run between the golden harness and `test_driver_cli`; sharing one mutable repo; merging scenarios.

## Known limitations

- Copies share the template's commit SHAs, commit/tag/phase timestamps and phase run ids; the traces normalise them.
- `warm_uv` assumes uv finds an interpreter outside the scratch home (setup-python in CI, a system Python locally).
- PR #1144's CI pre-task `warm_release_scenarios.py` stays until both PRs are merged (follow-up).
