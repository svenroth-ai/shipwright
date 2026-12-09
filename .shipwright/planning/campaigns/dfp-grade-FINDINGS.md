# shipwright-grade conversion: findings (campaign dfp-grade)

Opened by unit T0 (inventory), 7 December 2026. T0 changes no plugin file and fixes nothing. Every finding waits for the operator's answer in the gate document (`take along`, `later` or `no`); until then its line reads `later`.

Severity words: `ac-violation` (a written promise is not kept), `contradiction` (two texts or text and code disagree), `gap`, `test-gap`, `model-improvised`, `docs`.

Paths below are relative to `plugins/shipwright-grade/` unless they start with `.shipwright/`, `docs/`, `shared/` or `plugins/`.

## Findings

- **F-01: A private repository's owner and name are sent to GitHub after only one consent**
  - Today: with `--allow-network` alone, `scripts/lib/network_policy.py:68-71` runs `gh repo view <owner>/<name> --json visibility` before it can know the repository is private. Enrichment is then switched off (`:81-89`). Offline probe with a stand-in for `gh`: one call carrying `acme/secret`, enrichment off.
  - Expected: FR-01.18/AC08, "nothing about it leaves the machine unless consent was given twice".
  - Severity: ac-violation. The other side: for a github.com remote GitHub already holds that name, and visibility cannot be asked without sending it.
  - Proposed fix: either the criterion names the visibility question as the one exception, or no call is made without both flags. The operator chooses.
Disposition: F-01: unit dfp-grade/Wf-F-01 (gate 1: the one visibility question is allowed and named in FR-01.18/AC08)

- **F-02: With the network flag, a company GitHub server's repository is looked up on the public github.com and can be graded with another repository's data**
  - Today: `scripts/lib/gh_bridge.py:23-26` reads owner and name from any address containing `github` (company server `github.mycorp.com`, a local folder `.../github/<owner>/<name>`, a `github-...` group on another host). `network_policy.py:71` then asks without a host name, which `gh` resolves to github.com unless `GH_HOST` is set. If github.com has a public repository of that name, `visibility` reads public, one flag is enough, and its CI results and alerts enter the grade. The comment at `gh_bridge.py:81-86` names exactly this risk, but guards only the default path.
  - Evidence: offline probe, five address shapes, stand-in `gh` answering public: four non-github.com shapes produced a call and enabled enrichment. The live behaviour of `gh` was not exercised.
  - Expected: FR-01.18/AC08.
  - Severity: ac-violation.
  - Proposed fix: enrich only a literal github.com remote, or pass the remote's host to every `gh` call.
Disposition: F-02: unit dfp-grade/Wf-F-02 (gate 1: only a github.com remote is asked about, named in FR-01.18/AC08)

- **F-03: For a web address, the private-repository flag works alone although the help says it needs the network flag**
  - Today: a github.com address switches enrichment on by itself (`scripts/tools/grade.py:108-109`), so `--allow-network-private` alone enriches a private repository. The help at `grade.py:74-78` says "Requires --allow-network".
  - Expected: help text and FR-01.18/AC08.
  - Severity: contradiction. The other side: typing the address can count as the first consent.
  - Proposed fix: say in the help and the criterion that a github.com address is the first consent, or require both flags.
Disposition: F-03: unit dfp-grade/Wf-F-03 (gate 1: a typed github.com address is the first consent, named in FR-01.18/AC08)

- **F-04: The report does not state everything that left the machine**
  - Today: the visibility question is never listed (`network_policy.py:71`, no `record`). A `gh` call is listed only when it produced a score (`security_signal.py:126`, `test_health_signal.py:193` and `:201`, `provenance_signal.py:105`). The clone of a web address is not stated; for a non-github.com address the report reads "local-only (default)". A report graded from the project's own records replaces the network note altogether (`authoritative.py:140-141`), also after a visibility question was sent.
  - Expected: the criterion "it states exactly what was fetched" (today filed as FR-01.19/AC09, see F-05) and `SKILL.md:50`, "Exactly what left the machine".
  - Severity: ac-violation.
  - Proposed fix: record every outgoing call and the clone at the moment it is made, on both grading paths.
