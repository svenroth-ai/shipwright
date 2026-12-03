"""The stop function (campaign dfp-generator, G9): one test per stop condition, each with the case that must NOT stop."""

from __future__ import annotations

import contextlib
import io
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

import conversion_wave as cli  # noqa: E402
from lib import conversion_stops as stops  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC94")


def conds(obs):
    return [s["condition"] for s in stops.evaluate(obs, partial=True)]   # the tests state only the facts that matter; the full-observation rule has its own test


FULL = {k: [] for k in ("replay_vs_model", "trace_moves", "approved_deltas", "units", "p17a", "ac_records", "listed_exempt", "scope_frs", "lock_trips", "required", "approved_ids")} | {"unit": "T2"}


def test_a_clean_observation_stops_nothing_and_a_missing_fact_is_never_read_as_nothing():
    assert stops.evaluate(FULL) == []
    with pytest.raises(ValueError, match="missing fact.*lock_trips"):
        stops.evaluate({k: v for k, v in FULL.items() if k != "lock_trips"})
    with pytest.raises(ValueError, match="missing fact"):
        stops.evaluate({})


def test_replay_and_model_disagreement_is_the_operators_to_decide():
    out = stops.evaluate({**FULL, "replay_vs_model": [{"scenario": "S3", "field": "tag"}]})
    assert [s["condition"] for s in out] == ["replay_model_disagreement"]
    assert out[0]["decided_by"] == "operator" and "P7" in out[0]["source"] and "never the runner" in out[0]["source"]


def test_a_trace_field_moved_stops_unless_an_approved_delta_names_exactly_that_field():
    moves = [{"scenario": "S1", "field": "tag"}, {"scenario": "S1", "field": "subject"}]
    assert conds({"trace_moves": moves}) == ["trace_moved_without_delta"] * 2
    deltas = [{"scenario": "S1", "field": "tag", "before": "a", "after": "b", "approver": "x", "date": "d"}]
    out = stops.evaluate({**FULL, "trace_moves": moves, "approved_deltas": deltas})
    assert len(out) == 1 and "S1, field subject" in out[0]["detail"] and "P9" in out[0]["source"]


def test_a_unit_red_twice_is_released_with_its_dependents_and_once_is_not_enough():
    units = [{"id": "T2", "red_count": 2, "depends_on": ["T1"]}, {"id": "T3", "depends_on": ["T2"]}, {"id": "Tw", "depends_on": ["T3"]},
             {"id": "T4", "red_count": 1, "depends_on": ["T1"]}, {"id": "T1", "depends_on": []}]
    out = stops.evaluate({**FULL, "units": units})
    assert [(s["condition"], s["action"]) for s in out] == [("unit_red_twice", "release_with_dependents")]
    assert "T2" in out[0]["detail"] and "T3, Tw" in out[0]["detail"] and "T4" not in out[0]["detail"]


def test_t1_or_tp_red_stops_the_campaign_even_after_one_failure():
    assert conds({"units": [{"id": "T1", "red_count": 1}]}) == ["t1_tp_red"]
    assert conds({"units": [{"id": "Tp", "status": "red"}]}) == ["t1_tp_red"]
    assert conds({"units": [{"id": "T2", "red_count": 1}]}) == []   # another unit red once is retried, not a stop
    assert conds({"units": [{"id": "Tp", "red_count": 2}]}) == ["t1_tp_red", "unit_red_twice"]


def test_the_unclear_p17a_case_stops_and_a_bug_or_new_behaviour_does_not():
    assert conds({"p17a": [{"item": "a refusal", "class": "unclear"}]}) == ["p17a_unclear"]
    assert conds({"p17a": [{"item": "x", "class": "bug"}, {"item": "y", "class": "new"}]}) == []
    assert conds({"p17a": [{"item": "z", "class": "maybe"}]}) == ["p17a_unclear"]   # an unknown class is asked, never guessed


def test_a_record_kind_other_than_unchanged_or_an_unlisted_exempt_item_stops_the_unit():
    def rec(kind, ac="FR-09.01/AC01"):
        return {"unit": "T2", "ac": ac, "kind": kind}

    base = {"scope_frs": ["FR-09.01"]}
    assert conds({**base, "ac_records": [rec("unchanged")]}) == []
    assert conds({**base, "ac_records": [rec("change")]}) == ["ac_record_kind"]
    assert conds({**base, "ac_records": [rec("add")]}) == ["ac_record_kind"]
    assert conds({**base, "ac_records": [rec("exempt", "item-1")]}) == ["ac_record_kind"]
    assert conds({**base, "ac_records": [rec("exempt", "item-1")], "listed_exempt": ["item-1"]}) == []
    wave = {**base, "unit": "Wf-F-01"}   # a wave unit writes the ac-at-start change/remove item (P21), but still no `add`
    assert conds({**wave, "ac_records": [rec("change"), rec("remove")]}) == []
    assert conds({**wave, "ac_records": [rec("add")]}) == ["ac_record_kind"]


