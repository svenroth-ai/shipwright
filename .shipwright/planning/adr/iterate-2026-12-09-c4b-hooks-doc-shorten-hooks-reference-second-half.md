# The second half of the hooks and pipeline reference states what is in force (C4b)

Campaign agent-docs, unit C4b. Sizes, sweeps and corrected statements: `.shipwright/planning/iterate/iterate-2026-12-09-c4b-hooks-doc-shorten/deleted-text-sample.md`.

## Internal Architecture Review

Verdict approve. Low findings: name the headroom rule for the ceiling (done: 3 to 4 percent, recorded with the sizes); search the repository for inbound anchors and pinned phrases (done); no test guards "no dated history", it is checked by review only.

## Internal Plan Review

Three medium findings, all addressed: main merged before the final test run (it did not touch the document); inbound markers, phrases and headings searched and every test file that reads the document run; a sample of deleted passages with a disposition recorded. Low: corrections listed separately (done); one rule date is kept (`agent_doc_shape.CLOSED_FROM`); split checkpoint: the diff is smaller than C4's.

## Architecture Review

Both external reviewers approve.

## External-Plan-Review-Findings

| Finding | Disposition |
|---|---|
| search for inbound links and pins beyond the guide | accepted-and-fixed |
| scan the whole document for leftover history | accepted-and-fixed |
| record sample with disposition, before and after sizes | accepted-and-fixed |
| prove the ceiling test fails on an over-long document | rejected-with-reason: the existing second test case proves it |

## External-Code-Review-Findings

| Finding | Disposition |
|---|---|
| launcher path is bare on Windows, quoted only on POSIX | accepted-and-fixed |
| coverage matrix credited F7 for the iterate event | accepted-and-fixed (F5b) |
| before size missing from the test comment | accepted-and-fixed |
| deletion sample not in the reviewed diff | rejected-with-reason: it is in the run folder |
| `spec_impact_unclassified` and the F11 error arm are new claims | rejected-with-reason: both are in `spec_impact_gate.py` and `check_spec_impact_recorded` |
| override cap value is new | rejected-with-reason: `MAX_VALIDATION_OVERRIDES` is 200 in the code |
| drop the 2026-12-14 date | rejected-with-reason: it switches a rule on |
| pin the two headings and the phrase in a test | rejected-with-reason: out of scope; the phrase is already pinned by a changelog test |

## Self-Review

Spec compliance pass; error handling n/a; security pass; test quality pass; performance n/a; naming pass; affected boundaries pass; rules preserved pass (not a proof).

## Confidence Calibration

Boundary: text readers of the document. Probes: (1) every test file that reads it: one finding (a pinned retention phrase), fixed; (2) heading anchors and inbound links: two stale guide anchors, fixed; (3) every script, workflow, check and constant named in the new half exists in the repository: no finding; (4) full local test run: no finding.
