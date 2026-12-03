# Stop rules, fix-wave checker, closure and final report of a generated conversion

Campaign dfp-generator, unit G9. Spec: the unit spec and brief section G9. Complexity medium. New acceptance criteria FR-01.11 AC94 to AC96.

## Decision

Five new modules under `shared/scripts/lib/` and one command (`shared/scripts/tools/conversion_wave.py stop|check|closure|final`): `conversion_stops.py` (the stop function over plain facts, one condition per source rule), `conversion_baseline.py` (enforcement-baseline membership, execution points, probe records), `conversion_wave.py` (the fix-wave checker), `conversion_wave_collect.py` (the change read from git), `conversion_closure.py` and `conversion_final.py` (closure over findings and gate decisions, the savings records, the plain-language report). No bloat-capped file grew; the only edits to existing code are a public name for `constitution_rules`, one sentence in each wave unit's text (run the checker before finishing) and a documentation section.

## Decision: the stop function reads facts and fails closed

`evaluate(observation)` needs every fact (an empty list or `false` is the caller's statement that nothing happened); a missing key is refused, an unknown key is refused, because "not told" must never read as "nothing to stop". The command fills `scope_frs`, the freeze test's `REQUIRED` set and the approved ids from the definition and the operator's recorded answers. A replay-versus-model disagreement always names the operator as the decider; a unit red twice is `release_with_dependents` with the transitive dependents named; an unknown P17a class is treated as unclear.

## Decision: a lock or REQUIRED change is authorized only with a cited, gate-approved id

The brief says the promise-lock stop does not apply to a change to `promise.lock.json`, `golden.lock.json`, `approved_deltas.json` or a `REQUIRED` file "that cites a gate-approved F-nn or W-nn id". The sentence can be read as binding only the last item. Both plan reviewers read it as binding all (the exemption itself applies only inside a fix-wave unit; elsewhere every lock trip stops) four, and that reading cannot be abused (a false stop only asks the operator), so all four need a cited approved id in every phase. A stop-2 lock write is the operator's own iterate, outside the campaign. Inside a wave unit the checker goes further: the id must be the unit's own, every delta cites it, and a frozen file's delta names the same before and after hash as the move, so one delta cannot cover a file that also holds another edit.

## Decision: removals touching the enforcement baseline need a replacing promise test and a probe record

`baseline_hits` recomputes membership from the repository (required checks, `verify_local` guards, hooks, constitution gates, CODEOWNERS paths, the freeze test's `REQUIRED` set read with `ast`) and does not trust T0's `removable` flag. Which checks are *required* is host configuration; unnamed, every `ci.yml` job counts (fail closed). A promise test runs in F0 and CI, so only a required CI job and a `verify_local` guard can be replaced; a hook, an F11 verifier or any other kind cannot (a hook with a complete probe record is still refused). The row must name a promise test and `probe_records.json` (beside the decisions file) must hold a complete record naming that very test; a conditional row (`remove_if_tp_test`) also needs the test promise-locked, else it falls back to `later`. The bloat baseline: the removed file's entry must go in the same diff, nothing is added, nothing is raised; changed `.py` files stay at 300 lines or at their own baseline entry; a removal needs `docs/hooks-and-pipeline.md` in the diff.

## Decision: closure and the late rows

Closure is G3's open-findings check plus every gate row of the decisions file having a valid action and intent. A gate found after gate 1 is not in that file: it defaults to `later` (listed in the report, never removed). A removal of such a row would need a new gate-1 or stop-3 answer, which belongs to a later campaign. The report asks exactly one thing, the orphan list, and only if one exists; while anything is open it says so and asks nothing.

## Documented limits

- The probe record is checked for shape and for naming the row's test. Code cannot check that the named run really was red; the report prints the records so the operator reads the evidence (the run history lives in CI and the F0 report, which this tool does not read).
- The wave checker works at the granularity of the freeze lock (a frozen file, a promise-lock entry). A moved single trace field is the stop function's `trace_moves`, which whoever compares traces must fill; the checker is the second, coarser net and says so.
- `savings.json` is written by the Tz unit (`tz`) and by the last wave unit or the orchestrator (`after_wave`, `removed`); the tool validates and renders it and cannot measure.
- The decisions file stays the operator's confirmation (P17a); the checker reads the recorded copy written by `extend`.

## Alternatives rejected

Extending the freeze test and the bloat hook to know wave units (welds campaign concepts into permanent repository gates; the freeze test cannot read the operator's answers); one combined file (the 300-line cap); doing nothing and reading every wave PR (the brief asks for a checker); writing the probe into the delta instead of a separate file (the brief names `probe_records.json`).

## More limits, stated after the reviews

- The wave checker blocks only when somebody runs it. Each wave unit's text now tells its runner to run it and to fix every refusal; wiring its result into the merge-readiness verdict or an F11 verifier is a follow-up that would touch capped files and G1's verdict, not part of this unit.
- An ac-at-start item is accepted when it is a `change` or `remove` item of this run's AC record and the record is part of the diff; it is not matched to the AC of each moved lock entry (the lock's test-to-AC map is the source for that follow-up).
- The 300-line cap is checked for changed `.py` files; the bloat gate remains the check for prompt files.
- `stop` takes `scope_frs`, `required`, `approved_ids` and the golden folder from the definition and the record when `--definition` is given and refuses an observation that contradicts them; the unit id (not a flag) says whether the unit is a wave unit.

## Review dispositions (external plan, architecture, internal arms)

- External plan review, GLM (approve): stop function fail-open on missing facts: accepted-and-fixed (every fact required, unknown key refused). Hooks keep-only stated and tested with a probe record: accepted-and-fixed. Savings sources: accepted-and-fixed (documented who writes `savings.json`, JUnit for tests, F0 or CI time for gates, null = not measured). Probe authenticity: partly accepted (the report prints the records; the run history is not readable here, stated limit). Closure vs later default: accepted-and-fixed (defined and tested in three states). Field-level moves: accepted-and-fixed in the docs (the checker is the coarser net; `trace_moves` is the stop function's input).
- External plan review, OpenAI (revise): lock exemption outside the wave: accepted-and-fixed (a lock trip stops everywhere except a wave unit's change that cites a gate-approved id). File granularity: accepted-and-fixed (a frozen file's delta must name the same before and after hash; lock entries and the REQUIRED tuple are diffed). Enforcement points: partly accepted (the unit text runs the checker; blocking wiring is a stated follow-up). Probe evidence: stated limit. Late weight rows: default `later`, a later removal needs a new answer.
- External architecture review, GLM (revise): fold the wave checker into the promise lock and drop `probe_records.json`: rejected-with-reason (the brief names both; the freeze test is a repository gate that cannot read the operator's answers and should not learn campaign concepts, which the same review calls the foreclosing choice). OpenAI approve.
- Internal architecture review (approve, mediums): cited ids resolved against the recorded answers and a decisions file in the diff refused: accepted-and-fixed. Baseline taken from the base commit: accepted-and-fixed. Probe verification and a blocking execution point: stated limits above. Hooks refused before probes, stale bloat entry checked: already in the plan.
- Internal plan review (three high): the whole `approved_deltas.json` was read as the unit's deltas: accepted-and-fixed (added entries only; changed or removed earlier entries are refused). A gate edited out of `ci.yml`, `hooks.json` or a guard list was invisible: accepted-and-fixed (`gone` from the weight sources at base and now). Deleted files not tied to the row: accepted-and-fixed (a deletion that belongs to the baseline and is not the row's own file is refused). Mediums: golden lock and REQUIRED diffs, lock exemption only in a wave unit, observation cannot override the definition, released units listed in the report, the AC record must be in the diff: accepted-and-fixed. Lows: hook rows refused whatever the runtime, removed rows cross-checked against merged wave units, lock files matched inside the golden folder, an unknown answer is a named open point: accepted-and-fixed; the cap for non-`.py` files: stated limit.
