# The hooks and pipeline reference states what is in force

Unit C4 of campaign agent-docs: the first half of `docs/hooks-and-pipeline.md` (up to `## Codex Plugin Bundle`). Size 784,359 to 593,098 bytes; this unit's half about 386,800 to 195,500. The second half is unit C4b, which also lowers the ceiling (620,000 for now). Review of deleted text: `.shipwright/planning/iterate/iterate-2026-12-08-c4-hooks-doc-shorten/deleted-text-sample.md`.

## Internal Architecture Review

Approve. Three points: the bloat gate as an alternative (rejected: it does not measure plain docs), headroom and a failure message that names the remedy (done), a visible interim value (done: test comment).

## Architecture Review

External: GLM approve, GPT approve.

## Internal Plan Review

| Finding | Outcome |
|---|---|
| Section names quoted in code | fixed: one stale name in `conversion_baseline.py` |
| 600,000 leaves little headroom | fixed: 620,000 |
| Main may edit the document meanwhile | main merged before the final test run; no edit of the document arrived |
| No test against history returning | rejected: the ceiling is the agreed mechanism |
| State before and after sizes | fixed |
| Keep test-count lines | no action: the removal tooling compares against its own base |

## External Plan Review Findings

| Finding | Outcome |
|---|---|
| Ceiling set before measuring | fixed: set from the measured size |
| Anchors and the frozen phrase | checked: links resolve, phrase verbatim |
| Identifier check misses changed meaning | accepted: side-by-side reading added |

## External Code Review Findings

| Finding | Outcome |
|---|---|
| Stop guard lost "merged after the run started" | fixed |
| Rollout marker left in the range | fixed |
| Sample not in the reviewed diff | rejected: it is a file of this run directory |
| Edits past the split boundary | rejected: the second half is byte-identical to the base |
| Renamed headings may break pointers | checked: pinning tests and links pass |
| Line-ending test could be stricter | rejected: optional |

## Confidence Calibration

Probes: tests that read the document (pass); links into it (resolve); identifier loss (one finding, fixed); external review reading (one lost condition, fixed); numeric limits lost (none in force); anchors again after the fixes (none). The remaining risk is a shortened condition that no probe sees; the independent review before merge should look for it.

## Self-Review

Eight items: six pass, two not applicable.
