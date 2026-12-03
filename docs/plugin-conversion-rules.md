# Plugin conversion rules: the monorepo-only set, stops and unit template

The second half of the deterministic-first conversion rules. The **general** rules (P1 to P11, P13, P17 to P20, with P7a and P17a) ship with the plugins in `shared/prompts/plugin-conversion-rules.md`. This file carries the rules that cite this monorepo's own internals (`ci.yml`, `verify_local`, `docs/hooks-and-pipeline.md`, `shared/` import rules, the FR catalog, `e2e-webui`, the shared test roots), and a compact reference to the programme's stops and unit template. Every rule id (P1 to P24, P7a, P17a) lives in exactly one of the two files; a test pins the id set. Read `docs/building-skills-plugins-agents.md` first (what goes in code, what goes to the AI).

The programme brief `.shipwright/planning/campaigns/2026-10-25-deterministic-first-programme-BRIEF.md` stays normative for its section 2 (start conditions), section 4 (stops) and section 5 (template); the summaries below point to it and do not replace it. The generator campaign brief (`2026-12-02-dfp-generator-BRIEF.md`, decision 5a) amends the stops: stop 1 becomes gate 1, stop 2 fires only on a replay-versus-model disagreement, stop 3 keeps the orphan-list approval, and the fix wave starts after Tz.

Rules in the general file (with the weight-list amendment to P18 and the fix-wave amendment to P17a): P1, P2, P3, P4, P5, P6, P7, P7a, P8, P9, P10, P11, P13, P17, P17a, P18, P19, P20.

## Monorepo-only rules

**P12 A ratchet keeps converted skills converted.** Registry `shared/config/converted_skills.json`; `shared/scripts/tools/check_prompt_mechanics.py` fails, for registered skills only, on a fenced shell block with more than one command or an `&&`/`|` chain; an inline escape exists and is itself ratcheted. It runs as a `(gate)` step in the `python-checks` job of `ci.yml` and in `verify_local.LOCAL_GATES` (the drift test `test_verify_local_ci_drift.py` keeps the two equal).

**P14 Cache discipline, checked.** A campaign runs on the installed plugin cache, i.e. on the old version of what it rebuilds. Its start and stop conditions check the cache state (`check_plugin_cache_sync.py`); nobody syncs mid-campaign. After the definition of done: a canary in a throwaway repository with a private remote, then the cache sync, then the first real use.

**P15 Docs and decisions in the same diff.** A unit that changes what a plugin reads or writes updates `docs/hooks-and-pipeline.md` in that diff. Guide, glossary (cap test: replace, not only add), `architecture.md`, `conventions.md` in the unit that changes them. ADRs only as decision drops.

**P16 Import boundaries.** A plugin CLI's own modules live in the plugin's `scripts/lib/`; shared modules are imported flat, the way `setup-changelog.py` does, never as `lib.<x>` (ADR-045: two `lib` packages collide). Each CLI gets a boundary test. A sibling plugin's script (e.g. run's `orchestrator.py`) is reached through one constant with an L1 test across the repo and cache layouts (`test_phase_gate_cache_layouts.py` precedent); no general helper exists for it.

**P21 Change control is a lock per test, not an inference.** An earlier attempt inferred touched FRs from code and failed. Instead, at stop 2 the plugin's lock file next to the traces (P9) records, per promise test, its id to AC and a hash of its **normalized body**: the AST of the test function and of the fixtures it uses, so formatting and import order do not count.

A later diff that changes, removes or re-anchors a locked test fails the plugin's freeze test, which runs in that test's own root. The diff passes only when an entry in `approved_deltas.json` covers it. An entry is written:
- at an operator stop;
- after stop 3, by a recorded ac-at-start `change` or `remove` item for that AC in the same diff. A change that changes the promise authorizes the matching test change.

