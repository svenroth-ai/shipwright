# Review of deleted text (unit C4b, second half)

Range: `## Codex Plugin Bundle` to the end of `docs/hooks-and-pipeline.md`.

## Sweep (a): sentences with a condition or limit word

1,232 old sentences carry such a word; 1,186 were long enough to score. 335 had low word overlap with every part of the new text; 264 of those did not read as history and were read one by one. Most were rationale, incident history or superseded behaviour. Rules still in force that were missing or too thin were restored.

## Sweep (b): names present before and absent from the whole new document

| Class | Old | Gone | Judgement |
|---|---|---|---|
| file names | 711 | 14 | history, dated documents, a memory note, and functions or files that no longer exist (`rtm_generator.py::_open_triage_by_fr`) |
| environment-variable style names | 97 | 3 | gate-guard internals |
| command flags | 181 | 4 | history or defaults |
| snake_case identifiers | 1,119 | 35 | internal function and test names |
| `check_*` functions | 58 | 1 | `check_architecture_reviewed`, removed from the code |
| exit-code mentions | 20 | 3 | same codes stated in other words |
| requirement ids | 7 | 5 | cited only as the reason for a change |
| backticked spans | 2,999 | 272 | mostly formatting differences (full path became file name), history, ids |

## Sweep (c): who reads and writes what

120 old table rows naming two or more files were compared with the text around the same artifact in the new document. Every file name that moved is still stated in the second half, except `generate_adoption_artifacts.py` (a reason), `convert_configs_to_events.py` (a reason), `rtm_generator.py` / `triage_inbox.md` (stale: the reader is `_rtm_status.py` and links the tracked log).

## Statements that were wrong and are now what the code does

- iterate records `work_completed` at F5b, not "F3.5".
- the release merges with `gh pr merge <url> --<method> --match-head-commit <head> --delete-branch`.
- the required CI job has 13 blocking guards, five mirrored locally, not ten.
- the `Capability` column is filled by project and adopt.
- `resolve_main_repo_root` does not serve the decision-drop resolvers.
- a `spec_impact: none` without justification is an F11 error, and the refusal code list missed `spec_impact_unclassified`.
- campaign internal review arms use the campaign's plan-review tier, not a fixed model.
- the FR change classification is gated, not "read-side only".
- F5c stamps `event_at` for iterate.
- the RTM's open-finding links come from `_rtm_status.py`.

## Limit

These are mechanical and reading checks. They do not prove that no sentence-level rule was shortened away.

## Sizes (UTF-8 bytes with LF line endings, as the ceiling test counts)

| | Before | After |
|---|---|---|
| whole document | 596,309 | 452,085 |
| ceiling | 620,000 | 465,000 |

Headroom rule: the ceiling is set 3 to 4 percent above the measured size.

## Sample of deleted passages and their disposition (old line numbers)

| Old line | Deleted passage (shortened) | Disposition |
|---|---|---|
| 2861 | "the previous version of this section left hook execution under Codex as not yet proven" | history only; the rule (config-layer file only) is under "Codex Hooks Config-Layer Shim" |
| 3037 | an unrecognized tool class denies while armed | rule kept: "Allow/deny matrix" under "Codex Activation Protocol" |
| 3259 | the promotion reverses an inform-only rule on this path | reason only |
| 3795 | the first release after the report change needs `--allow-shrink` | rule kept in general form in the release refresh table |
| 3948 | why a count is used for inline suppressions | reason only; blocking rules and limits kept |
| 3956 | why race cards are not auto-dismissed | rule kept; reason shortened |
| 4015 | grade snapshot history lines are never compacted | rule kept: "Old lines are never compacted" |
| 4639 | the CI failure sample that motivated local diff coverage | history only |
| 4813 | why `spec` once lived under `gates` | history only; the old-record fallback is kept |
| 5205 | C3 once compared file mtime | history only |
| 5216 | build/test/changelog inherit an earlier `SHIPWRIGHT_RUN_ID` | was dropped; restored in "C3 Freshness" |
| 5427 | iterate entry writer "applies 200-entry retention" | phrase a test pins; was reworded, restored |
| 5756 | e2e run 22: 63 uncommitted files | history only |

Kept date: `full-corpus mode from 2026-12-14` is a rule switch (`agent_doc_shape.CLOSED_FROM`), not history.

## Review round 1

The spec review found two wrong statements (release merge command without the PR argument; the change classification rule without `new_frs`) and a set of dropped clauses. All were checked against the code and restored. Claude Code firing every enabled plugin's hooks is already stated in the first half and was not repeated.
