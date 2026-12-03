# Mini-plan: G3 findings disposition (run iterate-2026-12-03-g3-findings-disposition)

Goal: one pinned answer line per finding in a campaign FINDINGS file, the changelog pilot file migrated, and a read-only
check that reports exactly the findings still without an answer (campaign dfp-generator brief, section G3).

## Work breakdown
1. `lib/findings_disposition.py`: pure reader. Finding = table row or bold list item whose id is `D<n>`, `F-<nn>`, `W-<nn>`. Answer = `Disposition: <id>: <value>[; <value>]`, six value shapes. Closed = at least one line and every value well formed.
2. `checks/check_findings_closed.py`: CLI over the reader (`--file`, `--project-root`, `--json`, `--advisory`; exit 0/1/2).
3. `verifiers/findings_closed_check.py`: advisory F11 claim check (warning, strict-exempt), only when the branch changes a FINDINGS file; registered in `CLAIM_CHECKS`, documented in `docs/hooks-and-pipeline.md`.
4. Migrate the pilot file by a one-off script that writes a line only where a campaign record states the answer (follow-up brief section 4, STOP3-REPORT operator decisions, the file's own FIXED/closed/Done wording, git PR numbers). Everything else stays open and is reported.
5. Format written into `docs/plugin-conversion-rules.md` (a new section); the general shared prompt is not touched (customers do not read the monorepo-only report format).
6. Tests (`shared/tests/test_findings_disposition.py`), tagged FR-01.11/AC76; AC76 added to spec.md.

## Alternative approach considered
A separate disposition column in every table, or a sidecar JSON of dispositions. Rejected: bullets (82 findings) have no column, and a sidecar splits the answer from the finding the reader is looking at.

## Out of scope
Deciding the 51 findings that stay open; the generator's final report (G9) that blocks on them.
