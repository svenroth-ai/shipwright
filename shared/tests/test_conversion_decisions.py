"""The decisions file rules on their own, with a synthetic weight list (campaign dfp-generator, G7): each wrong answer, ids, outcomes."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "scripts"))

from lib import conversion_decisions as cd  # noqa: E402

FINDING_IDS = ["F-01", "F-02", "F-03"]


def _entry(i, kind="verifier", shared=False, removable=True):
    return {"id": i, "kind": kind, "name": f"name-{i}", "source": f"src/{i}", "weight_without_promise": True, "shared": shared, "removable": removable}


REPORT = {"entries": [_entry("b-gate"), _entry("a-hook", "hook", removable=True), _entry("c-shared", "ci_job", shared=True), _entry("d-gate"),
                      {**_entry("anchored"), "weight_without_promise": False}]}
ROWS = cd.weight_rows(REPORT)
GATE = next(r for r in ROWS if r["entry"] == "b-gate")
HOOK = next(r for r in ROWS if r["entry"] == "a-hook")
SHARED = next(r for r in ROWS if r["entry"] == "c-shared")


def answers():
    data = cd.template("acme", FINDING_IDS, ROWS, "fp")
    data["approvals"] = dict.fromkeys(cd.APPROVALS, "yes")
    data["findings"] = {"F-01": "take along", "F-02": "later", "F-03": "no"}
    for r in ROWS:
        data["weight"][r["id"]].update(action="keep", intent="later")
    return data


def problems(mutate):
    data = answers()
    mutate(data)
    return cd.validate(data, "acme", FINDING_IDS, ROWS, "fp")


@pytest.mark.covers("FR-01.27/AC84")
def test_the_rows_are_numbered_by_entry_and_a_mislabelled_hook_or_shared_gate_is_never_removable():
    assert [(r["id"], r["entry"]) for r in ROWS] == [("W-01", "a-hook"), ("W-02", "b-gate"), ("W-03", "c-shared"), ("W-04", "d-gate")]
    assert [r["removable"] for r in ROWS] == [False, True, False, True]   # the hook says removable in weight.json; the row does not


@pytest.mark.covers("FR-01.27/AC84")
def test_a_complete_file_is_valid_and_each_wrong_answer_is_named():
    assert problems(lambda d: None) == []
    assert any("not a finding of the findings file" in p for p in problems(lambda d: d["findings"].update({"F-77": "no"})))
    no_f03 = problems(lambda d: d["findings"].pop("F-03"))
    assert any("F-03: no answer" in p for p in no_f03)
    assert any("got 'maybe'" in p for p in problems(lambda d: d["findings"].update({"F-01": "maybe"})))
    assert any("approval canary" in p for p in problems(lambda d: d["approvals"].update({"canary": "perhaps"})))
    for row in (HOOK, SHARED):
        assert any(f"weight {row['id']}" in p and "can only be kept" in p for p in problems(lambda d: d["weight"][row["id"]].update(action="remove")))
    assert any("names the promise test" in p for p in problems(lambda d: d["weight"][GATE["id"]].update(action="remove_conditional")))
    assert problems(lambda d: d["weight"][GATE["id"]].update(action="remove_conditional", tp_test="tests/test_x.py::test_proves_it")) == []
    assert any("tp_test belongs" in p for p in problems(lambda d: d["weight"][GATE["id"]].update(tp_test="x")))
    assert any("entry is 'other'" in p for p in problems(lambda d: d["weight"][GATE["id"]].update(entry="other")))
    assert any("W-99: not a row" in p for p in problems(lambda d: d["weight"].update({"W-99": {}})))
    no_gate = problems(lambda d: d["weight"].pop(GATE["id"]))
    assert any(f"{GATE['id']}: no answer" in p for p in no_gate)
    assert any("must be an object" in p for p in problems(lambda d: d["weight"].update({GATE["id"]: None})))
    assert any("unknown field" in p for p in problems(lambda d: d["weight"][GATE["id"]].update(note="x")))
    assert any("plugin is" in p for p in cd.validate({**answers(), "plugin": "x"}, "acme", FINDING_IDS, ROWS, "fp"))
    assert any("t0_fingerprint" in p for p in cd.validate(answers(), "acme", FINDING_IDS, ROWS, "other"))
    assert cd.validate([], "acme", [], []) == ["the decisions file must be a JSON object"]


@pytest.mark.covers("FR-01.27/AC84")
def test_a_changed_weight_list_is_caught_by_the_entry_each_answer_repeats():
    rows = cd.weight_rows({"entries": [_entry("aaa-first"), *REPORT["entries"]]})   # a new entry sorts first and renumbers the others
    assert any("the list changed" in p for p in cd.validate(answers(), "acme", FINDING_IDS, rows, "fp"))


@pytest.mark.covers("FR-01.27/AC84")
def test_only_gates_hooks_and_checks_can_become_weight_rows():
    assert [r["entry"] for r in cd.weight_rows({"entries": [_entry("t", "test"), _entry("g")]})] == ["g"]   # an ordinary test never gets a row (P18)
    with pytest.raises(ValueError, match="knows only"):
        cd.weight_rows({"entries": [_entry("m", "mystery")]})


@pytest.mark.covers("FR-01.27/AC84")
def test_ids_found_after_the_gate_never_renumber_the_answered_ones_and_sort_as_numbers():
    known = {r["id"]: r["entry"] for r in ROWS}
    again = cd.weight_rows({"entries": [_entry("aaa-late"), *REPORT["entries"]]}, known)
    assert {r["id"]: r["entry"] for r in again if r["entry"] != "aaa-late"} == known
    assert [r["id"] for r in again if r["entry"] == "aaa-late"] == ["W-05"]
    many = cd.weight_rows({"entries": [_entry(f"e{i:03d}") for i in range(1, 112)]})
    assert [r["id"] for r in many][:3] == ["W-01", "W-02", "W-03"] and many[-1]["id"] == "W-111" and [r["id"] for r in many][98:101] == ["W-99", "W-100", "W-101"]


@pytest.mark.covers("FR-01.27/AC84")
def test_every_answer_pair_resolves_to_its_one_outcome():
    expect = {"later": "later", "no": "nothing"}
    take = {"keep": "write_promise", "remove": "remove", "remove_conditional": "remove_if_tp_test"}
    for action in cd.ACTIONS:
        for intent in cd.INTENTS:
            data = answers()
            data["weight"][GATE["id"]].update(action=action, intent=intent)
            if action == "remove_conditional":
                data["weight"][GATE["id"]]["tp_test"] = "t.py::test_x"
            got = cd.resolve(data)["weight"][GATE["id"]]
            assert got["do"] == (take[action] if intent == "take along" else expect[intent])
            assert ("tp_test" in got) == (action == "remove_conditional")
    assert cd.resolve(answers())["findings"] == {"F-01": "fix", "F-02": "later", "F-03": "nothing"}



@pytest.mark.covers("FR-01.27/AC84")
def test_every_kind_the_weight_sources_can_emit_is_accepted_and_a_repeated_entry_id_is_refused():
    kinds = ("hook", "verifier", "ci_job", "guard", "other")
    assert len(cd.weight_rows({"entries": [_entry(f"e-{k}", k) for k in kinds]})) == len(kinds)
    with pytest.raises(ValueError, match="twice"):
        cd.weight_rows({"entries": [_entry("same"), _entry("same")]})