An FR split (atomic-frs U2, `fr_split`) keeps each criterion's number and changes only its FR part (`FR-01.11/AC21` becomes `FR-01.22/AC21`), records the move in the spec's `## AC-Move-Map` and rewrites the binding tags. Without an exception, every split would trip the lock of the plugin whose FR was cut. The exception is narrow, because a hand-added map row would otherwise move a locked test onto a different promise with no approval:
- The lock stores the AC id separately and leaves the `covers(...)` id out of the body hash, so a re-anchor is visible as an id change, never as a body change.
- A re-anchor passes only when all of these hold: the move-map row is at the base or is added in the same diff by `fr_split`; it keeps the AC number; the old id is gone from the old FR; the catalog text at the new id equals the text at the base; the body hash is unchanged. Chains of moves are followed to the end.
- Anything else trips the lock: any other row, a body change in the same diff, or a map the lock cannot parse.

The map format is pinned once atomic-frs U2 merges; until then this rule is the specification the lock is built to. AC ids are written `FR-01.11/AC21` in prose and `FR-01.11.AC21` in Q1 records and the catalog; both name the same criterion.

*Amendment (decision 5a):* a fix-wave unit's ac-at-start `change`/`remove` item is the authorization path for lock changes after Tz, as stated above for stop 3 and later.

Adding a promise test is free, wherever it goes. **This lock does hold a PR when it trips.** That is deliberate, deterministic and narrow: it trips only on a locked test, never on an inference from the diff. Nothing else in this programme holds a PR. Files that other plugins' producers write are masked in the traces, so that another plugin's format change cannot turn this plugin's freeze test red.

**P22 Cross-cutting themes are cut once, before the pilot.** Review, stack profile and visual consistency have no FR home today. The rule: a theme that **produces an output** (a review record, a resolved stack profile) becomes a cross-cutting FR with ACs and one named owner, normally a module in `shared/`. A change elsewhere does not count as a change to it. A theme that is a **rule or a quality** (visual consistency, "never delete without asking") goes into the constitution or a gate, and its tests are not promise tests. This matches the existing boundary "an FR is a phase output". The cut is a small operator decision before the pilot (programme section 2.6), expected to be a handful of FRs, not a catalog rework. FR assignment is right in about 60 % of cases on this repo and the WebUI, against 86-96 % on a freshly cut catalog, because a few broad FRs absorb most files. Atomic FRs for new projects, and splitting the broadest FRs in old ones, belong to the **atomic-frs** campaign (brief `2026-11-08-atomic-frs-BRIEF.md`): the scope rule "can this FR still be split" (`shared/fr-authoring.md` section 3c), code-found seams (`fr_cluster_report.py`, audit check I10) and the cut tool `fr_split`. P22 uses its rules and does not build a second track; it stays limited to the themes the plugin touches. Two consequences for the order:
- A plugin campaign whose FRs the cluster report flags waits until they are split, because a split moves ACs between FRs and so changes `scope_frs` and the promise list.
- While a plugin campaign runs, no split touches its `scope_frs` (overlap, programme section 2.2).

**P23 E2E direction (built outside this programme).** The `integration-tests/e2e-webui` harness builds a fixture app with a real agent. Its checks B01-B46 test the **fixture app's** fit criteria, not Shipwright's ACs. The full run of 2026-11-03 took 389 minutes, about 80 % of it in five plan+build loops. The target shape:

| Level | What | Where | When |
|---|---|---|---|
| E1 pipeline, no model | the phase chain driven with recorded model answers (the replay of P7 across phases) | `integration-tests/` | PRs that touch a phase it covers (path filter) |
| E2 phase with model | one phase started from a frozen checkpoint of a good run | `integration-tests/e2e-webui` | operator procedure when a phase changes |
| E3 full run | autonomy rehearsal on the fixture app | `integration-tests/e2e-webui` | on request, before a release; not a test and not in CI |

E1 and E2 assert a short list of Shipwright ACs that are observable in a real run. B01-B46 keep checking the fixture app and are not relabelled. This is its own brief, not a start condition; a plugin campaign contributes only what it already produces (its frozen traces are the material E1 replays). **E2 has a tool** (`integration-tests/e2e-webui/fork/fork_run.py --from <run> --at <phase>[:<split>] --repo <checkout>`), which resets an earlier run's project to the first commit at which that phase could start and continues it with the plugins of `--repo` (identified by the git trees of `plugins/` and `shared/`; it refuses uncommitted changes there); `SHIPWRIGHT_E2E_STOP_AFTER` ends the run after that phase, so the comparison reads the project's commits, tags and files. For a plugin campaign this gives a same-input comparison: forks from the same run and boundary, once with `--repo` at the commit that closes stop 2 (the plugin is unchanged; only `tests/` and lock files differ from T0) and once at the commit that closes stop 3 (the converted plugin). Rules:
- **Nothing leaves the machine.** The fork's project uses a local bare remote and the `gh` stub, never a real remote or real `gh`.
- **Only normalized output is compared:** tag names and the content they point to, the `CHANGELOG.md` text, event fields without timestamps or hashes, the order of commit subjects.
- **One sample per side is noisy**, so a difference is logged as a finding only if it repeats on a second fork.

