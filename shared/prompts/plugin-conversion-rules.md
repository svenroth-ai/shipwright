# Plugin conversion rules: the general set

Normative rules for converting a plugin to deterministic-first ("everything that can be code becomes code; the prompt keeps only what needs an AI"). They bind every plugin conversion, in this monorepo and in a repo that has the plugins installed. This file is the **general** set (18 rules); the rules that cite this monorepo's own internals (its CI jobs, local verification scripts, hook documentation, FR catalog and `shared/` import rules) are in `docs/plugin-conversion-rules.md` of the Shipwright repository. Every rule id (P1 to P24, P7a, P17a) lives in exactly one of the two files; a test pins the id set.

Origin and history (these files exist only in the Shipwright repository, not in the plugin cache): the programme brief `.shipwright/planning/campaigns/2026-10-25-deterministic-first-programme-BRIEF.md` (section 1, rev 5 final), the decision source of the wording below. The start conditions (its section 2), the operator stops (section 4) and the campaign template (section 5) stay normative in that brief; the monorepo document summarizes them. Where this file is shorter than the brief, the rule's meaning is the same.

Rules the sibling file carries: P12, P14, P15, P16, P21, P22, P23, P24.

## Principles

**P1 Code first, prompt for judgement.** Everything that can be decided mechanically becomes a function or a CLI with tests. The prompt keeps the judgement, the questions to the user, and one line per tool call.

**P2 No new runtime layer until a plugin needs flow control.** The mechanics group is converted to one CLI per plugin (subcommands with JSON in and out) plus a thin `SKILL.md`. No step engine, no `workflow.json`, no task files. Whether flow control needs a shared engine is decided in the iterate campaign and nowhere earlier, starting from the question "extend the existing autonomous loop (it already has `next`/`record`, `depends_on` readiness, result validation, locks) or build something new", and how it composes with run's single-session loop. An engine, if any, is frozen only after a third, unlike plugin has used it.

**P3 The agent stays in the loop.** No headless driver steers the model. The agent runs in the operator's session, calls the CLIs, and keeps the conversation; the operator can interrupt at any point.

