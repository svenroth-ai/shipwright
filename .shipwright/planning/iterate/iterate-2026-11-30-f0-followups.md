---
run_id: iterate-2026-11-30-f0-followups
type: change
complexity: medium
status: draft
---

# F0 follow-ups: lease width, AC-aware selection, switch hygiene, shared/tests decision, two Windows flakes, defused XML

## Problem

Six open triage cards, five from the reviews of iterate-2026-11-30-f0-diff-selection (PR #1147) and one high Semgrep
finding on `main`:

1. **trg-399c2478** - F0 took its `f0-cpu` lease at the configured `max_workers` width (11) before the diff-driven
   selection was known, so a run that selects two units held half the host pool.
2. **trg-7fc66a2e** - the diff-coverage gate and the F11 cross-layer evidence see only the units that ran; a changed
   line covered only by a skipped unit, or an AC whose tests live in one, reads uncovered / MISSING locally although
   CI would pass.
3. **trg-0f36bed0** - unit processes inherited `SHIPWRIGHT_F0_RESUME` (`_exec` stripped only `SHIPWRIGHT_F0_FULL`); a
   per-conftest workaround in `shared/scripts/tools/tests` papered over it for one root only.
4. **trg-33f22251** - `shared/tests` dominates every selection (1170-1800 s); split the repo-wide walker guards out?
5. **trg-26425439** - two Windows CI flakes: `test_fifo_head_cannot_be_bypassed_by_a_smaller_request` ("timed out
   waiting for queued run small") and `test_waiter_follows_successor_token_until_its_done` ("cache healer owner timed
   out").
6. **trg-befa96e1** - Semgrep high `use-defused-xml-parse` in `shared/scripts/tools/ci_test_groups_gather.py`
   (`ET.parse` of shard reports another CI job uploaded).

## Acceptance Criteria
- [ ] **AC62 (FR-01.11)** F0 resolves the selection before its CPU lease and asks only for the selected units' width
  (one CPU per unit, an xdist unit its workers, capped at `max_workers`).
- [ ] **AC63 (FR-01.11)** With `--run-id`, every unit holding a `test_*.py` tagged with one of the run's frozen ACs runs;
  a failing diff-coverage gate and the F11 cross-layer gap text name the skipped units and `SHIPWRIGHT_F0_FULL=1`.
- [ ] **AC64 (FR-01.11)** `SHIPWRIGHT_F0_FULL` and `SHIPWRIGHT_F0_RESUME` never reach a unit's test process.
- [ ] **AC09 (FR-01.17)** The CI gather step refuses a shard report with a DTD / entity declaration / external
  reference instead of expanding it (defusedxml).

**Pre-build AC record (Step 2a):** four `add` items (auto mode, unattended), frozen in `ac-record.jsonl`.

## Spec Impact
- **Classification:** add
- **ADD:** FR-01.11 AC62, AC63, AC64; FR-01.17 AC09 (`.shipwright/planning/01-adopted/spec.md`)
- **MODIFY:** none
- **REMOVE:** none

## Out of Scope
- CI coverage, the global unit timeout, `suite.ci_groups` (no test root added or moved).
- A second test root carved out of `shared/tests` (measured and declined, see Card 4 below).
- Retries or longer timeouts for the two flaky tests.

## Design Notes
n/a (no UI).

## Decisions per card
- **Card 1:** `run_test_suite._run_host_leased_suite` calls `suite_selection.select_units` before the warm-up and CPU
  leases and passes the result into `run_suite(selected=...)`; `f0_cpu_lease(weight=selection_cpu_weight(...))`.
- **Card 2 (chosen: both, with reasoning).** Naming skipped units alone still STOPs the run at F11 and forces a
  manual full re-run; selecting by the AC record alone cannot help a diff-coverage miss caused by indirect coverage.
  So: (a) **select** every unit holding a test tagged with one of the run's frozen ACs - exact AC level (requirement
  token AND `ACnn` token in the same `test_*.py`, or the dotted id), which is precise and cheap (the index already
  reads every file); requirement-level selection was rejected because a broad requirement such as FR-01.11 is tagged
  in most units and would make nearly every run full; (b) **name** the skipped units plus `SHIPWRIGHT_F0_FULL=1` in a
  failing diff-coverage gate (`suite_selection_ac.skip_hint`) and in the F11 cross-layer gap text
  (`_layer_coverage_evidence.selection_skip_note`, read from the staged `selection_local`). Both only widen or explain.
- **Card 3:** `_exec` strips every `SHIPWRIGHT_F0_*` switch for every root, then sets the unit's own lease marker and marks env; the tools conftest guard stays only for a pytest typed by hand in a shell that exports them.
- **Card 4 (closed with numbers, no split):** see Confidence Calibration.
- **Card 5:** root causes reproduced, waits made event-driven (below).
- **Card 6:** `defusedxml>=0.7.1` added to the root `pyproject.toml` (every CI invocation of the script is a plain
  `uv run` from the repo root, so the root environment carries it; `uv.lock` regenerated; `touches_build`).

## Affected Boundaries

| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `ac_decision.py` / `write_plan_stub.py` (`ac-record.jsonl`) | `suite_selection_ac.record_acs` | JSONL (`items[].ac`, `restores_ac`) |
| `stage_f0_evidence.py` (`_provenance.json` `selection_local.skipped_units`) | `_layer_coverage_evidence.selection_skip_note` | JSON |
| CI shard legs (`.ci-junit/raw/*.xml`) | `ci_test_groups_gather.merge_root` | JUnit XML |

## Internal Plan Review (opus-plan-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Sound; the spec cited Card 4/5 evidence that was not yet written; the rest are precision and defence-in-depth points.
- **Findings:**
  - completeness/medium - Card 4 numbers and Card 5 root causes missing: **fix** (sections below).
  - architecture/low - `record_acs` merged superseded lines: **fix** (only the last record, as `lib.ac_record` reads it; test).
  - performance/low - file-level token pairing could pair two tags: **fix** (a tag is one token `FR-xx.yy/ACnn`, dotted form normalised; test with two tags in one file).
  - architecture/low - removing the conftest guard exposes hand-typed pytest runs: **fix** (guard kept for direct runs; `_exec` strips every `SHIPWRIGHT_F0_*` for every root).
  - architecture/low - top-level defusedxml import made every ci_test_groups subcommand need it: **fix** (imported inside `merge_root`).
  - completeness/low - rule-6 limits (Python `test_*.py`, resume): **fix** (docs row + module docstring).
  - performance/low - selection now runs before the leases, outside the queue spans, and can be stale after a long queue: **disclosed** (the source fingerprint still refuses a tree that changed while queued; a recompute after the grant is not worth the second index build).
  - architecture/low - the fan-out test counts every healer sleep as a poll: **disclosed** (the healer's only `time.sleep` calls are the three wait-loop polls in `_claim_session`).
- **Known limitations:** selection time is outside the queue spans; poll counting relies on the healer sleeping only in its wait loop.
- **Status:** 6 fixed, 2 disclosed

## Internal Architecture Review (architecture-internal-reviewer)
- **Ran:** yes
- **Severity:** medium
- **Summary:** Build option A; the AC rule is the only new standing mechanism and only widens; set `forbid_dtd=True`.
- **Findings:**
  - completeness/medium - defusedxml defaults do not refuse a bare DTD: **fix** (already `forbid_dtd=True`; a bare `<!DOCTYPE ... SYSTEM>` case is in the test).
  - smallest-option/low - keep defusedxml over a text pre-check: **fix** (kept; the root project has no CI-only dependency group that `uv run` installs, so it is a runtime dependency).
  - necessity/low - test against a real `ac-record.jsonl`: **fix** (reads PR #1147's committed record).
  - completeness/low - failure cases of the AC rule, path escape: **fix** (no record adds nothing, unreadable record runs everything, run ids with separators refused).
  - completeness/low - lease width after the AC widening: **fix** (rule 6 is inside `select_units`, whose one result feeds the lease and the suite).
  - complexity-cost/low - strip by prefix, not a denylist: **fix** (every `SHIPWRIGHT_F0_*`; the lease marker and the marks env are set after).
  - completeness/low - Card 4 numbers: **fix** (below).
  - completeness/low - note when `selection_local` is missing: **fix** (no note, never a claim; test).
- **Known limitations:** none
- **Status:** 8 fixed

## External Plan Review
- **Verdicts:** glm (findings, no verdict line) · openai (findings).
- **Findings and dispositions:**
  - openai/high - granted width vs xdist workers: **verified** - `_xdist_workers` caps every unit at the budget it holds (`min(requested, budget.total)`) and each unit acquires its weight from the budget; `selection_cpu_weight` uses the same `config.xdist` counts; an empty selection never reaches the lease (it runs `unclaimed_units` or everything).
  - openai/medium + glm/medium - two tags paired in one file / matcher misses: **fixed** (whole-tag tokens; real-record test). Tags only in docstrings still count (over-inclusion only).
  - openai/medium - unreadable record must not look like "no match": **fixed** (raises, the selection runs every unit with the reason).
  - openai/medium - stale `selection_local` after a full re-run: **verified** - `evidence_drop.stage_reports` clears the evidence and rewrites the provenance on every staging.
  - openai/medium - bare DTD: **fixed** (`forbid_dtd=True`, test).
  - glm/medium - resume re-selection: **verified** - each invocation records its own selection; a resume fallback re-enters the leased suite and re-selects (lease and evidence agree per invocation).
  - glm/low - exact-match consumers of the gap text: **verified** (the note is appended after the existing text; `shared/tests` layer-coverage tests run in this F0).
  - glm/low - hang backstop: **fixed** (120 s bound with a diagnosable message; early probe exit fails at once).
  - glm/low - defusedxml outside the root env: **fixed** (lazy import, every CI call is `uv run` from the root).

## Architecture Review
- **Brief:** `.shipwright/planning/iterate/iterate-2026-11-30-f0-followups/architecture_brief.md`
- **Verdicts:** glm=revise · openai=approve
- **Smallest thing that would do (per reviewers):** glm - option B (only name the skipped units); openai - option A.
- **Findings:** glm - the AC rule couples selection to the record format and the tag convention for good (medium); defusedxml vs text check (low, either fine); Card 4/5 add nothing standing (low).
- **Reconciliation:** kept A. Without the rule, every iterate whose criteria are tested in a unit the diff does not reach STOPs at F11 (a hard gap at medium+) and needs a manual full re-run (25-45 min) - the hint only explains the stop. The coupling is to two formats the repo already treats as contracts (`ac-record.jsonl` is read by F11, tags by the traceability collector); a format change breaks the rule loudly (unreadable record -> every unit runs), never silently narrows, and the real-record test pins the boundary. The internal architecture reviewer and openai chose A.

## Code Review Cascade
- **spec-reviewer (opus):** PASS. One stale sentence (Card 3) corrected; a stray `import pytest` inside the lease probe script removed.
- **code-reviewer (opus):** approve with 7 findings, all fixed: a wiring test for the diff-coverage hint through `_finish_locked` (incl. pass and source-drift cases); the AC units are added AFTER the unclaimed-units fallback (an inert-only diff with a record no longer narrows; test); no hint on a source-drift failure; run-id allowlist (`C:x` refused; test); `record_acs` docstring states it is stricter than `lib.ac_record`; unused `stderr` parameter dropped; docs/comment say every `SHIPWRIGHT_F0_*` is stripped.
- **doubt-reviewer (opus):** two doubts, both fixed: with no `unclaimed_units` configured, an inert-only diff plus a record narrowed a full run to the AC units - the full-run fallback is now decided from the diff alone before rule 6 (test); the boundary test no longer reads another run's record but one written by `lib.ac_record.append_record` (frozen + superseded). Lease sizing, env strip, the rewritten tests and defusedxml held under attack.
- **External code review (openai=revise, glm=revise):** uv.lock "missing" - it was only left out of the review diff (it is in the change); adjacent string-literal tags (`"FR-09.01/" "AC02"`) not resolved - **disclosed**, no tag in the repo is written that way; AC-less record items ignored rather than raising - **disclosed**, 39 such items exist in real records (no-AC decisions), raising would turn real records unreadable; F11 note wiring - **fixed** (`check_cross_layer_coverage` test); glm: `SHIPWRIGHT_F0_MARKS` stripped - **verified**, `_gating.apply_env` sets it after the strip; `evidence_drop` import and corrupt provenance - **verified** (imported; `read_provenance` returns None on bad JSON); `resolve_suite_config` validates unit ids as before (it discovers units itself); probe stderr file name per (run, resource) - no call site reuses one.

## Card 4 - shared/tests measured, split declined
- **Measured on this tree (2026-11-30, main 2cfa85235 + this run's small edits, 24-core host, CPU load 7 % and two
  Python processes at start; only this run's short test calls ran alongside):** `shared/tests` at F0's `-n 8`:
  **1489 s wall (24.8 min)**, 15840 passed / 56 skipped, 10515 test-seconds. Before #1148 (card): 1170-1800 s under
  fleet load. Slowest files: `test_golden_trace` 340 test-s, `test_gh_stub` 241, `test_finalization_claims_scenario`
  212. Inside this run's own full F0 (18 units in parallel, 45.0 min): `shared/tests` 1261 s,
  `shipwright-changelog` 1377 s (the critical path there), `integration-tests` 1125 s. It is still on the F0
  critical path whenever it is selected.
- **What a walker split would buy:** the repo-wide walker files (a `*.py`/`*.md`/`*.json` glob plus `plugins`) are 22
  of 1152 test files and **275 of 10515 test-seconds (2.6 %)**. Of 487 non-test plugin `.py` files, 198 reach
  `shared/tests` by NAME anyway; 289 only through the walker rule. **Replaying the selection over the last 100 `main`
  commits** (86 with a code change; finalization artifacts excluded): `shared/tests` is selected for **86/86** with the
  walker rule and **84/86** without it (73/86 are full runs: shared code, repo-wide inputs, the selector itself). A
  split would spare `shared/tests` in about 2 % of real changes, at the cost of a new test root (discovery, the
  repo-root conftest root list, both `ci_groups` maps, CI legs) and of moving 22 files away from the fixtures they use.
- **Decision:** no split; card closed with these numbers. The lever that remains is the speed of the slowest files
  (#1148 already took the cheap ones), not the root layout.

## Card 5 - root causes
- **Lease FIFO test:** the test polled `cpu.state.json` WITHOUT the lease mutex. On Windows `os.replace` onto a file
  another process has open fails (probe: `PermissionError [WinError 5]` while a reader holds the target), so the probe's
  own `_write` raised `HostLeaseError` and the probe died - "timed out waiting for queued run small". Second hazard:
  probes heartbeat every 0.1 s into an unread stderr PIPE (4 KB on Windows) and block once it fills. Fix: stderr to a
  file; wait for the probe's own `waiting:` line (printed after its entry is in the state), read the state under
  `_mutex`; every wait fails AT ONCE when the probe exits early (with its stderr); a 120 s bound only stops a hang.
- **Cache fan-out waiter:** the waiter had a 1.0 s budget while the main thread slept 0.05 s and then completed the
  successor; on a slow runner the budget ran out first ("cache healer owner timed out"). Fix: the hook module's clock
  is frozen for the test (the budget cannot run out), each poll releases a semaphore, the successor completes only
  after three observed polls; same assertions.

## Confidence Calibration
- **Boundaries touched:** the three rows above.
- **Empirical probes run:** Windows `os.replace` onto a read-open file -> `PermissionError` (root cause of the FIFO
  flake, reproduced); `ci_test_groups.py matrix` and `ci_test_groups_windows.py matrix` import and plan from the root
  environment with `defusedxml` (the CI invocation shape); the selection replay over 100 `main` commits (Card 4); the
  real `ac-record.jsonl` of this run drives the selection in this run's own F0 (dogfood).
- **Test Completeness Ledger:** see `iterate_latest.test_completeness` (F5).
- **Confidence-pattern check:** depth - each AC has a happy and a refusal/negative path (AC63: untagged AC and
  unreadable record add nothing, a passing gate gets no hint, another run's provenance gives no note; AC09: two
  hostile prologs). Breadth - the selection change is covered at the unit level (`ac_units`), through `select_units`
  on a real git repo, and end-to-end through `_run_host_leased_suite` (lease width).