It complements L3 at stops 2 and 3 and never replaces it, because it runs one fixture app, not the scenarios.

**P24 The conversion reports what it saved.** Tz records, for the plugin's test roots:
- the test count and wall-clock before T0 and after Tz (from JUnit durations, one root per process);
- the pins replaced and the orphans removed;
- the prompt lines removed.

The operator's aim: fewer tests that run without anyone knowing what they protect, and shorter CI runs. Conversion alone will not reach that aim soon: L2 adds tests, and the large pin sets (iterate: 126 files) come last. CI time was handled outside this programme. No target is set before the pilot has measured one plugin.

*Amendment (decision 5a):* savings are measured at Tz and again after the last fix-wave unit.

## Findings disposition format (generator campaign, unit G3)

P17's findings report must end with every finding answered. Each finding gets one line, anywhere in the file (under its bullet, or in a block after its table):

```
Disposition: <finding-id>: <value>[; <value>...]
```

A finding is a table row whose first cell is its id, or a list item that starts with the id in bold (`- **D27: ...`). Ids are `D<n>` (the changelog pilot), `F-<nn>` (a finding of a generated campaign) and `W-<nn>` (a weight row). A value is exactly one of:

| Value | Meaning |
|---|---|
| `unit <name>` | a campaign unit took it (`unit dfp-changelog-followups/U3`) |
| `PR #<n>[, #<m>]` | merged PRs that fixed it |
| `accepted` | seen and kept as it is; nothing to build |
| `operator decision: <text>` | the operator decided, with the words recorded |
| `card <id>` | a triage card carries it |
| `later` | deliberately deferred |

Any value may end with one note in parentheses (`PR #1109 (P8a)`); `operator decision:` takes the rest of the value as its text. A semicolon separates values, so neither a value nor a note contains one. A finding with several parts lists one value per part. A finding is **closed** when it has exactly one such line and every value on it has one of these shapes; otherwise it is **open** (no line, two lines, an unknown value, an empty value, or an id that heads two findings). The check lists the closed findings answered `later` apart, so a blocking caller can decide about them; the findings answered by an `operator decision:` and those handed to a `unit` or `card` (owned, not necessarily shipped) are listed apart too. `operator decision:` is written only where a dated operator record exists, and the note cites it; an agent's own observation is `accepted`. Only the shape of an answer is checked: the text of an operator decision is not compared with any record, and unit, PR and card ids are not looked up. A table row cannot carry a line under it, so a table's answers go in a block of `Disposition:` lines right after the table. An unreadable file is an error (exit 2), never zero open findings, and so is a code fence that never closes, which would hide the findings after it; a finding deleted from the file is not counted, which git history and review show. Do not invent an answer: where none is recorded in git history, a PR, an ADR or a decision of the operator, the finding stays open. Lines inside a code fence are examples and count for nothing (a fence closes only with the same character, at least as long, and no text after it). The check reads only the files directly in the campaigns folder, not subfolders. A `Disposition:` line naming no finding of the file is reported (a typo closes nothing).

`shared/scripts/checks/check_findings_closed.py --file <FINDINGS.md>` (or `--project-root <repo>` for every `*-FINDINGS.md` under `.shipwright/planning/campaigns/`) prints the open ids and exits 1 while any is open; `--advisory` always exits 0. In the F11 verifier list it is advisory (`check_findings_closed`, a warning only when the branch changes such a file); in the generator's final report (G9) it blocks.

## Plugin definition file (generator campaign, unit G4)

