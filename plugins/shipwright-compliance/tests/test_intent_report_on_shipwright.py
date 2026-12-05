"""U6b "done when", on this repository: page one is at most about 40 lines and the json validates.

Renders the dashboard from the real tree (read-only: nothing is written) and checks the numbers
that do not move with ordinary work: the line budget, the published shape, one row per capability
of ``intent.md`` and one entry per key scenario. It also pins that the producer's path is the path
the snapshot registry decided on, which a plugin test can only read through the shared loader.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from scripts.lib._intent_report_render import PAGE_ONE_MARKER, page_one_lines
from scripts.lib.collectors._lib_loader import load_shared_lib
from scripts.lib.compliance_report import render
from scripts.lib.data_collector import collect_all
from scripts.lib.intent_report import PAGE_ONE_MAX_LINES, REPORT_RELPATH, validate_report

REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def rendered():
    if not (REPO_ROOT / ".shipwright" / "planning" / "intent.md").is_file():
        pytest.skip("not a checkout of the shipwright monorepo")
    return render(collect_all(REPO_ROOT))


@pytest.mark.covers("FR-01.10/AC20")
def test_page_one_is_within_its_budget_and_the_marker_closes_it(rendered):
    text, report = rendered
    assert PAGE_ONE_MARKER in text.splitlines()
    assert page_one_lines(text) <= PAGE_ONE_MAX_LINES
    assert report["page_one"] == {"max_lines": PAGE_ONE_MAX_LINES, "lines": page_one_lines(text)}


@pytest.mark.covers("FR-01.10/AC20")
def test_the_json_validates_against_the_published_shape(rendered):
    assert validate_report(rendered[1]) == []


@pytest.mark.covers("FR-01.10/AC20")
def test_one_row_per_capability_and_one_entry_per_scenario_of_intent_md(rendered):
    text, report = rendered
    intent = (REPO_ROOT / ".shipwright" / "planning" / "intent.md").read_text(encoding="utf-8")
    caps = re.findall(r"^- (CAP-\d+) ", intent, re.M)
    scns = re.findall(r"^- (SCN-\d+):", intent, re.M)
    assert [c["id"] for c in report["capabilities"]] == caps
    assert [s["id"] for s in report["scenarios"]] == scns
    page = text.split(PAGE_ONE_MARKER)[0]
    assert all(f"| {cap} " in page for cap in caps)             # the whole table fits on page one at this size


@pytest.mark.covers("FR-01.10/AC20")
def test_the_grade_line_is_the_first_thing_under_the_heading(rendered):
    text, report = rendered
    lines = text.splitlines()
    at = lines.index("## Intent Report")
    assert lines[at + 2] == f"> **{report['grade']['line']}**"
    assert report["grade"]["line"].startswith(f"Grade {report['grade']['letter']} (")


@pytest.mark.covers("FR-01.11")
def test_the_producers_path_is_the_one_the_snapshot_registry_decided_on():
    assert REPORT_RELPATH == load_shared_lib("derived_snapshots").INTENT_REPORT
