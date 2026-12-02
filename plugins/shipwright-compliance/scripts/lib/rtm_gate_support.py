"""Support for the ``check_rtm_coverage`` commit hook (kept out of the hook file).

Threshold/baseline config, the measurement cascade (manifest first, legacy RTM
section line only when no manifest file exists), the legacy RTM readers and the
exact-rational gate comparison. Which repo a commit command targets lives in
``rtm_commit_scope``. Pure apart from reading project files and the git probes.
"""

from __future__ import annotations

import json
import os
import re
from fractions import Fraction
from pathlib import Path
from typing import Any

import rtm_manifest_coverage as manifest_cov
try:
    import sys as _sys, pathlib as _pl; _p = str(_pl.Path(__file__).resolve().parents[4] / "shared" / "scripts" / "lib"); _a = _p not in _sys.path; _a and _sys.path.append(_p); import shipwright_paths as _sp; _a and _sys.path.remove(_p)  # noqa: E402
except ImportError:  # stale or absent shared tree: keep this module usable
    _sp = None

DEFAULT_THRESHOLD = 0.80
_RTM_RELPATH = Path(".shipwright/compliance/traceability-matrix.md")
NOT_EVALUATING = "the 80% commit gate is NOT evaluating"
#: More than this share of the active requirements not measured (their linked tests
#: all ``not_run``): the figure from the few that ran would speak for the rest, so the
#: manifest is unmeasurable instead. Exactly half is still evaluated.


def pct_text(value: float) -> str:
    """A fraction as a percent without float noise (0.29 -> '29', 0.795 -> '79.5')."""
    return f"{round(value * 100, 6):g}"


def _exact(value: float) -> Fraction:
    return Fraction(str(round(value, 6)))


def get_coverage_from_rtm(project_root: str) -> int | None:
    """Legacy: the RTM's 'Traceability coverage NN%' (build sections with a commit)."""
    try:
        content = (Path(project_root) / _RTM_RELPATH).read_text(encoding="utf-8")
    except OSError:
        return None
    match = re.search(r"Traceability coverage\s*\|\s*(\d+)%", content)
    return int(match.group(1)) if match else None


def find_uncovered_sections(project_root: str) -> list[str]:
    """Legacy: RTM table rows whose commit cell is empty."""
    uncovered: list[str] = []
    try:
        with open(Path(project_root) / _RTM_RELPATH, encoding="utf-8") as f:
            for line in f:
                if line.startswith("|") and "| — |" in line:
                    parts = [p.strip() for p in line.split("|")]
                    if len(parts) >= 3 and parts[2]:
                        uncovered.append(parts[2])
    except OSError:
        pass
    return uncovered


def read_threshold(project_root: str) -> tuple[float, list[str], float | None]:
    """Effective threshold, WARN lines for config that could not be honoured, baseline.

    ``enforcement.rtm_coverage_min`` (default 0.80) is the target. A project far
    below it records its measured coverage as ``enforcement.rtm_coverage_baseline``
    and the gate ratchets from there (``min`` of the two) -- otherwise the
    soft-block fires on every commit and its override turns into noise.
    """
    warnings: list[str] = []
    baseline: float | None = None
    try:
        config_path = str(Path(project_root) / "shipwright_compliance_config.json" if _sp is None
                          else _sp.path("compliance_config", project_root))
    except getattr(_sp, "LayoutError", ()) as exc:  # two copies: the default threshold, and the hook says why (R1e-2)
        return DEFAULT_THRESHOLD, [f"{exc}; using the default {pct_text(DEFAULT_THRESHOLD)}% threshold"], baseline
    if not os.path.exists(config_path):
        return DEFAULT_THRESHOLD, warnings, baseline
    try:
        with open(config_path, encoding="utf-8") as f:
            enforcement = json.load(f).get("enforcement", {})
        if not isinstance(enforcement, dict):
            raise ValueError("enforcement is not an object")
    except (json.JSONDecodeError, OSError, AttributeError, ValueError):
        return DEFAULT_THRESHOLD, [
            "shipwright_compliance_config.json is unreadable; using the default "
            f"{pct_text(DEFAULT_THRESHOLD)}% threshold"
        ], baseline
    threshold = DEFAULT_THRESHOLD
    for key in ("rtm_coverage_min", "rtm_coverage_baseline"):
        if key not in enforcement:
            continue
        value = enforcement[key]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
            warnings.append(f"enforcement.{key} must be a number between 0 and 1; ignored")
        elif key == "rtm_coverage_min":
            threshold = float(value)
        else:
            baseline = float(value)
            threshold = min(threshold, baseline)
    return threshold, warnings, baseline


