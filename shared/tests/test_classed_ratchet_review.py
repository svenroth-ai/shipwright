"""S1c review round 3: the ratchet's repair path, moves and the git grep prefilter end to end (FR-01.11/AC157)."""

from __future__ import annotations

import json

import pytest

from tools.verifiers._classed_baseline import BASELINE_PATH, Baseline, judge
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


@pytest.mark.covers("FR-01.11/AC157")
def test_a_refused_class_already_in_the_merge_base_catalog_does_not_stop_the_repair_change(tmp_path):
    """A refused class on main is dropped at base with a warning; the change that removes it must still be judged."""
    bad = {CATALOG_PATH: json.dumps({"version": 1, "files": {"tests/test_a.py": ["infra", "no-such-class"]}})}
    base = {**_py_base(), **bad, "tests/test_a.py": _OLD + _MARKED, **_baseline(PROBE)}
    root, sha = _repo(tmp_path, base, {**_catalog("tests/test_a.py")})
    result = check_classed_set_ratchet(root, RUN, sha)
    assert "cannot enforce" not in result.detail and result.ok is True, result.detail
    assert "at the merge-base:" in result.detail and "no-such-class" in result.detail, result.detail


@pytest.mark.covers("FR-01.11/AC157")
def test_a_move_onto_an_id_that_existed_at_the_merge_base_fails_the_ratchet(tmp_path):
    plain = "\n\ndef test_probe_renamed():\n    assert True\n"
    new = "tests/test_a.py::test_probe_renamed"
    base = {**_py_base(), **_catalog("tests/test_a.py"), "tests/test_a.py": _OLD + _MARKED + plain, **_baseline(PROBE)}
    marked_new = _OLD + _MARKED.replace("test_probe", "test_probe_renamed")
    move = [{"from": PROBE, "to": new, "reason": "renamed"}]
    root, sha = _repo(tmp_path, base, {"tests/test_a.py": marked_new, **_baseline(new, moves=move)})
    result = check_classed_set_ratchet(root, RUN, sha)
    assert result.ok is False and "already existed at the merge-base" in result.detail


@pytest.mark.covers("FR-01.11/AC157")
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
    manifest = {"untagged_tests": [PROBE]}
    assert declaring_ids(lambda path, _side: _OLD + _MARKED, manifest, None) == [PROBE]


def test_the_marked_file_names_do_not_depend_on_the_working_directory_or_grep_config(tmp_path):
    root, sha = _repo(tmp_path, _py_base(), {"tests/test_a.py": _OLD + _MARKED, "tools/helper.py": "# @covers-none infra\n"})
    _git(root, "config", "grep.fullName", "false")
    sub = root / "tests"
    git = lambda *args: _run_git(sub, *args)  # noqa: E731 - run from a subdirectory
    assert marked_files(git, sha) == {"tests/test_a.py", "tools/helper.py"}  # the whole tree, not just the subdirectory


def test_a_git_that_failed_to_start_is_no_answer_not_no_marked_file():
    assert marked_files(lambda *_a: (1, "", ""), "abc") is None  # the runner reports a failed spawn exactly like this
    ran = lambda *a: (0, "git version 2", "") if a == ("--version",) else (1, "", "")  # noqa: E731
    assert marked_files(ran, "abc") == set()  # git ran and found nothing


A, B, C, D = (f"tests/test_{x}.py::test_{x}" for x in "abcd")


def _bl(classed: dict[str, str], moves=(), retired=()) -> Baseline:
    return Baseline({t: (c, f"why {t}") for t, c in classed.items()}, list(moves), {t: f"why not {t}" for t in retired})


_SAME = dict(same_body=lambda _o, _n: True, still_there=lambda _t: False, existed_at_base=lambda _t: False)


@pytest.mark.parametrize("bootstrap", [False, True])
def test_retiring_an_unlisted_honoured_test_while_classing_an_unrelated_one_is_a_swap(bootstrap):
    base = _bl({} if bootstrap else {B: "infra"})
    honoured_base = {A: "infra"} if bootstrap else {A: "infra", B: "infra"}
    head = {C: "infra"} if bootstrap else {B: "infra", C: "infra"}
    problems, _ = judge(head, base, _bl(head, retired=[A]), honoured_base=honoured_base)
    assert any("a swap keeps the number" in p for p in problems)


def test_a_bootstrap_that_retires_one_and_keeps_another_honoured_test_is_no_swap():
    both = {A: "infra", B: "infra"}
    assert judge({B: "infra"}, _bl({}), _bl({B: "infra"}, retired=[A]), honoured_base=both)[0] == []


def test_moves_away_from_unlisted_tests_obey_the_one_to_one_rule():
    base, hb = _bl({B: "infra"}), {A: "infra", B: "infra", D: "infra"}
    head = {B: "infra", C: "infra"}
    twice = judge(head, base, _bl(head, moves=[(A, C, "r"), (D, C, "r")]), honoured_base=hb, **_SAME)[0]
    assert any("one-to-one" in p for p in twice)
    mixed_base, mixed_hb = _bl({B: "infra", D: "infra"}), {A: "infra", B: "infra", D: "infra"}
    mixed = judge({B: "infra", C: "infra"}, mixed_base, _bl({B: "infra", C: "infra"}, moves=[(A, C, "r"), (D, C, "r")]),
                  honoured_base=mixed_hb, **_SAME)[0]
    assert any("one-to-one" in p for p in mixed)


def test_a_valid_move_from_an_unlisted_test_is_a_recorded_move_and_no_swap_with_another_retirement():
    head = {B: "infra", C: "infra"}
    problems, warnings = judge(head, _bl({B: "infra"}), _bl(head, moves=[(A, C, "renamed")], retired=[D]),
                               honoured_base={A: "infra", B: "infra", D: "infra"}, **_SAME)
    assert problems == [] and any("recorded move" in w for w in warnings) and not any("newly classed" in w for w in warnings)


def test_a_bootstrap_move_onto_an_id_that_existed_at_the_merge_base_is_refused():
    problems, _ = judge({C: "infra"}, _bl({}), _bl({C: "infra"}, moves=[(A, C, "r")]), honoured_base={A: "infra"},
                        same_body=lambda _o, _n: True, still_there=lambda _t: False, existed_at_base=lambda t: t == C)
    assert any("already existed at the merge-base" in p for p in problems)
    assert any(p.startswith(A) and "no baseline at the merge-base" in p for p in problems)
