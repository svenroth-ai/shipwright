# The architecture document states what holds now (agent-docs B2)

Run: iterate-2026-12-07-b2-distil-architecture. Ledger (one line per removed bullet):
`../iterate/iterate-2026-12-07-b2-distil-architecture/disposition-ledger.jsonl`.

## What happened to the 375 history bullets

| Decided by | Disposition | Count |
|---|---|---|
| code (pre-pass) | delete | 30 |
| model | delete | 325 |
| model | rule (16 distinct rules) | 20 |
| model | check, constitution | 0 |

The brief counted 328; the list had grown to 360 entries, plus 7 in a stray list at the top of the file and 8
between current-state sections. Of the 30 code deletes, 27 are a numbered bullet repeating a run's own bullet
and 3 have a superseded or deprecated decision; all 30 were read once by the author. A `delete` row with
`absorbed_in` means the fact is still true and now lives in the named section.

Check, from the repository root:
`uv run scripts/distil_agent_doc.py check --ledger <ledger> --base 466014292`

Judging took 9 batches of at most 40 bullets, read by the unit's own model; no subagent classified, nothing
was sent outside for it.

## Readers of the removed list

- `lib/doc_bullets`, `lib/architecture_doc`, `agent_doc_budget`, `agent_doc_shape` and Group F read an absent
  section as empty; the section gates are retired in B4, not here.
- Three unaggregated drops were documented only by a removed bullet (g10b-harness-generic-loader, g12-panel,
  u8c-pipeline-harness). Each got an applied record under `decision-drops/routing/`; the release sweep removes it
  once the drop is aggregated (tested).
- WebUI `server/src/core/mission-context/doc-updates.ts` was run read-only against the new file: a removed run
  returns no entry and no unreadable flag, a waiting note still shows as pending. WebUI end-to-end tests were
  not run.

## Not done here

Convention Updates and Learnings (B3, B4). The 27 waiting inbox notes (11 for architecture) stay for a release to answer.
The two `scripts/distil_*.py` files are for B2-B4; B4 should remove them together with their test.

## Architecture Review

External: glm `approve`, openai `revise`. Internal architecture reviewer: `approve`. No reject.

## External-Code-Review-Findings (plan and code passes: all four voices `revise`)

| Finding | Disposition |
|---|---|
| `strip` rewrote the document before the records existed | accepted-and-fixed (records first, retry tested) |
| A qualified path counted as present when only its file name existed | accepted-and-fixed |
| Names under `.shipwright/` kept a removed symbol alive | accepted-and-fixed |
| ADR id pattern too narrow | accepted-and-fixed |
| Nothing checked that cited decisions are still in force | accepted-and-fixed (`check --base` and a repository test) |
| `check`/`constitution` rows could never pass `check --base` (B3/B4) | accepted-and-fixed |
| A drop of the other document could get a record (B3) | accepted-and-fixed |
| Two ledger reasons called live gates dead | accepted-and-fixed |
| CI list contradicted the Reviews section on the PR review workflows | accepted-and-fixed |
| WebUI reader has no test here | rejected-with-reason: other repository, manual read-only run above, stated as manual |
| Ledger and document missing from the reviewed diff | rejected-with-reason: left out of the payload on purpose, both are committed |
| One-off script should not carry tests | rejected-with-reason: the unit requires them, B3 and B4 reuse it |
| Drop the `strip` command, merge verdicts incrementally | rejected-with-reason: all-or-nothing keeps the ledger consistent |
| `shared/scripts/lib/artifact_paths.py` comment still cites the stubbed ADR-088 | not changed: a code comment outside this document |

## Self-Review

All seven items pass; record: `self-review-payload.json` in the iterate folder.

## Confidence Calibration

| Probe | Finding |
|---|---|
| Ledger against the base document (`check --base`) | none, 375 rows, one disposition each |
| Release routing on a copy of the real inbox | none, the three records stay while the drops are open |
| Tightened pre-pass re-run on the base commit | none, the same 30 code deletes |

Not probed: WebUI end-to-end tests; whether each of the 325 judged deletes is right (sampled by the plan reviewer).