def measure(project_root: str) -> tuple[dict[str, Any] | None, list[str]]:
    """``(measurement, warnings)``; measurement is ``None`` when nothing is measurable.

    Requirement coverage from the committed manifest; the legacy section line only
    when there is no manifest at all (an unexpected git failure with no working-tree
    copy is "unreadable", not "absent": WARN, never the section line). A non-current schema or a manifest with no
    executed result (on an active requirement) is unmeasurable (WARN), never 0%, as is
    one where no active requirement
    is measured (the N-of-M WARN says how many). Every case that used to allow
    silently says why in a WARN -- except a project with no compliance data at all.
    """
    warnings: list[str] = []
    manifest, problem, notes = manifest_cov.read_manifest_noted(project_root)
    warnings.extend(notes)  # the git (index / HEAD) read failed unexpectedly
    if problem:
        warnings.append(problem)
    if manifest is not None:
        schema = manifest_cov.schema_problem(manifest)
        if schema:  # never relabel a stale-shape read as coverage, nor fall back
            return None, [*warnings, schema, NOT_EVALUATING]
        cov = manifest_cov.compute_coverage(manifest, project_root)
        stale = manifest_cov.staleness_warning(manifest, project_root)
        if stale:
            warnings.append(stale)
        unmeasured, total = cov["fr"]["not_measured"], cov["fr"]["total"]
        if unmeasured:
            warnings.append(
                f"{unmeasured} of {unmeasured + total} requirements not measured "
                "(every linked test not_run in the last evidence run); left out of the "
                "figure, neither covered nor uncovered")
        unexecuted = manifest_cov.execution_problem(manifest)
        if total == 0:  # whatever the unmeasured count: never a figure over zero
            if not unmeasured:
                return None, [*warnings, "traceability manifest lists no active "
                              f"requirements; nothing to measure ({NOT_EVALUATING})"]
            return None, [*warnings, *filter(None, [unexecuted]), NOT_EVALUATING]
        if unexecuted:
            return None, [*warnings, unexecuted, NOT_EVALUATING]
        return {"kind": "requirements", "pct": cov["fr"]["pct"], "coverage": cov,
                "source_commit": manifest.get("source_commit")}, warnings
    if problem or any(n.startswith(manifest_cov.UNREADABLE) for n in notes):
        # present but unreadable, or git failed unexpectedly with no working-tree copy:
        # never relabel build-section coverage as the answer
        warnings.append(NOT_EVALUATING)
        return None, warnings
    legacy = get_coverage_from_rtm(project_root)
    if legacy is not None:
        return {"kind": "sections", "pct": legacy}, warnings
    compliance_dir = Path(project_root) / ".shipwright" / "compliance"
    if compliance_dir.is_dir() and any(compliance_dir.iterdir()):
        warnings.append(
            "compliance data exists but no coverage figure could be read "
            "(no manifest requirements, no RTM 'Traceability coverage' line); "
            f"{NOT_EVALUATING}"
        )
    return None, warnings


def ratio(m: dict[str, Any]) -> Fraction:
    """The measured coverage as an exact fraction of 1 (the display pct is floored)."""
    if m["kind"] == "requirements":
        fr = m["coverage"]["fr"]
        return Fraction(fr["covered"], fr["total"])
    return Fraction(m["pct"], 100)


def meets(m: dict[str, Any], threshold: float) -> bool:
    """Exact comparison ``covered/total >= threshold``; never rounds a shortfall away."""
    return ratio(m) >= _exact(threshold)


def above_baseline(m: dict[str, Any], baseline: float) -> bool:
    return ratio(m) > _exact(baseline)


def describe(m: dict[str, Any]) -> str:
    if m["kind"] != "requirements":
        return (
            f"RTM build-section coverage {m['pct']}% (share of build sections with a "
            "commit; no requirement manifest)"
        )
    fr, ac = m["coverage"]["fr"], m["coverage"]["ac"]
    return (
        f"Requirement coverage {fr['pct']}% ({fr['covered']}/{fr['total']} active requirements "
        f"have an executed-passing bound test; ACs {ac['covered']}/{ac['total']}"
        + (f" = {ac['pct']}%" if ac["pct"] is not None else "")
        + f", AC inventory from {ac.get('source', 'manifest')}"
        + (f"; {fr['not_measured']} more not measured" if fr.get("not_measured") else "")
        + ")"
    )
