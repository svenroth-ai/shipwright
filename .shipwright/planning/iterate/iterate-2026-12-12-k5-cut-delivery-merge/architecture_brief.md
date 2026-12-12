# Architecture brief: Ownership of finished-change delivery

## The problem

A change can pass independent checks and still not merge. A pending change can also be out of date without the shared branch being broken. The catalog needs to distinguish those three cases.

## Ownership of the existing promises

- FR-01.17 owns performing independent tests, lint, security scans, code analysis and automatic review on the code host before merge. A machine-local pass does not substitute for those results.
- FR-01.19 owns diagnosing, attributing and repairing a broken shared branch after merge, with the recorded failed checks and the constraints on repairs.
- FR-01.30 owns taking a pending, finished change through delivery. It consumes the host's check results and explains merge or blockage, without running an alternative check. It updates a pending branch without losing landed work, without diagnosing or repairing the shared branch. It stops at merge or at a recorded reason why delivery cannot progress.

AC16 and AC17 explain an observed block and merge state. AC18 protects already-landed work when refreshing a still-pending change. AC21, AC22 and AC24 govern delivery and merge choices under host and project constraints. AC23 reports the merger and observed checks without executing them. AC25 delivers the exact refreshed and rechecked change without substituting for verification. AC43 keeps an unattended change progressing until delivery or a recorded stop; it does not implement checks or repair a merged branch. None belongs to the independent checks or post-merge recovery owner.

## Smallest change

Use one new entry in the existing catalog, under CAP-02; add it to existing SCN-01 and SCN-07 without replacing their current owners. Keep each criterion's full wording, number and test identities. Append the nine move records; preserve confirmed intent and existing runtime behavior. No new process, component, configuration or merge authority is introduced.

## Alternatives

Keeping all three under a single requirement hides the delivery boundary. Neither FR-01.17 nor FR-01.19 covers delivery as its own outcome, so extending either would conflate distinct promises. The ongoing-change requirement keeps its other existing promises.
