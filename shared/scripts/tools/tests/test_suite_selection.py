"""F0 diff-driven unit selection - rules and fallbacks
(iterate-2026-11-30-f0-diff-selection, FR-01.11/AC58).

References and guards on the real map: ``test_suite_selection_real_map.py``.
Wiring into the runner, evidence and resume: ``test_suite_selection_wiring.py``.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.suite_selection as mod  # noqa: E402
from scripts.tools.suite_selection_refs import build_index  # noqa: E402
import scripts.tools.suite_selection_refs as refs  # noqa: E402

from scripts.tools.tests._suite_selection_fixtures import _REPO, EMPTY, RULES, SHARED, UNITS, _index  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC58")


def _sel(changed, index=EMPTY, rules=RULES):
    return mod.select(UNITS, rules, frozenset(changed), index)


# --------------------------------------------------------------------------- the rules
def test_a_plugin_only_change_runs_that_plugin_and_its_dependents_only():
    got = _sel(["plugins/shipwright-alpha/scripts/lib/thing.py"])
    assert set(got) == {"shipwright-alpha", "integration-tests"}
    assert "in its tree" in got["shipwright-alpha"]


def test_a_shared_change_runs_the_shared_units_and_every_plugin_that_imports_it():
    idx = _index({"shipwright-beta": [("plugins/shipwright-beta/scripts/x.py",
                                       "from scripts.lib.middle import go\n")]},
                 {"shared/scripts/lib/middle.py": "from scripts.lib import leaf\n",
                  "shared/scripts/lib/leaf.py": "X = 1\n"})
    got = _sel(["shared/scripts/lib/leaf.py"], idx)
    assert set(got) == {*SHARED, "shipwright-beta"}  # reached THROUGH middle.py
    assert "shipwright-alpha" not in got


def test_a_run_all_path_the_test_config_or_the_selector_itself_runs_every_unit():
    for path in ("pyproject.toml", ".github/workflows/ci.yml", "shipwright_test_config.json",
                 "shared/scripts/tools/suite_selection.py"):
        rules = mod.parse_rules({"run_all_paths": ["pyproject.toml", ".github/**"],
                                 "plugin_dependents": ["integration-tests"],
                                 "shared_units": list(SHARED), "unclaimed_units": list(SHARED)},
                                [u.id for u in UNITS])  # adds the config + selector paths
        assert set(_sel([path], rules=rules)) == {u.id for u in UNITS}, path


def test_a_plugin_without_a_test_unit_runs_every_unit():
    got = _sel(["plugins/shipwright-gamma/scripts/x.py"])
    assert set(got) == {u.id for u in UNITS}
    assert "no test unit" in next(iter(got.values()))


def test_a_file_nothing_claims_runs_the_unclaimed_units():
    assert set(_sel(["docs/nobody-reads-this.md"])) == set(SHARED)


def test_a_plugin_file_reaches_another_unit_only_with_the_plugin_named_in_the_same_file():
    own_skill = ("plugins/shipwright-beta/tests/test_own.py", "p = 'SKILL.md'\n")
    alpha_too = ("shared/tests/test_all.py", "x = ('plugins', 'SKILL.md')\n")
    idx = _index({"shipwright-beta": [own_skill], "shared/tests": [alpha_too]}, {})
    got = _sel(["plugins/shipwright-alpha/skills/a/SKILL.md"], idx)
    assert "shipwright-beta" not in got and "shared/tests" in got


def test_a_plugin_file_reached_through_shared_code_needs_no_companion():
    """B8 contracts: shared/contracts/<x>.py imports a plugin module;
    another plugin uses the contract without naming that plugin."""
    user = ("plugins/shipwright-beta/scripts/bridge.py", "from contracts import iterate\n")
    idx = _index({"shipwright-beta": [user]},
                 {"shared/contracts/iterate.py": "import data_collector\n"})
    got = _sel(["plugins/shipwright-alpha/scripts/lib/data_collector.py"], idx)
    assert "shipwright-beta" in got


def test_per_run_artifacts_skip_the_unclaimed_fan_out_but_not_their_readers():
    rules = mod.parse_rules({"shared_units": list(SHARED), "unclaimed_units": list(SHARED),
                             "inert_paths": [".shipwright/planning/iterate/**"]},
                            [u.id for u in UNITS])
    assert _sel([".shipwright/planning/iterate/run-x.md"], rules=rules) == {}
    # ...but the run never shrinks to nothing: the unclaimed-file units still run
    sel = mod.resolve_selection(UNITS, rules, _REPO,
                                frozenset({".shipwright/planning/iterate/run-x.md"}), env={},
                                index_fn=lambda *a: EMPTY)
    assert set(sel.selected) == set(SHARED) and "per-run artifacts" in sel.reason + str(
        sel.selected)
    reader = ("shared/tests/test_r.py", "p = 'run-x.md'\n")
    idx = _index({"shared/tests": [reader]}, {})
    assert set(_sel([".shipwright/planning/iterate/run-x.md"], idx, rules)) == {"shared/tests"}


def test_a_companion_named_beside_the_reader_counts_and_a_plugin_document_is_not_followed(
        tmp_path):
    """The conftest that builds ITERATE_DIR names the plugin; the test names SKILL.md.
    A plugin's non-Python file reaches only its readers (and the shared roots when shared
    code reads it) - never every unit that imports such a reader."""
    files = {"shared/tests/conftest.py": "D = ROOT / 'shipwright-alpha'\n",
             "shared/tests/test_skill.py": "P = D / 'SKILL.md'\n",
             "plugins/shipwright-beta/tests/test_b.py": "from scripts.lib import checker\n",
             "shared/scripts/lib/checker.py": "N = 'SKILL.md'\n",
             "plugins/shipwright-alpha/skills/a/SKILL.md": "x\n"}
    for rel, text in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    idx = build_index(tmp_path, mod._unit_dirs(UNITS), mod.CODE_PREFIXES, SHARED)
    got = _sel(["plugins/shipwright-alpha/skills/a/SKILL.md"], idx)
    assert "shared/tests" in got and "shipwright-beta" not in got


def test_a_guard_that_walks_every_plugin_file_of_a_type_is_a_reader_of_each():
    walker = ("shared/tests/test_walk.py",
              "for f in (REPO / 'plugins').rglob('*.py'):\n    check(f)\n")
    md_walker = ("shared/scripts/tests/test_md.py", "x = ROOT / 'plugins'; g = '**/*.md'\n")
    idx = _index({"shared/tests": [walker], "shared/scripts/tests": [md_walker]}, {})
    got = _sel(["plugins/shipwright-alpha/scripts/lib/thing.py"], idx)
    assert "shared/tests" in got and "shared/scripts/tests" not in got


def test_a_file_too_large_to_index_whole_is_never_half_read(tmp_path):
    big = tmp_path / "big.py"
    big.write_bytes(b"x" * (refs._MAX_BYTES + 1))
    with pytest.raises(OSError, match="larger than"):
        refs._read_tokens(big, "big.py")  # resolve_selection then runs every unit


def test_the_resume_treats_a_per_run_artifact_as_unclaimed():
    rules = mod.parse_rules({"unclaimed_units": list(SHARED),
                             "inert_paths": [".shipwright/planning/iterate/**"]},
                            [u.id for u in UNITS])
    got = mod.affected_units(UNITS, rules, _REPO, [".shipwright/planning/iterate/x.md"],
                             index_fn=lambda *a: EMPTY)
    assert set(got) == set(SHARED)


def test_a_test_file_change_runs_its_own_unit():
    assert set(_sel(["shared/scripts/tests/test_x.py"])) == {"shared/scripts/tests"}


# --------------------------------------------------------------------------- fail open / force full
def _resolve(changed, **kw):
    return mod.resolve_selection(UNITS, RULES, _REPO, changed, "why", "abc",
                                 index_fn=lambda *a: EMPTY, **kw)


def test_unknown_changed_files_run_everything():
    sel = _resolve(None)
    assert sel.full and "unknown (why)" in sel.reason and not sel.skipped


def test_no_changed_file_runs_everything_never_an_empty_green_suite():
    assert _resolve(frozenset()).full


def test_the_force_env_runs_everything():
    sel = _resolve(frozenset({"plugins/shipwright-alpha/a.py"}), env={mod.ENV_FULL: "1"})
    assert sel.full and mod.ENV_FULL in sel.reason


def test_a_selection_failure_runs_everything():
    def boom(*_a):
        raise subprocess.SubprocessError("git exploded")
    sel = mod.resolve_selection(UNITS, RULES, _REPO, frozenset({"x"}), env={}, index_fn=boom)
    assert sel.full and "fail safe" in sel.reason


def test_a_selector_bug_widens_to_every_unit_instead_of_crashing_f0():
    def bug(*_a):
        raise KeyError("oops")
    sel = mod.resolve_selection(UNITS, RULES, _REPO, frozenset({"x"}), env={}, index_fn=bug)
    assert sel.full and "KeyError" in sel.reason


def test_no_rules_configured_runs_everything():
    sel = mod.resolve_selection(UNITS, None, _REPO, frozenset({"x"}), env={})
    assert sel.full and "no suite.selection" in sel.reason


def test_skipped_units_are_named_with_a_reason_and_printed():
    sel = _resolve(frozenset({"plugins/shipwright-alpha/a.py"}), env={})
    assert not sel.full and set(sel.skipped) == {"shipwright-beta", *SHARED} - {"integration-tests"}
    text = "\n".join(sel.lines())
    assert "SKIP shipwright-beta" in text and "CI still runs every unit" in text
    assert mod.manifest_extra(sel)["unit_selection"]["skipped"] == sel.skipped


# --------------------------------------------------------------------------- config
@pytest.mark.parametrize("raw,needle", [
    ({"bogus": []}, "unknown key"),
    ({"shared_units": ["shared/nope"]}, "unknown unit"),
    ({"run_all_paths": "x"}, "list of globs"),
    ([], "JSON object"),
])
def test_malformed_selection_config_is_refused(raw, needle):
    with pytest.raises(mod.SelectionConfigError, match=needle):
        mod.parse_rules(raw, [u.id for u in UNITS])
