Goal: Give project quality controls their own requirement without changing any criterion or test binding.
Reason: Audit evidence documents what happened; commit and deploy gates, consistent test discovery, rule checks and startup notices govern current work.
Reference: K8 campaign specification

## Ownership and acceptance

`FR-01.33`, **Apply project quality controls**, is a new CAP-02 requirement with inherited Must priority. `FR-01.10` and SCN-10 stay under CAP-04. No scenario or intent statement is added or changed. The change is accepted when the five unchanged criterion blocks and their links reach the new owner, the residual FR keeps its other criterion blocks, and the collector sees only the expected reassignments.

- **AC15** governs the commit decision using the traceability record, not production of that record. Criterion-level coverage and an inability to measure remain informational.
- **AC16** governs test discovery inputs used both to produce links and to check coverage. It preserves the project override, default fallback with a warning and continued evidence production, and local/merge root parity only when stack selection is committed. The compound criterion moves intact.
- **AC17** ensures the profile checker and constitution register agree on allowed rule classifications. It is a test of the control's integrity, not an evidence inventory or a profile-selection feature.
- **AC28** preserves PowerShell parity for exactly the coverage and deploy security blocks, not a new decision rule or scan.
- **AC30** tells a session about pre-existing phase audit findings at startup, without stopping, reprioritising or asking for an override. Reusing an earlier finding does not make the startup notice audit evidence or a new audit.

FR-01.17 owns the independent host re-check, not the inputs or local decisions that AC15, AC16 and AC28 describe. FR-01.31 owns test selection and execution before an ongoing change can finish; a commit-time decision reads a traceability record rather than running those tests. FR-01.07 owns scanning and remediation, not shell enforcement parity or earlier phase-audit notices. FR-01.25 and FR-01.26 cover profile selection and architecture rule declaration respectively, not the test that prevents the control vocabulary from drifting. Folding into those existing requirements would mix separate outcomes.

## Planning review dispositions

- The internal architecture and plan reviewers accepted the cut. Both flagged wording precision; the new row now names AC16's fallback and committed stack selection condition, and limits AC28 to the two named checks and PowerShell. The criterion text is untouched.
- Both external architecture and both external plan reviewers approved. The architecture suggestion to fold where a genuine home exists was checked against the existing requirements above. Test-location parity and profile rule consistency are the exact AC16 and AC17 text, not additional scope.
- External plan, GLM: the residual FR retains 25 criteria covering evidence production, provenance, freshness, reporting and audit. AC16 is genuinely compound; splitting the promise would violate the constraint to keep its exact text and identity, while its shared discovery outcome gives it one quality-control owner.
- External plan, Opus: the distinct catalogue title and scope are explicit in the adopted spec; catalogue readers represent scenario paths separately, and the existing paths are unchanged. The split tool found no shared-test conflict and used no exception. Current test markers were repointed, while historical records and parser examples were left as records and examples.
- Acceptance for the scope's placeholder is the outcome and conservation check above; the campaign source remains untouched.

## Internal acceptance and code review

- The spec reviewer passed the corrected product. Its advisory divergence is retained: the changed ownership is visible in the catalogue and its regenerated reports, but no existing runtime promise or test assertion changes.
- High, accepted and fixed: the split tool inserted the section beside its source while appending the row. FR-01.33 now follows FR-01.32 immediately before the detached review note; an exact-tree comparison checks the order of rows, headings and anchors.
- Medium, accepted and fixed: configured test roots are inputs for requirement coverage. The row no longer promises that local and merge discovery scan identical sets of folders. The whole AC16 block is unchanged.
- The second code review confirmed both corrections on `1eeeae3bb6a2c572c2a6921f760b21d9c9a283e9`.
- Low, accepted and fixed: the doubt reviewer found that projects with no selected stack use conventional test roots without a warning. The row now limits its warning to a selected stack description that is missing or unreadable; AC16 and runtime remain unchanged. The product pin with this correction is `a75c1e65a461688f5bad555dffb843072ff8c040`.

## External code review dispositions

- High, rejected with evidence: the registry is not a criterion count. `shared/scripts/tools/fr_split.py` `_registry` preserves the source's pre-cut maximum to prevent reuse; FR-01.10 already had AC30 despite its old recorded value of 14. Both registry highs of 30 were verified in the exact product tree.
- Medium, rejected with evidence: the existing FR-01.10 summary only promises evidence and an on-demand cross-check, not shell or coverage enforcement. The remaining 25 criteria still fit that promise.
- Medium, checked and resolved: production collector checks show no live binding was orphaned; the verifier recognizes the five moves and historical records remain unchanged. The code-mode review repeated on the final product with the relevant original contracts supplied; both legs approved. Its optional AC15 summary suggestion is not a missing guarantee: the intact criterion still expressly requires a visible warning when measurement is unavailable.
- The diagnostic verifier also found a real catalogue hygiene defect and F0 found a stale ordered priority expectation. These were fixed in `27c136acbfedf9cf2337559d9a4bebc5cd3fd161`: the row uses non-implementation wording for shell parity, and the parser test now pins the appended row to the inherited Must priority.

## Empirical checks

The split tool passed both the dry-run checks and the transactional manifest check. The production collector compared the exact base and corrected Git trees, retaining all 497 complete criterion blocks, 6,273 criterion links (36 repointed), and 3,999 independent bare links. The same comparison checked scenarios and confirmed intent, the standalone review note, previous move rows, ordered catalogue rows and anchors, and all existing registry highs. The old and new registry highs are 30. No component, contract or permission changed, so the architecture and pipeline documentation stay unchanged.

AC item: {"confirmed": false, "decided_by": "code", "kind": "exempt"}
AC decisions: [{"ac": "none", "mode": "auto", "answer": "auto", "kind": "exempt", "outcome": "no-observable-change", "answered_via": "none", "decided_by": "code", "confirmed": false}]
