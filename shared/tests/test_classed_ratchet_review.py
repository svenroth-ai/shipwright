"""S1c review round 3: the ratchet's repair path, moves and the git grep prefilter end to end (FR-01.11/AC151)."""

from __future__ import annotations

import json

import pytest

from tools.verifiers._classed_baseline import BASELINE_PATH
from tools.verifiers._layer_coverage_regen import _base_candidates
from tools.verifiers._tag_binding_class_report import _at_rest
from tools.verifiers._tag_binding_class_set import declaring_ids, marked_files
from tools.verifiers._tag_binding_infra_pass import CATALOG_PATH
from tools.verifiers.classed_set_ratchet import check_classed_set_ratchet
from tools.verifiers.git_helpers import _run_git

from shared.tests.test_tag_binding_infra_gate import RUN, _MARKED, _OLD, _catalog, _git, _py_base, _repo

PROBE = "tests/test_a.py::test_probe"
REASON = "a harness probe that proves no product requirement"


def _baseline(*ids: str, moves: list | None = None) -> dict[str, str]:
    body = {"version": 1, "classed": {i: {"class": "infra", "reason": REASON} for i in ids},
            "moves": moves or [], "retired": {}}
    return {BASELINE_PATH: json.dumps(body)}


@pytest.mark.covers("FR-01.11/AC151")
def test_a_refused_class_already_in_the_merge_base_catalog_does_not_stop_the_repair_change(tmp_path):
    """A refused class on main is dropped at base with a warning; the change that removes it must still be judged."""
    bad = {CATALOG_PATH: json.dumps({"version": 1, "files": {"tests/test_a.py": ["infra", "no-such-class"]}})}
    base = {**_py_base(), **bad, "tests/test_a.py": _OLD + _MARKED, **_baseline(PROBE)}
    root, sha = _repo(tmp_path, base, {**_catalog("tests/test_a.py")})
    result = check_classed_set_ratchet(root, RUN, sha)
    assert "cannot enforce" not in result.detail and result.ok is True, result.detail


@pytest.mark.covers("FR-01.11/AC151")
def test_a_move_onto_an_id_that_existed_at_the_merge_base_fails_the_ratchet(tmp_path):
    plain = "\n\ndef test_probe_renamed():\n    assert True\n"
    new = "tests/test_a.py::test_probe_renamed"
    base = {**_py_base(), **_catalog("tests/test_a.py"), "tests/test_a.py": _OLD + _MARKED + plain, **_baseline(PROBE)}
    marked_new = _OLD + _MARKED.replace("test_probe", "test_probe_renamed")
    move = [{"from": PROBE, "to": new, "reason": "renamed"}]
    root, sha = _repo(tmp_path, base, {"tests/test_a.py": marked_new, **_baseline(new, moves=move)})
    result = check_classed_set_ratchet(root, RUN, sha)
    assert result.ok is False and "already existed at the merge-base" in result.detail


@pytest.mark.covers("FR-01.11/AC151")
def test_a_rename_in_a_javascript_test_file_is_a_recorded_move_end_to_end(tmp_path):
    js = "tests/app.test.js"
    body = "test('%s', async () => {\n  expect(1).toBe(1);\n});\n"
    old_id, new_id = f"{js}::flow works", f"{js}::flow still works"
    base = {**_py_base(), **_catalog(js), js: "// @covers-none infra\n" + body % "flow works", **_baseline(old_id)}
    move = [{"from": old_id, "to": new_id, "reason": "renamed with its subject"}]
    root, sha = _repo(tmp_path, base, {js: "// @covers-none infra\n" + body % "flow still works",
                                       **_baseline(new_id, moves=move)})
    result = check_classed_set_ratchet(root, RUN, sha)
    assert "recorded move" in result.detail and "without a record" not in result.detail, result.detail


def test_the_class_report_is_at_rest_exactly_when_head_is_a_default_branch_candidate(tmp_path):
    root, head = _repo(tmp_path, _py_base(), {"tests/test_a.py": _OLD + _MARKED})
    main = _git(root, "rev-parse", "main")
    assert _at_rest(root, main) is True and _at_rest(root, head) is False
    assert any(_run_git(root, "rev-parse", "--verify", "-q", ref)[1].strip() == main for ref in _base_candidates(root))


def test_a_git_grep_that_cannot_answer_leaves_every_file_to_be_read(tmp_path):
    assert marked_files(lambda *_a: (128, "", "fatal"), "abc") is None
    root, sha = _repo(tmp_path, {**_py_base(), **_catalog("tests/test_a.py")}, {"tests/test_a.py": _OLD + _MARKED})
    manifest = {"untagged_tests": [PROBE]}
    assert declaring_ids(lambda path, _side: _OLD + _MARKED, manifest, None) == [PROBE]


def test_the_marked_file_names_do_not_depend_on_the_working_directory_or_grep_config(tmp_path):
    root, sha = _repo(tmp_path, _py_base(), {"tests/test_a.py": _OLD + _MARKED})
    _git(root, "config", "grep.fullName", "false")
    sub = root / "tests"
    git = lambda *args: _run_git(sub, *args)  # noqa: E731 - run from a subdirectory
    assert marked_files(git, sha) == {"tests/test_a.py"}