A generated conversion campaign starts from one definition per plugin, `plugins/<name>/conversion_definition.json` (a customer repository names its own path and sets `plugin_root`). Shape: `shared/schemas/conversion_definition.schema.json`; checks and loader: `shared/scripts/lib/conversion_definition.py` (`validate`, `load_definition`). Fields: `plugin`, `plugin_root`, `group`, `scope_frs`, `skill_path`, `prose_inputs`, `prose_exclude` (optional), `runtime_inputs`, `test_roots`, `enforcement_sources`, `outward_commands`, `other_plugin_callers`, `truth_table_axes`, `scenarios`, `unit_profile` (`full` or `thin`), `model_for_real_runs`, `findings_file`, `version` (2), and the optional `base_commit`.

- **Facts are checked, not trusted.** Every path it names must exist (`findings_file` is an output and need not). By default every fact is read from the working tree; `use_pin=True` (fixtures) reads a definition's `base_commit` tree instead.
- **Monorepo-only checks run only where their source exists:** `scope_frs` against the spec, `test_roots` and `group` against `suite.ci_groups`, and the registry link below. A customer repository validates without them. A source that is present but unreadable is a problem, never a skip.
- **A link, not a second registry.** `shared/config/plugin_conversion.json` stays the Tz registry of `check_plugin_conversion.py` (a_items, b_items, seeded tests). The definition never copies those lists; when the registry has an entry for the plugin, its `skill` must equal `skill_path`.
- **Prose is not code (G5).** `prose_inputs` lists the prompt text a conversion moves into code (SKILL.md, references; `skill_path` must be covered); `prose_exclude` names parts that stay (a runtime prompt). `runtime_inputs` is code and data only. A directory in `enforcement_sources` (a verifier package) is narrowed by `match` against file names; in a file, `match` narrows to the plugin's own CI job or verifier function.
- **Worked fixtures** in `shared/tests/fixtures/conversion_definitions/`: `grade.json` (pinned to the commit this format was built on) and `changelog_p0.json` (pinned to the changelog pilot's P0 base commit, `92dfee901`, the fixture unit G5 reproduces the pilot's numbers on; `changelog_p0_pins.json` records those numbers). A shallow clone that lacks a pinned commit gets a named problem, and the fixture test skips.

## Conversion tools (generator campaign, unit G5)

`uv run shared/scripts/tools/conversion_tools.py <command> --definition <file> [--repo-root .] [--use-pin]`, driven by the definition and by nothing plugin-specific. Restored from the tooling retired at pilot P7 (FINDINGS D27, D60), without the hand pinning of D29: anchors are file, heading path and content hash, sources cite a heading or a needle, never a line number, and `inventory --refresh` re-pins hashes mechanically.

- `inventory --data <file> [--refresh]`: every prose section is inventoried (class, target), none is orphaned or stale; the truth table has one cell per axis combination and question; the subprocess map's needles are still in their files.
- `coverage`: every AC of `scope_frs` carries a `covers("FR-xx.yy/ACnn")` marker in some test of the definition's roots (a comment naming it does not count), every scenario id is named in the code of a test file (a comment line does not count; a weaker rule than the AC marker), and a scope FR with no AC in the spec is a finding.
- `pins seed` is the cheap first guess (test files that name a prose file). `pins break [--only-from <pins.json>] [--expect-files N --expect-tests N]` is P11: the prose becomes one line `PLACEHOLDER` in a throwaway git worktree (the live tree's files are never written; the worktree shares the repository's refs, stash and config, so a test that touches git state of its own root still reaches them), each test root runs in its own pytest process, every failing test is a pin. Whole roots are heavy (the pilot measured about 75 minutes), so the operator runs it (on the changelog P0 fixture it reproduces 13 files and 30 tests, command below; no pytest test runs it, because CI skips opt-in tests and the keystone AC gate rejects a skipped one), and it takes a slot of the F0 host pool first; a run that does not finish (timeout, interrupted, no report) is an error, never a pin list; `--baseline` first runs the same selection unbroken and drops what already fails; `--pytest-cmd` replaces the default start command (`uv run --extra dev python -m pytest`) for a repository set up differently; `--only-from` runs only the recorded pin files (about 30 seconds on the changelog fixture, which reproduces 13 files and 30 tests: `uv run shared/scripts/tools/conversion_tools.py pins break --definition shared/tests/fixtures/conversion_definitions/changelog_p0.json --use-pin --only-from shared/tests/fixtures/conversion_definitions/changelog_p0_pins.json --expect-files 13 --expect-tests 30`, exit 0 when the numbers match).
- `weight [--required-check NAME]`: the weight inventory (P18's second list). Gates, verifiers, checks and hooks found through `enforcement_sources`, each with an anchor (an FR/AC id in its own text, a constitution rule whose register mechanism names it, a required check you pass in, or a CODEOWNERS pattern that names a specific path; blanket rules such as `shared/` or the plugin's own root anchor nothing), else flagged weight without a promise (P22: a rule or quality gate has an anchor, so it is never weight). An entry outside the plugin's root, or a shared script, is `shared` and never `removable` from a single plugin's campaign, and a hook is never `removable` (keep it and write its promise). Ordinary tests are not listed (P18).

