# Test-removal units are judged by code on the main branch, never by the unit that removes

Run: `iterate-2026-12-07-g13-wave-report` (campaign dfp-binding, unit G13).

## Decision

- `extend` adds one `Wt-T-nn` unit per test the sealed record of a **merged** panel unit resolved `remove`, after Tz. It keeps a hashed copy of the record in the campaign directory; a resumed run rebuilds the units from that copy.
- Unit id shapes live in `lib/conversion_ids.py`. `Wt` is in neither lock-exempt pattern, so every lock trip in a removal unit stops.
- `conversion_wave.py check --unit Wt-T-nn` reads git only, against the freshly fetched `origin/main`, which HEAD must contain. The test must still qualify there, and the change must remove exactly that test; otherwise it is recorded `later`.
- `final` reports test counts at T0's merge and at HEAD, each proposed removal with its outcome (an undone removal as undone), and the approved changes of frozen files per merged unit.
- Fixed on the way: the eligibility evaluator did not read the `promises` key of `promise.lock.json`.

## Internal Architecture Review

`architecture-internal-reviewer` (opus): approve. Medium: the checker must fail closed on any change beyond the one removal (done, tested), and each unit must be re-checked on its merge tree one at a time (orchestrator reference, lifecycle test).

## Architecture Review (external)

GLM: approve. OpenAI: approve. One low suggestion (no separate id module) rejected: the campaign brief requires one module.

## Internal Plan Review

`opus-plan-reviewer` (opus), 12 findings:

| Finding | Disposition |
|---|---|
| Inherited or aliased tests missed by a static id diff | fixed: `collection_doubts` (alias, subclass, base class, double definition, importing file) |
| Path allowlist undefined | fixed: explicit list bound to the unit's own run id |
| "Helpers unchanged" too broad | fixed: conftests reduced to what the test can see |
| `later` as a free exit | fixed: `cause` must match the checker's own finding |
| Merge-time fall undefined | fixed: orchestrator reference |
| Base can move between check and merge | accepted limit: head pin only; the report flags a module left without a running test |
| Loops extended before this unit | fixed: no recorded panel means no removal units |
| Parametrised cases, module-level marks | fixed, tested |
| Whole-file deletion | fixed: only when nothing but imports would be left |
| One lock reader | accepted: the evaluator reads both shapes, pinned by a lock the lock writer produced |
| Revert detection | fixed: presence of the test id, not commit messages |
| `origin/main` assumed | accepted limit: same assumption as the panel's authorization read |

## External Plan Review

GLM: revise. OpenAI: revise. Addressed: promise-lock fix tested; fixtures with a bare remote and fail-closed base; per-test fingerprint with same-file and either-order tests; unreadable T0 commit reported. Not done: pinning the "after" counts to a closure commit (the report names the commit it counted) and a revert-of-revert case (presence of the test decides).

## External Code Review

GLM: revise. OpenAI: revise.

| Finding | Disposition |
|---|---|
| Records of other runs allowed (both) | fixed |
| Whole-file deletion with fixtures | fixed |
| Test already gone on main could not be recorded | fixed |
| Unit text omitted `cause` | fixed |
| No re-check after main moves in the lifecycle test | fixed |
| Unreadable panel record named the wrong file | fixed |
| `roots_for(...)[0]` index error; `parse_json(None)` crash | rejected: the call returns a tuple; `None` returns `None`, now tested |

## Review cascade (opus)

- `spec-reviewer`: rejected once (missing tests, ids built by hand), then passed.
- `code-reviewer`: two high and one medium finding on the edit check (an emptied or shadowing class, tests collected through imports or inheritance, swapped imports, a fixture lost with its import), plus a short `--run-id` and a unit-chosen `--t0-dir`; all fixed, third round passed. Accepted low: a `from pkg import name` the removed test reads may go with it; a run id that prefixes another's matches that ADR file.
- `doubt-reviewer`: two high findings (worktree-keyed event drops refused; the merge-time check was not wired into step 3g and moved the pinned head) and two low; fixed with `--merge-tree`.

## Follow-up review findings (code and doubt review of the pushed unit)

| Finding | Disposition |
|---|---|
| Any deletion in the iterate history passed | fixed: only what retention does (top-level entry and its test results, unpinned, unprotected, older than every entry left, cap still met); the run's own files only at the top level |
| Shared records could be rewritten | fixed: logs, ADR index, `architecture.md` and `conventions.md` only gain lines, the architecture-rules block stays; `hooks-and-pipeline.md` changes numbers only; the bloat baseline changes entries only; the derived test results file is no longer allowed |
| A project `import` only the removed test used would fail lint | fixed in the unit text: it stays with `# noqa: F401`; the checker is unchanged |
| Auto-merge could bypass the merge-time check | fixed: `deliver_pr.py` refuses a `Wt` branch unless the campaign defers the merge |
| A 3g refusal could later be reconciled to merged | fixed: close the PR, hold as `removal_refused_at_merge` (not reconcilable), STRICT-STOP; resume is a fresh attempt |
| Free-text placeholders at 3g | fixed: the command is spelled out; the run id is the orchestrator's, trailers only cross-check; `extend` records the definition; `--merge-tree` is refused for other units |
| Lost tests went unreported | fixed: unexplained losses are problems of the final report. Explained: panel removals, orphan list, merges of approved gate or finding units, moved tests and T0's prose pins (the last two are listed) |

## Self-Review

Spec, error handling, security (test ids are data, validated before use), tests, size limits, naming, docs and affected boundaries checked; recorded in the run's `self-review-payload.json`.

## Confidence Calibration

Probe on the real repository (grade plugin, CRLF checkout): 370 tests, 38 CRLF files, 0 source-digest and 0 fingerprint mismatches between working tree and commit, 0 collection doubts. The synthetic campaign drives T0 to the final report; no real conversion campaign has run a `Wt` unit yet.

## Limits

- The analysis reads code and runs nothing; a test reached only dynamically is shielded, not removed.
- A pull request from outside the campaign that merges between the last check and the merge is not seen by the check.
- Acceptance criterion FR-01.11 AC121 was written in an unattended unit and is unconfirmed (renumbered twice because main took AC116 and AC117 first).
