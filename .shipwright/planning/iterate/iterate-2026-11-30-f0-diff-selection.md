---
run_id: iterate-2026-11-30-f0-diff-selection
type: change
complexity: medium
status: complete
---

# F0 runs the test roots the change can reach; heavy local runs share F0's host slots

## Problem

F0 ran all 18 test roots (units) for every iterate: measured 2026-11-30 on this host 25-30 minutes wall, with
`shared/tests` alone 1176 s, `integration-tests` 887 s, `shipwright-changelog` 971 s and `shipwright-compliance` 613 s
under fleet load. CI (`ci.yml`, PR #1144) already runs every test root on every PR in parallel groups, so the local
full run buys little the PR does not also buy, and it is the slowest step between code-done and merge (target: about
30 minutes). Four related gaps:

1. No unit selection: a one-file plugin change ran `shared/tests` (20 min).
2. Heavy local test runs outside F0 (`events_replay_gate.py`, `run_full_suite_evidence.py`, `behavior_snapshot.py`)
   ignored F0's host lease, so two worktrees overloaded the host and timeouts fired.
3. A degraded host (2026-11-29: `git --version` 0.7 s instead of 0.008 s) made F0 time out with no hint; a reboot fixed it.
4. Resume gap (PR #1143): a fix round reused a GREEN unit's result although the fix broke two guards in it; only CI
   caught it. The 2026-10-02 operator decision allowed that reuse; this run supersedes it (operator brief 2026-11-30).

## Operator brief (binding, 2026-11-30)
Diff-driven selection with the dependency fan-outs listed in the brief; unknown diff or git failure -> everything;
one source of truth in `shipwright_test_config.json`; print skipped units and why; an env var / flag forces the full
run; skipped units recorded honestly; every heavy test run takes the F0 host slot; the unit timeout must not count the
slot wait; a host-health warning (never a failure); the resume re-runs every unit whose inputs changed, with the same
selection logic. CI keeps running everything; no global timeout raised; no test deleted.

## Acceptance Criteria
- [x] **AC58 (FR-01.11)** F0 runs only the units the merge-base diff can reach, prints and records the rest as
  skipped (never passed); unknown diff, repo-wide input or `--full`/`SHIPWRIGHT_F0_FULL=1` -> every unit; CI unchanged.
- [x] **AC59 (FR-01.11)** Every heavy local test run takes a slot from F0's host pool before its first test process;
  per-process timeouts start after the grant (F0: after the budget slot).
- [x] **AC60 (FR-01.11)** A slow process start prints a loud "consider a reboot" warning; F0 continues. Limits per probe: `git --version` median > 0.25 s, `python -c pass` median > 1.0 s (an interpreter start is 0.1-0.4 s on a healthy loaded host, so one 0.25 s limit warned on every F0; amended after the external code review).
- [x] **AC61 (FR-01.11)** A resume runs every unit the files changed since the saved run can reach in full, red or green.

**Pre-build AC record (Step 2a):** four `add` items under FR-01.11 (auto mode, unattended), frozen in `ac-record.jsonl`.

## Spec Impact
- **Classification:** add
- **ADD:** FR-01.11 AC58, AC59, AC60, AC61 (`.shipwright/planning/01-adopted/spec.md`)
- **MODIFY:** none
- **REMOVE:** none

## Out of Scope
- CI (`ci.yml`, `suite.ci_groups`): unchanged, still runs every test root.
- Test-level (per-test) selection inside a unit; coverage-based impact analysis.
- The campaign runner (it tests through F0, so it inherits the selection).
- Raising any timeout; deleting or skipping tests in CI.

## Design Notes
n/a (no UI).

## Affected Boundaries

| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `suite_selection.manifest_extra` + `Retention.record_skipped` | `stage_f0_evidence.validated_junit_reports` / `published_skipped` | retained `manifest.json` (`unit_selection`, unit `outcome: "skipped"`) |
| `stage_f0_evidence.main` (`provenance_extra.selection_local`) | `verifiers/resumed_evidence.py` (F11 warning) | staged evidence provenance JSON |
| `shipwright_test_config.json` `suite.selection` | `suite_units.load_suite_config` -> `suite_selection.parse_rules` | JSON config |
| `suite_host_resources.heavy_test_slot` | F0's `host_resource_lease` (`f0-cpu`) | OS-lock lease state |

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Fail-open, evidence honesty and timeout-after-grant hold; one systematic false skip (the plugin companion applied to names reached through shared code - the B8 contracts boundary), several file-level fail-open gaps, and every real iterate's own spec falling into "unclaimed".
- **Findings:**
  - completeness/medium — companion rule on closure names skips contract consumers: **fix** (companion only for the file's own name; real guard data_collector.py -> shipwright-adopt).
  - completeness/medium — companion held by a conftest/helper beside the reader: **fix** (a unit file inherits the plugin names its directory's files mention).
  - completeness/medium — whitespace strings dropped (command lines, messages): **fix** (their paths and file names count; test).
  - completeness/medium — top-level `scripts/**` not followed through importers: **fix** (`CODE_PREFIXES = ("shared/", "scripts/")`).
  - architecture/medium — unreadable file silently ignored; narrow except: **fix** (read errors raise -> every unit; `except Exception`; test).
  - performance/medium — iterate artifacts always select the four heaviest units: **fix** (`inert_paths`; real guard).
  - performance/medium — F0's CPU lease is sized before selection: **disclosed / deferred** (triage card; two F0 runs still fit the pool).
  - completeness/medium — diff-coverage / layer-evidence gates see only selected units: **disclosed / deferred** (triage card; `--full` is the documented way out, and a unit holding a changed line's tests normally names it and is selected).
  - architecture/low — `--full` env leaks into unit processes: **fix** (stripped in `_exec`).
  - architecture/low — replay pool can exceed its grant; shared run id; per-repo pool: **fix** (pool capped at the grant, unique run id); per-repository scope **disclosed** (it is the existing F0 lease's scope).
  - architecture/low — nested lease deadlock: **fix** (`SHIPWRIGHT_F0_LEASE_HELD` -> no-op; test).
  - completeness/low — `SELF_PATHS` misses `suite_worktree_diff.py`, `suite_gating.py`: **fix**.
  - architecture/low — host probe under sibling load: **disclosed** (warning only, prints both medians; the operator decides).
  - completeness/low — a unit skipped in the saved run: **fix** (test: nothing to reuse -> full run).
- **Known limitations:** F0's own CPU grant is not narrowed by the selection; coverage/layer messages do not yet name skipped units; the pool is per repository, not per host.
- **Status:** 10 fixed, 4 disclosed

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Build it; option A is the smallest that meets the operator brief (C sends almost every change to a full run because most changes touch `shared/`); lean towards running too much, never too little.
- **Findings:**
  - necessity/low — each addition answers a measured problem; keep the probe advisory and the slot a thin wrapper over the existing lease: **fix** (as built: `heavy_test_slot` wraps `host_resource_lease`, no second lock scheme).
  - smallest-option/low — A = C's static fan-outs plus one reference layer that degrades to a full run, never a broken state: **fix** (any index, git or read failure -> every unit).
  - completeness/medium — path-built readers, `spec_from_file_location`, non-Python inputs: **fix** (Python string literals without whitespace count, so `parents[2] / "scripts" / "x.py"` names `x.py`; non-Python files match by file name; a real-map guard asserts a path-loaded subject, `scripts/run_full_suite_evidence.py`, selects `shared/tests`); glob walkers that never name the file **disclosed**.
  - completeness/medium — deletes, renames, conftest, lockfiles, the selector itself, untracked files: **fix** (the diff carries both rename sides, deletions and untracked files; `run_all_paths`, `SELF_PATHS` and the test config run all; a deleted shared module is still followed by name - guard test).
  - completeness/medium — `skipped` must never read as pass: **fix** (retention outcome `skipped`; staging refuses a skip the selection does not name and stages only what ran; the F11 warning names skipped units; the report says "NOT passed"; the resume treats an unrecorded unit as having no saved state).
  - complexity-cost/low — a second map to keep in step: **fix** (fan-out lists are validated against the discovered units at load; a new root is discovered and reached by its own tree and by name; guard `test_every_real_unit_is_reachable...`); a "CI red on an F0-skipped unit" metric **disclosed** as a follow-up idea.
  - security/low — only widening overrides: **fix** (as built: `--full` / `SHIPWRIGHT_F0_FULL=1` only widen; nothing narrows).
- **Known limitations:** a test that walks a directory (glob) without naming the file it reads is not seen locally; CI runs it.
- **Status:** 6 fixed, 1 disclosed

## External Plan Review
- **Verdicts (round 2, after integrating round 1 and the internal reviews):** glm=approve · openai=revise (round 1: glm verdict unreadable, openai=revise).
- **Findings and dispositions:**
  - Unknown / empty / unresolvable merge base, selector self-reachability, staging accounting, skipped-never-passed: **fixed** in round 1 (mini-plan 5a).
  - Resume baseline (openai r1): **verified** - the resume compares against the saved tree snapshot (dirty and untracked content included), not a SHA; a torn snapshot runs everything.
  - Diff-gated markers on resume (openai r2): **verified** - marker decisions are recomputed from the CURRENT merge-base diff on every invocation, never saved; a file edited after the saved run is in that diff and opens its markers.
  - Glob-discovered consumers (openai r1/r2): **disclosed** - the accepted residual; the static fan-outs are the floor, CI runs every test.
  - Lease scope per repository, not per host (openai r2): **disclosed** - the scope of the existing F0 lease, reused unchanged.
  - Lease fail-open outside F0 vs AC59 wording (glm): **disclosed by decision** - a lease error means coordination is impossible (not a checkout, unreadable lock dir); it is printed, and F0 itself fails closed.
  - Nested heavy runners inside F0 units (glm r2): **disclosed** - they run on the unit's share of F0's grant; no test starts one against the real repo today.
  - Coverage / layer evidence from skipped units (openai r2): **deferred** to a triage card; `--full` is the documented way out.
  - Supersession of the 2026-10-02 decision (glm r2): **fixed** - stated in `docs/hooks-and-pipeline.md`, `F0.md` and the `suite_resume` docstring; this run's ADR records it.
  - Tripwire for option A (glm r2): **fixed** - the measured selections are in Confidence Calibration.

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-11-30-f0-diff-selection/architecture_brief.md`
- **Verdicts:** glm=revise · openai=revise
- **Smallest thing that would do (per reviewers):** option C - a static directory map (plugin -> its unit, `shared/` or unknown -> all), the skip record, `--full`, the heavy slot and the probe; drop the reference layer.
- **Findings:** glm — the resolver is a standing correctness obligation (high); the resume could use a coarse rule (medium); the slot should live in one launch helper (low). openai — inference as a permanent dependency of the local gate (medium).
- **Reconciliation:** kept option A. The internal architecture reviewer (fresh context, same brief) chose A; the operator brief asks for "`shared/` -> the shared roots plus every CONSUMING plugin", which needs to know who consumes a shared file; under C every `shared/` change (most iterates) is a full 25-30 minute run, which misses the 30-minute target. Every failure of the reference layer widens to C-or-more, never narrower, and CI runs everything. The three heavy runners share no launch helper today, so the slot is one call in each plus a source-order guard test. **Operator decision (2026-11-30, relayed by the coordinator after PR #1147 opened):** option A, as built. Option C stays the fallback if the tripwire in Confidence Calibration ever fires.

## Code Review (spec-reviewer -> code-reviewer -> doubt-reviewer, opus; external GPT + GLM)
- **spec-reviewer:** pass (`spec_review_reply.json`).
- **code-reviewer (9 findings):** fixed - zero selected units fall back to `unclaimed_units` (never a GREEN run of nothing); plugin non-code files add `plugin_doc_units` (`shared/tests`); dotfiles are tokenized with their dot and `.gitignore`/`.gitattributes` run all; a held heavy slot exports `SHIPWRIGHT_F0_LEASE_HELD`; companions are inherited from every ancestor folder; the dead `suite_gating.resolve` is removed. Declined (low): the source-order guard test stays as the cheap structural check; the marker is not authenticated (it only lowers coordination for the caller's own process tree); the resume builds the index a second time (about 8 s, on a resume only).
- **doubt-reviewer (6 doubts):** fixed - F0's own lease (`f0_cpu_lease`) honours a held slot (the nested self-deadlock); repo-wide guards that glob `plugins/**/*.<ext>` are readers of every plugin file of that type (`RefIndex.walkers`); the resume treats inert paths as unclaimed; `--full` turns the resume off. Disclosed in `docs/hooks-and-pipeline.md`: CI is Linux-only, so a Windows-only regression in a skipped unit surfaces at the next full local run; data files read through a shared helper; plugin-internal importers; repositories without `suite.selection` use the default rules for the resume. Declined: a real-lease end-to-end slot test (the lease has its own real-lock tests in `test_host_resource_lease*.py`).
- **External code review (openai=revise, glm=revise):** fixed - a nested slot or F0 is capped at the parent's granted CPUs (`<holder>:<cpus>` marker, `held_weight`); the events-replay `--budget` clock starts after the grant; a file over the 2 MB index cap raises (the selection then runs every unit) instead of being half-read; an unleased slot no longer exports the marker; AC60 amended to per-probe limits. Declined with reasons: (openai) a fix that reverts plugin A to the merge base leaves A unselected - A is then identical to the base that CI already judges, so nothing new can break in it; (glm) `_reached_units` raising - `prepare_resume` catches every exception and runs every unit in full; (glm) out-of-diff callers of `suite_gating.resolve` - a repo-wide grep found none.

## Confidence Calibration
- **Measured selections on the real map (index 8-11 s):** plugin module (`plugins/shipwright-deploy/scripts/lib/data_drift.py`) 8/18 units (deploy, integration-tests, the `shared/tests` + `shared/scripts/tools/tests` walkers, and plugin units whose tests glob `plugins/**/*.py`); `shared/scripts/tools/main_health.py` 5/18; `shared/scripts/lib/atomic_write.py` 18/18; `docs/guide.md` 9/18; `.shipwright/triage.jsonl` 10/18; an iterate spec alone 1/18; an iterate `SKILL.md` 16/18.
- **Measured F0 wall (this host, 2026-11-30, under fleet load - another worktree's F0 held half the pool throughout):** plugin-only change 68.0 min for 8 units (`shared/tests` hit its 1800 s timeout once and re-ran; host health showed `git --version` 0.47 s = SLOW); shared change 26.3 min for 5 units (GREEN). The full 18-unit F0 of this run (every unit, as before this change): 46.6 min under the same load; 25-30 min measured unloaded earlier today. **Finding:** the wall time is dominated by `shared/tests` (1500-1800 s under load), which the walker rule (doubt review, PR #1143 symptom) keeps in almost every plugin `.py` selection; the selection removes up to 13 units of CPU, not the critical path. The critical-path lever is splitting or speeding `shared/tests` (follow-up card).
- **Tripwire for option A:** if the reference layer ever selects fewer units than option C would for a change that then breaks in CI, C replaces it; every failure mode found in review widened the selection, none narrowed it.

## Test Completeness Ledger
See `iterate_latest.test_completeness` in this run's F5 record: 9 behaviors, all tested, 4/4 ACs covered.

## Verification
- `uvx ruff@0.15.15 check .` clean; `scripts/verify_local.py` 4/4 mirrored gates green.
- F0 (`run_test_suite.py`, run id above): the diff reaches every unit (the selector's own files changed), 18 units in 46.6 min -> GREEN; diff-coverage PASS; AC ratchet clean.
- F0.5: surface `cli` = `suite_host_resources.py --probe` exit 0; `scan_test_hygiene.py --diff` no findings.
- Unit tests: 27903 passed / 115 skipped; integration 689 passed.
- Integration with main after PR #1146 (known-broken tests fix): `ensure_current.py` merge commit, no conflicts in source; F0 re-run on the merged tree (resume re-runs every unit the merge reaches).
