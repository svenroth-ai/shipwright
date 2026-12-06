# Iterate Spec: c2-size-ceiling

- **Run ID:** iterate-2026-12-06-c2-size-ceiling
- **Type:** feature (campaign `agent-docs`, unit C2)
- **Complexity:** small (re-checked at Step 3.4; plan review required because the diff is over 100 lines)
- **Reaches customers:** yes, report only. `shared/config/conventions.json` ships to every project, so it holds the ceiling and a report-only default. Blocking is a per-project override in the project-owned, non-shipping `shipwright_iterate_config.json` (`agent_doc_ceiling.blocking`, resolved through `shipwright_paths`).
- **Source:** `.shipwright/planning/campaigns/2026-12-02-agent-docs-BRIEF.md` section 2 unit C2, decision 6c-7.

## Goal
The docs every agent loads before it works exceed what one Read call returns, and nothing reports it (`conventions.md` 359 KB, `architecture.md` 180 KB, `decision_log_index.md` 142 KB measured on this branch). C2 adds one fixed byte ceiling (80,000 bytes, about 20k tokens at 4 bytes per token; the harness Read limit of about 25k tokens is harness knowledge, not a repo fact, so 80 KB keeps margin), measured by a small tool the iterate context loader calls, which prints "read K of N bytes" for an oversized doc. B4 later switches it to blocking in this repo.

## Design
1. `shared/config/conventions.json` section `agent_doc_ceiling`: `max_bytes` 80000, `blocking` false, `docs` = `conventions.md`, `architecture.md`, `decision_log_index.md` (under `.shipwright/agent_docs/`), `{shared_root}/constitution.md` (measured in the Shipwright installation, not in the project), root `CLAUDE.md`. A missing doc is reported, not an error (a consumer need not have all five).
2. `shared/scripts/lib/agent_doc_ceiling.py` (stdlib; sizes via `stat`, content never read): `load_ceiling` validates the shipped section; `resolve_blocking` takes a forced mode, else the project's `agent_doc_ceiling.blocking` in `shipwright_iterate_config.json`, else the shipped default. A non-boolean override, an unreadable config or a malformed shipped section is an error (exit 2), never a silent default.
3. `shared/scripts/tools/check_agent_doc_ceiling.py`: JSON report with one row per doc (`bytes`, `exceeds`, and `note` "read K of N bytes of PATH - not fully read" when over). Exit 0 report-only (or blocking and all fit), 1 blocking and a doc over, 2 config error. `--blocking` / `--report-only` force a mode for one run.
4. `plugins/shipwright-iterate/skills/iterate/references/context-loading.md` step 1a calls the tool before the docs are read. No SKILL.md changes.
5. This repo stays report-only. B4 sets `agent_doc_ceiling.blocking: true` in this repo's own iterate config after the docs are distilled.
6. `docs/hooks-and-pipeline.md`: paragraph in Context Loading by Phase, new key in the `shipwright_iterate_config.json` row.

## Acceptance Criteria
- [ ] AC111 (FR-01.11): the loader reports each always-loaded doc against one 80,000-byte ceiling and says how much of an oversized one a read covers; report only for every project by default; a project can make an over-ceiling doc fail the check.
- [ ] Done-when of the brief: the report on this branch lists bytes per doc; a synthetic oversize doc fails the blocking mode; the shipped default is report only.

## Spec Impact
- **Classification:** add
- **ADD:** FR-01.11 AC111. **MODIFY / REMOVE:** none.

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `shared/config/conventions.json` section `agent_doc_ceiling` (maintainer) | `lib/agent_doc_ceiling.load_ceiling` | JSON object `{max_bytes:int, blocking:bool, docs:[str]}` |
| the project's `shipwright_iterate_config.json` (operator) | `lib/agent_doc_ceiling.resolve_blocking` | JSON `{"agent_doc_ceiling": {"blocking": bool}}` |

## Measured on this branch (report, not blocking)
| Doc | Bytes (working copy) | Over 80,000 |
|---|---|---|
| `.shipwright/agent_docs/conventions.md` | 359,149 | yes |
| `.shipwright/agent_docs/architecture.md` | 179,757 | yes |
| `.shipwright/agent_docs/decision_log_index.md` | 142,302 | yes |
| `shared/constitution.md` | 15,952 | no |
| `CLAUDE.md` | 13,121 | no |
Working-copy bytes on Windows (CRLF checkout); a Linux checkout is slightly smaller. The brief's 63,870 B for the index is the planned row shape after A2, not today's file.

## Out of Scope
Turning blocking on in this repo (B4). Shrinking any doc (A2, A4, B2-B4). An F11 verifier on the ceiling (B4 decides whether blocking belongs at F11 or only at the loader).

## Review dispositions (plan stage)
Complexity small, diff over 100 lines: external plan review and architecture review ran (GLM approve both; second reviewer revise both, no reject). Internal plan and architecture arms are below their medium threshold.
- "read K of N" claims a measured read (GLM medium, second reviewer medium): accepted-and-fixed. K is the ceiling, labelled an estimate in the note and in the loader step; sizes are working-copy bytes (stated in `conventions.json`, the lib and the loader).
- Loader must act on the exit code (second reviewer medium): accepted-and-fixed. Step 1a states continue on 0, stop on 1, stop on 2.
- Roots, subdirectory, missing shipped config (second reviewer medium): accepted-and-fixed. The tool takes `--project-root` explicitly and finds its own `conventions.json`; tests run it from another directory and with a missing config (exit 2). Absent project config or key falls to the shipped default (test).
- Unmeasurable doc must not pass blocking (second reviewer medium): accepted-and-fixed (`any_unmeasurable`, blocking exits 1).
- Doc list drift between the shipped section and the loader (second reviewer, architecture, medium): accepted-and-fixed in a modified form: a test pins that every shipped doc is named by the loader reference or the skill, rather than passing the loader's paths in (the list must exist in shipped config for a tool-only run).
- "Ship only the report, leave blocking resolution to B4" (GLM, architecture, low): rejected-with-reason. The brief's Done-when for C2 requires a blocking mode that a synthetic oversize doc fails, and B4 switches it on; building it later would put an untested path into the unit that has to prove it.

## Review dispositions (code stage)
External code review (GLM approve, second reviewer revise):
- Check ran after the reads it guards (second reviewer medium): accepted-and-fixed. The step is now 1a, before the first covered read, with a test on the order.
- A non-object shipped section raised a traceback with exit 1 (medium): accepted-and-fixed (config error, exit 2, tested).
- A non-object project block silently meant report only (medium): accepted-and-fixed (error, exit 2, tested).
- A doc path that is not a regular file was reported as missing (GLM low): accepted-and-fixed (unmeasurable row, fails blocking). Shipped file read with `utf-8-sig` (low): accepted-and-fixed. Blocking-run output asserted (low): accepted-and-fixed.
- The internal cascade (spec, code, doubt) is run by the orchestrator at 3f-bis; the rows are recorded `not_run` with `delegated-to-orchestrator`.

## Fix round (code review of 77ae491a2)
- The constitution was measured under `--project-root`, so every customer project reported it missing (medium): fixed. The entry is `{shared_root}/constitution.md`, resolved against the installation; tested on a project without a `shared/` folder.
- A project root that is not a directory is exit 2; an iterate config whose top level is not an object is exit 2; the stat-failure stub is a fixture (low): fixed.
- AC111 wording: "by default" added so the report-only sentence does not contradict the override clause. The AC record has a superseding line; the criterion stays unconfirmed.
