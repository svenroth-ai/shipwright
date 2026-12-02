# Mini-plan: U8b, the golden replay runs the live merge line (D116)

Run: iterate-2026-12-02-u8b-ac16-replay-repin. Spec: the sub-iterate spec U8b of campaign dfp-changelog-followups. Complexity: medium. No product code changes; only the frozen replay, its pins and its traces.

## Work breakdown

1. Re-pin `pinned_prose/SKILL.md.pin` to the live `SKILL.md`; move the `CITES` line numbers (record-event, push-tag) and add a `merge-ready` citation.
2. CLI driver `merge-pr`: run `release.py merge-ready`, then run the printed line through the same helper the replay uses (`merge_line`).
3. Replay driver `merge-pr`: restate the merge-ready answer (pr view, repo view, method by settings, base-moved check for squash and rebase), then run the pinned line. Both drivers ask the host the same two questions in the same order, so the stub's argv log in every trace is equal.
4. AC16 coverage: two oracle functions, three new scenarios (S2s squash-only host, S2m base moved, S2h request moved after the check), S2a/S2u judge the merge-commit case, two promise tests, promise-list entry rewritten.
5. Remove `UNIT_TESTED_UNTIL_U6`, `check_unit_tested` and the special cases in `test_promises_meta.py` and `test_scenario_index.py`.
6. Traces: regenerate the five moved traces (S2a, S2u, S12a-c) and the three new ones under WSL with `uv` on the scratch PATH; approved deltas citing D116 and U8b, then `golden_lock.py --repin`, which empties `approved_deltas.json`.
7. FINDINGS: D116 closing note, D141 to D146; export `trace.json` regenerated; docs/hooks-and-pipeline.md updated.

## Alternative approach considered (rejected)

Have the replay driver call `release.py merge-ready` itself. Rejected: it needs the run state and release record that only `release.py`'s own steps write, and the replay is the independent restatement of the prose by design.

## Tests

Both drivers must produce the same trace for every scenario (`test_driver_cli.py`); `golden_lock.py --check` exits 0; P8c passes with no exemption.
