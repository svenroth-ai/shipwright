# Compliance Dashboard

Generated: 2026-12-24T12:45:58.505455+00:00
Source-State: run=iterate-2026-12-24-compliance-regen-timeout base=791b107d4885 release=v0.39.0
Consistency-audit: Audit for release v0.39.0 (base 791b107), ran 2026-12-25: 0 open findings; on demand: last run 2026-07-28 (149 days earlier) — FAIL
Profile: shipwright-monorepo
Scope: library

## Intent Report

> **Grade F (49/100); the cross-check is 149 days old and failed; 3 dimensions show a gap.**

**2 of 10 capabilities have every scenario proven and every requirement tested; 8 need attention. 1 key scenario has no path through any requirement.**

| Capability | Scenarios proven | FRs covered | Open gaps |
|---|---|---|---|
| CAP-01 Build new | 1 of 4 | 5 of 8 | 6 |
| CAP-02 Verify | 1 of 5 | 5 of 9 | 8 |
| CAP-03 Ship | 1 of 1 | 2 of 2 | 0 |
| CAP-04 Prove | 3 of 3 | 3 of 4 | 1 |
| CAP-05 Evolve | 5 of 6 | 4 of 4 | 1 |
| CAP-06 Extend | 0 of 1 | 0 of 1 | 2 |
| CAP-07 Install | 1 of 2 | 1 of 2 | 2 |
| CAP-08 Take over | 1 of 1 | 1 of 1 | 0 |
| CAP-09 Enforce | 0 of 1 | 0 of 2 | 3 |
| CAP-10 Hold the intent | 0 of 0 | 0 of 0 | 1 |

**Needs attention** (5 of 8 shown)

- **CAP-02 Verify**: 4 of 9 requirements not tested (FR-01.15, FR-01.30, FR-01.31, +1 more); 4 scenarios not proven (SCN-01, SCN-02, SCN-07, +1 more)
- **CAP-01 Build new**: 3 of 8 requirements not tested (FR-01.04, FR-01.12, FR-01.25); 3 scenarios not proven (SCN-02, SCN-05, SCN-15)
- **CAP-09 Enforce**: 2 of 2 requirements not tested (FR-01.21, FR-01.27); 1 scenario not proven (SCN-11)
- **CAP-06 Extend**: 1 of 1 requirements not tested (FR-01.26); 1 scenario not proven (SCN-05)
- **CAP-07 Install**: 1 of 2 requirements not tested (FR-01.24); 1 scenario not proven (SCN-17)

<!-- intent-report:page-one-end -->

<details>
<summary>Control verdict and grade dimensions</summary>

## ❌ Control Verdict

> **Out of control — AI changes you can't verify. Capped: security failing (3 open high/critical).**

### Control Grade: **F** (49/100) — Out of control — AI changes you can't verify.

| | Dimension | Signal | Anchor |
|---|-----------|--------|--------|
| ⚠️ | Requirement traceability | 25/33 FRs covered; 1128/1129 changes traced (FR-linked or classified no-FR) | requirement-to-work traceability (ISO/IEC/IEEE 29148) |
| ✅ | Test health | latest full suite 34240/34347 (2026-12-24) | automated tests pass (OpenSSF Scorecard) |
| ✅ | Change traceability | 1128/1129 changes linked to a commit, ADR or test run | change provenance (SLSA) |
| ✅ | Change reconciliation | 0/32 behavior-touched FRs not re-verified | re-verify changed requirements (ISO/IEC/IEEE 12207) |
| ⚠️ | Security | 3 open high/critical | no open high/critical vulns (NIST SSDF) |
| ✅ | Size / maintainability discipline | ratchet delta -1279 lines (net shrink) | no unchecked code-size growth (ISO/IEC 25010) |
| ⚠️ | Dependency hygiene | 7 unresolved / 18 licenses; 0 copyleft | dependency license & risk (OWASP) |

> 📊 **Test-Health · diff-coverage (Control-Grade input · target ≥80%):** not measured this session — per-PR signal; see the CI "Diff coverage" artifact.

Verified from: `shipwright_events.jsonl (1129 events, 2026-05-02 → 2026-12-24)`

_Grade = importance-weighted average over the measurable dimensions (n/a excluded from the denominator), modeled on OpenSSF Scorecard. Age is neutral; only unreconciled change and net growth are control failures. Each Anchor names the open standard the dimension follows — see the guide's Control-Grade dimensions table._


</details>

<details>
<summary>CI security, accepted risks and inline suppressions</summary>

## 🛡️ CI Security (fail-closed gate)

Latest scan: **2026-12-24** · source `security.yml#51591345123` · critical-gate **✅ PASS**

| Severity | Count |
|----------|-------|
| Critical | 0 |
| High | 3 |
| Medium | 14 |
| Low | 0 |

Prompt-injection findings: **21**

**Accepted risks** (`shipwright_accepted_risks.yaml` register):

| ID | Target | Expires | Status | Recorded under |
|----|--------|---------|--------|----------------|
| ar-2026-07-03-gh-owned-mutable-action-tags | semgrep-policy-toggle | 2027-01-03 | active | ADR-271 |
| ar-2026-07-28-brace-expansion-dev-only | trivy-ignore | 2027-01-28 | active | iterate-2026-07-28-security-pyasn1-bump-brace-accept |
| ar-2026-10-24-zod-dev-only | trivy-ignore | 2027-01-24 | active | iterate-2026-10-24-security-zod-accept |

**Inline suppressions** (`# nosemgrep`, anti-ratchet baseline):

