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


@pytest.mark.covers("FR-01.11/AC95")
def test_every_fix_wave_unit_names_the_checker_with_its_own_id_and_the_command_exists():
    d = {"plugin": "shipwright-x", "scenarios": [], "findings_file": "f.md"}
    dec = {"findings": {"F-01": "fix"}, "weight": {"W-02": {"entry": "e", "do": "remove"}, "W-03": {"entry": "e3", "do": "write_promise"}}}
    specs = {u["id"]: u["spec"] for u in eunits.units_after_gate(d, "dfp-x", "d.json", {}, dec)}
    for unit in ("Wf-F-01", "Ww-W-02", "Ww-W-03"):
        assert f"conversion_wave.py check --definition d.json --base origin/main --run-id <your run id> --unit {unit}`" in specs[unit]
    assert (ROOT / "shared" / "scripts" / "tools" / "conversion_wave.py").is_file()   # the command the text names
    assert "conversion_wave.py check" not in specs["Tz"]
