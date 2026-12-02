# A hand release does not start over a running automatic release

Run `iterate-2026-12-02-u9-q3-refuse-concurrent-release` (campaign dfp-changelog-followups, U9, Q3). Spec: `.shipwright/planning/iterate/campaigns/dfp-changelog-followups/sub-iterates/U9-q3-refuse-concurrent-release.md`.

## Decision

`release.py prepare` in standalone mode reads the stored run state before anything runs. It stops `automatic_release_in_progress` (exit 1, nothing written, no tool beyond the mode check run) while a pipeline or autonomous release is in progress: waiting for its PR merge or PR closed unmerged (any age), else not ended (`release_ended`) and younger than 48 h. `--take-over-release` starts a new release (own run id, date, baseline) and records `took_over`. `close-phase` (a passed, non-waiting pass) writes `release_ended: closed`; `cancel` writes `cancelled`; `prepare` writes `prepare_branch` (not `branch`, which the release guard reads as record-event's).

## Architecture Review

Brief: three new state fields, one module, one flag; options A refuse+override, B warn, C do nothing, D lock file. External: glm approve, openai revise (one lifecycle field instead of two). Internal (opus): approve; the override must say what it costs and is an operator's decision. Integrated: one field `release_ended` (closed|cancelled); the refusal text and docs say what the override does. A separate module stayed (tested alone, keeps release_prepare small).

## External-Plan-Review-Findings

| Finding | Severity | Disposition |
|---|---|---|
| Override does not stop the displaced release | high (glm) | rejected-with-reason: the displaced run finds no waiting mark and starts fresh; nothing can stop it from here; the message and docs say so (D150) |
| Failed close-phase keeps `waiting_for_merge` blocking | medium | rejected-with-reason: the message names the state file to delete and the override |
| TOCTOU between check and state write | high/medium | rejected-with-reason: a lock was rejected (D150); same-checkout best-effort is documented |
| Legacy finished states block up to 48 h | medium | accepted (D149) |
| Two flags for one lifecycle (architecture) | medium | accepted-and-fixed: `release_ended` |
| Take-over reuses the old run identity (internal plan review M1) | medium | accepted-and-fixed: `resolve(reuse=False)` |
| Autonomous asker bypasses the guard (internal plan review H1) | high | accepted-and-fixed for pipeline states; the standalone-state case stays (D151) |

## External-Code-Review-Findings

| Finding | Severity | Disposition |
|---|---|---|
| KeyError on a loadable state lacking version/run_id (glm) | low | rejected-with-reason: `load` requires both |
| Autonomous project: person A's standalone release blocks person B (glm) | low | accepted (D151) |
| Autonomous asker over a standalone state passes (openai) | high | accepted limit (D151): the project setting cannot tell the two apart |
| Legacy state without `release_ended` blocks (openai) | medium | accepted (D149) |
| Check and write not atomic (openai) | high | accepted limit (D150) |
| `prepare` wrote `branch`, weakening the release guard (code-reviewer) | high | accepted-and-fixed: own key `prepare_branch` |

## Self-Review

All 8 items pass (record `self`): spec compliance, error handling, security basics, test quality (20 L1 tests plus a prepare-to-prepare round trip), performance, naming and structure (new module 79 lines), affected boundaries (run state producers prepare/close-phase/cancel and the consumer), test hygiene probe.

## Confidence Calibration

Probes: (1) real `release.py prepare` in a scratch git repo against a seeded waiting pipeline state: refused, state bytes unchanged; (2) the same with the override: new run id, `took_over` recorded; hand re-run not blocked (F0.5 cli probe, exit 0). Two consecutive no-finding probes: asymptote reached. Not probed: two prepares started at the same instant (accepted, D150); another worktree of the repository (same-checkout only).
