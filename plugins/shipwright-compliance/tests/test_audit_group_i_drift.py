"""I11 - criteria that drift away from their FR (intent pyramid U3a): advisory, one finding per FR, dedup with I10."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT))

from scripts.audit import group_i  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.10")  # advisory audit check; no AC is claimed

FIXTURE = PLUGIN_ROOT.parents[1] / "shared" / "scripts" / "tests" / "fixtures" / "ac_drift" / "shipwright_catalog.md"
DRIFT_ACS = [*range(13, 23), *range(30, 39)]


def _w(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _project(root: Path, bind_tests: bool) -> None:
    _w(root, ".shipwright/planning/01-adopted/spec.md", FIXTURE.read_text(encoding="utf-8"))
    if bind_tests:  # two groups of criteria that share no test file, source file or wording: I10 fires as well
        _w(root, "src/pipeline.py", "")
        _w(root, "src/profiles.py", "")
        pipeline = " ".join(f"FR-01.01.AC{n:02d}" for n in range(1, 9))
        profiles = " ".join(f"FR-01.01.AC{n:02d}" for n in DRIFT_ACS)
        _w(root, "tests/test_pipeline.py", f"from src.pipeline import x\ndef test_a():\n    # {pipeline}\n    pass\n")
        _w(root, "tests/test_profiles.py", f"from src.profiles import x\ndef test_b():\n    # {profiles}\n    pass\n")


def _by_id(findings):
    return {f.check_id: f for f in findings}


def test_i11_routes_the_drifting_fr_once_and_no_clean_fr(tmp_path):
    _project(tmp_path, bind_tests=False)
    f = _by_id(group_i.run(tmp_path, None, None))["I11"]
    assert f.status == "pass" and f.detail.startswith("advisory")
    assert f.detail.count("FR-01.01 (D1:") == 1 and "1 FR(s) routed" in f.detail
    for clean in ("FR-01.05", "FR-01.07", "FR-01.08"):
        assert clean not in f.detail
    assert "CAP and non-goal fit not applicable: no .shipwright/planning/intent.md" in f.detail
    assert "I10:" not in f.detail  # no I10 evidence: the finding stands on D1 alone, it is not suppressed


def test_i11_and_i10_on_one_fr_give_one_i11_finding_with_both_evidences(tmp_path):
    _project(tmp_path, bind_tests=True)
    findings = _by_id(group_i.run(tmp_path, None, None))
    assert "FR-01.01" in findings["I10"].detail and "1 splittable" in findings["I10"].detail
    detail = findings["I11"].detail
    assert detail.count("FR-01.01 (D1:") == 1  # one entry for the FR, not one per layer
    assert "I10:" in detail and "groups by test files" in detail


def test_i11_is_skipped_without_requirements(tmp_path):
    f = _by_id(group_i.run(tmp_path, None, None))["I11"]
    assert f.status == "skip"


INTENT = """---
intent_version: 1
product: Shipwright
---

## Intent

- INT-01: Teams ship software with an assistant. [confirmed]

## Non-goals

- NG-01: Not a hosting provider. [confirmed]

## Capabilities

- CAP-01 Build new: Plan and build a working app one reviewed piece at a time. [confirmed]
- CAP-02 Extend: Teams plug in their own technology rules per stack profile. [assumption]

## Key scenarios

