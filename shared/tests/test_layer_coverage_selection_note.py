"""The F11 cross-layer gate names the test units F0's diff-driven selection skipped
(trg-7fc66a2e, iterate-2026-11-30-f0-followups): their tests never ran, so a layer whose
tests live there reads MISSING locally although CI runs them. The gap text says which units
and how to run everything; it never turns a gap into a pass.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))

import tools.verifiers.layer_coverage as _lc  # noqa: E402
from lib import evidence_drop  # noqa: E402
from tools.verifiers._layer_coverage_core import CrossLayerVerdict, LayerGap  # noqa: E402
from tools.verifiers._layer_coverage_evidence import selection_skip_note  # noqa: E402


def _provenance(root: Path, payload: dict) -> None:
    path = evidence_drop.evidence_dir(root) / "_provenance.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _gap(key: str) -> LayerGap:
    return LayerGap(key=key, display="FR-09.01", layer="unit", priority="Must",
                    reason="MISSING", source="explicit")


@pytest.mark.covers("FR-01.31/AC63")
def test_the_note_names_this_runs_skipped_units_and_the_full_switch(tmp_path):
    _provenance(tmp_path, {"run_id": "it-x", "selection_local": {
        "skipped_units": {"shipwright-beta": "why", "integration-tests": "why"}}})
    note = selection_skip_note(tmp_path, "it-x")
    assert "integration-tests, shipwright-beta" in note and "SHIPWRIGHT_F0_FULL=1" in note
    # another run's evidence, no skips, or no provenance at all: no note (never a guess)
    assert selection_skip_note(tmp_path, "it-other") == ""
    _provenance(tmp_path, {"run_id": "it-x"})
    assert selection_skip_note(tmp_path, "it-x") == ""
    assert selection_skip_note(tmp_path / "nowhere", "it-x") == ""


@pytest.mark.covers("FR-01.31/AC63")
def test_a_hard_gap_carries_the_note_and_still_fails():
    verdict = CrossLayerVerdict(changed_keys=["a::FR-09.01"], hard=[_gap("a::FR-09.01")])
    result = _lc._cross_layer_result("n", verdict, "", "F0 skipped 1 test unit(s): x")
    assert result.ok is False and result.detail.endswith("NOTE: F0 skipped 1 test unit(s): x")
    plain = _lc._cross_layer_result("n", verdict)
    assert plain.ok is False and "NOTE: F0 skipped" not in plain.detail


@pytest.mark.covers("FR-01.31/AC63")
def test_the_f11_check_reads_the_staged_selection_into_its_gap(tmp_path, monkeypatch):
    """Wiring: check_cross_layer_coverage itself reads this run's staged selection."""
    _provenance(tmp_path, {"run_id": "it-x", "selection_local": {
        "skipped_units": {"shipwright-beta": "why"}}})
    verdict = CrossLayerVerdict(changed_keys=["a::FR-09.01"], hard=[_gap("a::FR-09.01")])
    for name, value in {"_complexity": lambda *_: "medium", "_git_precheck": lambda *_: None,
                        "regenerate_base_head": lambda *_a, **_k: ({}, {}, {}),
                        "_merge_base": lambda *_: "base",
                        "changed_criteria_ids": lambda *_: (set(), None),
                        "evaluate_cross_layer": lambda *_: verdict,
                        "_no_scan_note": lambda *_: ""}.items():
        monkeypatch.setattr(_lc, name, value)
    result = _lc.check_cross_layer_coverage(tmp_path, "it-x", "head")
    assert result.ok is False
    assert "shipwright-beta" in result.detail and "SHIPWRIGHT_F0_FULL=1" in result.detail
