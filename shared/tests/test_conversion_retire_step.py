"""The retire step of the conversion generator: findings of severity ``retire``, their gate-1 block and answers, the stop rules and the final report."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

from lib import conversion_decisions as cd  # noqa: E402
from lib import conversion_final as cf  # noqa: E402
from lib import conversion_gate1 as g1  # noqa: E402
from lib import conversion_ids as ids  # noqa: E402
from lib import conversion_stops as stops  # noqa: E402
from lib.findings_disposition import RETIRE_REASONS, analyse, retire_findings  # noqa: E402

GOOD = """# Findings

- **F-01: An old rule that repeats a gate**
  - Today: the skill says to check the lock twice.
  - Evidence: `verify_local` already checks it; the same rule sits in section 4.
  - Severity: retire (b).
Disposition: F-01: later

- **F-02: Something else**
  - Severity: ac-violation.
Disposition: F-02: later
"""


@pytest.mark.covers("FR-01.11/AC150")
def test_a_retire_finding_needs_one_reason_and_an_evidence_line_and_a_plain_finding_is_not_one():
    found, problems = retire_findings(GOOD)
    assert found == {"F-01": "b"} and problems == []
    assert set(RETIRE_REASONS) == {"a", "b", "c", "d"}
    for bad, why in ((GOOD.replace("retire (b)", "retire"), "needs one reason"), (GOOD.replace("retire (b)", "retire (e)"), "needs one reason"),
                     (GOOD.replace("retire (b)", "retire (a, b)"), "needs one reason"),
                     (GOOD.replace("  - Evidence: `verify_local` already checks it; the same rule sits in section 4.\n", ""), "needs an `Evidence:` line")):
        found, problems = retire_findings(bad)
        assert found == {} and len(problems) == 1 and why in problems[0] and problems[0].startswith("F-01:")
    odd, problems = retire_findings("- **D27: old**\n  - Evidence: x\n  - Severity: retire (c)\n")
    assert odd == {} and "only a finding named F-nn" in problems[0]
    twice, problems = retire_findings(GOOD.replace("  - Severity: retire (b).\n", "  - Severity: retire (b).\n  - Severity: retire (c).\n"))
    assert twice == {} and "more than one" in problems[0]


@pytest.mark.covers("FR-01.11/AC150")
def test_a_retire_line_inside_a_code_fence_or_an_answer_line_is_not_read():
    fenced = GOOD.replace("Disposition: F-02: later", "Disposition: F-02: later\n\n```\n- **F-09: example**\n  - Severity: retire (z)\n```\n")
    assert retire_findings(fenced) == ({"F-01": "b"}, [])
    assert analyse(fenced).findings == ["F-01", "F-02"]


@pytest.mark.covers("FR-01.11/AC150")
def test_the_decisions_file_lists_the_retire_ids_and_a_take_along_answer_resolves_to_retire():
    tpl = cd.template("shipwright-x", ["F-01", "F-02"], [], "fp", ["F-01"])
    assert tpl["retire"] == ["F-01"]
    assert "retire" not in cd.template("shipwright-x", ["F-01"], [], "fp")                      # a campaign without retire findings is unchanged
    tpl["approvals"] = dict.fromkeys(cd.APPROVALS, "yes")
    tpl["findings"] = {"F-01": "take along", "F-02": "take along"}
    assert cd.validate(tpl, "shipwright-x", ["F-01", "F-02"], [], "fp", ["F-01"]) == []
    assert cd.resolve(tpl)["findings"] == {"F-01": "retire", "F-02": "fix"}
    tpl["findings"]["F-01"] = "later"
    assert cd.resolve(tpl)["findings"]["F-01"] == "later"                                       # later is the default and stays later
    assert any("retire is" in p for p in cd.validate({**tpl, "retire": []}, "shipwright-x", ["F-01", "F-02"], [], "fp", ["F-01"]))
    assert any("retire is" in p for p in cd.validate(cd.template("shipwright-x", ["F-01"], [], "fp", ["F-01"]) | {"retire": ["F-01"]}, "shipwright-x", ["F-01"], [], "fp", []))


@pytest.mark.covers("FR-01.11/AC150")
def test_the_gate_document_shows_retire_findings_as_their_own_block_with_the_reasons_and_the_never_list():
    titles = {"F-01": "An old rule that repeats a gate", "F-02": "Something else"}
    text = "\n".join(g1._findings(titles, {"F-01": "b"}))
    assert "### 6a. Proposed for retirement" in text and "(b) duplicates a code gate or another rule" in text
    assert "| F-01 |" in text.split("### 6a.")[1] and "| F-01 |" not in text.split("### 6a.")[0]   # not in the ordinary table
    assert "| F-02 |" in text.split("### 6a.")[0]
    assert "security check" in text and "required CI check" in text and "confirmed intent element" in text
    assert "### 6a" not in "\n".join(g1._findings(titles, {}))                                   # no block when there is none


@pytest.mark.covers("FR-01.11/AC150")
def test_a_retire_unit_may_record_change_and_remove_but_no_other_conversion_unit_may_and_it_gets_no_lock_exemption():
    def run(unit: str, kind: str, trips: list | None = None) -> list[str]:
        obs = {"unit": unit, "ac_records": [{"unit": unit, "kind": kind, "ac": "FR-01.01/AC01"}], "scope_frs": ["FR-01.01"], "lock_trips": trips or [],
               "approved_ids": ["F-01"], "required": []}
        return [s["condition"] for s in stops.evaluate(obs, partial=True)]
    assert run("Rt-F-01", "remove") == [] and run("Rt-F-01", "change") == [] and run("Wf-F-01", "change") == []
    assert run("T1", "change") == ["ac_record_kind"] and run("Wt-T-01", "remove") == ["ac_record_kind"]
    assert run("Rt-F-01", "add") == ["ac_record_kind"]
    trip = [{"path": "plugins/x/tests/golden/promise.lock.json", "cites": ["F-01"]}]
    assert run("Rt-F-01", "unchanged", trip) == ["promise_lock_trip"]                            # citing an approved id does not help: there is no lock before Tp


@pytest.mark.covers("FR-01.11/AC150")
def test_the_retire_unit_is_neither_a_wave_unit_nor_lock_exempt_and_its_id_is_checked():
    assert ids.is_retire_unit("Rt-F-03") and ids.retire_unit_for("F-03") == "Rt-F-03"
    for other in ("Rt-W-01", "Rt-F-1", "Wf-F-03", "T1", "Rt-F-03-x"):
        assert not ids.is_retire_unit(other)
    assert ids.wave_unit("Rt-F-03") is None and not ids.is_lock_exempt_unit("Rt-F-03")
    with pytest.raises(ValueError):
        ids.retire_unit_for("W-01")


@pytest.mark.covers("FR-01.11/AC150")
def test_the_final_report_names_the_retire_unit_and_refuses_a_retire_answer_without_one():
    assert cf.unit_label("Rt-F-03") == "retirement of finding F-03"
    closure = {"open_findings": [], "findings_problems": [], "weight_without_decision": [], "weight_default_later": [], "findings_default_later": []}
    base = dict(plugin="shipwright-x", units=[{"id": "T0", "status": "merged"}], prs={}, results={}, findings_text="- **F-01: x**\nDisposition: F-01: later\n", titles={},
                closure=closure, rows=[], savings=None, orphans=[])
    _doc, problems = cf.render(**base, resolved={"findings": {"F-01": "retire"}, "weight": {}})
    assert any("answered retire, but the loop has no retire unit Rt-F-01" in p for p in problems)
    _doc, problems = cf.render(**{**base, "units": [*base["units"], {"id": "Rt-F-01", "status": "merged"}]}, resolved={"findings": {"F-01": "retire"}, "weight": {}})
    assert not any("retire unit" in p for p in problems)


@pytest.mark.covers("FR-01.11/AC150")
def test_the_optional_golden_edits_approval_defaults_to_denied_and_a_no_stops_nothing():
    tpl = cd.template("shipwright-x", [], [], "fp")
    assert "golden_edits" in tpl["approvals"] and cd.OPTIONAL_APPROVALS == ("golden_edits",)
    answered = {**tpl, "approvals": dict.fromkeys(cd.APPROVALS, "yes")}
    assert cd.validate(answered, "shipwright-x", [], [], "fp") == []                # an answers file from before the question: valid, reads as no
    answered["approvals"]["golden_edits"] = None                                    # the template leaves it empty: reads as no
    assert cd.validate(answered, "shipwright-x", [], [], "fp") == []
    answered["approvals"]["golden_edits"] = "no"
    assert cd.validate(answered, "shipwright-x", [], [], "fp") == []
    answered["approvals"]["golden_edits"] = "maybe"
    assert any("golden_edits" in p for p in cd.validate(answered, "shipwright-x", [], [], "fp"))


@pytest.mark.covers("FR-01.11/AC150")
def test_a_retire_unit_records_only_under_its_own_id_and_a_bad_retire_list_is_named():
    rec = {"unit": "Rt-F-02", "kind": "remove", "ac": "FR-01.11/AC1"}
    ok = stops._ac_problems({"unit": "Rt-F-02", "scope_frs": ["FR-01.11"], "ac_records": [rec]})
    other = stops._ac_problems({"unit": "Rt-F-03", "scope_frs": ["FR-01.11"], "ac_records": [rec]})
    assert not any(p["condition"] == "ac_record_kind" for p in ok) and any(p["condition"] == "ac_record_kind" for p in other)
    tpl = cd.template("shipwright-x", ["F-01"], [], "fp", ["F-01"])
    tpl["retire"] = "F-01"
    assert any("retire must be a list" in e for e in cd.validate(tpl, "shipwright-x", ["F-01"], [], "fp", ["F-01"]))