**P4 Outward-facing actions stay visible.** `git push`, tag pushes, `gh pr create`/`merge`, release publishing, and anything else that leaves the machine are never moved behind a generic CLI. The agent runs the literal command, so the pre-tool command guard (the constitution's NEVER enforcement) and the permission rules see it. Where such a call already sits inside a script today, it stays as it is: no new hiding.

**P5 No state where it does not belong.** A converted CLI writes only what the skill writes today. Read-only skills (for example `grade`; `security` on a foreign repository) write nothing into the target tree; an L1 test asserts the tree is byte-identical afterwards.

**P6 Today's decision semantics are preserved exactly.** Every question the skill asks today, and every place it skips one (`autonomy`, mode), is written down as a **mode x autonomy truth table** (data, in the plugin brief), approved by the operator at stop 1, and pinned by L2 tests. The table describes the code as it is when the campaign starts: where run's gate catalog already lists a plugin's questions (gate id, catalog default, `unattended` behaving at least as `autonomous`), those cells are part of today's semantics and are reproduced as they are. A conversion never moves a further question into `gate_policy` (which keys on run mode, not autonomy); that is a separate, explicit change, after the gate-pending shape is defined.

## Traces, coverage and baselines

**P7 Behaviour traces, stated honestly.** Today the "before" behaviour is a model reading prose, so no run of it is deterministic. The trace is therefore an **operator-approved oracle** of today's behaviour, built from two sources: a **reference replay** (a test helper that runs the command sequence the current prose prescribes, each command citing its line) and **real-model runs** of the unchanged skill (at least three per scenario group, operator procedure). Differences between them are listed and decided by the operator, never picked by the runner. The trace recorder is a standard-library-only module (`golden_trace.py`) and records:
- per commit: `git diff-tree --name-status` against the parent and the normalized content of the changed blobs; commit subjects in order;
- refs: tag to target commit (by subject or ordinal, not SHA), branch heads, the refs of a local bare `origin`;
- the final `git status --porcelain` and the normalized working-tree files the skill writes;
- the **values** of a whitelist of semantic output fields, exit codes, and the ordered argv log of every stubbed external binary;
- judgement output (release-note prose, condensed summaries) is **masked** by an explicit rule in the normalizer's contract;
- timestamps, SHAs, run and session ids and absolute paths are normalized.

**One scenario, several drivers.** A scenario calls a per-step driver interface. The **replay driver** (today's prose) is frozen with the traces; each extraction unit adds the **CLI driver** for the steps it moves, in its own touch set, and must produce the same trace. The inverse coverage check (P8b) runs against a copy of the prose pinned by hash at stop 2, not the live `SKILL.md`.

**P7a Isolation of everything a scenario spawns.** T0 lists, mechanically, every subprocess and network call on each scenario path (binaries, `uv run --with` resolutions, audits, model calls). Each one is either stubbed through a seam, proven to run offline, or listed as a reason the scenario cannot exist. Scenarios build their environment explicitly (no inherited keys; a fake GitHub owner/repo; `GIT_ALLOW_PROTOCOL=file`); nothing imports a module that loads `.env.local` from the developer's checkout. Real-model runs (stops 2 and 3) load the plugin **from a directory at a recorded commit** (hash in the report), never from the installed cache, so the seams are present and real `gh`/GitHub is unreachable.

**P8 Coverage is checked mechanically, in both directions.** (a) Every inventory entry of class `mechanic`, `ask` or `judgement` names at least one scenario that exercises it, or carries `not_exercised` with a reason the operator approves. (b) Every fenced command and every conditional in the prose maps to a replay step or a `not_replayed` entry. (c) Every AC of the plugin is asserted by at least one scenario's oracle, or is listed as judgement-only. AC coverage alone is not enough: one AC hides several branches.

**P9 Frozen baselines.** After the operator stop that approves the traces, the golden files and the trace module are frozen by content hash in a lock file. A later diff to either fails the freeze test, and so the project's CI where it runs that test, unless it matches `approved_deltas.json` (scenario, field, before, after, approver, date), which is written only at an operator stop. Because a conversion is 1:1 (P17), the deltas are rare: a place where the replay and the real-model runs disagree about today's behaviour, decided at stop 2. The freeze is enforced by a test in the plugin's own test root. The lock file and `approved_deltas.json` reach `main` through an iterate opened right after the stop.

**P10 The inventory is a migration tool.** `inventory.json` (kept with the campaign reports, not under `plugins/*/skills/`, which the PR-review sensitive-path rule blocks for new data) lists every section of `SKILL.md` and every reference file (anchor = file + heading path + content hash) with a class (`judgement`, `ask`, `mechanic`, `rationale`, `method`, `reference`, `runtime-input`) and a target (`cli:<subcommand>`, `keep`, `adr`, `delete`, `pack:<name>`). A file that code reads at runtime is `runtime-input` + `keep`. It reconciles with the AC-evidence ledger in both directions: rows that claim `enforced` must point at code the skill actually runs. The inventory, its checker and the coverage checks are **retired at the definition of done**; what stays is a ratchet that keeps the converted behaviour from regressing (in the Shipwright repository this is P12, in the monorepo document; elsewhere it is the project's own CI).

**P11 Prose-pin tests are moved, never dropped.** The list of tests that read a skill's prose is produced mechanically, not by hand: every test root is run once with the plugin's `SKILL.md` and references replaced by a placeholder, and every test that fails is a pin (the earlier grep for skill and reference paths only seeds the list). The list grows with every change to the skill, so P0 measures it on its own starting tree. Guards that check **every** phase skill (canon marker, mode resolution, gate discipline, event-log reference) are not pins to move: they are constraints the thin `SKILL.md` must keep satisfying. Each pin either follows its text or is replaced by a behaviour test in the same diff, with its own FR (for example the canon-marker inventory is bound to the cross-cutting requirement that owns it, not to the plugin's). A pin that encodes a recorded decision is changed only with the operator's sign-off at stop 1 and a ledger update.

**P13 Three test levels.**

| Level | Proves | Model | When |
|---|---|---|---|
| L1 | each CLI subcommand, in process with an injected runner (subprocess-only tests show 0 % diff coverage, and below the project's diff-coverage threshold the change is flagged or blocked; 80 % in the Shipwright repository) | no | every PR |
| L2 | scenarios against the frozen traces; the truth table; placed in the **plugin's** test root (with the shared testkit on `sys.path`), never in a root where `cross_plugin` tests are not collected (a rule of the Shipwright repository's test roots) | no | every PR, within a time budget per plugin; no nightly workflow exists, so nothing is deferred to one |
| L3 | real-model behaviour, the seeded regressions | yes | operator procedure only (stops); never a CI check |

Every seeded regression must be caught by L1 or L2 after conversion; L3 is evidence, not the safety net. New tests carry the anchor of their class (P18): a promise test `pytest.mark.covers` with the FR/AC minted by the producers, a rule test its rule, a module test nothing beyond its location.

## Conversion discipline

**P17 Convert 1:1, report everything else.** A plugin campaign changes **how** the plugin works, never **what** it does: today's behaviour, including what looks wrong, is reproduced exactly. Alongside, the campaign checks whether the plugin does what is expected of it and writes every gap into a **findings report** (`.shipwright/planning/campaigns/<campaign>-FINDINGS.md`), which becomes the brief of a separate follow-up campaign. Sources of "expected": the plugin's FRs and ACs, its guide chapter, the operator's answers at stop 1, and what the real-model runs show. A finding records: what happens today (evidence: file and line, scenario, or L3 transcript), what was expected and by whom, the affected FR/AC, a severity (`ac-violation`, `contradiction`, `gap`, `missing-ac`, `test-gap`, `model-improvised`, `docs`), and a proposed fix. It is written from T0 onwards and closed at stop 3. **No unit of the campaign fixes a finding** (exceptions: P17a for a bug or contradiction, and its fix-wave amendment for findings the operator approved at gate 1). The operator alone may pull a finding out as a standalone iterate, and only before stop 2 (the traces then characterize the fixed state) or after stop 3, never between them, where the plugin's files belong to the campaign.

**P17a How a unit sorts what it finds (operator rule, 2026-11-25, every plugin conversion).** The operator's own words: "eins zu eins rüber, aber deterministisch. Fehler fixen, wo unsicher, fragen. Und wenn wir neue Sachen haben, die sinnvoll sind, notieren und nachdem die Kampagne abgeschlossen ist, dann noch umsetzen, nachdem der User es bestätigt hat." Every item a unit meets falls into one of three classes:
- **Bug or contradiction:** fix it inside the campaign, with a test that fails on the old behaviour. Examples: two texts that say different things, a preview that writes files, a refusal that breaks a flow that works today. For two texts that disagree, pin what the code does today.
- **Unclear whether it is a bug or a change:** STRICT-STOP and ask the operator in plain words. Never build the stricter reading and ask afterwards.
- **New behaviour, however sensible:** record it in FINDINGS. It is built only after the campaign closes, as its own change, once the operator confirms it.

A conversion never requires a repo-setting change, from the operator or from any Shipwright user ("wir ändern keine Funktionalität, wir machen sie nur berechenbar"). This rule replaces the stricter "no unit fixes a finding" of P17 for bugs and contradictions; everything else in P17 stands.

*Amendment (generator campaign, decision 5a, 2026-12-02; gate 1 = the operator's first approval, after the inventory unit T0; Tz = the campaign's last conversion unit; this amendment also lifts P17's "no unit fixes a finding" and its stop 2 to stop 3 window for these units):* findings the operator marks "take along" at gate 1 are fixed in a **fix wave** that starts only after Tz, once the 1:1 conversion has passed its final checks; gate-1 approval is the operator confirmation this rule requires for new or changed behaviour. Findings that appear after gate 1 default to `later`, unless this rule classes them as a bug (fix) or unclear (stop).

**P18 Only promise tests are bound to ACs; every other test keeps its location as its anchor.** Forcing every test onto an AC would produce ritual tags. Two lasting classes:

| Class | Anchored to | Under change control (P21) |
|---|---|---|
| `promise` | one AC (`pytest.mark.covers`), listed in the plugin's promise list | yes, locked per test |
| everything else | the module it exercises, computed from its location and imports on demand | no |

Two worklists sit beside them; neither is a lasting class (a third list, weight without a promise, follows below):
- **Prose pins.** These are found by breaking the prose (the pilot's step 0.3), not by grep, and moved or replaced at Tw (P11).
- **Orphans.** An orphan is a test whose module no longer exists. Nothing else counts as an orphan: duplicate detection has no tool. Orphans are removed in Tz from a per-test list the operator approves at stop 3.

**Binding check (amendment, campaign dfp-binding).** Before any plugin conversion runs on its own, every test of the plugin's test roots is read (never run) and given exactly one class: `orphan`, `bound` (carries a `covers` or `scenario` marker), `gate_or_hook`, `uncertain` (runs the plugin's code in a way the analysis cannot follow), `module_anchored` (reaches a module that a bound test also reaches) or `candidate`. The lasting classes above stay as they are: the new classes only sort the "everything else" row and take doubtful tests out of any later proposal. The check also blocks the gate document while a requirement in scope names no capability of the product intent, or an acceptance criterion has no test that is not statically skipped.

**Weight without a promise (amendment, decision 5a).** A separate list beside the orphan list, never an orphan: a gate, verifier, check or hook that names no FR/AC, constitution rule, required check or CODEOWNERS path it protects. Ordinary tests stay anchored to their module and enter removal only through the orphan list.

No coverage-based "nothing lost" claim is made: per-test coverage contexts are not configured, subprocess tests show 0 %, and coverage would have to be combined across roots. A binding says a test claims an AC, not that it ran green. **A test that already carries `covers` is a promise candidate, whatever it reads** (a test that reads `SKILL.md` and is still deterministic AC evidence is listed at stop 1 as "promise, rebinds to the CLI", never as a pin to remove). **Scope:** the plugin's own test root plus every test the pin search finds in other roots; there is no repo-wide retagging.

**P19 Promise tests first, against the unchanged plugin, through a driver.** Changing code and its tests in the same step protects nothing. Per plugin:
1. Write the promise tests for the plugin's ACs. They call the per-step **driver interface** of P7, never a module path or a `SKILL.md` block directly. Run them green against the **unchanged** plugin through the replay driver.
2. Freeze them with the traces at stop 2.
3. Convert. The CLI driver is added per unit; the promise tests stay untouched and must stay green through it.
4. Pins move at Tw (P11). Only orphans and leftovers are removed in Tz.

Where today's behaviour lives only in prose that a model reads, the replay driver is the oracle for that AC. It is recorded as `oracle: trace` in the promise list. P0 counts the plugin's ACs by class. If fewer than half get a green driver-level promise test against the unchanged plugin, that is reported at stop 1: the lock then protects little, and the operator decides whether to proceed.

**P20 An AI prose-rule map, tried once in the pilot.** P8b already forces every fenced command and every conditional onto a replay step or an approved `not_replayed` entry; P10 gives every section a target. The open question is whether an AI that maps each moved instruction to its new home (function, test, or `dropped: <reason>`) finds gaps that P8 misses. Code would check the map: every rule listed, every named function and test exists. The pilot runs the map **once**, on pilot step P3 (a step of the pilot campaign, not rule P3), as an experiment. Its result goes into the findings report. The programme keeps it only if it found a gap P8 missed. It never blocks a PR. It differs from the parked AI gap check of an earlier campaign (63-66 % disagreement): there the AI made an open judgement, here every claim can be checked against code.
