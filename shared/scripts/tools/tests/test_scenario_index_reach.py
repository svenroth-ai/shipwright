"""Scenario marks and reach: which test is bound to which scenario, which changed file can reach it
(intent-pyramid U8a, FR-01.11/AC103). The selection decision itself: ``test_scenario_select.py``."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from scripts.tools import scenario_index as idx  # noqa: E402
from scripts.tools import scenario_reach as reach  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.31/AC103")


# ---------------------------------------------------------------------------- the marks
def test_a_module_wide_mark_binds_the_whole_file():
    m = idx.marks_in('import pytest\npytestmark = pytest.mark.scenario("SCN-03")\n')
    assert m.module == {"SCN-03"} and m.nodes == {} and m.bad == ()


def test_a_list_of_marks_binds_one_scenario_per_scenario_mark_and_ignores_the_others():
    m = idx.marks_in('pytestmark = [pytest.mark.covers("FR-01.01"), pytest.mark.scenario("SCN-05"), '
                     'pytest.mark.scenario("SCN-06")]\n')
    assert m.module == {"SCN-05", "SCN-06"}


def test_a_class_and_a_function_are_bound_on_their_own():
    src = (
        "class TestA:\n"
        "    pytestmark = pytest.mark.scenario('SCN-04')\n"
        "    @pytest.mark.scenario('SCN-07', 'SCN-08')\n"
        "    def test_x(self): pass\n"
        "@pytest.mark.scenario('SCN-10')\n"
        "def test_y(): pass\n"
        "def test_z(): pass\n")
    m = idx.marks_in(src)
    assert m.module == frozenset() and m.nodes == {
        "TestA": {"SCN-04"}, "TestA::test_x": {"SCN-07", "SCN-08"}, "test_y": {"SCN-10"}}


@pytest.mark.parametrize("mark", [
    "pytest.mark.scenario()", "pytest.mark.scenario", 'pytest.mark.scenario("SCN-3")', 'pytest.mark.scenario("scn-03")',
    "pytest.mark.scenario(NAME)", 'pytest.mark.scenario(id="SCN-03")'])
def test_a_malformed_mark_is_reported_never_dropped(mark):
    m = idx.marks_in(f"pytestmark = {mark}\n")
    assert m.module == frozenset() and len(m.bad) >= 1


def test_other_marks_and_look_alikes_do_not_bind():
    m = idx.marks_in('pytestmark = [pytest.mark.slow, helpers.scenario("SCN-03")]\n')
    assert m == idx.FileMarks()
    aliased = idx.marks_in('pytestmark = [mark.scenario("SCN-03")]\n')  # `from pytest import mark`: reported, never skipped
    assert aliased is not None and not aliased.module and aliased.bad


def test_a_file_that_does_not_parse_is_none():
    assert idx.marks_in("def (:\n") is None


def test_bind_collects_files_and_nodes_and_flags_a_broken_file(tmp_path):
    (tmp_path / "test_a.py").write_text('pytestmark = pytest.mark.scenario("SCN-03")\n', encoding="utf-8")
    (tmp_path / "test_b.py").write_text('@pytest.mark.scenario("SCN-03")\ndef test_q(): pass\n', encoding="utf-8")
    (tmp_path / "test_c.py").write_text('pytestmark = pytest.mark.scenario("nope")\n', encoding="utf-8")
    bound, broken = idx.bind(tmp_path, ["test_a.py", "test_b.py", "test_c.py", "test_gone.py"])
    assert bound == {"SCN-03": [idx.Binding("test_a.py"), idx.Binding("test_b.py", "test_q")]}
    assert list(broken) == ["test_c.py"]
    assert idx.Binding("test_b.py", "test_q").pytest_arg() == "test_b.py::test_q"


# ---------------------------------------------------------------------------- the reach
def _graph(code: dict[str, set[str]], tests: dict[str, set[str]]) -> reach.Graph:
    g = reach.Graph()
    for rel, toks in code.items():
        g.code_tokens[rel] = frozenset(toks)
        for t in toks:
            g.by_token.setdefault(t, set()).add(rel)
    for rel, toks in tests.items():
        g.test_tokens[rel] = frozenset(toks)
        g.test_frs[rel] = frozenset()
        p = Path(rel)
        g.by_dir_stem[(p.parent.as_posix(), p.stem)] = rel
    return g


def test_names_by_hop_follow_the_code_that_names_a_file():
    g = _graph({"shared/a.py": set(), "shared/b.py": {"a"}, "shared/c.py": {"b"}}, {})
    layers = reach.names_by_hop(g, "shared/a.py", frozenset(), 3)
    assert layers[0] == {"a.py", "a"} and layers[1] == {"b.py", "b"} and layers[2] == {"c.py", "c"}


def test_ignored_names_are_not_followed_and_the_hops_are_capped():
    g = _graph({"shared/a.py": set(), "shared/b.py": {"a"}, "shared/c.py": {"b"}}, {})
    assert len(reach.names_by_hop(g, "shared/a.py", frozenset({"b", "b.py"}), 3)) == 1
    assert len(reach.names_by_hop(g, "shared/a.py", frozenset(), 1)) == 2


def test_reach_hop_is_the_nearest_layer_the_test_names():
    layers = [frozenset({"a"}), frozenset({"b"}), frozenset({"c"})]
    assert reach.reach_hop(layers, frozenset({"c", "b"})) == 1
    assert reach.reach_hop(layers, frozenset({"zzz"})) is None


def test_a_helper_the_test_imports_joins_its_closure_and_a_conftest_always_does():
    g = _graph({}, {"x/tests/test_t.py": {"helper", "FR-01.01"}, "x/tests/helper.py": {"lib_mod"},
                    "x/tests/conftest.py": {"fixture_mod"}, "x/tests/other.py": {"unrelated"}})
    tokens, members, _ = reach.test_closure(g, "x/tests/test_t.py")
    assert members == {"x/tests/test_t.py", "x/tests/helper.py", "x/tests/conftest.py"}
    assert {"lib_mod", "fixture_mod"} <= tokens and "unrelated" not in tokens


def test_a_conftest_above_the_test_root_is_not_part_of_the_closure():
    g = _graph({}, {"x/tests/test_t.py": {"FR-01.01"}, "x/conftest.py": {"combine_coverage"},
                    "conftest.py": {"combine_coverage"}})
    tokens, members, _ = reach.test_closure(g, "x/tests/test_t.py")
    assert members == {"x/tests/test_t.py"} and "combine_coverage" not in tokens


@pytest.mark.parametrize("stmt", ['pytestmark: list = [pytest.mark.scenario("SCN-03")]',
                                  'pytestmark += [pytest.mark.scenario("SCN-03")]'])
def test_an_annotated_or_augmented_pytestmark_binds_too(stmt):
    marks = idx.marks_in(f"import pytest\npytestmark = []\n{stmt}\n")
    assert marks is not None and marks.module == {"SCN-03"}


@pytest.mark.parametrize("rel,expected", [
    ("plugins/shipwright-x/tests/test_a.py", True), ("integration-tests/test_a.py", True),
    ("shared/tests/helpers/conftest.py", True), ("plugins/shipwright-test/scripts/lib/test_runner.py", False),
    ("shared/scripts/lib/a.py", False)])
def test_only_files_in_a_test_tree_are_readers(rel, expected):
    assert reach.is_test_path(rel) is expected


def test_a_mark_through_an_alias_and_an_unparsable_file_are_reported_not_skipped(tmp_path):
    marks = idx.marks_in('import pytest as pt\n@pt.mark.scenario("SCN-03")\ndef test_a():\n    pass\n')
    assert marks is not None and marks.bad and not marks.nodes
    (tmp_path / "test_x.py").write_text('def (:\n# pytest.mark.scenario("SCN-03")\n', encoding="utf-8")
    bound, broken = idx.bind(tmp_path, ["test_x.py"])
    assert bound == {} and "test_x.py" in broken
