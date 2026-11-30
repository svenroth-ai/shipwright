Goal: Changelog golden tests copy one template scratch repo per shape per test session instead of building one per test; the golden warm_uv fixture fills uv's cache for every environment the release scenarios run offline.
Reason: Building scratch repos dominates the changelog test time (median 19 s per build vs 0.1 s per copy, measured 2026-11-29), and a changelog test session on a cold uv cache failed at the evidence step (trg-15f0cc94).
Reference: .shipwright/planning/iterate/iterate-2026-11-30-changelog-template-repo.md
AC item: {"confirmed": false, "decided_by": "code", "kind": "exempt"}
AC decisions: [{"ac": "none", "mode": "auto", "answer": "auto", "kind": "exempt", "outcome": "no-observable-change", "answered_via": "none", "decided_by": "code", "confirmed": false}]
