# Test Evidence Report

Generated: 2026-12-30T11:24:17.827705+00:00
Source-State: run=iterate-2026-12-30-stale-plugin-mirrors base=51f19d1f687f release=v0.40.0
Consistency-audit: Audit for release v0.40.0 (base 51f19d1), ran 2026-12-30: 0 open findings; on demand: last run 2026-07-28 (155 days earlier) — FAIL

## Summary

| Metric | Value |
|--------|-------|
| Total test checkpoints | 1135 |
| Total unit tests (latest full suite) | 34356/34464 (2026-12-25) |
| New tests from iterations | +307 |

## Per-Requirement Drill-down

Status words: Tested · Failing (the latest run recorded failed tests) · Needs re-verification (behaviour changed since the last test run) · Never verified · Work recorded, no test run · Tested, but <gap> (a required test layer has no tagged or no passing test) · Open finding (links the inbox card).

One row per requirement. *Tests passing* is `passed/total` of the latest run that executed tests (`(diff run)`: only part of the tests ran); the layer columns come from the traceability manifest, read exactly as the RTM status reads it (`ok` = a passing test is recorded, `tagged, not run` = tests exist but no result is recorded, `none tagged` = a required layer without a tagged test, `failed` = a recorded failure, `n/a` = layer not required, `—` = unknown). *Events* links to the requirement's row in the [RTM](traceability-matrix.md).

