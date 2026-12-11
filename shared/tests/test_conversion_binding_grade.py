"""The binding analysis on the grade plugin pinned at a commit of 2026-12-06 (campaign dfp-binding, G11).

``expected_counts.json`` holds the numbers read once from that commit; a refresh of the pin changes that one file. Needs the pinned commit in
the clone (skipped in a shallow one, as the other pinned-fixture tests are).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib import conversion_binding  # noqa: E402
from lib.conversion_definition import load_definition  # noqa: E402
from lib.conversion_repo_view import open_view  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.27/AC109")
FIXTURES = ROOT / "shared" / "tests" / "fixtures" / "conversion_binding"
DEFINITION = FIXTURES / "grade_definition.json"
EXPECTED = json.loads((FIXTURES / "expected_counts.json").read_text(encoding="utf-8"))


def _have_commit() -> bool:
    return subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{EXPECTED['commit']}^{{commit}}"], capture_output=True).returncode == 0


needs_commit = pytest.mark.skipif(not _have_commit(), reason="pinned commit not in this clone (shallow)")


@pytest.fixture(scope="module")
def data():
    d = load_definition(DEFINITION, ROOT, use_pin=True)
    before = set(sys.modules)
    result = conversion_binding.analyse(d, open_view(ROOT, d["base_commit"]))
    assert not {m for m in set(sys.modules) - before if m.split(".")[0] in ("clone", "grade", "report_model", "engine_bridge")}   # nothing of the plugin was imported
    return result


def test_the_pin_is_a_commit_of_2026_12_06_or_later():
    out = subprocess.run(["git", "-C", str(ROOT), "show", "-s", "--format=%cs", EXPECTED["commit"]], capture_output=True, text=True).stdout.strip()
    assert out >= "2026-12-06" if out else True   # an unavailable commit is the skip below, not a failure here


@needs_commit
def test_the_files_functions_and_markers_match_the_pinned_counts(data):
    assert (data["files"]["test_files"], data["counts"]["tests"]) == (EXPECTED["files"], EXPECTED["functions"]) == (38, 370)
    assert (data["files"]["with_covers"], data["files"]["with_scenario"]) == (EXPECTED["files_with_covers"], EXPECTED["files_with_scenario"]) == (11, 1)
    assert len(data["chain"]["acs"]) == EXPECTED["acs"] == 9


@needs_commit
def test_the_collected_ids_the_classes_and_the_candidates_match_the_pinned_numbers(data):
    assert [t["id"] for t in data["tests"]] == EXPECTED["test_ids"]
    assert data["counts"]["classes"] == EXPECTED["classes"]
    assert [t["id"] for t in data["tests"] if t["class"] == "candidate"] == EXPECTED["candidates"]
    for key in ("bound_conditional", "covered_but_skipped", "shielded_by_dynamic_reach"):
        assert data["counts"][key] == EXPECTED[key]


@needs_commit
def test_every_criterion_has_a_running_test_and_the_chain_blocks_nothing(data):
    assert data["blocking"] == EXPECTED["blocking"] == []
    assert all(row["tests"] for row in data["chain"]["acs"].values()) and data["chain"]["frs"] == {"FR-01.18": {"capability": "CAP-04"}}


@needs_commit
def test_the_class_counts_sum_and_each_test_has_one_class(data):
    assert sum(data["counts"]["classes"].values()) == data["counts"]["tests"]
    assert {t["class"] for t in data["tests"]} <= set(conversion_binding.CLASSES)
    assert len({t["id"] for t in data["tests"]}) == len(data["tests"])
