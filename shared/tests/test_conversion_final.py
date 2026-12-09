"""Closure, savings and the final report (campaign dfp-generator, G9), and the wave command end to end."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

from lib import conversion_closure as cc  # noqa: E402
from lib import conversion_decisions as cd  # noqa: E402
from lib import conversion_final as cf  # noqa: E402
from lib.conversion_gate1_text import plain_language_problems  # noqa: E402
from lib.findings_disposition import titles  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC96")

CLOSED = "| F-01 | One |\n| F-02 | Two |\n\nDisposition: F-01: unit Wf-F-01\nDisposition: F-02: later\n"
OPEN = "| F-01 | One |\n| F-02 | Two |\n\nDisposition: F-01: unit Wf-F-01\n"
MEASURE = {"tests": 120, "test_seconds": 84.5, "pins_replaced": 13, "orphans_removed": 0, "prompt_lines": 400, "gates": 9}
SAVINGS = {"version": 1, "tz": MEASURE, "after_wave": {**MEASURE, "tests": 118, "test_seconds": 80, "gates": 7},
           "removed": [{"row": "W-01", "name": "idle check", "kind": "verifier", "lines": 42, "runtime_seconds": 2.5, "runtime_source": "f0", "gates": 1},
                       {"row": "W-02", "name": "old job", "kind": "ci_job", "lines": 30, "runtime_seconds": None, "runtime_source": None, "gates": 1}]}


def weight_report():
    def e(i):
        return {"id": i, "kind": "verifier", "name": f"n-{i}", "source": f"s/{i}", "weight_without_promise": True, "shared": False, "removable": True}
    return {"entries": [e("a"), e("b")]}


def decisions(**kw):
    rows = cd.weight_rows(weight_report())
    data = cd.template("acme", ["F-01", "F-02"], rows, "fp")
    data["weight"] = {r["id"]: {"entry": r["entry"], "action": "remove", "intent": "take along"} for r in rows}
    return {**data, **kw}


def test_closure_refuses_open_findings():
    ok = cc.closure(CLOSED, decisions(), weight_report())
    assert ok["ok"] and ok["open_findings"] == []
    out = cc.closure(OPEN, decisions(), weight_report())
    assert not out["ok"] and out["open_findings"] == ["F-02"]
    twice = cc.closure(CLOSED + "Disposition: F-02: accepted\n", decisions(), weight_report())
    assert not twice["ok"] and any("more than one answer line" in p for p in twice["findings_problems"])
    stray = cc.closure(CLOSED + "Disposition: F-09: later\n", decisions(), weight_report())
    assert not stray["ok"] and any("F-09" in p for p in stray["findings_problems"])


def test_closure_refuses_a_weight_row_without_a_decision_and_defaults_a_late_row_to_later():
    d = decisions()
    d["weight"]["W-02"] = {"entry": "b", "action": None, "intent": None}
    out = cc.closure(CLOSED, d, weight_report())
    assert not out["ok"] and out["weight_without_decision"] == ["W-02"]
    gone = decisions()
    gone["weight"]["W-07"] = {"entry": "zz", "action": "keep", "intent": "later"}   # an answer for a row the list no longer holds
    got = cc.closure(CLOSED, gone, weight_report())
    assert got["weight_without_decision"] == ["W-07"]
    answered = decisions()
    del answered["weight"]["W-02"]   # a row found after gate 1: not in the answers, never removed, defaults to later
    late = cc.closure(CLOSED, answered, weight_report())
    assert late["ok"] and late["weight_default_later"] == ["W-02"]


def test_savings_need_both_measurements_and_complete_removals():
    got = cc.savings_problems(SAVINGS)
    assert got == []
    got = cc.savings_problems({k: v for k, v in SAVINGS.items() if k != "after_wave"})
    assert any("after_wave measurement is missing" in p for p in got)
    bad = copy.deepcopy(SAVINGS)
    bad["tz"]["tests"] = "many"
    bad["removed"][0]["runtime_source"] = None
    bad["removed"][1]["kind"] = "hook"
    bad["removed"][1]["runtime_seconds"] = 1.0
    problems = cc.savings_problems(bad)
    assert any("tz.tests" in p for p in problems) and any("runtime_source" in p for p in problems) and any("keep-only" in p for p in problems)
    hook = copy.deepcopy(SAVINGS)
    hook["removed"][1].update(kind="hook", runtime_seconds=None, runtime_source=None)   # untimed is the normal case, a removed hook is still refused
    got = cc.savings_problems(hook)
    assert any("keep-only" in p for p in got)
    got1 = cc.savings_problems(None)
    got2 = cc.removal_totals(SAVINGS["removed"])
    assert got1 and got2 == {"lines": 72, "gates": 2, "runtime_seconds": 2.5, "runtime_measured": 1, "runtime_not_measured": 1}


def render(findings=CLOSED, savings=SAVINGS, orphans=(), units=None, dec=None, probes=None):
    rows = cd.weight_rows(weight_report())
    d = dec or decisions()
    closed = cc.closure(findings, d, weight_report())
    valid = {**d, "findings": {"F-01": "take along", "F-02": "later"},   # the recorded answers are valid; closure is what sees a missing one
             "weight": {k: v if v["action"] else {**v, "action": "keep", "intent": "later"} for k, v in d["weight"].items()}}
    resolved = cd.resolve(valid)
    units = units or [{"id": "T0", "status": "merged"}, {"id": "Tz", "status": "merged"}, {"id": "Wf-F-01", "status": "merged"},
                      {"id": "Ww-W-01", "status": "merged"}, {"id": "Ww-W-02", "status": "merged"}]
    return cf.render(plugin="acme", units=units, prs={"T0": "#10", "Tz": "#14"}, results={"Tz": (30, 30)}, findings_text=findings, titles=titles(findings),
                     closure=closed, resolved=resolved, rows=rows, savings=savings, orphans=list(orphans), probes=probes)


def test_the_final_report_renders_units_savings_removals_and_findings_in_plain_language():
    doc, problems = render()
    assert problems == []
    for text in ("## What was built", "inventory of what the plugin does | merged | #10", "final conversion check | merged | #14 | 30 of 30", "fix of finding F-01",
                 "handling of gate W-01", "## What it saved", "| gates, checks and hooks | 9 | 7 | fell by 2 |", "| tests | 120 | 118 | fell by 2 |",   # both measurements
                 "## What the fix wave removed", "| W-01: idle check | verifier | 42 | 2.5 s (f0) | 1 |", "| W-02: old job | ci_job | 30 | not measured | 1 |",
                 "Together: 72 lines, 2.5 seconds of measured run time; 1 of 2 not measured, 2 gates.", "## Findings", "2 findings, 2 answered, 0 open", "F-02: Two",
                 "## Words used in this document"):
        assert text in doc, text
    assert plain_language_problems(doc) == []


def test_the_final_report_shows_the_probe_evidence_of_a_guarding_gate_removal():
    probes = {"version": 1, "records": [{"test_id": "t/test_p.py::test_x", "broken_condition": "the job is deleted", "red_run_id": "f0-17"}]}
    doc, problems = render(probes=probes)
    assert problems == [] and "- test t/test_p.py::test_x went red when: the job is deleted (run f0-17)" in doc and "cannot check that the run named was really red" in doc
    got = render()
    assert "Evidence kept" not in got[0]
    assert plain_language_problems(doc) == []


def test_the_final_report_asks_only_for_the_orphan_list_and_only_when_there_is_one():
    doc, problems = render()
    assert problems == [] and "Nothing. There are no orphans" in doc and "Should they be removed" not in doc
    doc, problems = render(orphans=["plugins/acme/tests/test_old.py", "plugins/acme/tests/test_older.py"])
    assert problems == [] and "Should they be removed? Answer yes or no for the whole list." in doc and "- plugins/acme/tests/test_older.py" in doc
    assert doc.count("Should they be removed") == 1


def test_the_final_report_does_not_close_over_open_findings_gates_without_decision_unmerged_units_or_missing_savings():
    doc, problems = render(findings=OPEN)
    assert "finding F-02 has no answer line" in problems and "The campaign cannot be closed yet" in doc and "Should they be removed" not in doc
    d = decisions()
    d["weight"]["W-01"] = {"entry": "a", "action": None, "intent": None}
    got = render(dec=d, orphans=["x.py"])
    assert "gate W-01 has no decision" in got[1]
    got = render(units=[{"id": "Tz", "status": "running"}])
    assert "unit Tz is running, not merged" in got[1]
    doc, problems = render(savings=None)
    assert any("savings.json is missing" in p for p in problems) and "Nothing to answer until" in doc
    half = {k: v for k, v in SAVINGS.items() if k != "after_wave"}
    doc, problems = render(savings=half)
    assert any("after_wave measurement is missing" in p for p in problems) and "measurements are incomplete" in doc


def test_released_units_are_listed_and_a_removal_without_a_merged_wave_unit_or_an_unknown_answer_is_an_open_point():
    units = [{"id": "T0", "status": "merged"}, {"id": "T2", "status": "failed", "failure_reason": "red twice"}]
    doc, problems = render(units=units)
    assert "## Units that were released" in doc and "red twice" in doc and "unit T2 is failed, not merged" in problems
    assert "the removal of W-01 is recorded (removed/W-01.json) but its fix-wave unit Ww-W-01 is not merged" in problems   # the fixture's wave units are absent here
    d = decisions()
    rows = cd.weight_rows(weight_report())
    odd = cd.resolve({**d, "findings": {"F-01": "take along", "F-02": "later"}})
    odd["weight"]["W-01"]["do"] = "mystery"
    doc, problems = cf.render(plugin="acme", units=[], prs={}, results={}, findings_text=CLOSED, titles={}, closure=cc.closure(CLOSED, d, weight_report()), resolved=odd, rows=rows,
                              savings=SAVINGS, orphans=[])
    assert "gate W-01 has an answer this report does not know" in problems and "W-01: n-a" not in doc


def test_a_gate_found_after_gate_1_is_reported_as_left_for_later():
    d = decisions()
    del d["weight"]["W-02"]
    doc, problems = render(dec=d)
    assert problems == [] and "found after the first approval: left for later" in doc


def test_an_approved_row_whose_wave_unit_is_missing_from_the_loop_is_an_open_point():
    d = decisions()
    resolved = cd.resolve({**d, "findings": {"F-01": "take along", "F-02": "later"}})
    rows = cd.weight_rows(weight_report())
    _doc, problems = cf.render(plugin="acme", units=[], prs={}, results={}, findings_text=CLOSED, titles={}, closure=cc.closure(CLOSED, d, weight_report()), resolved=resolved,
                               rows=rows, savings={**SAVINGS, "removed": []}, orphans=[])
    assert "F-01: answered fix, but the loop has no fix-wave unit Wf-F-01" in problems
