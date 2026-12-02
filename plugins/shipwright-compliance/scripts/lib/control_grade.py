"""Control Grade — deterministic A–F control-posture score for a repository.

This is the keystone scoring function behind (a) the dashboard's Control
Verdict block, (b) the future public repo-grader (lead magnet), and (c) the
certification gate. It is therefore written **repo-agnostic**: the scoring
operates purely over a normalized :class:`GradeInputs` value, with no
dependency on Shipwright's collectors. A thin adapter
(:func:`grade_from_compliance_data`) maps this project's ``ComplianceData``
onto ``GradeInputs``; a future generic-grader plugin populates the same
struct from any repo's data and reuses ``compute_grade`` unchanged.

Methodology — *modeled on* **OpenSSF Scorecard** (Apache-2.0): the aggregate is
an importance-weighted average of per-dimension [0, 1] scores, and a dimension
that cannot be evaluated is excluded from the denominator (Scorecard's ``-1``
"inconclusive" convention) rather than scored 0. If no dimension can be measured
the result is "Not Gradeable" — never an unearned ``F``. A measurable-but-poor
dimension *does* score low and *does* count: ``failed != n/a``. Each dimension
carries an ``anchor`` naming the recognized **open** standard it follows
(ISO/IEC/IEEE 29148/12207, SLSA, NIST SSDF, OWASP, ISO/IEC 25010, OpenSSF
Scorecard), so the rubric is defensible rather than bespoke — and a CI dashboard
deliberately does *not* borrow safety-certification (DO-178C/IEC 62304)
vocabulary it cannot honestly claim.

The raw average is then passed through :mod:`scripts.lib._grade_gate` (the
honesty layer): the headline is capped below "A — full control" when a
load-bearing pillar is dark-but-expected (configured but unmeasured) or broken
(F-band) — so the headline can't lie while the per-dimension table keeps the
full detail. Workload composition (feature vs. maintenance mix) is deliberately
grade-neutral: it measures work type, not control, so it never caps or penalises
the score.
"""

from __future__ import annotations

# Per-dimension scoring lives in _grade_dimensions; the threshold is re-exported
# because docs and suite_coverage_rules cite `control_grade._DIFF_COV_WARN_THRESHOLD`.
from scripts.lib._grade_dimensions import _DIFF_COV_WARN_THRESHOLD, score_dimensions  # noqa: F401
from scripts.lib._grade_gate import apply_verdict_gate
from scripts.lib._grade_types import DimensionResult, GradeInputs, GradeReport

# Re-export the value model so external callers keep importing it from here.
__all__ = ["GradeInputs", "DimensionResult", "GradeReport", "compute_grade"]


# --- Bands (per the agreed rubric; 50-point F-floor has SQALE precedent) ----
# (min_score_inclusive, letter, plain-language verdict mapped 1:1 — no drift).
_BANDS: list[tuple[float, str, str]] = [
    (90.0, "A", "Under full control."),
    (80.0, "B", "Controlled, minor gaps."),
    (70.0, "C", "Mostly controlled — verification gaps."),
    (50.0, "D", "Weak control — untraceable or untested changes."),
    (0.0, "F", "Out of control — AI changes you can't verify."),
]

_NOT_GRADEABLE_VERDICT = (
    "Not gradeable — no control dimension could be measured for this repository."
)


def _band(score: float) -> tuple[str, str]:
    """Map a 0–100 score to (letter, verdict-label)."""
    for threshold, letter, label in _BANDS:
        if score >= threshold:
            return letter, label
    return "F", _BANDS[-1][2]


def compute_grade(inp: GradeInputs) -> GradeReport:
    """Compute the Control Grade deterministically from ``inp``.

    Aggregation follows OpenSSF Scorecard: weighted average over the
    *measurable* dimensions only (n/a dimensions excluded from the
    denominator). All-n/a ⇒ "Not Gradeable", never a 0/F.
    """
    dims = score_dimensions(inp)
    measurable = [d for d in dims if d.score is not None]

    if not measurable:
        return GradeReport(
            gradeable=False, score=None, grade="?",
            verdict=_NOT_GRADEABLE_VERDICT, band_label="Not gradeable",
            dimensions=dims, reasons=[], verified_from=inp.verified_from,
        )

    total_weight = sum(d.weight for d in measurable)
    weighted = sum(d.weight * d.score for d in measurable)
    # Clamp to [0, 100] — dimension scores are already [0, 1], this makes the
    # contract explicit and bulletproof against out-of-range adapter inputs.
    raw_score = max(0.0, min(100.0, round(weighted / total_weight * 100.0, 1)))

    # Honesty gate: cap the headline (score + letter together) when a
    # load-bearing pillar is dark-but-expected or broken. The number stays the
    # weighted average unless a gate condition fires. Workload composition is
    # grade-neutral and never caps here.
    ceiling, gate_reasons = apply_verdict_gate(inp, dims, raw_score)
    score100 = min(raw_score, ceiling)
    grade, band_label = _band(score100)
    # The gate only owns the headline when it actually lowered it; a non-binding
    # condition (raw already below the ceiling) must not claim "Capped:".
    gate_binding = bool(gate_reasons) and ceiling < raw_score

    # Top reasons: when the gate capped the headline its why leads (it explains
    # the cap); otherwise the dimensions that lost the most weighted points —
    # capped at three total.
    losers = sorted(
        (d for d in measurable if d.weighted_loss > 0),
        key=lambda d: d.weighted_loss, reverse=True,
    )
    loser_reasons = [f"{d.label}: {d.detail}" for d in losers]
    if gate_binding:
        reasons = (gate_reasons + loser_reasons)[:3]
        verdict = f"{band_label} Capped: {gate_reasons[0]}."
    else:
        reasons = loser_reasons[:3]
        verdict = band_label
        if losers:
            verdict = f"{band_label} Primarily capped by {losers[0].label.lower()}."

    return GradeReport(
        gradeable=True, score=score100, grade=grade, verdict=verdict,
        band_label=band_label, dimensions=dims, reasons=reasons,
        verified_from=inp.verified_from,
    )
