"""Group D — FR coverage detectives (event-log + traceability manifest).

Cross-references ``shipwright_events.jsonl`` (and, for D-orphan/D-layer, the TT1
test-traceability manifest) against the project's spec table FRs (via
``drift_parsers.collect_requirements_from_planning``). All checks are detective-only.

- D1 — Spec FR uncovered. Needs a *tested* event (tests.total>0) naming it AND, for an
  explicit/post-rollout FR, a real manifest test link (TT2 hardening, two SEPARATE proofs
  — an untested 0/0 commit or a missing link no longer marks it covered; §2 false-green).
  Severity priority-driven: Must=HIGH, Should=MEDIUM, May=LOW.
- D2 — Stale FR reference: ``affected_frs`` FR-IDs the spec lists neither live nor removed. MEDIUM.
- D3 — Promised FR (``new_frs``) never delivered: no tested mint, and no
  same-event-or-later ``affected_frs``. MEDIUM.
- D4 — Latest covering event landed in a FAILING build. Keys on genuine failures
  (``total - passed - skipped``), not the raw gap — a gap without an explicit
  ``tests.skipped`` count is host-gated skips, not failures. LOW.
- D5 — FEATURE/CHANGE iterate event, no FR linkage, no ``spec_impact=none``. MEDIUM, advisory (AC06).
- D-orphan / D-layer — manifest-driven (see ``_group_d_traceability``): a test tagged with
  a removed/absent FR; an active FR missing an executed-passing test at a required layer.

**Epoch floor (D2 only):** the most recent ``spec_updated`` event is a watermark.
D1 dropped it (BP-1, all-time coverage); D3/D4 are time-invariant.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from scripts.audit import _group_d_empty_state as _empty_state
from scripts.audit import _group_d_promise as _promise
from scripts.audit import _group_d_traceability as _traceability
from scripts.audit._events_read import load_events
from scripts.audit.audit_adapters import (
    SOURCE_DETECTIVE_ONLY,
    Finding,
    load_shared_lib,
)
from scripts.audit.group_i_rows import scan_specs

# Pollution-free import — see group_a.py for the rationale. Loads
# ``shared/scripts/lib/drift_parsers.py`` under a sentinel module name
# without touching the ``lib`` namespace.
drift_parsers = load_shared_lib("drift_parsers")
events_amend = load_shared_lib("events_amend")  # honor event_amended corrections
fr_classification = load_shared_lib("fr_classification")  # D5↔write-gate SSOT parity
_ADVISORY_PREFIX = "advisory — "  # pass + prefix = flagged w/ fix, never fails the audit


# ---------------------------------------------------------------------------
# Suggested-iterate hint
# ---------------------------------------------------------------------------

def _suggest(check_id: str, label: str) -> str:
    return (
        f"/shipwright-iterate --type change "
        f"\"reconcile {check_id} ({label}) "
        f"— see .shipwright/compliance/audit-report.md\""
    )


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------


# Shared with Group B — one event-log read policy, record-boundary aware
# (iterate-2026-07-19-…-readers). ``None`` on absent/unreadable, malformed input
# skipped (the audit must not crash on a bad row), and records that share one
# physical line after a union merge are RECOVERED rather than discarded whole.
_load_events = load_events


def _load_spec_frs(project_root: Path) -> list[drift_parsers.FunctionalRequirement]:
    return drift_parsers.collect_requirements_from_planning(project_root)


# ---------------------------------------------------------------------------
# Epoch floor
# ---------------------------------------------------------------------------


def _watermark_ts(events: Iterable[dict]) -> str | None:
    """Return the highest ``ts`` of any event that carries a non-empty
    ``spec_updated`` field, or ``None`` when no such event exists.

    Comparison is done as plain ISO-8601 strings — the timestamps record_event
    writes are always ``isoformat()`` UTC, so lexical comparison agrees with
    chronological comparison. Tolerant of missing/empty values."""
    best: str | None = None
    for ev in events:
        if not ev.get("spec_updated"):
            continue
        ts = ev.get("ts")
        if not isinstance(ts, str):
            continue
        if best is None or ts > best:
            best = ts
    return best


def _filter_after_watermark(events: list[dict], watermark: str | None) -> list[dict]:
    if watermark is None:
        return events
    return [ev for ev in events if isinstance(ev.get("ts"), str) and ev["ts"] > watermark]


# ---------------------------------------------------------------------------
# D1 — Spec FR uncovered
# ---------------------------------------------------------------------------


_PRIORITY_TO_SEVERITY = {"Must": "HIGH", "Should": "MEDIUM", "May": "LOW"}


def _check_d1(
    spec_frs: list[drift_parsers.FunctionalRequirement],
    events: list[dict] | None,
    project_root: Path,
) -> tuple[str, str, str, list[str]]:
    """Returns (status, severity, detail, evidence)."""
    if not spec_frs:
        return "skip", "LOW", _empty_state.GENERIC, []
    if events is None:
        return "skip", "LOW", "shipwright_events.jsonl not present", []

    work_completed = [ev for ev in events if ev.get("type") == "work_completed"]
    if not work_completed:
        return "skip", "LOW", "no work_completed events recorded", []

    # TT2 hardening (Spec §5 — two SEPARATE proofs, never joined into one false-green):
    # (1) event proof — only a *tested* event (tests.total>0) counts; a 0/0 docs/refactor
    # commit no longer marks an FR covered (§2). (2) link proof — an explicit/post-rollout
    # FR ALSO needs a real manifest test link (refine_d1_covered), provenance-gated (§9).
    covered: set[str] = set()
    for ev in work_completed:
        # isinstance guard: a non-dict ``tests`` in a hand-edited / union-merged
        # log would otherwise raise AttributeError (D4 guards the same way).
        tests = ev.get("tests")
        total = tests.get("total") if isinstance(tests, dict) else None
        if not (isinstance(total, int) and total > 0):
            continue
        # ``new_frs`` counts alongside ``affected_frs``: the change that
        # INTRODUCES an FR most certainly covers it. Reading only the latter
        # made every minted FR invisible, though the writer has always accepted
        # ``new_frs`` alone — a reader/writer mismatch, not missing work. The
        # ``tests.total > 0`` guard above applies to BOTH keys, so TT2 holds.
        for key in ("affected_frs", "new_frs"):
            for fr in ev.get(key, []) or []:
                if isinstance(fr, str):
                    covered.add(fr)
    covered, _d1_note = _traceability.refine_d1_covered(covered, project_root)

    uncovered = [fr for fr in spec_frs if fr.id not in covered]
    if not uncovered:
        return "pass", "LOW", "every spec FR has a covering event" + _d1_note, []

    # Severity = highest priority among uncovered FRs.
    severities = {_PRIORITY_TO_SEVERITY.get(fr.priority, "LOW") for fr in uncovered}
    severity = "HIGH" if "HIGH" in severities else (
        "MEDIUM" if "MEDIUM" in severities else "LOW"
    )

    by_priority = {"Must": [], "Should": [], "May": []}
    for fr in uncovered:
        by_priority.setdefault(fr.priority, []).append(fr.id)
    parts: list[str] = []
    for prio in ("Must", "Should", "May"):
        ids = by_priority.get(prio, [])
        if not ids:
            continue
        head = ", ".join(ids[:3])
        if len(ids) > 3:
            head += f", … (+{len(ids) - 3})"
        parts.append(f"{prio}: {head}")
    detail = "uncovered FRs — " + "; ".join(parts) + _d1_note
    evidence = [f"{fr.id} ({fr.priority}, in {fr.spec_path})" for fr in uncovered]
    return "fail", severity, detail, evidence


# ---------------------------------------------------------------------------
# D2 — Stale FR references in events
# ---------------------------------------------------------------------------


def _check_d2(
    spec_frs: list[drift_parsers.FunctionalRequirement],
    events: list[dict] | None,
    project_root: Path,
) -> tuple[str, str, str, list[str]]:
    if events is None:
        return "skip", "MEDIUM", "shipwright_events.jsonl not present", []

    spec_ids = {fr.id for fr in spec_frs}  # live only: drives the empty-spec skip
    known_ids = spec_ids | {r.id for r in scan_specs(project_root, include_retired=True).rows}  # + retired

    watermark = _watermark_ts(events)
    in_window = _filter_after_watermark(events, watermark)

    # Every event type with ``affected_frs`` is scanned. FV-2 (S6): the empty-spec skip
    # stays on the clean branch, else zero spec FRs (every ref stale) could never fail.
    stale: dict[str, int] = {}
    for ev in in_window:
        for fr in ev.get("affected_frs", []) or []:
            if not isinstance(fr, str) or fr in known_ids:
                continue
            stale[fr] = stale.get(fr, 0) + 1

    if not stale:
        if not spec_ids:
            return _empty_state.empty_requirements_skip(project_root)
        return "pass", "MEDIUM", "every event FR-ref exists in the current spec", []

    detail, evidence = _empty_state.stale_ref_report(stale, known_ids, project_root)
    return "fail", "MEDIUM", detail, evidence


# ---------------------------------------------------------------------------
# D3 — Promised FRs (new_frs) never delivered
# ---------------------------------------------------------------------------


def _check_d3(
    events: list[dict] | None,
) -> tuple[str, str, str, list[str]]:
    """Body lives in :mod:`_group_d_promise`; kept here for _check_d1.._check_d5
    symmetry in the plan table below."""
    return _promise.check_d3(events)


# ---------------------------------------------------------------------------
# D4 — Latest covering event has failing tests
# ---------------------------------------------------------------------------


def _failed_count(passed: int, total: int, skipped: object) -> int:
    """Genuine failures in a work_completed tests block (``total`` counts
    passed+failed+skipped). Explicit int skipped → ``max(0, total-passed-skipped)``;
    absent/non-int (every legacy event) → 0, charitable to a green-at-merge gap —
    what stops D4 false-flagging host-gated skips (iterate-2026-07-23-tests-skipped).
    Shares the ``isinstance(int)`` predicate with test_evidence + the dashboard."""
    if isinstance(skipped, int):
        return max(0, total - passed - skipped)
    return 0


def _check_d4(
    spec_frs: list[drift_parsers.FunctionalRequirement],
    events: list[dict] | None,
) -> tuple[str, str, str, list[str]]:
    """Flag each spec FR whose latest covering event landed in a FAILING build.

    Keys on genuine failures (``_failed_count``), not the raw passed/total gap —
    a gap without an explicit skip count is host-gated skips, not a failing build.

    Design choice: only ``work_completed`` events are considered as
    "covering" (the test_run / phase_completed event types don't carry
    ``affected_frs`` in their canonical schema). Events lacking a
    parseable ``tests`` dict are skipped silently — most work_completed
    events legitimately omit the field (planning-phase commits, doc-only
    iterates, infra refactors). Flagging every test-less event as
    failing would generate noise that drowns out the real signal.
    Operators wanting strict enforcement can enable Group F or wire a
    follow-up rule once tests are mandatory across the event log.
    """
    if not spec_frs:
        return "skip", "LOW", _empty_state.GENERIC, []
    if events is None:
        return "skip", "LOW", "shipwright_events.jsonl not present", []

    spec_ids = {fr.id for fr in spec_frs}
    latest_event_for: dict[str, dict] = {}
    for ev in events:
        if ev.get("type") != "work_completed":
            continue
        ts = ev.get("ts")
        if not isinstance(ts, str):
            continue
        for fr in ev.get("affected_frs", []) or []:
            if not isinstance(fr, str) or fr not in spec_ids:
                continue
            current = latest_event_for.get(fr)
            if current is None or current.get("ts", "") < ts:
                latest_event_for[fr] = ev

    if not latest_event_for:
        return "skip", "LOW", "no FR has a covering event yet", []

    failing: list[tuple[str, int, int, int]] = []
    for fr_id, ev in latest_event_for.items():
        tests = ev.get("tests")
        if not isinstance(tests, dict):
            continue
        passed = tests.get("passed")
        total = tests.get("total")
        if not isinstance(passed, int) or not isinstance(total, int):
            continue
        failed = _failed_count(passed, total, tests.get("skipped"))
        if failed > 0:
            failing.append((fr_id, passed, total, failed))

    if not failing:
        return "pass", "LOW", "every covered FR's latest event passed its tests", []

    failing.sort()
    head = ", ".join(f"{fr_id} ({p}/{t}, {f} failed)" for fr_id, p, t, f in failing[:3])
    if len(failing) > 3:
        head += f", … (+{len(failing) - 3})"
    detail = f"FRs last touched in failing builds — {head}"
    evidence = [f"{fr_id}: {f} failed ({p}/{t} passed)" for fr_id, p, t, f in failing]
    return "fail", "LOW", detail, evidence


# ---------------------------------------------------------------------------
# D5 — FEATURE/CHANGE iterate event with no FR linkage (inverse drift)
# ---------------------------------------------------------------------------


def _check_d5(
    events: list[dict] | None,
) -> tuple[str, str, str, list[str]]:
    """(status, severity, detail, evidence). Inverse of D1: flags FEATURE/CHANGE
    iterate ``work_completed`` events touching no FR. ADVISORY (AC06): ``pass`` +
    ``advisory —`` prefix, never fails; ``run`` attaches the fix. Exempt when
    ``spec_impact=none`` OR an exempt ``change_type`` + ``none_reason``
    (record_event ADR-C.1 parity). BUG/build out of scope; time-invariant.
    """
    if events is None:
        return "skip", "MEDIUM", "shipwright_events.jsonl not present", []

    iterate_changes = [
        ev for ev in events
        if ev.get("type") == "work_completed"
        and ev.get("source") == "iterate"
        and str(ev.get("intent", "")).lower() in ("feature", "change")
    ]
    if not iterate_changes:
        return "skip", "MEDIUM", "no feature/change iterate events recorded", []

    unlinked: list[dict] = []
    for ev in iterate_changes:
        affected = [f for f in (ev.get("affected_frs") or []) if isinstance(f, str)]
        new = [f for f in (ev.get("new_frs") or []) if isinstance(f, str)]
        if affected or new:
            continue
        if str(ev.get("spec_impact", "")).lower() == "none":
            continue  # explicit, justified no-op
        # Write-gate parity (BP-1): exempt only a *satisfied* no-FR change
        # (behavior-affecting must link an FR — matches the record_event gate).
        if fr_classification.is_satisfied_no_fr(
                ev.get("change_type"), ev.get("none_reason"),
                ev.get("spec_impact")):
            continue
        unlinked.append(ev)

    if not unlinked:
        return "pass", "MEDIUM", "every feature/change iterate event links an FR", []

    def _label(ev: dict) -> str:
        commit = str(ev.get("commit", ""))[:8] or "?"
        desc = str(ev.get("description", "")).strip()
        desc = desc if len(desc) <= 60 else desc[:57] + "…"
        return f"{ev.get('intent', '?')} {commit}: {desc or '(no description)'}"

    head = "; ".join(_label(ev) for ev in unlinked[:3])
    if len(unlinked) > 3:
        head += f", … (+{len(unlinked) - 3})"
    detail = (
        f"{_ADVISORY_PREFIX}{len(unlinked)} feature/change iterate event(s) with "
        f"no FR linkage and no spec_impact=none — {head}"
    )
    return "pass", "MEDIUM", detail, [_label(ev) for ev in unlinked]


# ---------------------------------------------------------------------------
# Top-level run()
# ---------------------------------------------------------------------------


_NAME_BY_CHECK = {
    "D1": "Spec FR coverage in events",
    "D2": "Event FR-refs exist in spec",
    "D3": "Promised FRs delivered",
    "D4": "Latest covering event passed tests",
    "D5": "Iterate feature/change events link an FR",
}


def run(
    project_root: Path,
    _config: dict[str, Any] | None,
    _data: Any,
) -> list[Finding]:
    """Run D1-D4 and return Findings."""
    spec_frs = _load_spec_frs(project_root)
    events = events_amend.apply_amendments(raw) if (raw := _load_events(project_root)) is not None else None

    plan: list[tuple[str, callable]] = [
        ("D1", lambda: _check_d1(spec_frs, events, project_root)),
        ("D2", lambda: _check_d2(spec_frs, events, project_root)),
        ("D3", lambda: _check_d3(events)),
        ("D4", lambda: _check_d4(spec_frs, events)),
        ("D5", lambda: _check_d5(events)),
    ]

    out: list[Finding] = []
    for check_id, fn in plan:
        try:
            status, severity, detail, evidence = fn()
        except Exception as exc:  # noqa: BLE001 — never crash the whole group
            out.append(Finding(
                group="D", check_id=check_id, name=_NAME_BY_CHECK[check_id],
                severity="HIGH", source=SOURCE_DETECTIVE_ONLY,
                status="fail",
                detail=f"check raised {type(exc).__name__}: {exc}",
            ))
            continue
        out.append(Finding(
            group="D", check_id=check_id, name=_NAME_BY_CHECK[check_id],
            severity=severity, source=SOURCE_DETECTIVE_ONLY,
            status=status, detail=detail, evidence=list(evidence),
            suggested_iterate_cmd=(
                _suggest(check_id, _NAME_BY_CHECK[check_id])
                if status == "fail" or detail.startswith(_ADVISORY_PREFIX) else None
            ),
        ))
    # D-orphan + D-layer consume the TT1 manifest (self-contained + fail-closed).
    out.extend(_traceability.traceability_findings(project_root))
    return out