| Rule | Sites | Baseline | Recorded under |
|------|-------|----------|----------------|
| `python.lang.compatibility.python36.python36-compatibility-Popen1` | 2 | 2 | iterate-2026-08-05-inline-suppression-ratchet |
| `python.lang.compatibility.python36.python36-compatibility-Popen2` | 2 | 2 | iterate-2026-08-05-inline-suppression-ratchet |
| `python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected` | 6 | 6 | iterate-2026-08-05-inline-suppression-ratchet |
| `python.lang.security.audit.non-literal-import.non-literal-import` | 10 | 10 | iterate-2026-08-05-inline-suppression-ratchet |
| `python.lang.security.audit.subprocess-shell-true.subprocess-shell-true` | 1 | 1 | iterate-2026-08-05-inline-suppression-ratchet |

_Inline suppressions are deliberately **not** tracked in the accepted-risk register: an offline reconciler would have to mirror the scanner's own suppression semantics and would drift, and a re-review date does not fit a permanent false positive at a fixed source site. The control is the anti-ratchet above — the count cannot grow without a recorded decision. This is visibility, **not** per-site review: unlike a register entry, no site here carries an owner or a re-review date._

_Ingested from CI `findings.json` (public-safe: severity counts + gate verdict only — no finding detail). The local `.shipwright/securityreports/` is intentionally **not** used (stale/FP-laden). Open high/critical feed the Control Grade's Security dimension._


</details>

<details>
<summary>Quality indicators, bloat and velocity</summary>

## Quality Indicators

| Metric | Value | Status | Why warn? |
|--------|-------|--------|-----------|
| Pipeline phases completed | n/a (adopted) | INFO |  |
| Work events (iterate) | 1128 changes | INFO |  |
| Recent changes traced to an FR | 30/30 (100%) | INFO | feature vs. maintenance mix — informational, does not affect the Control Grade |
| All unit tests passing | 34240/34347 | WARN | 107/34347 not green in last full suite — see test-evidence.md; +2 change(s) since last full suite |
| Architecture decisions | 969 ADRs | INFO |  |
| Iterate tests passing | 433/487 testable changes tested | WARN | 54 testable change(s) without tests — see the event log (shipwright_events.jsonl) and the traceability matrix |
| Dependencies | 18 packages | INFO |  |
| Copyleft risk | 0 | PASS |  |
| Triage open | 1 open | WARN | 1 actionable item(s) — see ../triage.jsonl |
| Bloat over-limit (grandfathered) | 215 | INFO |  |
| Bloat in allowlist | 304 entries | INFO |  |
| Bloat ratchet delta | -1279 lines | PASS |  |

## Project Velocity

- Iterate: 1128 changes (2026-05-02 → 2026-12-24)
- Last activity: 2026-12-24


</details>

<details>
<summary>Change activity: changes per capability and AI share</summary>

Recorded work events per capability (last 30 days up to 2026-12-24, and all time). An event counts under every capability its requirements belong to.

| Capability | Last 30 days | All time |
|---|---|---|
| CAP-01 Build new | 13 | 91 |
| CAP-02 Verify | 15 | 60 |
| CAP-03 Ship | 20 | 54 |
| CAP-04 Prove | 46 | 104 |
| CAP-05 Evolve | 104 | 233 |
| CAP-06 Extend | 0 | 0 |
| CAP-07 Install | 1 | 1 |
| CAP-08 Take over | 5 | 29 |
| CAP-09 Enforce | 1 | 3 |
| CAP-10 Hold the intent | 0 | 0 |
| Unassigned (no declared capability) | 35 | 642 |

AI share: 1925 of 2100 commits (92%) name Claude as author or co-author; the other commits are human-authored.

Released changes: [CHANGELOG.md](../../CHANGELOG.md); every commit: `git log`.

</details>

<details>
<summary>External LLM review evidence</summary>

## External LLM Review Evidence

| Split | Status | Provider | Findings | Self-review fallback | Reason |
|-------|--------|----------|----------|----------------------|--------|
| 01-adopted | missing | — | 0 | no | — |
| adr | missing | — | 0 | no | — |
| campaigns | missing | — | 0 | no | — |


</details>

## 🔎 Consistency Audit

**Audit for release v0.39.0 (base 791b107), ran 2026-12-25: 0 open findings**

On-demand runs: last run 2026-07-28 (149 days earlier) — FAIL.

_On-demand runs have no schedule and no CI trigger; the release runs its own audit (above)._

## Compliance Artifacts

| Document | Path | Description |
|----------|------|-------------|
| Event Log | [shipwright_events.jsonl](../../shipwright_events.jsonl) | Unified append-only event log |
| Traceability Matrix | [traceability-matrix.md](./traceability-matrix.md) | Requirements → Work Events → Tests |
| Test Evidence | [test-evidence.md](./test-evidence.md) | Per-requirement test drill-down and full-suite runs |
| Commit Change Log | [change-history.md](./change-history.md) | Pointer to the dashboard block Change activity, plus commit and AI counts |
| Decision Log | [decision_log.md](../agent_docs/decision_log.md) | Architecture decisions (ADRs) |
| SBOM | [sbom.md](./sbom.md) | Open-source dependencies + licenses |
| Activity Dashboard | [build_dashboard.md](../agent_docs/build_dashboard.md) | Per-event change history + pipeline status |
| Changelog | [CHANGELOG.md](../../CHANGELOG.md) | Release notes |

---

_Intent report v1, computed by code from `intent.md`, the FR tables' `Capability` column, the `## Scenario paths` tables, each requirement's RTM status, the control-grade dimensions and the committed audit record; machine-readable twin `intent-report.json` (shape `shared/schemas/intent_report.schema.json`). Covered = status Tested in the traceability matrix; a scenario is proven when every requirement on its path is Tested; an open gap is an untested requirement, an unproven scenario, or a capability no scenario passes through. A cross-check older than 30 days is called stale. Page one is everything before the page-one marker, at most 40 lines._

