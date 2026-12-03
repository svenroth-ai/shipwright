# Mini-plan: G5 restore the conversion tooling generically, and the weight inventory

Run: iterate-2026-12-03-g5-restore-tooling. Campaign dfp-generator unit G5. FR-01.11 (ongoing change); new ACs AC78 (tools) and AC79 (weight inventory).

## Goal
The tooling retired at pilot P7 (inventory checker, coverage, prose-pin search; FINDINGS D27, D60) returns as generic modules driven by the G4 plugin definition, without the hand-pinned line numbers (D29), plus the P11 "break the prose" command and a weight inventory of gates, verifiers, checks and hooks.

## Approach
1. Schema extension (G4's open item): `prose_inputs` (required) and `prose_exclude` (optional) separate prompt text from code in `runtime_inputs`; the validator checks that they exist, that `skill_path` is prose and not excluded, and narrows a directory enforcement source by file name through `match`.
2. New small modules in `shared/scripts/lib/`: `conversion_sections` (heading sections + hashes), `conversion_inventory` (check + refresh, truth table from the definition's axes, subprocess map by needle), `conversion_coverage` (AC and scenario coverage through `covers` marks), `conversion_pins` (seed, break and run in a throwaway worktree, one pytest process per root, JUnit to a pin list), `conversion_weight` + `conversion_weight_sources` (entries per enforcement-source kind, anchors FR/AC, constitution rule, required check, CODEOWNERS specific path; else weight; shared never removable).
3. One CLI `shared/scripts/tools/conversion_tools.py` with `inventory`, `coverage`, `pins seed|break`, `weight`.
4. A `grep_files` method on both repository views (one `git grep` for a pinned commit) so the tools can scan whole test roots at a pinned commit.
5. Fixtures: both definitions gain `prose_inputs`; the changelog one points its verifier source at the verifier directory narrowed to the changelog files; `changelog_p0_pins.json` records the pilot's 13 files and 30 tests.
6. Tests: synthetic repository tests (every inventory fact, coverage, pins with a stubbed runner, weight, CLI exit codes), fixture tests at the pinned commit, and an opt-in real reproduction (13 files, 30 tests, about 30 s).

## Risks
- The restored code was deleted for hand pinning (D29): no line number is stored anywhere; hashes are re-pinned by `--refresh`.
- A whole-root break run is heavy (about 75 minutes in the pilot): it is operator-run; the recorded pin files give the 30-second reproduction.
- CODEOWNERS blanket patterns would anchor everything and make "weight" empty: only a specific path anchors.

## Done when
On the changelog fixture pinned at 92dfee901 the tools reproduce 13 pinned files and 30 failing tests, and the weight inventory lists 15 hooks and verifiers each with an anchor or flagged.
