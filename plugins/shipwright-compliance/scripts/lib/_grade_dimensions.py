"""Control Grade — per-dimension scoring (the seven importance-weighted dimensions).

Split out of :mod:`scripts.lib.control_grade` (bloat hygiene); behaviour is
unchanged. ``control_grade.compute_grade`` aggregates what
:func:`score_dimensions` returns, and re-exports ``_DIFF_COV_WARN_THRESHOLD`` so existing
references to ``control_grade._DIFF_COV_WARN_THRESHOLD`` keep working.
"""

from __future__ import annotations

from scripts.lib._grade_gate import _BROKEN_BELOW
from scripts.lib._grade_types import DimensionResult, GradeInputs

# --- Diff-coverage → Test-Health blend (diff-coverage roadmap Phase 3) -------
# Below this diff-coverage % (of the CHANGED lines vs merge-base that tests run),
# Test-Health takes a moderate, non-collapsing penalty + a WARN in its detail.
# Conservative start (roadmap "WARN < 80%"); WARN-only — the hard CI gate is
# Phase 4. None (not measurable) is grade-neutral, so any repo that supplies no
# diff-coverage (the generic grader, or this repo on `main`) is unaffected.
_DIFF_COV_WARN_THRESHOLD = 80.0
_DIFF_COV_PENALTY_FACTOR = 0.85  # ×0.85 = −15% (≈3 headline pts on a green suite)
# Floor sourced from the gate's collapse threshold so the two cannot drift: the
# penalty can never push an otherwise-non-collapsed suite into the F-collapse
# band — diff-coverage stays a WARN, never a hard block.
_DIFF_COV_FLOOR = _BROKEN_BELOW


def _ratio(num: int, den: int) -> float:
    """Clamped num/den in [0, 1]; 0 when den <= 0."""
    if den <= 0:
        return 0.0
    return max(0.0, min(1.0, num / den))


