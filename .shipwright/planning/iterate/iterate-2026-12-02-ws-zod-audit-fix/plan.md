Goal: Bump the perf runner's lighthouse and ws so npm audit is clean
Reason: ws pong memory DoS (CVE-2026-140009, alerts 1530/1531) and zod collection DoS advisories hit the Lighthouse runner dependencies
Reference: triage trg-b2b999b9
Affected ACs: FR-01.06.AC14
AC item: {"ac": "FR-01.06.AC14", "confirmed": false, "decided_by": "code", "files": ["plugins/shipwright-test/scripts/perf/package-lock.json", "plugins/shipwright-test/scripts/perf/package.json"], "kind": "unchanged", "owner_fr": "FR-01.06"}
AC decisions: [{"ac": "FR-01.06.AC14", "mode": "auto", "answer": "auto", "kind": "unchanged", "answered_via": "none", "decided_by": "code", "confirmed": false}]
