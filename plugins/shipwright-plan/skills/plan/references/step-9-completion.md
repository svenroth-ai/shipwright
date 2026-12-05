# Step 9 — Completion

**Verification (all must pass before "phase complete"):**

Gates 5–11 are one command. `--plugin-root` is required (not merely
accepted) — gate 11 reads this plugin's own `config.json` through it and
refuses to run (usage error, exit 2) without it. Run it and fix what it
names — do not eyeball them:

```bash
uv run --project {plugin_root} {plugin_root}/scripts/checks/check-plan-gates.py \
  --planning-dir "{planning_dir}" --project-root "$(pwd)" --plugin-root {plugin_root} --gate sections
```

Non-zero exit = STOP. The phase-completion validator (`_validate_plan`, via
`plan_checks.run_plan_checks`) re-runs gates 5-8 below (dependency order, FR
coverage, section trace, section quality). FR coverage, section trace and
section quality warn instead of blocking on a split written before this
format existed; dependency order has no such legacy branch — it is
vacuously satisfied when nothing is declared. It never re-runs gates 9-11
(decision recorded, findings addressed, E2E journeys), and never
runs the boundary check. This command is the only strict, complete run of
all of them; fix what it names now rather than counting on that backstop.

1. plan.md exists with SECTION_MANIFEST
2. All declared sections have files
3. Interview transcript exists
4. E2E test plan exists (if enabled)
5. **Section Quality Gate** — each section file says what it is for
   (`## Overview`), lists **at least 2** implementation steps
   (`## Implementation Steps`), states how it will be tested
   (`## Tests First`), and names its prerequisites (`## Prerequisites`,
   FR-01.03 #9 — write `None` if there truly are none).
6. **FR Coverage Check** — every live requirement in the split's `spec.md` is
   named by at least one section's `Requirements:` line. An uncovered
   requirement → assign it to a section, or add one.
7. **Section Trace Check** — every section names at least one live requirement
   it serves. A section that serves none is work nobody asked for: remove it,
   or find the requirement it belongs to.
8. **Dependency Order** — every dependency a section declares in
   `SECTION_MANIFEST` must appear **earlier** in the manifest than the section
   naming it. Declaration format: [section-index.md](section-index.md).
   `check-sections.py` (Step 7) fails this too.
9. **Decision Recorded** (FR-01.03 #8) — a Plan-phase decision-log entry
   (`- **Section:** Plan Interview — {split_name}` or another
   Plan-phase-tagged section) exists for this split.
10. **Findings Addressed** (FR-01.03 #10) — every finding Step 5's marker
    recorded (`findings_count`) has a matching `External Review —
    {split_name}` **or** `Internal Plan Review — {split_name}` decision-log
    entry — whichever review actually carried the gate.
11. **E2E Journeys Named** (FR-01.03 #11) — a UI project's
    `claude-plan-e2e.md` names at least one `### Flow N: ...`-style heading,
    not merely exists.

Gates 5–7 are *lenient in the verifier* toward splits written before these
formats existed (they warn instead of failing), but `check-plan-gates.py` is
strict: a plan written now complies.

**Boundary gate** (FR-01.03 #7 — planning writes no production code, runs no
tests), a separate invocation since it checks the whole session rather than
`{planning_dir}`:

```bash
uv run --project {plugin_root} {plugin_root}/scripts/checks/check-plan-gates.py \
  --planning-dir "{planning_dir}" --project-root "$(pwd)" --gate boundary
```

Fails if this session's own uncommitted changes touch anything outside
`.shipwright/`, `.shipwright/config/shipwright_run_config.json`, `.shipwright/config/shipwright_project_config.json`,
`.shipwright/config/shipwright_plan_config.json`, or `CHANGELOG-unreleased.d/`. A non-git project
passes trivially — nothing to check against. "This session's own" is measured
against the baseline `setup-planning-session.py` records when the session starts
(`.shipwright/plan-boundary-baseline-<split>.json`, one per split, output `boundary_baseline`): files an
earlier phase (Project, Design, an earlier split's Build) left uncommitted are not
this session's change while their content is unchanged. **With a baseline
(`written`/`kept`) never ask to commit earlier phases' output to clear this gate** —
in any mode; a red gate then means this session wrote outside planning: a real STOP.
On `not_written` (the project root is not the git top level) the gate judges the
whole dirty tree and cannot tell earlier output from this session's, so a red gate
is handled as before (put to the operator), in every mode.

---

## Phase complete — update pipeline state

Iterate 12.2 brings the plan plugin to full Minimum Phase Completion
Canon (C1+C2+C3+C4 + `phase_history`). C1/C2/C4 were already in place;
C3 (canon-marker handoff) + `phase_history` append are new. **C5 is
skipped by policy** — plan is an internal decomposition artifact, not a
user-facing change (no CHANGELOG entry).

Set `SHIPWRIGHT_RUN_ID` at the top of this step so the C3 canon marker
and `phase_history` entry share one id. Missing env var → safe degrade
(stderr warning, no canon marker, Stop hook regenerates normally).

```bash
# If the orchestrator didn't already set it, derive one here (a driven run's id is kept):
: "${SHIPWRIGHT_RUN_ID:=plan-$(date +%Y%m%d-%H%M%S)-{split_name}}"
export SHIPWRIGHT_RUN_ID

# Update plan config to complete
uv run "{plugin_root}/scripts/checks/write-plan-config.py" \
  --project-root "$(pwd)" --status complete --split "{split_name}" --sections {N}

# C1 — Record phase completion event (idempotent — skips if recorded).
# --split-id makes a multi-split plan phase record one end PER split (dedup key
# is (phase, splitId)); aligns this SKILL emit with the orchestrator's per-split
# end so they collapse rather than leaving a phantom split-less plan end.
# (iterate-2026-07-11-phase-completed-per-split)
uv run "{shared_root}/scripts/tools/record_event.py" \
  --project-root "$(pwd)" --type phase_completed --phase plan \
  --split-id "{split_name}" \
  --detail "{N} sections for {split_name}"

# C2 — Update delivery dashboard.
uv run "{shared_root}/scripts/tools/update_build_dashboard.py" \
  --project-root "$(pwd)" --phase plan --detail "{N} sections for {split_name}" \
  --session-id "{SHIPWRIGHT_SESSION_ID}"

# C3 (NEW 12.2) — Canon-marked session handoff.
uv run "{shared_root}/scripts/tools/generate_session_handoff.py" \
  --project-root "$(pwd)" --canon-marker --phase plan \
  --reason "plan complete: {split_name}, {N} sections"

# C4 — already written in Step 2 / Step 5 via write_decision_log.py
# (interview + external review decision ADRs). Nothing to do here.

# C5 — SKIPPED by policy (plan is internal decomposition, not user-facing).

# phase_history (NEW 12.2) — audit trail entry.
uv run "{shared_root}/scripts/tools/append_phase_history.py" \
  --project-root "$(pwd)" --phase plan --run-id "$SHIPWRIGHT_RUN_ID" \
  --entry-json '{"split":"{split_name}","sections":{N},"outcome":"sectioned"}'

# Mark plan phase complete. _validate_plan() runs the modular plan_checks
# verifier (plan_config status, section files, FR orphans, section id
# validity, gates 5-8 above — leniently, not gates 9-11 — canon,
# phase_history) — missing artifacts or drift blocks this call via
# ask-level issues.
uv run "{plugin_root}/../../plugins/shipwright-run/scripts/lib/orchestrator.py" \
  update-step --project-root "$(pwd)" --step plan --status complete
```
Where `{shared_root}` = `{plugin_root}/../../shared`.

---

## Print Summary

```
================================================================================
SHIPWRIGHT-PLAN COMPLETE
================================================================================
Plan:         {planning_dir}/plan.md
Sections:     {N} sections generated
Review:       internal ({ran | not run}) + {external via OpenRouter GLM/OpenAI | direct OpenAI only | none, user opt-out | none, config opt-out}{ + self-review fallback (if the Pre-5b Checkpoint ran it)}
E2E Plan:     {generated | skipped}

Section files:
  - sections/01-name.md
  - sections/02-name.md
  ...

Next steps:
  1. Review plan.md and section files
  2. Run /shipwright-build for each section:
     /shipwright-build @sections/01-name.md
     /shipwright-build @sections/02-name.md
     ...
================================================================================
```

**Design check (autonomous runs).** `--gate sections` also compares each section's quoted UI text,
stated breakpoint widths and named colors with the screens its `## Design Reference` names
(`shared/scripts/lib/plan_design_check.py`; near-miss only, a new string is a harmless addition) and
fails an autonomous run (brief package or autonomy `autonomous`/`unattended`, only while the run is not complete) on an unresolved mismatch
or on a `Design contradiction:` line that does not say `rule cannot decide`. Fix it by writing
`Design decision: <what> -> <winner>, <reason>` (screen wins; an explicit brief override wins over the
screen). `uv run --project {plugin_root} {plugin_root}/scripts/checks/check-design-contradictions.py --planning-dir "{planning_dir}" --project-root "$(pwd)" --record-decisions` (run it before the gates; the gate itself never writes the log) writes each decision to the decision log
(`Plan Design Decision — {split}/{section}`). Interactive runs: notes only, nothing fails.
