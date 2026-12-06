"""The gate-1 report reads exactly the folder and files that T0 (``conversion_campaign.py init``) tells the unit to write (G7).

The two live in different trees (the shared tool must not import the plugin), so this test is the one place that pins them together.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "lib"))
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

import conversion_campaign_units as cunits  # noqa: E402
import conversion_report as report  # noqa: E402

DEFINITION = json.loads((ROOT / "shared" / "tests" / "fixtures" / "conversion_definitions" / "grade.json").read_text(encoding="utf-8"))


@pytest.mark.covers("FR-01.11/AC83")
def test_the_report_reads_the_files_and_folder_t0_writes(tmp_path):
    assert report.T0_FILES == cunits.T0_OUTPUTS
    slug = cunits.campaign_slug_for(DEFINITION)
    assert report.t0_dir_for(DEFINITION, tmp_path, None) == tmp_path / cunits.t0_dir(slug)


@pytest.mark.covers("FR-01.11/AC108")
def test_the_binding_stamp_init_writes_is_the_one_gate_1_looks_for():
    assert report.BINDING_MARKER == cunits.BINDING_MARKER and cunits.T0_OUTPUTS["binding"] == "binding.json" and cunits.BINDING_VERSION == 1


@pytest.mark.covers("FR-01.11/AC83")
@pytest.mark.parametrize("fixture", ["grade.json", "changelog_p0.json"])
def test_the_folder_does_not_depend_on_the_findings_file_name(tmp_path, fixture):
    d = json.loads((ROOT / "shared" / "tests" / "fixtures" / "conversion_definitions" / fixture).read_text(encoding="utf-8"))
    assert report.t0_dir_for(d, tmp_path, None) == tmp_path / cunits.t0_dir(cunits.campaign_slug_for(d))
    assert report.t0_dir_for(d, tmp_path, str(tmp_path / "x")) == tmp_path / "x"
