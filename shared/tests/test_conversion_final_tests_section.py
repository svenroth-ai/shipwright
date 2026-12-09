"""The final report's test section (campaign dfp-binding, G13): counts before and after, removals, what was left, an undone removal, frozen-file changes;
and the id shapes every consumer of a unit id agrees on."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from conversion_removal_helpers import A, ONE, T, T0, TWO, B, Camp, git, without_a  # noqa: E402
from lib import conversion_ids, conversion_stops, conversion_wave  # noqa: E402
from lib.conversion_closure import MEASURES  # noqa: E402
from lib.conversion_final import _gate_rows, _unit_of, unit_label  # noqa: E402
from lib.conversion_final_tests import section  # noqa: E402
from lib.conversion_removal_record import removals, safe_test_id  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC121")
FILE = f"{T}/test_cand_a.py"


def _report(camp: Camp) -> tuple[int, str]:
    git(camp.root, "switch", "-q", "main")
    measured = dict.fromkeys(MEASURES, 1)
    (camp.t0 / "savings.json").write_text(json.dumps({"version": 1, "tz": measured, "after_wave": measured}), encoding="utf-8")
    done = camp.wave("final")
    assert done.returncode in (0, 1), done.stderr
    return done.returncode, done.stdout


def test_a_merged_removal_closes_the_report_with_counts_before_and_after(tmp_path):
    camp = Camp(tmp_path)
    uid = camp.branch(A, {FILE: None})
    camp.merge(uid)
    code, doc = _report(camp)
    assert code == 0, doc
    assert "| tests | 4 | 3 |" in doc and "| not bound to a rule | 2 | 1 |" in doc and "| bound to a rule | 2 | 2 |" in doc
    assert "Removed: 1. Left for later: 0. Undone after removal: 0." in doc and f"| T-01: `{A}` | removed |" in doc


def test_a_removal_that_was_undone_is_shown_as_undone_not_as_removed(tmp_path):
    camp = Camp(tmp_path)
    uid = camp.branch(A, {FILE: None})
    camp.merge(uid)
    camp.on_main({FILE: ONE}, "revert the removal")
    code, doc = _report(camp)
    assert "undone: the test is back" in doc and "Removed: 0. Left for later: 0. Undone after removal: 1." in doc, doc


def test_a_test_left_for_later_shows_its_reason_and_a_unit_that_gave_up_is_marked(tmp_path):
    camp = Camp(tmp_path, {"test_cand_a.py": TWO})
    one = camp.branch(A, outcome="later", cause="runner_gave_up", note="the tool crashed")
    assert camp.check(one)[0] == 0
    camp.merge(one)
    two = camp.branch(B, {FILE: without_a().replace("\n\ndef test_alone_b():\n    import lonely\n    assert lonely.lonely() + 1 == 3\n", "")
                          + "\n\ndef test_alone_a():\n    import lonely\n    assert lonely.lonely() == 2\n"})
    camp.merge(two)
    code, doc = _report(camp)
    assert "left for later (it still qualified: the unit gave up): the tool crashed" in doc and "Left for later: 1." in doc, doc


def test_a_proposed_removal_without_a_unit_keeps_the_campaign_open(tmp_path):
    camp = Camp(tmp_path)
    camp.units = [u for u in camp.units if not u["id"].startswith("Wt")]
    camp.save_state()
    code, doc = _report(camp)
    assert code == 1 and "the loop holds no unit for it" in doc


def test_a_row_that_contradicts_the_tree_is_a_problem():
    row = {"row": "T-01", "test": A, "unit": "Wt-T-01", "status": "merged", "released": False, "pr": "#1", "present_now": True,
           "absent_at_merge": False, "recorded": {"outcome": "removed", "test": A, "note": "n"}}
    _lines, problems = section({"ran": True, "removals": [row], "kept": [], "lonely": ["plugins/acme/scripts/lib/lonely.py"]})
    assert any("still there after the merge" in p for p in problems) and any("no running test exercises" in p for p in problems)
    gone_before = {**row, "present_now": False, "absent_at_merge": True, "absent_before": True}
    lines, problems = section({"ran": True, "removals": [gone_before], "kept": []})
    assert any("already gone before" in p for p in problems) and "Removed: 0. Left for later: 0. Undone after removal: 0." in lines


def test_a_panel_that_did_not_run_is_said_and_a_campaign_without_one_says_nothing():
    assert "did not run" in "\n".join(section({"not_run": True})[0])
    assert section({}) == ([], [])


def test_the_approved_changes_of_frozen_files_are_listed_per_unit(tmp_path):
    camp = Camp(tmp_path)
    delta = [{"scenario": "plugins/acme/tests/golden/S1.trace.json", "after": "x", "authority": {"kind": "chat", "ref": "said so"}}]
    sha = camp.on_main({"plugins/acme/tests/golden/approved_deltas.json": json.dumps(delta)}, "a unit approves a change")
    camp.units.append({"id": "T1", "status": "merged", "merged_commit": sha})
    camp.save_state()
    camp.merge(camp.branch(A, {FILE: None}))
    _code, doc = _report(camp)
    assert "## Changes of frozen files" in doc and "EXCEPTION plugins/acme/tests/golden/S1.trace.json | behaviour | chat said so" in doc, doc


@pytest.mark.parametrize("uid, kind, row, exempt, label", [
    ("Wf-F-01", "Wf", "F-01", True, "fix of finding F-01"),
    ("Ww-W-02", "Ww", "W-02", True, "handling of gate W-02"),
    ("Wt-T-03", "Wt", "T-03", False, "removal of test T-03"),
])
def test_each_wave_unit_kind_is_read_the_same_by_every_consumer(uid, kind, row, exempt, label):
    assert conversion_ids.wave_unit(uid) == (kind, row) and conversion_ids.unit_for_row(row) == uid
    assert conversion_ids.is_lock_exempt_unit(uid) is exempt and unit_label(uid) == label
    assert (conversion_wave.unit_target(uid) is not None) is exempt and conversion_ids.is_removal_unit(uid) is (kind == "Wt")
    assert bool(conversion_stops.ID_RE.match(row)) is exempt and _unit_of(row) == uid   # the report's existence and removed-row checks
    if kind == "Ww":
        assert "| yes |" in _gate_rows([{"id": row, "name": "g"}], {"weight": {row: {"do": "remove"}}}, [], [{"id": uid, "status": "merged"}])[-1]


def test_a_lock_trip_in_a_removal_unit_always_stops_even_when_it_cites_an_approved_id():
    obs = {"replay_vs_model": [], "trace_moves": [], "approved_deltas": [], "units": [], "p17a": [], "ac_records": [], "listed_exempt": [], "scope_frs": [],
           "unit": "Wt-T-01", "required": [], "approved_ids": ["W-01", "T-01"], "lock_trips": [{"path": "a/promise.lock.json", "cites": ["W-01", "T-01"]}]}
    assert [s["condition"] for s in conversion_stops.evaluate(obs)] == ["promise_lock_trip"]


@pytest.mark.parametrize("bad", ["a b.py::test_x", "/abs/test_a.py::test_x", "../test_a.py::test_x", "t.py::test_x`rm`", "t.py", "t.py::test x"])
def test_a_test_id_that_is_not_a_plain_path_and_name_is_refused(bad):
    assert not safe_test_id(bad)


def test_an_unsealed_record_names_no_removal(tmp_path):
    camp = Camp(tmp_path)
    assert removals(camp.record) == [("T-01", A)]
    with pytest.raises(ValueError):
        removals({**camp.record, "sealed_at": None})

OTHER = f"{T}/test_gate.py"


def test_a_test_lost_without_an_approved_removal_is_a_problem(tmp_path):
    camp = Camp(tmp_path)
    camp.on_main({OTHER: None}, "somebody deletes a test")
    camp.merge(camp.branch(A, {FILE: None}))
    code, doc = _report(camp)
    assert code == 1 and "no approved removal explains it" in doc and OTHER in doc, doc


@pytest.mark.covers("FR-01.11/AC150")
@pytest.mark.parametrize("how", ["orphan", "gate unit", "moved", "prose pin", "retire unit"])
def test_a_lost_test_the_campaign_can_explain_keeps_the_report_closed(tmp_path, how):
    extra, body = f"{T}/test_extra.py", "def test_extra():\n    pass\n"
    camp = Camp(tmp_path)
    pins = {f"{T0}/pins.json": json.dumps({"pinned_files": {extra: ["test_extra"]}})} if how == "prose pin" else {}
    camp.unit_row("T0").update(merged_commit=camp.on_main({extra: body, **pins}, "the tree after T0"))
    files = {extra: None}
    if how == "orphan":
        files[f"{T0}/orphans.json"] = json.dumps({"orphans": ["test_extra.py"]})
    if how == "moved":
        files[f"{T}/test_extra_moved.py"] = body
    sha = camp.on_main(files, "the conversion moves on")
    if how == "gate unit":
        camp.units.append({"id": "Ww-W-01", "status": "merged", "merged_commit": sha})
    if how == "retire unit":
        camp.units.append({"id": "Rt-F-01", "status": "merged", "merged_commit": sha})
    camp.save_state()
    camp.merge(camp.branch(A, {FILE: None}))
    _code, doc = _report(camp)
    assert "no approved removal explains it" not in doc, doc
    if how == "retire unit":
        assert f"`{extra}::test_extra` (retired by Rt-F-01)" in doc, doc
    if how in ("moved", "prose pin"):
        assert f"`{extra}::test_extra` ({how})" in doc, doc
