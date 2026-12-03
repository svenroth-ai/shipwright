"""The tools on the changelog fixture pinned to the pilot's P0 base commit (campaign dfp-generator, G5)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib import conversion_inventory, conversion_pins  # noqa: E402
from lib.conversion_definition import load_definition  # noqa: E402
from lib.conversion_definition_prose import prose_files  # noqa: E402
from lib.conversion_repo_view import open_view  # noqa: E402
from lib.conversion_weight import weight_inventory  # noqa: E402
from shared.tests.conversion_definition_helpers import CHANGELOG_P0, FIXTURES  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC78")
FIXTURE = FIXTURES / "changelog_p0.json"
PINS = json.loads((FIXTURES / "changelog_p0_pins.json").read_text(encoding="utf-8"))
SKILL_DIR = "plugins/shipwright-changelog/skills/changelog"


def _have_commit() -> bool:
    return subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{CHANGELOG_P0}^{{commit}}"], capture_output=True).returncode == 0


needs_commit = pytest.mark.skipif(not _have_commit(), reason="pinned commit not in this clone (shallow)")


def _pinned():
    d = load_definition(FIXTURE, ROOT, use_pin=True)
    return d, open_view(ROOT, d["base_commit"])


def test_the_recorded_pin_list_is_the_pilots_13_files_and_30_tests():
    assert PINS["commit"] == CHANGELOG_P0 and PINS["files"] == 13 == len(PINS["pinned_files"])
    assert PINS["tests"] == 30 == sum(PINS["pinned_files"].values())
    roots = json.loads(FIXTURE.read_text(encoding="utf-8"))["test_roots"]
    assert all(any(f.startswith(r + "/") for r in roots) for f in PINS["pinned_files"])   # each pin lies under a declared root


@needs_commit
def test_every_recorded_pin_file_exists_at_the_pinned_commit():
    _, view = _pinned()
    assert [f for f in PINS["pinned_files"] if not view.exists(f)] == []


@needs_commit
def test_the_prose_to_break_is_the_skill_and_the_nine_references_the_pilot_broke():
    d, view = _pinned()
    files = prose_files(d, view)
    assert len(files) == 10 and f"{SKILL_DIR}/SKILL.md" in files                       # SKILL.md + nine references
    assert f"{SKILL_DIR}/references/release-notes-prompt.md" not in files               # the kept runtime prompt


@needs_commit
def test_the_inventory_lists_every_prose_section_of_the_pinned_commit_without_line_numbers():
    d, view = _pinned()
    fresh = conversion_inventory.refresh({}, d, view)
    assert fresh["sections"] and all(set(e) == {"file", "path", "hash", "class", "target"} for e in fresh["sections"])
    assert all(e["class"] == "unclassified" for e in fresh["sections"])                  # nothing is classified for the operator
    assert not any("orphan" in p or "stale" in p for p in conversion_inventory.check(fresh, d, view))


@needs_commit
@pytest.mark.covers("FR-01.11/AC79")
def test_the_weight_inventory_of_the_changelog_names_each_gate_with_an_anchor_or_flags_it():
    d, view = _pinned()
    rep = weight_inventory(d, view)
    kinds = {e["kind"] for e in rep["entries"]}
    assert kinds == {"hook", "verifier"} and rep["counts"]["entries"] == 15
    assert all(e["anchors"] or e["weight_without_promise"] for e in rep["entries"])      # an anchor, else flagged
    assert rep["counts"]["shared"] == 14 and rep["counts"]["removable"] == 0              # shared ones and hooks are never removable
    assert rep["counts"]["anchored"] == 0                                                 # at P0 nothing names an FR, rule or protected path
    assert all(not e["removable"] for e in rep["entries"] if e["shared"])
    assert "verifier:shared/scripts/tools/verifiers/changelog_checks.py:check_git_tag_exists" in {e["id"] for e in rep["entries"]}


@needs_commit
@pytest.mark.skipif(not os.environ.get("SHIPWRIGHT_REPRODUCE_PINS"), reason="opt-in: builds a worktree and runs 13 test files (about 30 s)")
def test_breaking_the_prose_reproduces_the_pilots_13_files_and_30_tests():
    d, view = _pinned()
    missed = set(PINS["pinned_files"]) - set(conversion_pins.seed(d, view))   # the grep seed is only a first guess
    assert missed == {"integration-tests/test_multi_session_removal_residue.py"}
    rep = conversion_pins.break_and_run(d, ROOT, only_files=sorted(PINS["pinned_files"]))
    assert (rep["files"], rep["tests"]) == (13, 30)
    assert {f: len(t) for f, t in rep["pinned_files"].items()} == PINS["pinned_files"]   # same files under the same roots
