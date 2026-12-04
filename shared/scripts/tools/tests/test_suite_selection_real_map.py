"""F0 diff-driven unit selection - references and guards on the real map
(iterate-2026-11-30-f0-diff-selection, FR-01.11/AC58).

Split out of ``test_suite_selection.py`` (bloat hygiene); the tests are unchanged.
Rules and fallbacks: ``test_suite_selection.py``; wiring: ``test_suite_selection_wiring.py``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.suite_selection as mod  # noqa: E402
from scripts.tools.suite_selection_refs import build_index, names_of, tokens_of  # noqa: E402
from scripts.tools.suite_units import discover_units, load_suite_config  # noqa: E402

from scripts.tools.tests._suite_selection_fixtures import _REPO, EMPTY, SHARED  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC58")


# --------------------------------------------------------------------------- references
def test_python_references_count_imports_and_path_literals_not_prose():
    toks = tokens_of('"""Talks about state and config."""\n# leaf.py in a comment\n'
                     'from scripts.lib import alpha\nimport beta.gamma\n'
                     'P = ROOT / "shared" / "data.json"\nMSG = "could not resolve state"\n',
                     "x.py")
    assert {"alpha", "beta", "gamma", "data.json", "shared"} <= toks
    assert not {"state", "config", "leaf.py", "resolve"} & toks
    # a command line / message keeps its paths and file names, never its prose words
    assert ".gitignore" in tokens_of('P = ROOT / ".gitignore"\n', "t.py")
    assert ".gitignore" in tokens_of("read `.gitignore` first", "t.md")
    cmd = tokens_of('C = "uv run shared/scripts/tools/x_tool.py --flag"\n'
                    'M = "run `verify_local.py` before you push state"\n', "t.py")
    assert {"x_tool.py", "x_tool", "verify_local.py", "verify_local"} <= cmd
    assert not {"run", "uv", "push", "state", "before"} & cmd


def test_names_of_a_package_file_is_its_package_and_a_dotfile_is_itself():
    assert names_of("shared/scripts/lib/__init__.py") == {"lib"}
    assert names_of("shared/scripts/dev/__main__.py") == {"dev"}
    assert names_of("shared/scripts/.gitkeep") == {".gitkeep"}
    assert names_of("shared/prompts/code_reviewer/user") == {"user", "code_reviewer"}
    assert names_of("a/b/leaf.py") == {"leaf", "leaf.py"}


# --------------------------------------------------------------------------- guards on the real map
def _real():
    units = discover_units(_REPO)
    return units, load_suite_config(_REPO, [u.id for u in units]).selection


def test_the_real_config_declares_selection_and_its_fallbacks():
    units, rules = _real()
    assert rules is not None, "suite.selection must stay configured (one source of truth)"
    raw = json.loads((_REPO / ".shipwright" / "config" / "shipwright_test_config.json").read_text(encoding="utf-8"))
    assert "selection" in raw["suite"]
    for must in ("pyproject.toml", "uv.lock", "conftest.py", ".github/**", "shared/testkit/**"):
        assert must in rules.run_all_paths, f"{must} must run everything"
    assert "shipwright_test_config.json" in rules.run_all_paths  # resolved in code
    assert set(rules.shared_units) >= set(SHARED) and rules.unclaimed_units
    assert "integration-tests" in rules.plugin_dependents


def test_every_real_unit_is_reachable_and_a_run_all_path_reaches_all():
    units, rules = _real()
    ids = {u.id for u in units}
    for unit in units:  # a file in its own tree always selects it
        tree = unit.cwd if unit.cwd != "." else unit.target
        assert unit.id in mod.select(units, rules, frozenset({f"{tree}/tests/x.txt"}), EMPTY)
    assert set(mod.select(units, rules, frozenset({"uv.lock"}), EMPTY)) == ids


def test_the_real_index_builds_and_a_real_plugin_change_skips_unrelated_plugins():
    units, rules = _real()
    idx = build_index(_REPO, mod._unit_dirs(units), mod.CODE_PREFIXES,
                      ("shared/tests", "shared/scripts/tests", "shared/scripts/tools/tests",
                       "integration-tests"))
    rel = "plugins/shipwright-deploy/scripts/lib/hosting.py"  # measured: no other unit names it
    assert (_REPO / rel).is_file(), "pick another single-plugin module for this guard"
    got = mod.select(units, rules, frozenset({rel}), idx)
    assert "shipwright-deploy" in got and "integration-tests" in got
    assert "shared/tests" in got, "the repo-wide guards that walk plugins/**/*.py read it"
    assert len(got) < len(units), "a single plugin file must not select every unit"

    # A test that loads its subject BY PATH (no import) still selects its unit: the path
    # literal names the file (`REPO_ROOT / "scripts" / "run_full_suite_evidence.py"`).
    got = mod.select(units, rules, frozenset({"scripts/run_full_suite_evidence.py"}), idx)
    assert "shared/tests" in got
    # The B8 contract boundary: a compliance module behind shared/contracts reaches adopt.
    rel = "plugins/shipwright-compliance/scripts/lib/data_collector.py"
    assert (_REPO / rel).is_file()
    assert "shipwright-adopt" in mod.select(units, rules, frozenset({rel}), idx)
    # An iterate's own spec is a per-run artifact: it alone selects nothing heavy.
    got = mod.select(units, rules, frozenset(
        {".shipwright/planning/iterate/iterate-2099-01-01-x.md"}), idx)
    assert "shared/tests" not in got
    # A plugin prompt reaches the repo-wide guards that walk plugins/** (shared/tests).
    got = mod.select(units, rules, frozenset(
        {"plugins/shipwright-iterate/skills/iterate/references/F0.md"}), idx)
    assert "shared/tests" in got and "shipwright-iterate" in got
    assert set(mod.select(units, rules, frozenset({".gitignore"}), idx)) == {u.id for u in units}
    # A deleted (or renamed-away) shared module is still followed by name.
    got = mod.select(units, rules, frozenset({"shared/scripts/lib/no_longer_here_x.py"}), idx)
    assert set(SHARED) <= set(got)
