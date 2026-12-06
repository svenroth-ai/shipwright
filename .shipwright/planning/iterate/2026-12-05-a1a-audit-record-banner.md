# Iterate Spec: a1a-audit-record-banner

- **Run ID:** iterate-2026-12-05-a1a-audit-record-banner
- **Type:** change (campaign `agent-docs`, unit A1a)
- **Complexity:** medium (re-checked at Step 3.4)
- **Reaches customers:** yes. The compliance banner in a consumer's documents, and the release path: a release no longer stops on an audit.
- **Source:** `.shipwright/planning/campaigns/2026-12-02-agent-docs-BRIEF.md` section 2 unit A1a, decisions 6c-1 and 2.

## Goal
Compliance documents say "cross-check last ran 2026-07-28 FAIL" forever, because no automatic audit records itself. The release audit gets its own record and slot, the banner names the audit of the most recent release that has one (the audit runs after the release commit, so a release's own documents carry the previous release's audit until the next release; running it before the commit is A1b, which removes this carry-over bridge), and a failed, incomplete or mismatching audit never stops a tag.

## Design
1. `shared/scripts/lib/release_audit_record.py` (new): record shape `{kind, release, base_commit, ran_at, scope, verdict, open_findings, checks, verified}`, `build` (outcome: verified / audit_failed / incomplete / mismatch), tolerant `parse`, `load`, atomic `write`, `promote` (local record to committed slot when newer), `line` (banner sentence).
2. Two files: the gitignored local record `.shipwright/runtime/release_audit.json` (written post-commit) and the committed slot `.shipwright/compliance/release-audit.json` (`{"last_release_audit": ...}`, decision 6c-1). Not in `REFRESH_SET`, not a derived snapshot. `last_audit` / `last_full_audit` stay on-demand only.
3. `shared/scripts/tools/release_audit_flow.py` (new): the audit step moved out of `refresh_compliance_docs.py` (which is at its cap): runs the audit, builds and writes the local record, writes one card per release and outcome when not verified, never blocks. `promote` (before regeneration), `stage_record` (stage + `evidence_pathspec`, release) and `record_bytes` (the slot's bytes for the `--pr` refresh) are the producers' half.
4. `refresh_compliance_docs.py`: calls the flow; `--verify-commit` exits 0 whenever the stamp verifies (only `unstamped_in_commit` stops); `--expect-open-ids` (for A1b's pre-commit set); `--stage` and `--pr` both promote before they render; `--stage` stages the record and names it in `evidence_pathspec`, `--pr` hands `record_bytes` to `compliance_delivery.deliver_pr(extra=...)`, which writes it on the fresh branch, adds it with `git add -f` and commits it with the seven documents.
5. `release_audit_summary.py`: the summary also carries failing check ids, status counts and the coverage verdict.
6. `_audit_disclosure_render.py`: the `Consistency-audit:` line and the dashboard section lead with "Audit for release vX (base abc1234): N open findings[, unverified]"; on-demand runs are a second clause; no release record renders as before; a damaged one reads "unreadable", never "never run".
7. `docs/hooks-and-pipeline.md`: release audit paragraph and write-matrix row.

## Acceptance Criteria
- [ ] AC1: A failed, an incomplete and a mismatching release audit each exit 0 (the tag follows), leave one triage card and `verified: false`.
- [ ] AC2: An on-demand audit run never changes the release slot; the release slot is a file of its own.
- [ ] AC3: Old records without the new keys still render; a damaged one is "unreadable", not "never run".
- [ ] AC4: A fresh clone after the next release or documents-only `--pr` refresh commit reads the unverified state. Scope: the local record exists only in the main checkout that cut the release, and it is carried only once the tag's commit is on `origin/<default>` (a release whose PR is open or closed unmerged never counts; the ref is read as this clone last saw it, `push-tag` does not refresh it, a default branch other than `main` needs `origin/HEAD` set, and a skipped record is lost, not delayed) and the release's tag marks the audited base commit, or the merge commit `push-tag` moved it onto, proved by `release_state.json` (`commit` = the audited commit, `published_commit` = the tag's commit) or by the annotated tag's own message `Release vN (<via> merge of the release commit <sha>)`, which survives a deleted per-session worktree; an aborted, re-cut or rewritten release (any other tag state) is skipped, fail-safe; another clone or machine that cuts the next release carries nothing, and a failed local write only prints "record not written".
- [ ] AC5: The banner names the release and its base commit first, so it cannot be mistaken for the current release's, and shows on-demand runs second.
- [ ] AC6: `--expect-open-ids` is inert when absent (no comparison, no mismatch); it only feeds A1b's pre-commit set.

## Spec Impact
- **Classification:** modify
- **MODIFY:** FR-01.10 AC07: the documents name the audit of their own release; a release goes out whatever the audit found.
- **ADD / REMOVE:** none

## Affected Boundaries
| Producer (writes) | Consumer (reads) | Format |
|---|---|---|
| `release_audit_flow.run` -> runtime record; `release_audit_flow.stage_record` (release) and `release_audit_flow.record_bytes` -> `compliance_delivery.deliver_pr(extra=...)` (`--pr` refresh) -> committed slot | `_audit_disclosure_render` (banner), `release_audit_record.promote` | JSON `{"last_release_audit": {...}}` |
| `audit_compliance_lifecycle.py --summary-out` (`release_audit_summary.write`) | `release_audit_flow.run` (`read`) | JSON summary |

## Review dispositions
- External architecture review (openai, low): keep the pending result in `release_state.json` instead of its own file: rejected, `commit-and-tag` rewrites that file whole after the tag and the release guard trusts it; a stale key from an earlier release could survive a failed write.
- Plan reviews: timing tension (post-commit audit) accepted, wording changed above; bookkeeping errors after a verified stamp never raise (wrapped); promote compares `ran_at` (one comparison) and a damaged committed slot is replaced, a damaged local record is never promoted; a leftover record of an aborted release is truthful (names its release and base commit).

## Card routing

The release-audit card goes through `triage.should_route_to_outbox`, exactly as the audit's own advisory findings did before this change (`release_close.ADVISORY` already tolerates a tracked `triage.jsonl` change): the outbox on the default branch, the tracked per-tree log on a release branch. No new dirty-tree behaviour was introduced.

## Out of Scope
Running the audit before the release commit and the `candidate` scope (A1b). Carrying the record through iterate finalize: an iterate commits no compliance evidence (derived snapshots are forbidden to an iterate), so the brief's premise for it does not hold and a person should correct the brief. The documents-only `--pr` path IS carried (`deliver_pr(extra=...)`).
