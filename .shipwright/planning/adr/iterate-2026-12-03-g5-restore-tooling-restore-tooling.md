# Restored conversion tooling, driven by the plugin definition

Campaign dfp-generator, unit G5. Spec: the unit spec and brief section G5. Complexity medium.

## Decision

The conversion tooling that was retired at pilot P7 (inventory checker, coverage, prose-pin search; FINDINGS D27, D60) is restored as eight modules under `shared/scripts/lib/conversion_*.py` and one CLI, `shared/scripts/tools/conversion_tools.py` (`inventory`, `coverage`, `pins seed|break`, `weight`). Everything is read from the G4 plugin definition; no changelog constant is in the code. Inventory anchors are file, heading path and content hash, never line numbers (risk D29); `inventory --refresh` re-pins mechanically. `pins break` is the P11 procedure as a command: it writes a placeholder into each prose input in a throwaway `git worktree`, runs each test root in its own pytest process under a host-pool slot, and treats a run that does not finish as an error, never a pin list. The weight inventory lists hooks, verifiers, CI jobs and guards named by `enforcement_sources`; each is anchored (FR/AC, constitution rule, required check, a specific CODEOWNERS path) or flagged "weight without a promise"; shared entries and hooks are never removable.

G4's open item is closed here: the definition moves to version 2 with `prose_inputs` and `prose_exclude` (the prose a run breaks, kept apart from the code), and `match` narrows a directory source by file name.

## Decision: no CI source in the changelog fixture

At P0 (`92dfee901`) `.github/workflows/ci.yml` holds no job that names the changelog plugin, so the changelog fixture drops its `ci_workflow` source and the weight inventory lists 15 hooks and verifiers (14 shared, 0 removable, 0 anchored). The CI-job path is tested on a synthetic repository.

## Reproduction of the pilot numbers

On the changelog fixture pinned to P0, `pins break --use-pin --only-from changelog_p0_pins.json` reports 30 failing tests in 13 files (about 30 s; saved output: `.shipwright/planning/iterate/iterate-2026-12-03-g5-restore-tooling/p0_reproduction_run.txt`, run with `--expect-files 13 --expect-tests 30`). The reproduction is an operator command, not a pytest test: an opt-in test was tried and dropped, because CI skips it and the keystone AC gate rejects an AC whose test is skipped, an untagged test fails F11 tag binding, and `covers_none` needs an infra-catalog entry merged earlier. The grep seed finds 12 of the 13 files (it misses `integration-tests/test_multi_session_removal_residue.py`), which is why the seed is a first guess only. Limit, stated in the rules document: the reproduction runs the recorded pin files; discovery over whole roots (about 75 minutes) is operator-run.

## Architecture Review

External (glm and openai) and internal (architecture-internal-reviewer): recorded in `architecture-review-raw.json` and `reviews.json`; no reject.

## External-Plan-Review-Findings

| Finding | Disposition |
|---|---|
| Scope overlap with G4's open item (schema extension) | accepted-and-fixed: the schema, validator and both fixtures are updated together, version 2 |
| Replacing prose in the live tree is risky | accepted-and-fixed: throwaway worktree, symlink and containment guard before each write, cleanup in finally |
| A run that does not finish yields a short pin list | accepted-and-fixed: exit other than 0/1, timeout and missing report raise |
| Heavy whole-root runs compete with F0 | accepted-and-fixed: `heavy_test_slot` host-pool slot in the CLI |

## Self-Review (7 items)

1. Spec Compliance: pass. Inventory, coverage, pin search, break command, weight inventory, version 2 schema, AC78 and AC79.
2. Error Handling: pass. A pytest run that does not finish raises; unreadable data files, malformed hooks, CI, verifier or register sources are errors, never an empty list.
3. Security Basics: pass. Argument-list subprocesses, a scrubbed environment for the tests under break, the live tree is never written.
4. Test Quality: pass. Synthetic-repository tests for every fact, fixture tests at the pinned commit; the real reproduction is the operator command with its saved output.
5. Performance Basics: pass. One `git grep` per scan, a per-view blob cache; whole-root runs are operator-run.
6. Naming & Structure: pass. Every new file is under 300 lines; no bloat-baseline entry.
7. Affected Boundaries: pass. The definition file gained prose fields and version 2; both fixtures load through the loader against their pinned commit and the working tree; the pin list round-trips through JUnit XML.

## External-Code-Review-Findings

