"""The fix-wave units tell their runner to run the wave checker before finishing (campaign dfp-generator, G9)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
LIB = Path(__file__).resolve().parents[1] / "scripts" / "lib"
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

import conversion_extend_units as eunits  # noqa: E402


@pytest.mark.covers("FR-01.27/AC95")
def test_every_fix_wave_unit_names_the_checker_with_its_own_id_and_the_command_exists():
    d = {"plugin": "shipwright-x", "scenarios": [], "findings_file": "f.md"}
    dec = {"findings": {"F-01": "fix"}, "weight": {"W-02": {"entry": "e", "do": "remove"}, "W-03": {"entry": "e3", "do": "write_promise"}}}
    specs = {u["id"]: u["spec"] for u in eunits.units_after_gate(d, "dfp-x", "d.json", {}, dec)}
    for unit in ("Wf-F-01", "Ww-W-02", "Ww-W-03"):
        assert f"conversion_wave.py check --definition d.json --base origin/main --run-id <your run id> --campaign-dir <campaign_worktree>/.shipwright/planning/iterate/campaigns/dfp-x --state <state_path> --t0-dir .shipwright/planning/campaigns/dfp-x-t0 --unit {unit}`" in specs[unit]
        assert "Commit first" in specs[unit] and "`<campaign_worktree>` and `<state_path>` are in your brief" in specs[unit]   # the answers and the loop state are not in the unit's own worktree
    assert (ROOT / "shared" / "scripts" / "tools" / "conversion_wave.py").is_file()   # the command the text names
    assert "conversion_wave.py check" not in specs["Tz"]


@pytest.mark.covers("FR-01.27/AC96")
def test_the_units_say_who_writes_which_part_of_savings_and_orphans_and_how_a_removal_is_named():
    d = {"plugin": "shipwright-x", "scenarios": [], "findings_file": "f.md"}
    dec = {"findings": {}, "weight": {"W-02": {"entry": "e", "do": "remove"}}}
    specs = {u["id"]: u["spec"] for u in eunits.units_after_gate(d, "dfp-x", "d.json", {}, dec)}
    t0 = ".shipwright/planning/campaigns/dfp-x-t0"
    assert f"{t0}/savings.json" in specs["Tz"] and "`tz`" in specs["Tz"] and "The orchestrator measures `after_wave` after the last wave unit has merged" in specs["Tz"]
    assert f"{t0}/orphans.json" in specs["Tz"] and "an empty list when there are none" in specs["Tz"]
    wave_text = specs["Ww-W-02"]
    assert "--removals FILE" in wave_text and f"{t0}/probe_records.json" in wave_text and f"{t0}/savings.json" in wave_text
    assert f"{t0}/removed/W-02.json" in wave_text and "The orchestrator measures `after_wave`" in wave_text and "after the last wave unit has merged" in wave_text   # who writes which, and when
