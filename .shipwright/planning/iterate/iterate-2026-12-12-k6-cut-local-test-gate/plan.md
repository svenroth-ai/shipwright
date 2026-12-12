Goal: Give local pre-finish test verification one requirement without changing what the product promises or what its tests prove.
Reason: Local verification selects, runs and accounts for tests before a change can be finished; the finish-time tag and compliance checks are separate.
Reference: K6 campaign specification

Use the existing split tool to assign FR-01.31 (next free), CAP-02, and SCN-01 only. The alternative is folding into the pipeline's multi-level testing requirement, which would conflate full project testing with the bounded verification of an ongoing change. Keep the catalog, its append-only move map, tags and fixture expectations in sync without changing runtime.

| Candidate | Decision and ownership |
|---|---|
| AC08, AC09 | Move: local parallel execution and its independent serial parity check. |
| AC41, AC42, AC51 | Keep: finish-time test-tag enforcement and collection rules, not local selection or execution. |
| AC56 | Keep: compliance refresh error reporting, not test evidence or execution. |
| AC57, AC58 | Move: slow groups and diff-driven group selection, with exclusions and full-run fallback. |
| AC59, AC60 | Move: pool admission before timeouts and local host-start health reporting. |
| AC61, AC62 | Move: discard reused results affected by a fix, and request only the capacity selected groups can use. |
| AC63 | Move the entire criterion: recorded criteria widen local test selection; the coverage and finishing messages explain that same selection and its full-run remedy, not a separate finalization policy. |
| AC64 | Move: keep local runner switches out of test subprocesses. |
| AC65, AC66, AC67, AC68 | Move: shared Linux capacity, fairness, release and parity of shard assignment and results. |
| AC103, AC104, AC105 | Move: choose bounded scenario tests, validate the selection inputs and measure the budget with passing tests. |
| AC106, AC107 | Move: the isolated one-sentence scenario test and its time, network and repeatability checks; its stub delivery actions are assertions in a local test, not real delivery rules. |
| AC146 | Move: preserve a result of local Linux-mirror verification when copying back, not the general triage lifecycle. |

Compare all criterion text and numbers, ordered headings and anchors, prior move-map prefix, prior scenario memberships, detached Review note and intent bytes. Use the production F11 collector on exact git base and candidate trees across all configured roots. Remap only the base criterion links listed in the K6 move-map suffix. Then require exact equality of criterion numbers, test IDs, layers and marker sources. Compare bare FR bindings without remapping; fail on any unexpected addition or loss. No inherited gaps are converted into coverage claims. Run F0 and F11 and retain the test receipt at its actual tested commit.

## Review and verification closure

- The split tool allocated FR-01.31 after checking the live catalog, registry and remote base. The move records use AC08 and AC09 as written in the catalog. The archived criteria name no moved-to-kept criterion references, and the collector preserves every binding outside the 20 recorded moves.
- The initial code review found a stale current docstring reference. The fix updates 13 current docstrings without changing synthetic fixtures. The first F0 run identified the missing trailing Must in the exact priority fixture; the fix appends it without changing earlier values. Both internal code review stages passed the corrected diff.
- Both external plan and architecture reviewers approved. The external code reviewers approved the initial full diff. A narrow recheck returned revise because it lacked the catalog and binding context; the corrected full review included both and received both approvals. The request to extend the legacy priority assertion's already long diagnostic is optional: the assertion prints the precise value and length difference, and its position maps to the exact ordered ID assertion immediately above it.
- Confidence checks used the existing catalog parser and the production F11 collector on git blobs at the base and candidate. These check 497 full criterion blocks, 90 preceding move rows, 234 criterion link remaps without loss or unexpected links, and 3,999 unchanged bare links. No new serialized format, runtime component or permission was introduced. Remaining source examples with old IDs are tokenization examples, not live lookups.

AC item: {"confirmed": false, "decided_by": "code", "kind": "exempt"}
AC decisions: [{"ac": "none", "mode": "auto", "answer": "auto", "kind": "exempt", "outcome": "no-observable-change", "answered_via": "none", "decided_by": "code", "confirmed": false}]
