"""The harness's scenario loader is driven by the plugin's conversion definition (G10b), not by names in the code."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_REPO = _TESTS.parent.parent
sys.path.insert(0, str(_TESTS.parent / "testkit"))

import fullrun_definition as fd  # noqa: E402

PLUGIN = "plugins/demo"


def _definition(**over) -> dict:
    base = {"version": 2, "plugin": "demo", "plugin_root": PLUGIN, "skill_path": f"{PLUGIN}/skills/demo/SKILL.md",
            "test_roots": [f"{PLUGIN}/tests", "shared/tests"], "scenarios": [{"id": "D1", "title": "one"}]}
    return {**base, **over}


def _plugin_tree(root: Path, modules: dict[str, str] | None = None, helpers: bool = True) -> Path:
    golden = root / PLUGIN / "tests" / "golden"
    golden.mkdir(parents=True)
    (golden / "__init__.py").write_text("", encoding="utf-8")
    for name, body in (modules or {"scenarios_release": "SCENARIOS = {'D1': 'one'}", "scenarios_modes": "SCENARIOS = {'D2': 'two'}"}).items():
        (golden / f"{name}.py").write_text(body + "\n", encoding="utf-8")
    for name in fd.HELPERS if helpers else ():
        (golden / f"{name}.py").write_text("\n", encoding="utf-8")
    return root


@pytest.fixture
def isolated_imports():
    """The loader puts the tree first on sys.path and imports a package named golden: undo all of it afterwards."""
    before_modules, before_path = set(sys.modules), list(sys.path)
    aside = {n: m for n, m in list(sys.modules.items()) if n == "golden" or n.startswith("golden.")}
    for name in aside:
        del sys.modules[name]
    yield
    sys.path[:] = before_path
    for name in set(sys.modules) - before_modules:
        sys.modules.pop(name, None)
    sys.modules.update(aside)


@pytest.mark.covers("FR-01.27/AC102")
def test_the_scenario_modules_come_from_the_definition_not_from_the_code(tmp_path, isolated_imports):
    tree = _plugin_tree(tmp_path / "tree").resolve()
    (tree / "plugins" / "demo" / fd.DEFINITION_NAME).write_text(json.dumps(_definition()), encoding="utf-8")
    conv = fd.resolve(tree, "demo")
    assert (conv.plugin_root, conv.tests_root, conv.scenario_ids) == (PLUGIN, f"{PLUGIN}/tests", ("D1",))
    assert fd.module_names(tree, conv) == ["scenarios_modes", "scenarios_release"]
    golden, mods = fd.import_golden(tree, conv)
    assert Path(golden.__file__).resolve().is_relative_to(tree)
    assert {sid: name for sid, (name, _) in fd.all_scenarios(mods).items()} == {"D1": "scenarios_release", "D2": "scenarios_modes"}
    assert fd.run_conversion({"definition": json.loads(json.dumps(conv.as_run()))}) == conv
    legacy = fd.run_conversion({"scenario": "S1"})  # a run.json written before the loader existed
    assert (legacy.plugin, legacy.tests_root) == ("shipwright-changelog", "plugins/shipwright-changelog/tests")


@pytest.mark.covers("FR-01.27/AC102")
def test_the_changelog_pilot_is_found_by_convention_in_the_real_repository():
    conv = fd.resolve(_REPO, "shipwright-changelog")
    assert conv.source == "built-in pilot definition"
    assert fd.module_names(_REPO, conv) == [
        "scenarios_assets", "scenarios_branches", "scenarios_modes", "scenarios_refusals", "scenarios_release",
        "scenarios_rerun", "scenarios_version"]
    with pytest.raises(SystemExit) as stopped:
        fd.resolve(_REPO, "shipwright-no-such-plugin")
    assert "no definition for shipwright-no-such-plugin" in str(stopped.value)


@pytest.mark.covers("FR-01.27/AC102")
def test_a_definition_file_outside_the_tree_is_read_and_a_committed_one_parses(tmp_path):
    path = tmp_path / "d.json"
    path.write_text(json.dumps(_definition()), encoding="utf-8")
    assert fd.resolve(_REPO, None, str(path)).plugin == "demo" and fd.resolve(_REPO, "demo", str(path)).plugin == "demo"
    with pytest.raises(SystemExit) as mismatch:
        fd.resolve(_REPO, "shipwright-changelog", str(path))
    assert "names plugin demo, not shipwright-changelog" in str(mismatch.value)
    with pytest.raises(SystemExit) as odd:
        fd.resolve(_REPO, "../x")
    assert "not a plugin name" in str(odd.value)
    committed = _TESTS / "fixtures" / "conversion_definitions" / "grade.json"
    assert fd.parse(json.loads(committed.read_text(encoding="utf-8")), "grade").plugin_root == "plugins/shipwright-grade"


@pytest.mark.covers("FR-01.27/AC102")
@pytest.mark.parametrize("change, message", [
    ({"version": 1}, "not a version-2"),
    ({"plugin_root": "../x"}, "repo-relative"),
    ({"skill_path": "/abs/SKILL.md"}, "repo-relative"),
    ({"test_roots": ["shared/tests"]}, "exactly one entry inside"),
    ({"test_roots": [f"{PLUGIN}/tests", f"{PLUGIN}/more"]}, "exactly one entry inside"),
    ({"skill_path": "plugins/other/SKILL.md"}, "must lie under"),
    ({"scenarios": [{"id": "D1"}, {"id": "D1"}]}, "listed twice"),
    ({"scenarios": "D1"}, "scenarios must be a list"),
    ({"plugin": "Bad Name"}, "plugin must be a plugin name"),
    ({"plugin": "demo\n"}, "plugin must be a plugin name"),
    ({"test_roots": [f"{PLUGIN}/tests", 7]}, "test_roots a list of paths"),
])
def test_a_malformed_definition_is_refused(change, message):
    with pytest.raises(SystemExit) as stopped:
        fd.parse(_definition(**change), "t")
    assert message in str(stopped.value)


@pytest.mark.covers("FR-01.27/AC102")
def test_a_definition_without_a_skill_path_is_refused():
    broken = _definition()
    del broken["skill_path"]
    with pytest.raises(SystemExit) as missing:
        fd.parse(broken, "t")
    assert "missing skill_path" in str(missing.value)


@pytest.mark.covers("FR-01.27/AC102")
def test_a_plugin_without_the_changelog_helper_modules_is_refused_early(tmp_path, isolated_imports):
    tree = _plugin_tree(tmp_path / "tree", helpers=False).resolve()
    with pytest.raises(SystemExit) as stopped:
        fd.import_golden(tree, fd.parse(_definition(), "t"))
    assert "still follows the changelog's golden root" in str(stopped.value)
    assert "scenario_core.py" in str(stopped.value)


@pytest.mark.covers("FR-01.27/AC102")
def test_a_missing_golden_root_a_missing_scenario_and_a_duplicate_id_are_refused(tmp_path, isolated_imports):
    conv = fd.parse(_definition(scenarios=[{"id": "D1"}, {"id": "GONE"}]), "t")
    with pytest.raises(SystemExit) as no_root:
        fd.module_names(tmp_path, conv)
    assert "no golden root" in str(no_root.value)
    tree = _plugin_tree(tmp_path / "tree").resolve()
    with pytest.raises(SystemExit) as absent:
        fd.import_golden(tree, conv)
    assert "GONE" in str(absent.value)
    with pytest.raises(SystemExit) as dup:
        fd.all_scenarios({"scenarios_a": type("M", (), {"SCENARIOS": {"D1": 1}}), "scenarios_b": type("M", (), {"SCENARIOS": {"D1": 2}})})
    assert "defined in scenarios_a and in scenarios_b" in str(dup.value)


@pytest.mark.covers("FR-01.27/AC102")
@pytest.mark.parametrize("change, message", [({"extra": 1}, "must hold exactly"), ({"scenario_ids": "D1"}, "must hold exactly"),
                                              ({"tests_root": "../x"}, "exactly one entry inside"), ({"plugin_root": "/abs"}, "repo-relative")])
def test_a_hand_edited_run_definition_is_refused_in_plain_words(change, message):
    recorded = fd.parse(_definition(), "t").as_run()
    assert fd.Conversion.from_run(recorded) == fd.parse(_definition(), "t")
    with pytest.raises(SystemExit) as stopped:
        fd.Conversion.from_run({**recorded, **change})
    assert message in str(stopped.value)

