# Iterate Spec: release-audit-visible

- **Run ID:** iterate-2026-12-03-release-audit-visible
- **Type:** change
- **Complexity:** small. One new small library, two tool edits, one test file, one docs paragraph. No exit code changes.
- **Status:** in progress

## Goal
The release audit (`audit_compliance_lifecycle.py --scope release`, spawned by `refresh_compliance_docs.py --verify-commit --release-audit`) exits 0 unless its coverage is incomplete, so a release goes through whatever the audit found (STOP3 report, observation "Audit exit code"). Operator decision 2026-12-03: do **not** block the release; make the findings **visible** so they are not overlooked.

## Design
1. `shared/scripts/lib/release_audit_summary.py`: `summarize(result)` -> `{failing, mirrored, triage}`; `write(path, result)` (best effort, never raises); `read(path)` (None when missing or malformed, a bool is not a count); `line(summary)` (the one stderr line).
2. `audit_compliance_lifecycle.py`: new optional `--summary-out PATH`; after `run()` it writes the record. Output and exit code are unchanged. A file, not stdout, because the caller keeps only the first 1000 characters of the audit's output.
3. `refresh_compliance_docs.py --verify-commit --release-audit`: passes a temp `--summary-out`, reads it, adds `release_compliance_audit.findings_summary` to its JSON, prints one stderr line ("N failing finding(s); M item(s) written to `.shipwright/triage.jsonl` (appended plus amended: the backlog is one rolling bundle). The release is NOT blocked by them"), or says the summary is unavailable (an audit that ran but left no record; the audit tool and refresh sit in the same folder, so they are always the same version). Its own exit code is unchanged.
3a. `plugins/shipwright-changelog/scripts/release.py`: a green `verify-evidence` shows that one stderr line (it printed a command's stderr only on failure, which buried the count in the JSON; found by the doubt review).
4. `docs/hooks-and-pipeline.md`: one paragraph in the compliance lifecycle section.

## Acceptance Criteria
- [ ] AC1: After a release audit ran, the refresh report carries `findings_summary` (failing count, new triage items) and stderr names the count, the triage file and that the release is not blocked; zero failures say so.
- [ ] AC2: The audit's exit code and the refresh exit code are unchanged by findings (failures never block).
- [ ] AC3: A missing, malformed or unwritable summary never breaks the audit or the release; the refresh says the summary is unavailable.

## Spec Impact
NONE: no requirement text changes; FR-01.10 (audit-ready compliance evidence) is the owning requirement and the operator decision is recorded in the ADR.

## Out of Scope
Blocking a release on audit failures (declined by the operator); the merge-scope audit (its result is already read by delivery); the sensitive-path idea for `known_failures` / `ac_coverage_baseline` (not part of this run).