def score_dimensions(inp: GradeInputs) -> list[DimensionResult]:
    """Compute each dimension's [0, 1] score (or None when not measurable)."""
    dims: list[DimensionResult] = []

    # 1. Requirement traceability (25%) — coverage + change classification.
    if inp.frs_total > 0:
        coverage = _ratio(inp.frs_covered, inp.frs_total)
        tag_rate = (
            _ratio(inp.events_fr_tagged, inp.events_total)
            if inp.events_total > 0 else 1.0
        )
        # Composition-neutral: coverage (are all FRs implemented?) + classification
        # completeness (is every change traced — FR-linked or classified no-FR?).
        # Both are independent of the feature-vs-maintenance work mix.
        req_score: float | None = 0.6 * coverage + 0.4 * tag_rate
        req_detail = (
            f"{inp.frs_covered}/{inp.frs_total} FRs covered; "
            f"{inp.events_fr_tagged}/{inp.events_total} changes traced "
            "(FR-linked or classified no-FR)"
        )
    else:
        req_score, req_detail = None, "no requirements declared"
    dims.append(DimensionResult(
        "requirement_traceability", "Requirement traceability", 0.25,
        req_score, "requirement-to-work traceability (ISO/IEC/IEEE 29148)",
        req_detail,
    ))

    # 2. Test health (20%) — latest *full* suite pass-ratio, moderated by
    # diff-coverage (Phase 3): were the CHANGED lines actually tested, or just
    # the suite green? Below the threshold, a moderate non-collapsing WARN.
    if inp.latest_full_suite_total:
        th_score: float | None = _ratio(
            inp.latest_full_suite_passed or 0, inp.latest_full_suite_total)
        th_detail = (
            f"latest full suite {inp.latest_full_suite_passed}/"
            f"{inp.latest_full_suite_total}"
            + (f" ({inp.latest_full_suite_date})"
               if inp.latest_full_suite_date else "")
        )
        dc = inp.diff_coverage_percent
        if dc is not None and dc < _DIFF_COV_WARN_THRESHOLD:
            # Floor: never create OR deepen a collapse via diff-coverage. When the
            # raw suite is already below the floor its own failure dominates
            # (min keeps it); when above, the penalty can't cross the floor.
            th_score = max(th_score * _DIFF_COV_PENALTY_FACTOR,
                           min(th_score, _DIFF_COV_FLOOR))
            th_detail += (f"; WARN diff-coverage {dc:.1f}% < "
                          f"{_DIFF_COV_WARN_THRESHOLD:.0f}% — changed lines "
                          "under-tested")
        elif dc is not None:
            th_detail += f"; diff-coverage {dc:.1f}% >= {_DIFF_COV_WARN_THRESHOLD:.0f}%"
    else:
        th_score, th_detail = None, "no full suite run recorded"
    dims.append(DimensionResult(
        "test_health", "Test health", 0.20,
        th_score, "automated tests pass (OpenSSF Scorecard)", th_detail,
    ))

    # 3. Change traceability (15%) — provenance to commit/ADR/test. n/a unless the
    # provenance is trustworthy (real records or --allow-network PR-association);
    # the cold git-log fallback anti-correlates with quality (see GradeInputs).
    if not inp.change_traceability_measurable:
        ct_score: float | None = None
        ct_detail = "not measurable without --allow-network (reviewed-PR provenance)"
    elif inp.events_total > 0:
        ct_score = _ratio(inp.events_with_provenance, inp.events_total)
        ct_detail = (
            f"{inp.events_with_provenance}/{inp.events_total} changes "
            "linked to a commit, ADR or test run"
        )
    else:
        ct_score, ct_detail = None, "no change events recorded"
    dims.append(DimensionResult(
        "change_traceability", "Change traceability", 0.15,
        ct_score, "change provenance (SLSA)", ct_detail,
    ))

    # 4. Change reconciliation (15%) — needs BP-2 behavior-affecting impact.
    if inp.reconciliation_measurable:
        if inp.frs_behavior_touched > 0:
            rec_score: float | None = _ratio(
                inp.frs_behavior_touched - inp.frs_unreconciled,
                inp.frs_behavior_touched)
            rec_detail = (
                f"{inp.frs_unreconciled}/{inp.frs_behavior_touched} "
                "behavior-touched FRs not re-verified"
            )
        else:
            rec_score, rec_detail = 1.0, "no behavior-affecting FR touches"
    else:
        rec_score = None
        rec_detail = "not measurable — needs per-change behavior-impact (BP-2)"
    dims.append(DimensionResult(
        "change_reconciliation", "Change reconciliation", 0.15,
        rec_score, "re-verify changed requirements (ISO/IEC/IEEE 12207)",
        rec_detail,
    ))

    # 5. Security (10%) — open high/critical from a trustworthy scan.
    if inp.security_measurable and inp.security_open_high_critical is not None:
        open_hc = inp.security_open_high_critical
        sec_score: float | None = (
            1.0 if open_hc == 0 else min(1.0, max(0.0, 1.0 - 0.34 * open_hc)))
        sec_detail = f"{open_hc} open high/critical"
    else:
        sec_score = None
        sec_detail = "no trustworthy local scan (see CI security gate)"
    dims.append(DimensionResult(
        "security", "Security", 0.10,
        sec_score, "no open high/critical vulns (NIST SSDF)", sec_detail,
    ))

    # 6. Size / maintainability (10%). Net ratchet growth is the primary signal
    # (the dashboard baseline path); a cold repo with no baseline instead scores
    # the static oversize-file ratio (additive — G2). Existing inputs (delta set,
    # or both size signals None) are byte-identical: same score, detail AND anchor.
    mt_anchor = "no unchecked code-size growth (ISO/IEC 25010)"
    if inp.bloat_ratchet_delta is not None:
        delta = inp.bloat_ratchet_delta
        mt_score: float | None = (
            1.0 if delta <= 0 else max(0.0, 1.0 - delta / 100.0))
        direction = ("net shrink" if delta < 0
                     else "no change" if delta == 0 else "net growth")
        mt_detail = f"ratchet delta {delta:+d} lines ({direction})"
    elif inp.oversize_file_ratio is not None:
        # Static proxy: score = fraction of source files WITHIN the size
        # threshold. The engine gets only the float ratio, so it renders an
        # honest, distinct **percentage** detail here; the raw "N/M files over
        # threshold" count string is layered in by the cold-repo projector (the
        # only caller that sets this field — it holds the counts). Adding N/M
        # count fields to GradeInputs was rejected as engine-surface bloat for a
        # single consumer (external review GPT #3/#4).
        ratio = max(0.0, min(1.0, inp.oversize_file_ratio))
        mt_score = round(1.0 - ratio, 4)
        mt_detail = f"{ratio:.0%} of source files over the size threshold"
        mt_anchor = "bounded module size (ISO/IEC 25010)"
    else:
        mt_score, mt_detail = None, "no size baseline"
    dims.append(DimensionResult(
        "maintainability", "Size / maintainability discipline", 0.10,
        mt_score, mt_anchor, mt_detail,
    ))

    # 7. Dependency hygiene (5%) — resolved licenses, 0 copyleft surprises.
    if inp.deps_total > 0:
        base = _ratio(inp.deps_total - inp.deps_unknown_license, inp.deps_total)
        dep_score: float | None = min(1.0, max(0.0, base - 0.1 * inp.deps_copyleft))
        dep_detail = (
            f"{inp.deps_unknown_license} unresolved / {inp.deps_total} "
            f"licenses; {inp.deps_copyleft} copyleft"
        )
    else:
        dep_score, dep_detail = None, "no dependencies declared"
    dims.append(DimensionResult(
        "dependency_hygiene", "Dependency hygiene", 0.05,
        dep_score, "dependency license & risk (OWASP)", dep_detail,
    ))

    return dims
