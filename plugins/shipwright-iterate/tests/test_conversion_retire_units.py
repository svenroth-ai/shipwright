"""The retire units of a generated conversion campaign: one per taken-along ``retire`` finding, before Ts/T1 (generator retire step)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
LIB = Path(__file__).resolve().parents[1] / "scripts" / "lib"
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

import conversion_extend_units as eunits  # noqa: E402
import conversion_campaign_units as cunits  # noqa: E402

DEF = {"plugin": "shipwright-x", "scenarios": [{"id": "s1"}], "findings_file": "f.md"}
SEAM_INV = {"subprocess_map": [{"id": "gh", "plan": "seam"}]}


def _units(findings: dict, inventory: dict | None = None) -> list[dict]:
    return eunits.units_after_gate(DEF, "dfp-x", "d.json", inventory or {}, {"findings": findings, "weight": {}})


@pytest.mark.covers("FR-01.11/AC150")
def test_a_taken_along_retire_finding_gets_a_unit_in_a_chain_right_after_t0_and_before_the_seams_and_the_harness():
    units = _units({"F-02": "retire", "F-01": "retire", "F-03": "fix", "F-04": "later"}, SEAM_INV)
    ids = [u["id"] for u in units]
    assert ids[:5] == ["Rt-F-01", "Rt-F-02", "Ts", "T1", "Tp"]
    deps = {u["id"]: u["depends_on"] for u in units}
    assert deps["Rt-F-01"] == ["T0"] and deps["Rt-F-02"] == ["Rt-F-01"]
    assert deps["Ts"] == ["Rt-F-02"]                      # T1 and everything after depend on the last retire unit
    assert "Wf-F-03" in ids and "Wf-F-04" not in ids and "Wf-F-01" not in ids   # a retire finding is never also a fix-wave unit
    assert deps["Wf-F-03"] == ["Tz"]


@pytest.mark.covers("FR-01.11/AC150")
def test_without_a_retire_finding_the_units_are_exactly_what_they_were():
    assert [u["id"] for u in _units({"F-01": "fix"})][:2] == ["T1", "Tp"]
    assert _units({"F-01": "fix"}) == eunits.units_after_gate(DEF, "dfp-x", "d.json", {}, {"findings": {"F-01": "fix"}, "weight": {}})
    assert _units({})[0]["depends_on"] == ["T0"]


@pytest.mark.covers("FR-01.11/AC150")
def test_the_retire_unit_text_tells_the_runner_to_check_the_evidence_strike_refresh_and_record_the_ac_kinds():
    text = _units({"F-07": "retire"})[0]["spec"]
    for needle in ("finding `F-07`", "Evidence:", "irreversible or outward", "security check", "`confirmed` intent element", "required CI check",
                   "inventory.json", "coverage.json", "truth table", "`remove`", "`change`", "no `;` inside the parenthesis"):
        assert needle in text, needle
    assert "inventory shared/scripts/tools/conversion_tools.py" not in text   # the command line is the tool's own, shaped `uv run <tool> inventory`
    assert "conversion_tools.py inventory --definition d.json --data .shipwright/planning/campaigns/dfp-x-t0/inventory.json --refresh" in text


@pytest.mark.covers("FR-01.11/AC150")
def test_t0_asks_for_retire_candidates_with_the_four_reasons_and_the_never_list():
    text = cunits.t0_unit({**DEF, "plugin_root": "plugins/x", "skill_path": "s", "scope_frs": ["FR-1"], "test_roots": ["t"]}, "dfp-x", "d.json")["scope"]
    assert "Severity: retire" in text and "(a)" in text and "(d)" in text and "Evidence:" in text and "required CI check" in text


@pytest.mark.covers("FR-01.11/AC150")
def test_the_retire_text_forbids_striking_what_later_units_depend_on_and_ties_the_criterion_edit_to_the_ac_item():
    text = _units({"F-07": "retire"})[0]["spec"]
    for needle in ("scenario of the definition", "extraction block", "planned test seam", "approved promise", "weight row (`W-nn`)", "matching edit of the criterion text",
                   "`weight.json` and `binding.json` are deliberately not refreshed"):
        assert needle in text, needle
