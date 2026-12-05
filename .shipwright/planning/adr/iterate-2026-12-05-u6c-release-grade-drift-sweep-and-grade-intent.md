# Release drift sweep as information, and "not applicable" intent in the grade

Iterate `iterate-2026-12-05-u6c-release-grade`, campaign `intent-pyramid`, unit U6c. Spec impact: MODIFY FR-01.10 (AC21) and FR-01.18 (AC09).

## Decision 1: the sweep is a read-only command, advisory, run last in `prepare`

`release.py prepare` runs `shared/scripts/tools/intent_drift_sweep.py` once (key `drift-sweep`, 180 s) after the run state is saved. The tool calls
the audit's I11 code layers (`group_i_drift.drift_sweep`, D1 per requirement, D2 per criterion, D3 with I10's evidence) and prints one JSON object.
It writes nothing. The result is the `drift_sweep` key of the output; routed requirements or a sweep that could not run add one `Notice:` line.
It never changes the exit code, the version, the entries or a gate. A malformed, missing or non-zero answer is `unavailable` and the release goes on.

Rejected: running `run_audit.py --only I` from `prepare`. It writes `audit-report.*` and records a tracked audit run, which dirties the tree the
release's clean-tree check compares against and would record a partial run as a cross-check.

Why a separate process and not an import: every other command of `prepare` is a process the injected runner starts (`release_runner`), and the plugin's own modules import no shared module as
`lib.<x>` (ADR-045; `test_release_paths_and_boundary.py`); the tool is the one place that puts the compliance plugin on a `sys.path`, as
`audit_compliance_lifecycle.py` already does.

## Decision 2: the release path does not produce or commit `intent-report.json` (open question inherited from U6b)

The refresh set stays the seven files. (a) Nothing on the release path reads the report: the sweep reads `spec.md` and `intent.md`.
(b) The only reader, `read_intent_report`, returns `None` for an absent file, which its contract already names ("compliance has not run yet"),
so a fresh clone is a defined state. (c) Committing a derived, run-written file adds a merge surface, and `compliance_refresh.EXCLUDED` records
that no fixpoint is claimed for it. Revisit only when a reader needs it on a fresh clone; that is a new decision with its own reader, not a widening of the set.

## Decision 3: the grade says "not applicable" in words, not in a field

The grade scores no intent (no dimension, no weight). The WebUI renders `ReportModel` field for field and the campaign forbids a new grade field, so the sentence travels
beside the model: each text renderer takes an optional `intent_note=` and prints one `Intent:` line; without the argument the output is byte-identical (the existing
snapshots pin it). `grade.py` passes `intent_note(target.local_path)`: `not applicable` without `.shipwright/planning/intent.md` (a directory or a symlink out of the
repository does not count), `not scored` with it. The JSON output is unchanged, and a test pins that declaring an intent moves no grade, score or dimension.

## Known limitations (from the internal architecture review)

- The WebUI renders the report model field for field, so it shows no intent status: "not applicable" is a line of the terminal, Markdown and HTML reports only.
  Closing that needs a model field (a minor `schema_version` bump and a WebUI change), which this campaign forbids.
- The drift notice is console output of `prepare` only: it is not written to the changelog, the release notes or the release event.
- The sweep passes I10's evidence too (`splittable_full`), so its routed ids and detail match the audit's I11 finding; the notice only lists ids and points at I11 for the evidence.

- The 180 s limit is the release runner's `subprocess.run(timeout=...)` as for every other `prepare` command. On Windows the grandchild python that `uv run` starts may outlive a
  kill of `uv` itself and hold the pipes, so the bound is not proven there; this is a property of the runner, not of the sweep, and is left as it is.
- The answer check does not trust, rather than repair, an answer it cannot print: a `detail` or `routed` id holding a lone surrogate (JSON `\ud800` decodes to one; a non-UTF-8 file name on
  WSL can produce `\udcXX`) makes the sweep `unavailable`, because `release.py` prints strict UTF-8 after the run state is saved and would otherwise end in a traceback. `sweep_version` must be
  the integer 1 (neither `true` nor `1.0`).
- "Writes no file" is the tool's own behaviour (no write in the code layers it calls, no bytecode: `sys.dont_write_bytecode`). `uv run` with the project as working directory
  may sync a `.venv` or lock file, as every earlier `uv run` of `prepare` already did; by the time the sweep runs that state is in sync.
- A repository with no `.shipwright/` directory moves from routing state absent to partial when it adds `intent.md`; both route to the heuristic engine, so grade, score and
  dimensions stay the same (tested); the routing reason text differs.
- `skipped` (no readable requirements) is silent in `prepare`; "cannot run" in AC21 means the sweep itself failed (`unavailable`). Judgement call, left as written.

## Where the criterion lives: FR-01.10 AC21, not FR-01.09

The first draft put the criterion under FR-01.09 (the release). F0 refused it: FR-01.09 is the golden-promise requirement, every one of its ACs needs a promise entry
(`promise_list.json`), an oracle function (`oracle.py`) and a re-hash, all frozen files (`golden.lock.json`) that only change through an `approved_deltas.json` entry carrying
an operator's approval, which this run does not have. The criterion is about the audit's drift check reaching the person who prepares a release, so it sits with the
audit evidence (FR-01.10, AC21) and leaves the frozen promise set untouched. The release golden traces and promises therefore stay as they are; the new golden scenario file
is an additional, unfrozen test.

## Golden traces

The release golden traces record repository state and a fixed set of `prepare` fields. The sweep is read-only and adds a field the CLI driver does not copy,
so no existing trace moved and none was re-pinned; the unit's "traces updated and green" is met as "existing traces unchanged and green, plus one new scenario".
The frozen scenarios run in scratch repos without requirements, where the sweep only ever answers `skipped`, so
`tests/golden/test_release_drift_sweep_scenario.py` (not a trace, not in the freeze lock) seeds the shipped drift fixture, runs the real `release.py prepare`
and asserts the routed requirement, the notice, the `drift-sweep` command and an unchanged working tree.

## Plan review reconciliation

Internal plan review (opus-plan-reviewer, medium), fixed: a fault inside I11 (a skip whose detail starts `I11 broken`) is `unavailable` in the tool, not a silent `skipped`;
the tool prints ASCII-only JSON (a Windows pipe writes the locale code page, the release decodes UTF-8); the tool's `intent` field uses the grade's rule (file inside the
project); the golden scenario above. Disclosed: the sweep adds one `uv run` per `prepare` pass (a re-run after an answered question runs it again); guide.md describes
prepare's merge switch and its concurrency rule, not its output or notices, so it was not changed.
External plan review: glm approve, openai revise (installed layout, UI path, a real routed fixture): the tool resolves the compliance plugin in the same four layouts `release_paths` names
(`plugins/` for a checkout and the cache mirror, `origin/` for the Codex bundle, `shipwright-compliance/<version>` newest first without orphaned ones in the installed cache;
unlike `release_paths` it does not prefer the version of the calling plugin; tested per layout), after the code review found the first draft knew only the checkout layout; the WebUI limitation is recorded above; the routed fixture is the new scenario and a real-tool test.
Architecture review: internal approve (two completeness points, both addressed: failure handling is tested, the UI gap is recorded); glm and openai approve.