## Gate-1 document and decisions file (generator campaign, unit G7)

`uv run shared/scripts/tools/conversion_report.py gate1 --definition <file> [--t0-dir DIR] [--out FILE] [--template FILE]` renders the one document the operator answers after T0, from T0's four outputs (`inventory.json`, `coverage.json`, `pins.json`, `weight.json` in `<campaign>-t0/`), the requirements text and the findings file. Sections: inventory; the promise list with the P19 "fewer than half" count (counted as criteria that a test names today: promise tests do not exist before gate 1); the P6 truth table in words; the pins (P11); the questions; every finding with `take along | later | no`; "weight without a promise" (P18) with stable `W-nn` ids beside the findings' `F-nn` ids; the L3 budget and model (section 2.4 of the programme: at least three runs per scenario, one extra sonnet sample, no fixed cap); the canary, approved in advance. Everything is plain words: internal shorthand stays out of the body and each term the document does use is explained in its closing section (`lib/conversion_gate1_text.py`, checked by a test).

Weight rows: only gates, verifiers, checks and hooks that name no anchor (an ordinary test never gets a row: it enters removal only through the orphan list; an unknown entry kind is refused). A hook, a gate tied to one, and a gate shared with another plugin are keep-only but still get a row, so every gate and hook of `enforcement_sources` shows up with an anchor or as a `W-nn` row. Every other row offers `keep` (write the promise), `remove`, or `remove_conditional` ("remove, conditional on Tp test <id>": the wave unit removes the gate only if that test exists, is promise-locked and passes G9's probe, else the row is `later`; `tp_test` is the test's node id as pytest prints it and G9 matches it exactly). `W-nn` numbers follow the sorted entry ids of `weight.json`. **After gate 1 the decisions file is the only place a `W-nn` id resolves to an entry**: G8 and G9 read the `entry` of each answer and never renumber; rows found later get the next free number (`weight_rows(report, known)`). `removable` in `weight.json` is not permission: G9 recomputes removability and the enforcement baseline itself.

`conversion_report.py decisions --definition <file> [--file F] [--json]` validates the answers (default `<t0-dir>/decisions.json`, written empty by `gate1 --template`, which never overwrites): five yes/no approvals (`truth_table`, `pins`, `promise_list`, `l3_budget`, `canary`), an intent per finding id, per weight row an `action` and an `intent`, and a `t0_fingerprint` of T0's outputs and the findings file's full text: answers written against other outputs are refused. `gate1` warns on stderr when text copied from the plugin (a criterion, a finding title) carries shorthand the plain-language check forbids, and refuses a findings file the disposition reader cannot read in full. With `--json` a valid file also prints `resolved`, one outcome per id (`write_promise`, `remove`, `remove_if_tp_test`, `later`, `nothing`; findings `fix`, `later`, `nothing`): the one reading G8 and G9 use. Exit 0 valid, 1 incomplete or wrong (each problem named), 2 unusable input (also a missing findings file or T0 output). A `no` approval is valid and reported (`all_approved: false`); what it stops is `extend`'s (G8) decision. **The file is the operator's confirmation (P17a) and must be written by the operator, never by an agent**; the validator cannot tell, so G8 must refuse a file an agent wrote. Known limits: the promise list is read from the requirements text, not from a T0-written plain-words list; "tested today" counts criteria that a test names by marker, not green promise tests (none exist at gate 1); pins are listed without separating those that encode a recorded decision; the model-run budget has a floor (three runs per scenario), no ceiling. The document prints its check code (the `t0_fingerprint`) at the top and in its last section; an answers file with another code is refused, so answers cannot be filled from an older document. A findings file that holds `W-nn` rows, a repeated key in the answers file and a T0 output of the wrong shape are refused (exit 2). Known limits: pins that protect a recorded decision are not separated from other pins (needs a T0 pins field); the "fewer than half" count uses criteria a test marker names; `weight_rows(known)` rows that vanish or two ids for one entry are for G8/G9 to report; `decisions` is read once at gate time by G8, because later disposition lines change the findings and so the code.