Disposition: F-04: unit dfp-grade/Wf-F-04 (gate 1: the report names everything a run sent off the machine, named in FR-01.18/AC08)

- **F-05: Two grade promises are filed under the broken-shared-branch requirement and fall outside this conversion**
  - Today: `.shipwright/planning/01-adopted/spec.md`, FR-01.19/AC09 ("states exactly what was fetched") and AC10 ("claims only which controls a repository visibly has") are about the grade. They sat under FR-01.18 until commit `24a56158f` (PR #497, 29 July 2026) inserted the FR-01.19 heading above them. No test proves either (`.shipwright/config/shipwright_ac_coverage_baseline.json`, `.shipwright/planning/iterate/2026-09-11-req3-05-seam-survey.md`, Exception 11, and `.shipwright/planning/adr/iterate-2026-09-15-t9-contract-cihost-repair-contextcost-ac-bindings.md`).
  - Effect: the campaign's scope is FR-01.18, so neither promise is on the promise list or protected during the conversion.
  - Severity: contradiction.
  - Proposed fix: move both back under FR-01.18 with new numbers (AC09 is taken) before promise tests are written, and add the two tests.
Disposition: F-05: unit dfp-grade/Wf-F-05 (gate 1: both promises are stated under FR-01.18, once each, in AC01 and AC08, and FR-01.19/AC09 and AC10 are removed)

- **F-06: The same commit given as a web address can get different grades on different days or machines**
  - Today: a github.com address is enriched by default (`grade.py:108-109`). Change traceability, test health and security then depend on current CI runs and alerts, on whether `gh` is installed and logged in, and on rate limits.
  - Expected: FR-01.18/AC02; `SKILL.md:202-203`, "always reproducible from the repository state alone".
  - Severity: ac-violation.
  - Proposed fix: say in report and criterion that an enriched grade rests on the code host at that moment, or keep the base grade free of enrichment.
Disposition: F-06: unit dfp-grade/Wf-F-06 (gate 1: scoring unchanged, an enriched grade says it rests on what GitHub answered at that moment, named in FR-01.18/AC02)

- **F-07: A local checkout and a fresh clone of the same commit can get different grades**
  - Today: dependency hygiene is scored from installed packages (`.venv`, `node_modules`) and reads "not determinable" without them (`scripts/lib/dependency_signal.py:60-66`; npm lockfiles that carry licences are the exception). The file list is the working folder, uncommitted files included (`scripts/lib/repo_context.py:109-132`).
  - Expected: FR-01.18/AC02, "the same repository at the same point in its history".
  - The history differs too: the grader clones with `--depth 500` (`scripts/lib/clone.py:52` and `:112`), which counts steps back from the newest commit, merges included, while the history it reads is `git log --no-merges --max-count=500` (`scripts/lib/synthetic_projection.py:131`). With many merges the two need not hold the same 500 commits. Offline probe scaled down to depth 5 on eight merged branches: the full repository listed `work 8` to `work 4`, the shallow clone listed `work 8, 7, 6, merge 4, work 5` (a merge at the cut counts as an ordinary commit).
  - Severity: ac-violation. Reading the code; no two-machine run was made.
  - Proposed fix: name the dependence in the report, or grade only what the commit holds.
Disposition: F-07: unit dfp-grade/Wf-F-07 (gate 1: a local folder is graded from what its commit holds, a fetched copy reads the same history, and the report names what stays with the machine, named in FR-01.18/AC02)

- **F-08: A project with an old and a new event log is graded from its records or by estimate depending on file dates**
  - Today: `scripts/lib/routing.py:207-221` picks between the old single log and the newest per-run file by modification time. A fresh clone sets those times at checkout.
  - Evidence: offline probe, identical content, only the two file times swapped: `valid, authoritative` against `stale, heuristic`. It needs an old log whose last entry names a commit other than the current one.
  - Expected: FR-01.18/AC02.
  - Severity: ac-violation.
  - Proposed fix: decide by event content, not by file time.
Disposition: F-08: unit dfp-grade/Wf-F-08 (gate 1: the old and the newer event log are told apart by the newest recorded event, never by file dates, named in FR-01.18/AC02)

- **F-09: The tests for the consent and same-grade promises pass while those promises are broken**
  - Today: the FR-01.18/AC08 tests check only the resulting setting; their stand-in `gh` accepts any call (`tests/test_network_policy.py:13-53`). The FR-01.18/AC02 test grades one local folder twice in one process without network (`tests/test_projector_fixtures.py:217-221`).
  - Severity: test-gap.
  - Proposed fix: promise tests that record every outgoing call, and that grade a second clone of the same commit.
Disposition: F-09: unit dfp-grade/Wf-F-09 (gate 1: take along, and no promise test was missing on main: the consent promise is judged from every recorded outgoing call and a folder and a second clone of one commit are compared, named in FR-01.18/AC02 and FR-01.18/AC08)

- **F-10: No test proves that a whole grading run leaves the repository unchanged**
  - Today: two tests compare the top-level file names around two internal steps (`tests/test_reused_collector_audit.py:61-90`); the other FR-01.18/AC01 tests check report content.
  - Evidence that the behaviour holds today: one full run on a clone of this repository, graded from its own records, left all 11201 files byte-identical.
  - Severity: test-gap.
  - Proposed fix: one promise test hashing every file before and after a full run, for both grading paths.
Disposition: F-10: unit dfp-grade/Wf-F-10 (gate 1: take along, and no promise test was missing on main: test_ac01_grading_leaves_every_file_of_the_repository_as_it_was hashes every file, .git included, of a heuristic and an authoritative repository around a full run, named in FR-01.18/AC01)

- **F-11: The list of tests that read the instruction text says none, but ten shared tests do**
  - Today: `.shipwright/planning/campaigns/dfp-grade-t0/pins.json` reports 0 files, because the search runs only the definition's test root (`plugins/shipwright-grade/tests`). `shared/tests/test_cross_repo_contract_documented.py` reads `skills/grade/SKILL.md`.
  - Evidence: the same tool, run on a temporary copy of the definition that adds `shared/tests` and limited to that one file, reported 10 failing tests. A text search of all test files finds no other one that names this file.
  - Effect: the gate document will show 0 tests. Whoever thins `SKILL.md` must keep the cross-repo contract section or move these ten tests with it.
  - Severity: gap.
  - Proposed fix: add the file to the pin search of this plugin, or treat the contract section as text that must stay.
Disposition: F-11: unit dfp-grade/Wf-F-11 (gate 1: contract section pinned as text that must stay: named in FR-01.18/AC01 and held by a test in the plugin)

- **F-12: The usage line runs from the plugin folder, so "." grades the plugin instead of the user's project**
  - Today: `SKILL.md:137-142` says "From the plugin directory" and shows `grade.py .` as "a local repo". No `${CLAUDE_PLUGIN_ROOT}` is used.
  - Expected: `docs/guide.md`, Appendix B: `/shipwright-grade <path|url>` grades the given repository.
  - Severity: gap.
  - Proposed fix: call the script by the plugin root path and pass the project path explicitly. See F-15 for what a relative path does today.
Disposition: F-12: unit dfp-grade/Wf-F-12 (gate 1: the skill text starts the script by its plugin path and says where it runs and what a relative path means, named in FR-01.18/AC01 and held by a test in the plugin)

- **F-13: The optional questions in a session have nowhere to put the answer**
  - Today: `SKILL.md:196-203` allows up to two questions (example: "do you have a CI run to point at?") and promises provenance-stamped answers. `grade.py` has no option that accepts either; the override mode is described as future.
  - Severity: model-improvised (what happens with an answer is left to the model). No acceptance criterion covers the questions.
  - Proposed fix: drop the questions, or give the answer a defined place in the report.
Disposition: F-13: unit dfp-grade/Wf-F-13 (gate 1: the two optional questions are dropped because they have nowhere to put the answer, the skill text says a session asks none, named in FR-01.18/AC01 and held by a test in the plugin)

- **F-14: Several statements in the instruction text and help no longer match the code**
  - `SKILL.md:207` "All git calls go through one hardened runner": grading from the project's own records reuses compliance code that starts `git` directly (`plugins/shipwright-compliance/scripts/lib/collectors/change_history.py`).
  - `SKILL.md:210-211` "Every gh call is ... gated behind `--allow-network`": a github.com address needs no flag.
  - `SKILL.md:19` (the opening sentence) and `grade.py:59-61` (the help text) still say local path only; `SKILL.md:104-108` and the code accept web addresses. `grade.py:9-10` lists three formats, there are four.
  - `SKILL.md:90-92` requires a root-level event log; `routing.py:198-221` also accepts the per-run folders and `.shipwright/events.jsonl`.
  - `scripts/lib/routing.py:8-13` still says the grade is always an estimate.
  - Severity: docs.
  - Proposed fix: correct the sentences when the instruction text is rewritten.
Disposition: F-14: unit dfp-grade/Wf-F-14 (gate 1: the sentences that no longer matched are corrected in the skill text, its safety reference, the command help and the two code headers, named in FR-01.18/AC01 and held by a test in the plugin, and the git runner and first-consent sentences had moved to the safety reference and were corrected there)

- **F-15: A local path that does not exist where the tool runs is taken as a GitHub name, sent to github.com and graded without any flag**
  - Today: an input shaped `name/name` for which no folder exists counts as a GitHub shorthand (`scripts/lib/resolve_target.py:136`), is cloned from `https://github.com/<name>/<name>` (`scripts/lib/clone.py:74-75`) and, being a github.com target, is enriched with no flag (`scripts/tools/grade.py:108-109`). With F-12 (the tool runs from the plugin folder) a user's relative path such as `work/myapp` does not exist there. If a public repository of that name exists, a stranger's project is graded as the user's.
  - Evidence: offline probe from the plugin folder with stand-ins for the clone and for `gh` (public): `grade.py work/myapp` asked to clone `https://github.com/work/myapp`, then made `gh` calls for `work/myapp`; the report named the target `repo`, and only its network note named `work/myapp`. No request left the machine, so what github.com answers for a missing or private name was not exercised.
  - Not affected: `./work/myapp`, absolute paths, paths written with backslashes, and runs with `--no-clone`.
  - Expected: FR-01.18/AC08. AC01 also presumes that the report is about the repository the user meant.
  - Severity: ac-violation, the most serious entry of this file: no consent is given and the wrong repository can be graded.
  - Proposed fix: treat the shorthand as remote only when the user says so (a full address or a flag), or stop with an error when the input could be a local path.
Disposition: F-15: unit dfp-grade/Wf-F-15 (gate 1: the owner/repo shorthand is dropped, only a web address written in full is fetched, a name/name that is no folder stops with an error and fetches nothing, named in FR-01.18/AC01 and held by a test in the plugin)

- **F-16: The behaviour table cannot show a change in consent behaviour**
  - Today: the definition (`conversion_definition.json`) has two table axes, target and GitHub enrichment. Neither says which consent flags were given or whether the repository is private, so no cell can differ when consent behaviour changes. Scenario S5 (private repository, second consent) has the same axis values as S1; consent appears in its title only, and no scenario covers a web address with the private flag alone (F-03). No test names any scenario yet.
  - Effect: a conversion could change what is sent without consent (F-01, F-03) and the approved table would still read the same.
  - Severity: gap.
  - Proposed fix: the operator chooses at the gate: promise tests alone carry FR-01.18/AC08 (they must record every outgoing call, see F-09), or the definition gets a consent axis before the conversion starts and the table is produced again.
Disposition: F-16: unit dfp-grade/Wf-F-16 (gate 1: the promise tests alone carry FR-01.18/AC08 and the definition was left unchanged, tests/test_consent_matrix.py records every outgoing call for each consent case and is named in FR-01.18/AC08, a consent axis for the table is left to the closing iterate)

- **F-17: The safety text claims more than the code does in three places**
  - Today: `skills/grade/references/safety.md` says all `git` calls go through one hardened runner and repo-derived strings are stripped before printing. (a) In authoritative mode the reused compliance reader runs its own `git log` (`plugins/shipwright-compliance/scripts/lib/collectors/change_history.py`, `collect_git_history`): argument list and no shell, but without the hardening flags or the output cap. (b) `--format json` prints the report model without stripping (`scripts/tools/grade.py`, `json.dumps`). (c) It says every `gh` call is gated behind `--allow-network`, but a github.com web address or `owner/repo` target has enrichment on by default (`scripts/tools/grade.py`, `allow_network`); `SKILL.md` states that default, so the two texts also disagree with each other on (b) and (c).
  - Expected: text and code agree.
  - Severity: contradiction. The summary in `SKILL.md` states only what holds (unit Tw); the reference keeps the older wording.
  - Proposed fix: route that `git log` through a hardened call and decide whether JSON strings are stripped, or narrow the three sentences; change the reference and `SKILL.md` together.
Disposition: F-17: unit dfp-grade/Wf-F-17 (gate 1: the compliance reader's git log now runs through the hardened runner with the output cap, the JSON form strips control characters from every string as the other forms do, and the consent sentence already said a typed github.com address counts, and the safety reference and the skill text were changed together, named in FR-01.18/AC01 and held by a test in the plugin)

- **F-18: In the Codex bundle the skill's own command line does not point at the command**
  - Today: `skills/grade/SKILL.md` calls `uv run --project "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/tools/grade.py"`. The bundle holds the command at `origin/shipwright-grade/scripts/tools/grade.py`, carries no `pyproject.toml` for the plugin, and `shared/scripts/tools/build_codex_plugin.py` states that it does not rewrite paths in skill prose.
  - Evidence: the bundle built at unit Tz holds the command, it starts there and grades a repository when called by its bundle path with its two packages supplied. The literal line of the skill was not run inside Codex. The prose before the conversion already used the same two paths (introduced by change #1254), so the conversion did not create this.
  - Expected: the Codex skill runs the grade as written.
  - Severity: gap. It is a property of the bundle builder and not specific to this plugin.
  - Proposed fix: rewrite skill paths in the bundle builder, or give the bundled skills a Codex-specific line; its own change.
Disposition: F-18: unit dfp-grade/Wf-F-18 (gate 1: the bundle builder rewrites the plugin-root paths in every bundled skill the way it already does for hook commands and ships each plugin's project file and lock next to its scripts, so the skill's own command line runs as written in the Codex bundle, named in FR-01.21/AC07 and held by a test that runs the grade command from a built bundle)

## Proposed promise list (the acceptance criteria in scope, in plain words)

Nine criteria of FR-01.18. "Test today" says that a test names the criterion, not that it proves it.

| Criterion | The promise in plain words | Test today | Note |
|---|---|---|---|
| FR-01.18/AC01 | You get a letter grade with score, evidence and source per dimension, and the repository is not changed. | yes | F-10, F-15 |
| FR-01.18/AC02 | Grading the same state of the same repository again gives the same grade. | yes | F-06, F-07, F-08, F-09 |
| FR-01.18/AC03 | Projects built with Shipwright and all others are measured with the same rubric and engine. | yes | |
| FR-01.18/AC04 | A dimension that cannot be determined is marked so and left out, never scored zero or guessed. | yes | |
| FR-01.18/AC05 | If nothing can be measured, the answer is "cannot be graded", not the worst grade. | yes | |
| FR-01.18/AC06 | A missing or broken important control caps the headline grade, and the reason is stated. | yes | |
| FR-01.18/AC07 | Dimensions that could not be determined are named as what adopting Shipwright would make visible. | yes | |
| FR-01.18/AC08 | Nothing about a non-public repository leaves the machine without two separate consents. | yes | F-01, F-02, F-03, F-09, F-15, F-16 |
| FR-01.18/AC09 | Without a product intent file the text reports say intent does not apply, and the grade is unaffected. | yes | JSON output carries no such line, on purpose |

Not on the list because they are filed elsewhere (F-05): "the report states exactly what was fetched" and "the grade claims only which controls are visible".

AC record of T0: all nine criteria `unchanged` (no plugin file, no requirement text changed).

## Measurement before the conversion (savings are compared with this)

Taken on 7 December 2026 on Windows (native), Python 3.11, commit `7ee3443e5` (main at `f864dff43` plus one triage log line). Command, run in `plugins/shipwright-grade` under a slot of the host test pool: `uv run --extra dev python -m pytest tests -q -p no:cacheprovider --junitxml=<report>`; repeat it the same way after the conversion.

| What | Value |
|---|---|
| Test files / test functions in the plugin's test folder | 38 / 370 |
| Test cases run | 407 (404 passed, 3 skipped); 12 more deselected by configuration |
| Test time reported by the test report | 30.0 s |
| Wall-clock including start-up | 33.0 s |
| Instruction text (`skills/grade/SKILL.md`) | 226 lines |
| Gates and hooks found | 5 (4 without a stated promise, 0 removable) |
| Tests that read the instruction text | 0 in the plugin folder, 10 in `shared/tests` (F-11) |
| Test classes of the binding check (370 tests) | 48 bound, 308 module-anchored, 14 uncertain, 0 orphan, 0 panel candidate |

## Notes for later units

- The five scenarios of the definition are named by no test yet (`.shipwright/planning/campaigns/dfp-grade-t0/coverage.json`); that is expected before promise tests exist.
- A web-address scenario cannot run offline through the command line: the clone refuses local sources there (`scripts/lib/clone.py:96-106`), only the internal function allows it. Such scenarios need a test seam first.
- `.shipwright/planning/campaigns/dfp-grade-t0/binding.json`: there is no candidate for the panel unit. The 14 `uncertain` tests are not firmly placed: the scan could not resolve what they reach, so it shields them from any removal proposal.
- `.shipwright/planning/campaigns/dfp-grade-t0/inventory.json`: section classes, truth table and program-call list are T0's judgement, written into the data file by script and then re-pinned by the inventory command. In the truth table, `asks` for the extra questions means "is allowed to ask" (`SKILL.md:196-199`: at most two, only when an answer would sharpen the report); the table has no value for a conditional question.
- For the conversion check unit (Tz), from unit Tw: `skills/grade/SKILL.md` was thinned, while `conversion_definition.json` (`prose_inputs`) and `dfp-grade-t0/inventory.json` still name the old shape. Read `references/how-it-grades.md` and `references/safety.md` as the targets `pack:how-it-grades` and `pack:safety`; "Scope in this version" was split (targets and consent stayed in the skill under "Targets and what leaves the machine", which now answers the four consent cells of the truth table; scoring moved to the reference); an inventory run on the live tree reports these as orphaned or missing sections. Count both reference files in `prompt_lines`: that text moved, it was not saved. `SKILL.md:` line numbers in this file are those of commit `7ee3443e5`.