def test_an_ac_outside_scope_frs_stops():
    out = stops.evaluate({**FULL, "scope_frs": ["FR-09.01"], "ac_records": [{"unit": "T2", "ac": "FR-09.02.AC03", "kind": "unchanged"}]})
    assert [s["condition"] for s in out] == ["ac_outside_scope"] and "FR-09.02" in out[0]["detail"]
    assert conds({"scope_frs": ["FR-09.01"], "ac_records": [{"unit": "T2", "ac": "FR-09.01.AC03", "kind": "unchanged"}]}) == []
    assert conds({"ac_records": [{"unit": "T2", "ac": "nonsense", "kind": "unchanged"}]}) == ["ac_outside_scope"]   # no scope given: nothing is in scope


def test_a_promise_lock_trip_stops_except_a_wave_units_lock_or_required_change_that_cites_a_gate_approved_id():
    def trip(path, cites=None, unit="Wf-F-01", **extra):
        return {"lock_trips": [{"path": path, "cites": cites or []}], "approved_ids": ["F-01"], "required": ["shared/testkit/golden_trace.py"], "unit": unit, **extra}
    assert conds(trip("plugins/x/tests/test_promise_a.py", ["F-01"])) == ["promise_lock_trip"]   # a promise test body is no authorized change, cited or not
    for lock in ("promise.lock.json", "golden.lock.json", "approved_deltas.json"):
        assert conds(trip(f"plugins/x/tests/golden/{lock}")) == ["promise_lock_trip"]   # the lock files need a cited approved id
        assert conds(trip(f"plugins/x/tests/golden/{lock}", ["F-01"])) == []
        assert conds(trip(f"plugins/x/tests/golden/{lock}", ["F-09"])) == ["promise_lock_trip"]   # an id nobody approved
        assert conds(trip(f"plugins/x/tests/golden/{lock}", ["F-01"], unit="T2")) == ["promise_lock_trip"]   # before the wave a lock trip always stops
    assert conds(trip("shared/testkit/golden_trace.py")) == ["promise_lock_trip"]   # a REQUIRED file without a cited id
    assert conds(trip("shared/testkit/golden_trace.py", ["F-01"])) == []   # ... with a gate-approved id
    assert conds(trip("shared/testkit/golden_trace.py", ["F-01"], unit="Tr")) == ["promise_lock_trip"]
    assert conds(trip("shared/testkit/other.py", ["F-01"])) == ["promise_lock_trip"]   # citing an id does not authorize an arbitrary file
    assert conds(trip("plugins/x/golden.lock.json", ["not-an-id"])) == ["promise_lock_trip"]
    home = {"golden_dir": "plugins/x/tests/golden"}
    assert conds(trip("plugins/x/tests/golden/golden.lock.json", ["F-01"], **home)) == []
    assert conds(trip("elsewhere/golden.lock.json", ["F-01"], **home)) == ["promise_lock_trip"]   # a file of that name anywhere else is not the lock


def test_an_unknown_observation_key_is_refused_so_a_typo_cannot_read_as_nothing_to_stop():
    with pytest.raises(ValueError, match="unknown observation key"):
        stops.evaluate({"trace_move": [{"scenario": "S1", "field": "x"}]})
    with pytest.raises(ValueError):
        stops.evaluate([])
    with pytest.raises(ValueError, match="unknown observation key"):
        stops.evaluate({**FULL, "trace_move": []})


def test_every_condition_names_its_source():
    assert set(stops.CONDITIONS) == {"replay_model_disagreement", "trace_moved_without_delta", "unit_red_twice", "t1_tp_red", "p17a_unclear",
                                     "ac_record_kind", "ac_outside_scope", "promise_lock_trip"}
    assert all(v for v in stops.CONDITIONS.values())


def test_the_stop_command_prints_the_stops_and_exits_one(tmp_path):
    obs = tmp_path / "obs.json"
    obs.write_text(json.dumps({**FULL, "p17a": [{"item": "x", "class": "unclear"}]}), encoding="utf-8")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = cli.main(["stop", "--observation", str(obs)])
    assert rc == 1 and json.loads(out.getvalue())["stops"][0]["condition"] == "p17a_unclear"
    obs.write_text(json.dumps(FULL), encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        assert cli.main(["stop", "--observation", str(obs)]) == 0
    obs.write_text("{}", encoding="utf-8")   # a missing fact is refused, never read as nothing to stop
    with contextlib.redirect_stderr(io.StringIO()) as err:
        assert cli.main(["stop", "--observation", str(obs)]) == 2
    assert "missing fact" in err.getvalue()
    obs.write_text('{"nope": 1}', encoding="utf-8")
    with contextlib.redirect_stderr(io.StringIO()):
        assert cli.main(["stop", "--observation", str(obs)]) == 2