## Start conditions (summary; normative: programme brief section 2)

1. ac-at-start Q1 merged, checked against artifacts (`pre_build_ac_check.py` at F11, the AC record written before the build); a conversion unit records only kind `unchanged` per kept AC, listing every observable file; any other kind, or an unlisted `exempt` item, is a STRICT-STOP; an AC outside `scope_frs` is a STRICT-STOP. The record proves what the runner declared, never that it is true: the trace freeze (P9) and the promise lock (P21) catch a mislabelled unit.
2. No overlap with active campaigns (touch sets, open worktree and branch diffs); events layout pinned in scenarios (both `legacy` and `drops`).
3. Briefs committed to `main` through an iterate.
4. Budgets and models written down (L3 runs and spend, wall-clock, L2 time budget; build with Sonnet, validate with Opus).
5. The L3 tool is verified live (`claude -p --setting-sources project --plugin-dir <checkout>/plugins/<plugin>`, scrubbed `SHIPWRIGHT_*` and `CLAUDE_PLUGIN_ROOT` variables, init event checked).
6. The cross-cutting cut (P22) is decided for the themes the plugin touches.
7. The code-versus-AI convention exists: `docs/building-skills-plugins-agents.md`.

## Operator stops (summary; normative: programme brief section 4)

1. **Stop 1, after T0:** inventory, truth table, pin list, the promise list read as ACs in plain language with the P19 count, findings so far, the operator's expectations.
2. **Stop 2, after T1:** real-model runs, the reconciliation list, `approved_deltas.json`, the trace freeze and the promise lock.
3. **Stop 3, after Tz:** conversion report, L3 on the worktree plugin (hash recorded), canary, closed findings report.

Between the stops the campaign is autonomous; a runner never answers a stop's question itself (anything that needs one is a STRICT-STOP). Amended for generated campaigns: see the introduction of this file (decision 5a).

## Unit template (summary; normative: programme brief section 5)

`branch_strategy: serial` with `depends_on` edges; one PR per unit; the standard review cascade.

| id | Unit | Leaves when |
|---|---|---|
| **T0** | Inventory, truth table, pin list, promise list, findings report opened, P24 "before" | checks green, then stop 1 |
| **Ts** | Test seams (only if T0 finds a need) | L1 test proves the default is unchanged |
| **T1** | Trace harness, driver interface, scenarios, reference replay, P8 coverage | green on the unchanged skill |
| **Tp** | Promise tests through T1's driver, green against the unchanged plugin | green, then stop 2 |
| **T2..Tn** | Extraction into the plugin's CLI, one block per unit, with L1 tests | traces equal; lock unchanged; touch sets disjoint |
| **Tw** | Thin `SKILL.md`; pins moved (P11) | L2 green |
| **Tr** | Ratchet registration (P12), guide, glossary, architecture, bloat entry lowered last | gates green |
| **Tz** | Conversion check, orphan list removed, P24 saving report, Codex bundle, `verify_local.py` green | then stop 3 |

Stop conditions: a unit red twice is released with its dependents; T1 or Tp red stops the campaign; a trace change not in `approved_deltas.json` stops the unit. The thin `SKILL.md` contract (purpose and trigger with the description word for word, the judgement it asks for, mode resolution, one line per CLI call and literal outward command, the questions from the truth table, references; no shell choreography, no rationale history) is in the programme brief section 5.
