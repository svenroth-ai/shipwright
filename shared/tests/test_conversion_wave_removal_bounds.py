"""Further bounds of the test-removal checker (campaign dfp-binding, G13): whole-file deletion, other runs' records, frozen files, the closure wait,
the bloat entry, a test main already lost, a missing row."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from conversion_removal_helpers import A, ONE, T, T0, Camp, git, write  # noqa: E402
from lib import conversion_decisions  # noqa: E402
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
    for extra in ([], ["--run-id", "../x"]):
        assert camp.wave("check", "--unit", camp.branch(A, {FILE: None}), *extra).returncode == 2
