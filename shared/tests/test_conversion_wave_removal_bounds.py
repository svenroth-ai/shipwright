"""Further bounds of the test-removal checker (campaign dfp-binding, G13): whole-file deletion, other runs' records, frozen files, the closure wait,
the bloat entry, a test main already lost, a missing row."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from conversion_removal_helpers import A, B, ONE, T, T0, TWO, Camp, git, without_a, without_b, write  # noqa: E402
from lib import conversion_decisions  # noqa: E402
from lib.conversion_removal_basis import deletion_problems, edit_problems  # noqa: E402
from lib.conversion_closure import MEASURES  # noqa: E402

FILE = f"{T}/test_cand_a.py"
BLOAT = ".shipwright/config/shipwright_bloat_baseline.json"
pytestmark = pytest.mark.covers("FR-01.11/AC117")


def _refused(camp: Camp, uid: str, why: str) -> None:
    code, out = camp.check(uid)
    assert code == 1 and any(why in r for r in out["refusals"]), out


@pytest.mark.parametrize("extra", ["\n\ndef helper():\n    return 1\n", "\n\n@pytest.fixture\ndef shared_one():\n    return 1\n", "\n\npytest_plugins = []\n"])
def test_a_file_is_deleted_only_when_nothing_else_would_be_left_in_it(tmp_path, extra):
    camp = Camp(tmp_path, {"test_cand_a.py": ONE + extra})
    _refused(camp, camp.branch(A, {FILE: None}), "holds more than this test")


@pytest.mark.parametrize("path", [
    ".shipwright/planning/iterate/run-other/ac-record.jsonl", ".shipwright/agent_docs/iterates/run-other.json",
    "CHANGELOG-unreleased.d/Added/run-other_001.md", ".shipwright/some_state.json", "docs/guide.md",
])
def test_another_runs_records_do_not_come_with_a_removal(tmp_path, path):
    camp = Camp(tmp_path)
    _refused(camp, camp.branch(A, {FILE: None, path: "x\n"}), "may not change this file")


def test_a_frozen_file_is_refused_even_where_docs_would_be_allowed(tmp_path):
    camp = Camp(tmp_path)
    camp.on_main({"docs/hooks-and-pipeline.md": "# frozen\n",
                  "plugins/acme/tests/golden/golden.lock.json": json.dumps({"files": {"docs/hooks-and-pipeline.md": "x"}})})
    _refused(camp, camp.branch(A, {FILE: None, "docs/hooks-and-pipeline.md": "# changed\n"}), "docs/hooks-and-pipeline.md: a test-removal unit may not")


def test_a_removal_waits_for_the_closure_check(tmp_path):
    camp = Camp(tmp_path)
    camp.on_main({"docs/acme-FINDINGS.md": "# Findings\n\n| Id | Finding |\n|---|---|\n| F-01 | open |\n"})
    recorded = {"approvals": {}, "findings": {"F-01": "later"}, "weight": {}}
    (camp.campaign / "decisions.recorded.json").write_text(json.dumps(recorded), encoding="utf-8")
    resolved = json.loads((camp.campaign / "decisions.resolved.json").read_text(encoding="utf-8"))
    (camp.campaign / "decisions.resolved.json").write_text(json.dumps({**resolved, "resolved": conversion_decisions.resolve(recorded)}), encoding="utf-8")
    _refused(camp, camp.branch(A, {FILE: None}), "closure check")


def test_the_deleted_files_bloat_entry_goes_with_it(tmp_path):
    camp = Camp(tmp_path)
    entry = {"path": FILE, "current": 400, "limit": 300}
    camp.on_main({BLOAT: json.dumps({"entries": [entry]})})
    _refused(camp, camp.branch(A, {FILE: None}), FILE)
    uid = camp.branch(A, {FILE: None, BLOAT: json.dumps({"entries": []})})
    code, out = camp.check(uid)
    assert code == 0, out


def test_a_test_main_already_lost_is_recorded_as_later_and_the_report_closes(tmp_path):
    camp = Camp(tmp_path)
    camp.on_main({FILE: None})
    uid = camp.branch(A, outcome="later", cause="check_failed", note="main already removed it")
    code, out = camp.check(uid)
    assert code == 0 and out["outcome"] == "later", out
    camp.merge(uid)
    measured = dict.fromkeys(MEASURES, 1)
    (camp.t0 / "savings.json").write_text(json.dumps({"version": 1, "tz": measured, "after_wave": measured}), encoding="utf-8")
    done = camp.wave("final")
    assert done.returncode == 0 and "left for later: main already removed it" in done.stdout, done.stdout + done.stderr


def test_a_unit_without_its_row_is_refused_not_crashed(tmp_path):
    camp = Camp(tmp_path)
    uid = camp.branch(A, {FILE: None})
    git(camp.root, "rm", "-q", f"{T0}/removed/T-01.json")
    git(camp.root, "commit", "-q", "-m", "drop the row")
    _refused(camp, uid, "writes its row")


def test_the_check_needs_its_own_run_id(tmp_path):
    camp = Camp(tmp_path)
    write(camp.root, "x", "y")
    for extra in ([], ["--run-id", "../x"], ["--run-id", "iterate"]):
        assert camp.wave("check", "--unit", camp.branch(A, {FILE: None}), *extra).returncode == 2


SUITE = "class SharedSuite:\n    def test_inherited(self):\n        pass\n"


@pytest.mark.parametrize("before, after, why", [
    ("class TestB(SharedSuite):\n    pass\n\n\ndef test_x():\n    pass\n", "", "beyond the removal"),   # an "empty" subclass that collects tests goes
    ("class TestA:\n    def test_kept(self):\n        pass\n\n\ndef test_x():\n    pass\n",
     "class TestA:\n    def test_kept(self):\n        pass\n\n\nclass TestA:\n    pass\n", "a second time"),   # an empty class hides one with tests
    ("from shared import helper\n\n\ndef test_x():\n    helper()\n\n\ndef test_y():\n    pass\n", "from evil import helper\n\n\ndef test_y():\n    pass\n", "beyond"),
    ("def test_x():\n    pass\n\n\ndef test_y():\n    pass\n", "import os\n\n\ndef test_y():\n    pass\n", "beyond"),
    # an imported autouse fixture the removed test took as a parameter: the other tests still get it through the import
    ("from helpers import auto_db\n\n\ndef test_x(auto_db):\n    assert auto_db\n\n\ndef test_y():\n    pass\n", "def test_y():\n    pass\n", "beyond"),
    ("import plugin_x\n\n\ndef test_x():\n    plugin_x.go()\n\n\ndef test_y():\n    pass\n", "def test_y():\n    pass\n", "beyond"),
])
def test_an_edit_that_changes_more_than_the_one_test_is_seen(before, after, why):
    found = edit_problems(before, after, "t.py::test_x")
    assert any(why in p for p in found), found


@pytest.mark.parametrize("before, test", [
    ("from shared import helper\nimport os\n\n\ndef test_x():\n    helper(os)\n\n\ndef test_y():\n    pass\n", "test_x"),
    ("class TestA:\n    def test_x(self):\n        pass\n\n\ndef test_y():\n    pass\n", "TestA::test_x"),
])
def test_the_plain_removal_with_its_unused_imports_or_emptied_class_passes(before, test):
    after = "def test_y():\n    pass\n"
    assert edit_problems(before, after, f"t.py::{test}") == []


@pytest.mark.parametrize("rest", ["from shared import test_contract\n", "from base import TestSuite\n", "from shared import *\n", "class TestB(Suite):\n    pass\n"])
def test_a_file_that_brings_tests_in_by_import_or_inheritance_is_not_deleted(rest):
    assert deletion_problems(rest + "\n\ndef test_x():\n    pass\n", "t.py::test_x")


def test_another_t0_folder_is_not_taken(tmp_path):
    camp = Camp(tmp_path)
    uid = camp.branch(A, {FILE: None})
    assert camp.check(uid, "--t0-dir", "docs")[0] == 2


def _at_merge(camp: Camp, uid: str, sha: str | None = None):
    """The check step 3g runs: from the unit's head, without --run-id, on the tree the merge would produce."""
    git(camp.root, "switch", "-q", f"wt-{uid[3:]}")
    done = camp.wave("check", "--unit", uid, "--merge-tree", sha or git(camp.root, "rev-parse", "HEAD"))
    return done.returncode, json.loads(done.stdout) if done.stdout.startswith("{") else {"error": done.stderr}


