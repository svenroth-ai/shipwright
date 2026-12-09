"""Fix round 5 of the wave tools (campaign dfp-generator, G9): a conditional row that falls back needs no AC item, probe records are read at HEAD."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

import conversion_wave_inputs as inputs  # noqa: E402
from lib import conversion_decisions as cd  # noqa: E402
from lib import conversion_wave as wave  # noqa: E402
from shared.tests.test_conversion_wave import RESOLVED, change, ctx  # noqa: E402
from shared.tests.test_conversion_wave_cli import CAMPAIGN, T0, commit, git, make_repo, run  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC94", "FR-01.11/AC95", "FR-01.11/AC96")

RES = {**RESOLVED, "weight": {**RESOLVED["weight"], "W-03": {"entry": "e-guard", "do": "remove_if_tp_test"}}}


def bare(**kw):
    """A change with no AC item at all (the shared helper injects a default one, which hid the rule)."""
    return {**change("Ww-W-03", ac_items=[]), **kw}


# --- a conditional row that falls back has nothing to authorize ------------------------------------------------------------------------------

def test_a_conditional_unit_that_changes_nothing_needs_no_ac_item_and_records_the_row_later():
    out = wave.check(bare(), ctx(resolved=RES))
    assert out["ok"] is True and out["fallback_later"] is True, out


@pytest.mark.parametrize("extra", [{"moves": [{"scenario": "p::t", "field": None}]}, {"deltas": [{"scenario": "s", "field": "f", "cites": ["W-03"]}]},
                                   {"removals": [{"row": "W-03", "files": ["plugins/acme/scripts/gone.py"]}]}, {"gone": ["x"]}, {"required_dropped": ["a.py"]}])
def test_the_same_unit_with_a_move_a_delta_or_a_removal_still_needs_its_ac_item(extra):
    out = wave.check(bare(**extra), ctx(resolved=RES))
    assert any("no ac-at-start" in r for r in out["refusals"]), out


def test_a_unit_that_is_not_conditional_still_needs_its_ac_item_when_it_moves_a_lock_entry():
    for unit in ("Ww-W-01", "Ww-W-07", "Wf-F-01"):
        out = wave.check({**bare(), "unit": unit, "moves": [{"scenario": "p::t", "field": None}]}, ctx())   # a unit that moves a lock entry still needs it
        assert any("no ac-at-start" in r for r in out["refusals"]), unit


def test_the_command_exits_clean_for_a_falling_back_conditional_unit_without_an_ac_item(tmp_path):
    repo = make_repo(tmp_path)
    recorded = json.loads((repo / CAMPAIGN / "decisions.recorded.json").read_text(encoding="utf-8"))
    wid = sorted(recorded["weight"])[0]
    recorded["weight"][wid] = {**recorded["weight"][wid], "action": "remove_conditional", "intent": "take along", "tp_test": ""}
    (repo / CAMPAIGN / "decisions.recorded.json").write_text(json.dumps(recorded), encoding="utf-8")
    (repo / CAMPAIGN / "decisions.resolved.json").write_text(json.dumps({"resolved": cd.resolve(recorded)}), encoding="utf-8")
    chg = repo / "change.json"
    chg.write_text(json.dumps({"unit": f"Ww-{wid}", "ac_items": []}), encoding="utf-8")
    rc, out, err = run(repo, "check", "--unit", f"Ww-{wid}", "--change", str(chg))
    verdict = json.loads(out)
    assert rc == 0 and verdict["fallback_later"] is True and verdict["refusals"] == [], err
    chg.write_text(json.dumps({"unit": f"Ww-{wid}", "ac_items": [], "moves": [{"scenario": "p::t", "field": None}]}), encoding="utf-8")
    rc, out, _err = run(repo, "check", "--unit", f"Ww-{wid}", "--change", str(chg))
    assert rc == 1 and any("no ac-at-start" in r for r in json.loads(out)["refusals"])


# --- probe records are read at HEAD and parsed like every other input ------------------------------------------------------------------------

def test_a_probe_file_committed_at_head_and_deleted_locally_is_refused(tmp_path):
    repo = make_repo(tmp_path)
    probes = repo / T0 / "probe_records.json"
    probes.write_text(json.dumps({"version": 1, "records": [{"test_id": "t::t", "row": "W-09", "broken_condition": "x", "red_run_id": "r"}]}), encoding="utf-8")
    git(repo, "init", "-q")
    base = commit(repo, "base")
    probes.unlink()
    rc, _out, err = run(repo, "check", "--unit", "Wf-F-01", "--base", base)
    assert rc == 2 and "the probe records" in err and "differs from its committed version" in err


def test_the_branch_point_side_is_parsed_with_the_same_rules_as_the_head_side():
    assert inputs.parse_json(None, "x") is None
    assert inputs.parse_json("\ufeff" + '{"a": 1}', "x") == {"a": 1}
    with pytest.raises(inputs.Unusable, match="cannot read"):
        inputs.parse_json('{"a": 1, "a": 2}', "probe_records.json at the branch point")
    with pytest.raises(inputs.Unusable, match="not a JSON object"):
        inputs.parse_json("[1]", "x")
