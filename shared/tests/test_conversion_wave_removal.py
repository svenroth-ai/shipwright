"""The checker of a test-removal unit (campaign dfp-binding, G13): what passes, what is refused, and what falls to "later"."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from conversion_binding_helpers import DEFINITION, build  # noqa: E402
from conversion_removal_helpers import A, B, DEF_FILE, ONE, T, T0, TWO, Camp, git, without_a, without_b  # noqa: E402
from lib.conversion_binding_modules import Index  # noqa: E402
from lib.conversion_eligibility_source import locked_tests  # noqa: E402
from lib.conversion_removal_basis import collection_doubts  # noqa: E402
from lib.conversion_repo_view import open_view  # noqa: E402
from testkit import golden_lock  # noqa: E402

FILE = f"{T}/test_cand_a.py"
pytestmark = pytest.mark.covers("FR-01.11/AC117")


@pytest.fixture
def camp(tmp_path):
    return Camp(tmp_path)


def test_a_clean_removal_of_the_files_only_test_passes(camp):
    uid = camp.branch(A, {FILE: None})
    code, out = camp.check(uid)
    assert code == 0 and out["ok"] and out["outcome"] == "removed", out


@pytest.mark.parametrize("files, expect", [
    ({"plugins/acme/scripts/lib/core.py": "def core():\n    return 2\n"}, "may not change"),
    ({f"{T}/test_bound1.py": None}, "must remove exactly"),
    ({f"{T}/conftest.py": "import sys\n"}, "may not change"),
    ({"plugins/acme/pyproject.toml": "[tool.pytest.ini_options]\n"}, "may not change"),
    ({f"{T0}/orphans.json": '{"orphans": ["x"]}'}, "may not change"),
    ({".shipwright/planning/01-adopted/spec.md": "### FR-09.01\n"}, "may not change"),
])
def test_a_second_change_beside_the_removal_is_refused(camp, files, expect):
    uid = camp.branch(A, {FILE: None, **files})
    code, out = camp.check(uid)
    assert code == 1 and any(expect in r for r in out["refusals"]), out


def test_docs_and_the_runs_own_records_may_come_with_the_removal(camp):
    camp.on_main({"docs/hooks-and-pipeline.md": "# 4 counts\n"})
    uid = camp.branch(A, {FILE: None, "docs/hooks-and-pipeline.md": "# 3 counts\n", "CHANGELOG-unreleased.d/Removed/iterate-2026-12-07-run-T-01_001.md": "- one test\n",
                          ".shipwright/planning/iterate/iterate-2026-12-07-run-T-01/miniplan.md": "plan\n", "shipwright_events.jsonl": "{}\n",
                          ".shipwright/agent_docs/iterates/iterate-2026-12-07-run-T-01.json": "{}\n", ".shipwright/agent_docs/decision-drops/iterate-2026-12-07-run-T-01_001.json": "{}\n",
                          ".shipwright/events/drops/iterate-2026-12-07-run-T-01--a--b.jsonl": "{}\n", ".shipwright/agent_docs/decision-drops/bullets/learnings--iterate-2026-12-07-run-T-01--a--b.md": "- x\n"})
    code, out = camp.check(uid)
    assert code == 0, out


def test_the_removal_must_leave_the_rest_of_the_file_as_it_was(tmp_path):
    camp = Camp(tmp_path, {"test_cand_a.py": TWO})
    uid = camp.branch(A, {FILE: without_a().replace("== 3", "== 3 or True")})
    code, out = camp.check(uid)
    assert code == 1 and any("beyond the removal" in r for r in out["refusals"]), out


def test_deleting_a_file_that_holds_another_test_is_refused(tmp_path):
    camp = Camp(tmp_path, {"test_cand_a.py": TWO})
    uid = camp.branch(A, {FILE: None})
    code, out = camp.check(uid)
    assert code == 1 and any("holds other tests" in r for r in out["refusals"]), out


def test_two_removals_from_one_file_both_pass_one_after_the_other(tmp_path):
    camp = Camp(tmp_path, {"test_cand_a.py": TWO})
    assert set(camp.rows) == {A, B}
    first = camp.branch(A, {FILE: without_a()})
    assert camp.check(first)[0] == 0
    camp.merge(first)
    second = camp.branch(B, {FILE: None})
    code, out = camp.check(second)
    assert code == 0, out


@pytest.mark.parametrize("first, second, left", [(A, B, "a"), (B, A, "b")])
def test_two_removals_of_the_last_tests_of_a_module_remove_only_one_in_either_order(tmp_path, first, second, left):
    camp = Camp(tmp_path, {"test_cand_a.py": TWO})
    camp.on_main({f"{T}/test_gate.py": None})   # the third test of the module goes, so the two candidates are its last
    one = camp.branch(first, {FILE: without_a() if first == A else without_b()})
    assert camp.check(one)[0] == 0
    camp.merge(one)
    two = camp.branch(second, {FILE: None})
    code, out = camp.check(two)
    assert code == 1 and out["fallback_later"], out
    assert any("lonely" in r for r in out["refusals"])


def _later(camp, test=A):
    uid = camp.branch(test, outcome="later", cause="check_failed", note="it no longer qualifies")
    return camp.check(uid)


@pytest.mark.parametrize("files, why", [
    ({FILE: ONE.replace("== 2", "== 2.0")}, "source changed"),
    ({FILE: ONE.replace("def test_alone_a", '@pytest.mark.covers("FR-09.01/AC01")\ndef test_alone_a')}, "no longer a candidate"),
    ({f"{T}/conftest.py": "import pytest\n\n\n@pytest.fixture(autouse=True)\ndef _env():\n    pass\n"}, "conftest or a helper"),
    ({f"{T0}/orphans.json": json.dumps({"orphans": ["test_alone_a"]})}, "orphan list"),
    ({"plugins/acme/tests/golden/promise.lock.json": json.dumps({"version": 1, "promises": {A: {}}})}, "lock"),
    ({FILE: ONE + "\n\ntest_again = test_alone_a\n"}, "referred to elsewhere"),
    ({f"{T}/test_gate.py": None}, "last"),
])
def test_a_test_that_stopped_qualifying_on_main_falls_to_later(camp, files, why):
    camp.on_main(files)
    code, out = _later(camp)
    assert code == 0 and out["outcome"] == "later" and out["fallback_later"], out
    assert any(why in r for r in out["later_reasons"]), out["later_reasons"]


def test_removing_a_test_that_stopped_qualifying_is_refused(camp):
    camp.on_main({FILE: ONE.replace("== 2", "== 2.0")})
    uid = camp.branch(A, {FILE: None})
    code, out = camp.check(uid)
    assert code == 1 and out["fallback_later"] and any(r.startswith("falls to later") for r in out["refusals"]), out


def test_an_unrelated_conftest_fixture_does_not_stop_a_removal(camp):
    camp.on_main({f"{T}/conftest.py": (camp.root / f"{T}/conftest.py").read_text(encoding="utf-8")
                  + "\n\nimport pytest\n\n\n@pytest.fixture\ndef unrelated():\n    return 1\n"})
    uid = camp.branch(A, {FILE: None})
    code, out = camp.check(uid)
    assert code == 0, out


def test_leaving_a_test_that_still_qualifies_is_named_as_giving_up(camp):
    uid = camp.branch(A, outcome="later", cause="check_failed")
    code, out = camp.check(uid)
    assert code == 1 and any("runner_gave_up" in r for r in out["refusals"]), out


@pytest.mark.parametrize("ac", [[], [{"ac": "FR-09.01/AC01", "kind": "change"}], [{"ac": "FR-01.01/AC01", "kind": "unchanged"}]])
def test_the_ac_record_holds_unchanged_items_of_the_scope_only(camp, ac):
    uid = camp.branch(A, {FILE: None}, ac=ac)
    code, out = camp.check(uid)
    assert code == 1 and any("ac" in r for r in out["refusals"]), out


def test_a_branch_that_does_not_hold_main_is_refused(camp):
    uid = camp.branch(A, {FILE: None})
    camp.on_main({"docs/other.md": "x\n"})
    git(camp.root, "switch", "-q", "wt-T-01")
    code, out = camp.check(uid)
    assert code == 1 and any("does not contain the current main" in r for r in out["refusals"]), out


@pytest.mark.parametrize("extra", [("--base", "HEAD"), ("--change", "x.json"), ("--use-pin",), ("--removals", "x.json")])
def test_nothing_the_unit_says_about_itself_is_taken(camp, extra):
    uid = camp.branch(A, {FILE: None})
    assert camp.check(uid, *extra)[0] == 2


@pytest.mark.parametrize("unit, expect", [("Tq", "Tq is not merged"), ("Tz", "Tz is not")])
def test_a_removal_waits_for_the_panel_and_the_final_check(camp, unit, expect):
    uid = camp.branch(A, {FILE: None})
    camp.unit_row(unit).update(status="failed")
    camp.save_state()
    code, out = camp.check(uid)
    assert code == 1 and any(expect in r for r in out["refusals"]), out


def test_an_edited_copy_of_the_panel_record_is_unusable(camp):
    uid = camp.branch(A, {FILE: None})
    copy = camp.campaign / "panel.recorded.json"
    copy.write_bytes(copy.read_bytes() + b" ")
    code, out = camp.check(uid)
    assert code == 2 and "hashes" in out["error"]


def test_an_outside_vote_without_a_reservation_is_refused(camp):
    camp.on_main({f"{T0}/panel_ledger.json": "[]"})
    uid = camp.branch(A, {FILE: None})
    code, out = camp.check(uid)
    assert code == 1 and any("reservation" in r for r in out["refusals"]), out


def test_a_test_row_the_panel_did_not_resolve_is_unusable(camp):
    assert camp.check("Wt-T-77")[0] == 2


def test_the_definition_must_be_the_committed_one(camp):
    uid = camp.branch(A, {FILE: None})
    path = camp.root / DEF_FILE
    path.write_text(path.read_text(encoding="utf-8") + "\n ", encoding="utf-8")
    assert camp.check(uid)[0] == 2


@pytest.mark.parametrize("files, why", [
    ({FILE: ONE.replace("def test_alone_a", "pytestmark = pytest.mark.covers('FR-09.01/AC01')\n\n\ndef test_alone_a")}, "covers or scenario"),
    ({FILE: ONE.replace("def test_alone_a", "@pytest.mark.parametrize('n', [1, pytest.param(2, marks=pytest.mark.covers('FR-09.01/AC02'))])\ndef test_alone_a")}, "no longer a candidate"),
    ({f"{T}/test_other.py": "from test_cand_a import test_alone_a\n"}, "imports the test's file"),
])
def test_a_mark_added_through_the_module_or_a_case_and_an_importing_file_are_seen(camp, files, why):
    camp.on_main(files)
    code, out = _later(camp)
    assert code == 0 and any(why in r for r in out["later_reasons"]), out


@pytest.mark.parametrize("source, why", [
    ("class Base:\n    pass\n\n\nclass TestX(Base):\n    def test_a(self):\n        pass\n", "base class"),
    ("class TestX:\n    def test_a(self):\n        pass\n\n\nclass TestY(TestX):\n    pass\n", "referred to elsewhere"),
    ("def test_a():\n    pass\n\n\ndef test_a():\n    pass\n", "exactly once"),
])
def test_a_removal_that_would_not_remove_exactly_one_collected_test_is_doubted(tmp_path, source, why):
    root = build(tmp_path, {"test_x.py": source})
    view = open_view(root)
    name = "TestX::test_a" if "TestX" in source else "test_a"
    found = collection_doubts(Index(view, DEFINITION["plugin_root"], DEFINITION["test_roots"]), view, f"{T}/test_x.py::{name}")
    assert any(why in d for d in found), found


def test_a_lock_written_by_the_lock_writer_itself_shields_its_test(tmp_path):
    root = build(tmp_path, {"golden/test_promise_x.py": "import pytest\n\n\n@pytest.mark.covers(\"FR-09.01/AC01\")\ndef test_p():\n    pass\n"})
    golden = root / T / "golden"
    (golden / "promise.lock.json").write_text(json.dumps(golden_lock.promise_doc(root, golden, None)), encoding="utf-8")
    assert f"{T}/golden/test_promise_x.py::test_p" in locked_tests(open_view(root), open_view(root).files())