| Requirement | Status | Tests passing | Result | Unit | Integration | E2E | Events | Last verified |
|-------------|--------|---------------|--------|------|-------------|-----|--------|---------------|
| FR-01.01 End-to-end delivery pipeline | Tested | 19538/19606 | PASS (68 skipped) | tagged, not run | tagged, not run | n/a | [43](traceability-matrix.md#rtm-fr-0101) | 2026-12-06 ([iter](traceability-matrix.md#evt-050ab19b32f84b41)) |
| FR-01.02 Project decomposition into scoped units | Tested | 17264/17323 | PASS (59 skipped) | tagged, not run | n/a | n/a | [18](traceability-matrix.md#rtm-fr-0102) | 2026-12-05 ([iter](traceability-matrix.md#evt-e1b9768645ea46b6)) |
| FR-01.03 Implementation planning with independent review | Tested | 25593/25701 | PASS (108 skipped) | tagged, not run | n/a | n/a | [15](traceability-matrix.md#rtm-fr-0103) | 2026-11-11 ([iter](traceability-matrix.md#evt-c18bcb5a57a242b9)) |
| FR-01.04 Mockups from requirements | Tested, but no end-to-end test tagged to it | 17264/17323 | PASS (59 skipped) | tagged, not run | tagged, not run | none tagged | [19](traceability-matrix.md#rtm-fr-0104) | 2026-12-05 ([iter](traceability-matrix.md#evt-e1b9768645ea46b6)) |
| FR-01.05 Test-driven build of planned sections | Tested | 18419/18465 (diff run) | PASS (46 skipped) | tagged, not run | tagged, not run | n/a | [19](traceability-matrix.md#rtm-fr-0105) | 2026-12-09 ([iter](traceability-matrix.md#evt-d017d42ddc4a47da)) |
| FR-01.06 Multi-level project testing | Tested | 32492/32588 | PASS (96 skipped) | tagged, not run | tagged, not run | n/a | [25](traceability-matrix.md#rtm-fr-0106) | 2026-12-08 ([iter](traceability-matrix.md#evt-374c93657d3444ac)) |
| FR-01.07 Security scanning and remediation | Tested | 46/46 | PASS | tagged, not run | n/a | n/a | [19](traceability-matrix.md#rtm-fr-0107) | 2026-12-05 ([iter](traceability-matrix.md#evt-49f5112144724cc0)) |
| FR-01.08 Deployment and rollback | Tested | 463/463 | PASS | tagged, not run | n/a | n/a | [12](traceability-matrix.md#rtm-fr-0108) | 2026-10-31 ([iter](traceability-matrix.md#evt-6e3151fd)) |
| FR-01.09 Release notes and changelog | Tested | 33184/33292 (diff run) | PASS (108 skipped) | tagged, not run | tagged, not run | n/a | [51](traceability-matrix.md#rtm-fr-0109) | 2026-12-25 ([iter](traceability-matrix.md#evt-2328b9fb14854a8c)) |
| FR-01.10 Audit-ready compliance evidence | Tested | 34356/34464 | PASS (108 skipped) | tagged, not run | tagged, not run | n/a | [78](traceability-matrix.md#rtm-fr-0110) | 2026-12-25 ([iter](traceability-matrix.md#evt-ea2dd53e940b4a3f)) |
| FR-01.11 Ongoing change at the depth it deserves | Tested | 33169/33275 (diff run) | PASS (106 skipped) | tagged, not run | tagged, not run | n/a | [201](traceability-matrix.md#rtm-fr-0111) | 2026-12-24 ([iter](traceability-matrix.md#evt-2d30ea9132024917)) |
| FR-01.12 Local project preview | Tested, but no end-to-end test tagged to it | 463/463 | PASS | tagged, not run | n/a | none tagged | [9](traceability-matrix.md#rtm-fr-0112) | 2026-10-31 ([iter](traceability-matrix.md#evt-6e3151fd)) |
| FR-01.13 Onboarding an existing codebase | Tested | 32492/32588 | PASS (96 skipped) | tagged, not run | tagged, not run | n/a | [29](traceability-matrix.md#rtm-fr-0113) | 2026-12-08 ([iter](traceability-matrix.md#evt-374c93657d3444ac)) |
| FR-01.14 Triage Inbox | Tested | 32352/32448 | PASS (96 skipped) | tagged, not run | n/a | n/a | [32](traceability-matrix.md#rtm-fr-0114) | 2026-12-07 ([iter](traceability-matrix.md#evt-00a571a52f9849a2)) |
| FR-01.15 Cross-repo output contract | Tested, but no end-to-end test tagged to it | 12433/12433 | PASS | tagged, not run | n/a | none tagged | [4](traceability-matrix.md#rtm-fr-0115) | 2026-09-15 ([iter](traceability-matrix.md#evt-0bf72871)) |
| FR-01.16 Guided requirement elicitation | Tested | 18856/18921 | PASS (65 skipped) | tagged, not run | n/a | n/a | [12](traceability-matrix.md#rtm-fr-0116) | 2026-11-29 ([iter](traceability-matrix.md#evt-50a3e4713ecb4985)) |
| FR-01.17 Independent re-check on the code host | Tested | 33184/33292 (diff run) | PASS (108 skipped) | tagged, not run | n/a | n/a | [17](traceability-matrix.md#rtm-fr-0117) | 2026-12-25 ([iter](traceability-matrix.md#evt-2328b9fb14854a8c)) |
| FR-01.18 /shipwright-grade | Tested | 33223/33319 | PASS (96 skipped) | tagged, not run | n/a | n/a | [28](traceability-matrix.md#rtm-fr-0118) | 2026-12-09 ([iter](traceability-matrix.md#evt-8d547bff62284c1a)) |
| FR-01.19 Recovery of a broken shared branch | Tested | 32872/32968 (diff run) | PASS (96 skipped) | tagged, not run | n/a | n/a | [4](traceability-matrix.md#rtm-fr-0119) | 2026-12-09 ([iter](traceability-matrix.md#evt-f637e6df95de4879)) |
| FR-01.20 Context-Cost Meter | Tested | 32990/33086 | PASS (96 skipped) | tagged, not run | n/a | n/a | [3](traceability-matrix.md#rtm-fr-0120) | 2026-12-08 ([iter](traceability-matrix.md#evt-2d722ce1ec4a4fb0)) |
| FR-01.21 Codex Plugin Distribution | Tested, but no end-to-end test tagged to it | 33227/33323 | PASS (96 skipped) | tagged, not run | n/a | none tagged | [3](traceability-matrix.md#rtm-fr-0121) | 2026-12-09 ([iter](traceability-matrix.md#evt-655dbfdce3e546a2)) |
| FR-01.22 Operator reminders | Tested | 15207/15266 | PASS (59 skipped) | tagged, not run | n/a | n/a | [1](traceability-matrix.md#rtm-fr-0122) | 2026-11-21 ([iter](traceability-matrix.md#evt-88cd0d3182234b44)) |
| FR-01.23 Install with a built-in setup check | Tested | 19538/19606 | PASS (68 skipped) | tagged, not run | n/a | n/a | [1](traceability-matrix.md#rtm-fr-0123) | 2026-12-06 ([iter](traceability-matrix.md#evt-050ab19b32f84b41)) |
| FR-01.24 Update the marketplace install | Tested | 20720/20801 (diff run) | PASS (81 skipped) | tagged, not run | n/a | n/a | [1](traceability-matrix.md#rtm-fr-0124) | 2026-12-30 ([iter](traceability-matrix.md#evt-8165bb3e1e0e4e3d)) |
| FR-01.25 Technology profile selection | Never verified | — | — | tagged, not run | n/a | n/a | 0 | — |
| FR-01.26 Architecture rules per technology profile | Never verified | — | — | tagged, not run | n/a | n/a | 0 | — |
| FR-01.27 Deterministic-first plugin conversion | Never verified | — | — | tagged, not run | n/a | n/a | 0 | — |
| FR-01.28 Run unattended campaigns | Tested | 34145/34252 | PASS (107 skipped) | tagged, not run | tagged, not run | n/a | [2](traceability-matrix.md#rtm-fr-0128) | 2026-12-16 ([iter](traceability-matrix.md#evt-41253d47528d4e2b)) |
| FR-01.29 Independent review of ongoing changes | Tested | 34333/34441 | PASS (108 skipped) | tagged, not run | n/a | n/a | [5](traceability-matrix.md#rtm-fr-0129) | 2026-12-25 ([iter](traceability-matrix.md#evt-845180ef89da4c0e)) |
| FR-01.30 Deliver finished changes | Never verified | — | — | tagged, not run | n/a | n/a | 0 | — |
| FR-01.31 Verify ongoing changes with local tests | Never verified | — | — | tagged, not run | tagged, not run | n/a | 0 | — |
| FR-01.32 Curate decision records and agent guidance | Tested | 120/120 | PASS | tagged, not run | n/a | n/a | [1](traceability-matrix.md#rtm-fr-0132) | 2026-12-30 ([iter](traceability-matrix.md#evt-37fcfab199b147e4)) |
| FR-01.33 Apply project quality controls | Never verified | — | — | tagged, not run | tagged, not run | n/a | 0 | — |

## Full Suite Runs

_Synthesized from per-iterate **unit** results of the full-suite runs (diff-selected runs and runs below half of the largest recorded run are left out) — Integration / pgTAP / E2E / Smoke read `—` because no `test_run` events (the only source of a full layer breakdown) are recorded; an empty column means the breakdown is unavailable, not that a layer failed._

| Run | Trigger | Unit | Integration | pgTAP | E2E | Smoke | Date |
|-----|---------|------|-------------|-------|-----|-------|------|
| 1 | iterate | 33075/33171 | — | — | — | — | 2026-12-09 |
| 2 | iterate | 33098/33194 | — | — | — | — | 2026-12-09 |
| 3 | iterate | 33127/33223 | — | — | — | — | 2026-12-09 |
| 4 | iterate | 33148/33244 | — | — | — | — | 2026-12-09 |
| 5 | iterate | 33148/33244 | — | — | — | — | 2026-12-09 |
| 6 | iterate | 33176/33272 | — | — | — | — | 2026-12-09 |
| 7 | iterate | 33223/33319 | — | — | — | — | 2026-12-09 |
| 8 | iterate | 33227/33323 | — | — | — | — | 2026-12-09 |
| 9 | iterate | 33503/33599 | — | — | — | — | 2026-12-09 |
| 10 | iterate | 33557/33653 | — | — | — | — | 2026-12-09 |
| 11 | iterate | 33532/33628 | — | — | — | — | 2026-12-09 |
| 12 | iterate | 33634/33730 | — | — | — | — | 2026-12-10 |
| 13 | iterate | 33659/33755 | — | — | — | — | 2026-12-10 |
| 14 | iterate | 33670/33767 | — | — | — | — | 2026-12-10 |
| 15 | iterate | 33700/33799 | — | — | — | — | 2026-12-11 |
| 16 | iterate | 33701/33808 | — | — | — | — | 2026-12-11 |
| 17 | iterate | 33840/33947 | — | — | — | — | 2026-12-12 |
| 18 | iterate | 33851/33958 | — | — | — | — | 2026-12-12 |
| 19 | iterate | 33851/33958 | — | — | — | — | 2026-12-12 |
| 20 | iterate | 33914/34021 | — | — | — | — | 2026-12-13 |
| 21 | iterate | 34049/34156 | — | — | — | — | 2026-12-15 |
| 22 | iterate | 33972/34079 | — | — | — | — | 2026-12-15 |
| 23 | iterate | 34089/34196 | — | — | — | — | 2026-12-15 |
| 24 | iterate | 34145/34252 | — | — | — | — | 2026-12-16 |
| 25 | iterate | 34182/34289 | — | — | — | — | 2026-12-22 |
| 26 | iterate | 34203/34310 | — | — | — | — | 2026-12-23 |
| 27 | iterate | 34240/34347 | — | — | — | — | 2026-12-24 |
| 28 | iterate | 34305/34413 | — | — | — | — | 2026-12-25 |
| 29 | iterate | 34333/34441 | — | — | — | — | 2026-12-25 |
| 30 | iterate | 34356/34464 | — | — | — | — | 2026-12-25 |

## Code Review Evidence

| Event | Review Type | Findings | Fixed | Status |
|-------|------------|----------|-------|--------|
| B8: shared/contracts/* cross-plugin contracts (compliance + iterate); adopt-bridge + boundary_coverage_report refactor | external-iterate-review | 12 | 12 | PASS |
| Add .shipwright/triage.outbox.jsonl gitignored buffer; route 3 background producers via should_route_to_outbox; two-pass ts-primary union reader; tracked-only GC. ADR-100 bloat exception. | external-plan+external-code | 18 | 18 | PASS |
| evt-b9b5ddf2 | external-plan+code | 16 | 4 | OPEN |
| Real non-mocked empirical harness over the real D2 code + real git: 200 thread + 40 cross-process concurrency trials (multiset zero-loss/zero-dup), abandoned-branch e2e, exactly-once after a real merge, no main pollution; pytest_sessionfinish fails a partial gate. GATE PASS (all 5 methods). | plan+code | 20 | 8 | OPEN |