External code review (glm and openai) returned `revise` at each head. Taken: marker-only AC coverage, parsed CI jobs, recursive verifier directories, a directory `match` by file name, blob cache, class name in a failure's identity, reported check name, strict hooks and constitution register. Not taken, with reason: coverage by syntax tree (a docstring that quotes `covers(...)` still counts; documented, advisory output); one hook id per script per event (a second registration of the same script under one event is merged; advisory list); full AC-pair validation of an anchor (an anchor naming an existing FR is accepted; the spec check stays at FR level, as for the G4 validator); a fast always-run end-to-end of `pins break` (the stubbed runner covers the logic, the real run is the operator command).

## Review cascade (opus)

Spec: PASS at three heads (the last at 5440deca7). Code: no high finding in any round; mediums taken at each round (process-tree kill on any exception, named baseline failures, collection errors and a configured maxfail do not cut the measurement, malformed sources raise). Doubt at the final head: see `reviews.json`; the earlier doubt round raised a hook script offered as removable through a guard source and a leaking project environment in the pytest subprocess (both fixed), and the circular default-on reproduction test (documented limit). The runner's spawn cap (three per reviewer) was reached after the last fixes, so the spec and code passes at the final head are left to 3f-bis.

## Confidence Calibration

Boundaries: the definition file (version 2), the JUnit report read back by `failures_from_junit`, the commit view versus the working tree. Probes run: (1) commit-view and working-tree coverage and seed compared on one repository (equal); (2) a real `pins break` at `92dfee901` (13 files, 30 tests, worktree removed); (3) a JUnit report with two classes sharing a method name (kept apart); (4) a line shift in a prose file (no hash change); (5) a hooks file that does not parse, a verifier that does not parse (errors). Findings: the class-name case (3) first collapsed two failures into one and led to the class-qualified identity; probes after the fix found nothing further. Not probed: whole-root runs (operator-run), a pytest older than 7.

## Residual doubts, accepted with reason (doubt review at the final head 52e809429: no high)

- Medium: on a Linux or WSL block-pool host the held host-pool slot is not passed to the pytest children (no marker, no scope), so a nested heavy runner inside a test could queue on the pool. Accepted as a limit of the operator-run mode: the always-run tests and the operator command do not start nested heavy runners, whole-root runs are run by the operator, who can run them through the F0 wrapper; a follow-up can route the roots through `run_process` with the grant.
- Low, accepted: a detached grandchild can keep the pipes open after the kill (the post-kill read has no bound); `GIT_DIR`-style variables are not scrubbed from the child environment; a two-segment directory CODEOWNERS pattern counts as a specific path; the reproduction command takes a host-pool slot before it starts (about 30 s with `--only-from`). Earlier rounds: baseline and broken run share one worktree; uncommitted prose is measured at HEAD under a live definition; the hook keep-only rule matches by exact script path; the worktree shares refs, stash and config with the repository (documented in the rules).
- Spec and code passes: both passed at 5440deca7 (the last head they saw); the runner's spawn cap was then reached, so the passes at the final head are left to 3f-bis.

## Internal plan review (opus-plan-reviewer)

Verdict: approve with medium follow-ups, none blocking. Dispositions, not code changes: required checks reach the weight list only through `--required-check` (the operator, or G7's generator, supplies them; documented; a forgotten flag reads as weight, never as an anchor, and G7 shows it for approval); an FR id mentioned in a gate's text counts as its anchor (a deliberate simplification until the intent pyramid, the check against the spec's known FRs holds where a spec exists); the fixture tests skip when the pinned commit is absent, CI checks out the full history (a CI-time failure on a missing commit is a follow-up); `inventory --refresh` stays operator-run, the generator's T0 runs `inventory` without it; the tool runs the code at `--commit` with the operator's environment, so only commits of this repository belong there; a `--timeout` flag and the cache-sync and guide checks are follow-ups for G6 and the delivery.

## AC78 evidence, stated plainly

CI proves, by always-run tests, that the recorded pin list is the pilot's 13 files and 30 tests and that every pinned file exists at the pinned commit. CI does not run the reproduction itself (about 30 s, heavy; a skipped test cannot back an AC under the keystone gate). That clause of AC78 is operator-verified: the full output and exit code of `pins break ... --expect-files 13 --expect-tests 30` are saved in `p0_reproduction_run.txt`. The behaviour row stays `tested` for the recorded list and names the operator run for the rest.