def test_the_check_at_merge_time_judges_the_merged_tree_without_moving_the_head(tmp_path):
    camp = Camp(tmp_path)
    uid = camp.branch(A, {FILE: None})
    camp.on_main({"notes.txt": "unrelated\n"})
    assert camp.check(uid)[0] == 1   # the branch is behind main, which only the merge-tree check accepts
    code, out = _at_merge(camp, uid)
    assert (code, out["refusals"]) == (0, [])
    assert _at_merge(camp, uid, "0" * 40)[0] == 2


def test_two_removals_of_the_last_two_tests_of_a_module_cannot_both_merge(tmp_path):
    camp = Camp(tmp_path, {"test_cand_a.py": TWO})
    first = camp.branch(A, {FILE: without_a()})
    second = camp.branch(B, {FILE: without_b()})
    camp.merge(first)
    code, out = _at_merge(camp, second)
    assert code != 0, out


def test_an_event_drop_keyed_by_the_units_worktree_and_the_runs_spec_may_come_along(tmp_path):
    camp = Camp(tmp_path)
    row = camp.rows[A]
    uid = camp.branch(A, {FILE: None, f".shipwright/events/drops/campaign-dfp-acme--Wt-{row}--ab--cd.jsonl": "{}\n", f".shipwright/events/drops/campaign-dfp-acme--Wt-{row}-a1--ab--cd.jsonl": "{}\n",
                          f".shipwright/planning/iterate/2026-12-07-run-{row}.md": "# spec\n"})
    assert camp.check(uid)[0] == 0
    other = camp.branch(A, {FILE: None, ".shipwright/events/drops/campaign-dfp-acme--Wt-T-99--ab--cd.jsonl": "{}\n"})
    assert camp.check(other)[0] == 1


def test_finalizing_may_delete_old_iterate_entries_but_not_edit_them(tmp_path):
    old = ".shipwright/agent_docs/iterates/iterate-2026-01-01-old.json"
    camp = Camp(tmp_path)
    camp.on_main({old: "{}\n"})
    assert camp.check(camp.branch(A, {FILE: None, old: None}))[0] == 0
    code, out = camp.check(camp.branch(A, {FILE: None, old: '{"x": 1}\n'}))
    assert code == 1 and any(old in r for r in out["refusals"])