- SCN-01: A team describes an app and gets it built. [confirmed]
"""


def test_i11_uses_cap_sentences_and_non_goals_when_intent_and_column_exist(tmp_path):
    _project(tmp_path, bind_tests=False)
    spec = tmp_path / ".shipwright/planning/01-adopted/spec.md"
    text = spec.read_text(encoding="utf-8").replace("| ID | Area |", "| ID | Area | Capability |").replace("|---|---|", "|---|---|---|", 1)
    spec.write_text(text.replace("| Adopted |", "| Adopted | CAP-01 |"), encoding="utf-8")
    _w(tmp_path, ".shipwright/planning/intent.md", INTENT)
    detail = _by_id(group_i.run(tmp_path, None, None))["I11"].detail
    assert "CAP and non-goal fit not applicable" not in detail and "FR-01.01 (D1:" in detail
    assert "other_cap" in detail  # the CAP part contributed: criteria of the drift block sit nearer the Extend sentence


def test_a_fault_inside_i11_skips_only_i11(tmp_path, monkeypatch):
    _project(tmp_path, bind_tests=False)
    drift = group_i.drift_report.__globals__["load_shared_lib"]("ac_drift")

    def boom(*_a, **_k):
        raise ZeroDivisionError("seeded fault")

    monkeypatch.setattr(drift, "analyse_frs", boom)
    findings = _by_id(group_i.run(tmp_path, None, None))
    assert len(findings) == 11 and findings["I11"].status == "skip" and "ZeroDivisionError" in findings["I11"].detail


def test_a_fault_after_the_analysis_still_skips_only_i11(tmp_path, monkeypatch):
    _project(tmp_path, bind_tests=False)
    drift = group_i.drift_report.__globals__["load_shared_lib"]("ac_drift")
    monkeypatch.setattr(drift, "merge_evidence", lambda **_k: 1 / 0)
    findings = _by_id(group_i.run(tmp_path, None, None))
    assert len(findings) == 11 and findings["I11"].status == "skip" and {"I4", "I5"} <= set(findings)


def _with_intent(root: Path, intent: str | None, capability_cell: str | None) -> None:
    _project(root, bind_tests=False)
    spec = root / ".shipwright/planning/01-adopted/spec.md"
    if capability_cell is not None:
        text = spec.read_text(encoding="utf-8").replace("| ID | Area |", "| ID | Area | Capability |").replace("|---|---|", "|---|---|---|", 1)
        spec.write_text(text.replace("| Adopted |", f"| Adopted | {capability_cell} |"), encoding="utf-8")
    if intent is not None:
        _w(root, ".shipwright/planning/intent.md", intent)


def _detail(root: Path) -> str:
    return _by_id(group_i.run(root, None, None))["I11"].detail


def test_a_capability_column_with_only_invalid_cells_is_partial_not_full(tmp_path):
    _with_intent(tmp_path, INTENT, "not-a-capability")
    detail = _detail(tmp_path)
    assert "CAP fit not applicable" in detail and "no FR with one valid capability cell" in detail
    assert "FR-01.01 (D1:" in detail and "other_cap" not in detail


def test_intent_without_a_capability_column_is_partial(tmp_path):
    _with_intent(tmp_path, INTENT, None)
    detail = _detail(tmp_path)
    assert "CAP fit not applicable" in detail and "non-goal fit applied" in detail and "FR-01.01 (D1:" in detail


def test_an_intent_md_that_does_not_parse_is_unparsed(tmp_path):
    _with_intent(tmp_path, "this is not an intent document\n", None)
    detail = _detail(tmp_path)
    assert "intent.md does not parse" in detail and "FR-01.01 (D1:" in detail


def test_a_fault_reading_the_intent_inputs_keeps_the_d1_route(tmp_path, monkeypatch):
    _with_intent(tmp_path, INTENT, "CAP-01")
    from scripts.audit import group_p

    def boom(*_a, **_k):
        raise RuntimeError("seeded fault in the spec reader")

    monkeypatch.setattr(group_p, "_read_specs", boom)
    f = _by_id(group_i.run(tmp_path, None, None))["I11"]
    assert f.status == "pass" and "FR-01.01 (D1:" in f.detail and "intent inputs could not be read" in f.detail


def test_a_thin_anchor_gets_the_note_under_the_shipped_config_and_a_full_anchor_does_not(tmp_path):
    _project(tmp_path, bind_tests=False)  # FR-01.01 has a full name and description
    assert "thin anchor" not in _detail(tmp_path)
    terse = tmp_path / "terse"
    _w(terse, ".shipwright/planning/01-adopted/spec.md", (FIXTURE.parent / "terse_coherent.md").read_text(encoding="utf-8"))
    detail = _detail(terse)
    assert "FR-08.01 (D1:" in detail and "its name and description have only 2 terms" in detail and "thin anchor" in detail


def test_a_fault_in_the_fit_report_keeps_the_d1_routes(tmp_path, monkeypatch):
    _project(tmp_path, bind_tests=False)
    fit = group_i.drift_report.__globals__["load_shared_lib"]("ac_drift_fit")
    monkeypatch.setattr(fit, "fit_report", lambda *_a, **_k: 1 / 0)
    f = _by_id(group_i.run(tmp_path, None, None))["I11"]
    assert f.status == "pass" and "FR-01.01 (D1:" in f.detail and "D2 (sweep only): not run (internal error)" in f.detail
