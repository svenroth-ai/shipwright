Goal: Give finished-change delivery and merge one catalog owner without changing the promises or their test bindings.
Reason: Delivery consumes the host verdict rather than producing it and ends at merge rather than diagnosing a broken branch afterward. Keep host checks and shared-branch recovery separate.
Reference: K5 campaign specification

Append FR-01.30 after FR-01.29 in the requirements and acceptance-criteria sections. Assign CAP-02 and add FR-01.30 to SCN-01 and SCN-07 only; retain all other memberships and intent bytes. Use strict fr_split to move AC16, AC17, AC18, AC21, AC22, AC23, AC24, AC25 and AC43 from FR-01.11 with one appended map row per criterion. Preserve wording, numbers and test identities. Relocate the existing detached review note outside the criterion sections without editing it.

- AC16 reports an observed delivery block; it neither runs host checks nor diagnoses a merged branch.
- AC17 explains the host's merge state while delivery is waiting; it neither validates the change nor recovers a merged branch.
- AC18 keeps landed work intact while updating a pending change; it neither runs host checks nor repairs anything after merge.
- AC21 chooses the unprotected-branch delivery path using the host verdict; it neither produces that verdict nor repairs the branch.
- AC22 respects protected-branch delivery constraints; it neither configures the independent checks nor acts after merge.
- AC23 reports who performed the merge and the number of host checks; it neither runs those checks nor diagnoses shared-branch health.
- AC24 applies a project preference to the merge request and wait; neither verification nor recovery is its result.
- AC25 delivers exactly the refreshed, rechecked change; verification is a prerequisite, and the branch has not yet received the change.
- AC43 keeps the hands-off change working until delivery or a recorded stop; it consumes checks and merge state without doing independent verification or recovery.

Compare the complete catalog and append-only map, check ordered headings and anchors, update exact live-catalog expectations, and compare test identities, bare links and untagged identities across all configured roots. Search the active text for old slash, dot and spaced references; retain historical and synthetic examples. Run F0 on the candidate. No product code or merge, protection and recovery behavior changes.
AC item: {"confirmed": false, "decided_by": "code", "kind": "exempt"}
AC decisions: [{"ac": "none", "mode": "auto", "answer": "auto", "kind": "exempt", "outcome": "no-observable-change", "answered_via": "none", "decided_by": "code", "confirmed": false}]
