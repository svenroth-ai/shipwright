"""F0 diff-gated markers: applying a decision to a unit (FR-01.11/AC57).

Split out of ``test_suite_gating.py`` (bloat hygiene); the tests are unchanged.
A skipped marker is composed into the unit's ``-m`` expression without replacing an
existing one, and a unit whose own config or environment already sets a marker
expression is refused rather than silently overridden.
"""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.suite_gating as mod  # noqa: E402
from scripts.tools.suite_units import SuiteConfigError, Unit  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.31/AC57")

GATE = mod.Gate("slow_git", ("shipwright-alpha",), ("plugins/shipwright-alpha/**",))


@pytest.fixture(autouse=True)
def _no_ambient_addopts(monkeypatch):
    """A developer or CI shell's PYTEST_ADDOPTS must not change what these tests decide."""
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)


# --------------------------------------------------------------------------- applying
def test_compose_never_replaces_an_existing_expression():
    assert mod.compose_markers((), "slow_git") == ("-m", "not slow_git")
    assert mod.compose_markers(("-m", "not slow"), "slow_git") == (
        "-m", "(not slow) and not slow_git")
    # pytest honours the LAST -m, so that is the one composed
    assert mod.compose_markers(("-m", "a", "-m", "b"), "slow_git") == (
        "-m", "a", "-m", "(b) and not slow_git")
    with pytest.raises(SuiteConfigError, match="no expression"):
        mod.compose_markers(("-m",), "slow_git")


def _plugin_project(tmp_path, addopts="-v"):
    p = tmp_path / "plugins" / "shipwright-alpha"
    (p / "tests").mkdir(parents=True)
    (p / "pyproject.toml").write_text(
        f'[tool.pytest.ini_options]\naddopts = "{addopts}"\n', encoding="utf-8")
    (p / "tests" / "test_slow.py").write_text("", encoding="utf-8")
    return tmp_path


def test_apply_bakes_markers_and_the_expanded_file_map_into_the_unit(tmp_path):
    root = _plugin_project(tmp_path)
    unit = Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests")
    gate = replace(GATE, mark_files=("plugins/shipwright-alpha/tests/test_*.py",))
    (gated,) = mod.apply_gates([unit], [gate], mod.decide([gate], frozenset()), root)
    assert gated.markers == ("-m", "not slow_git")
    assert json.loads(gated.gate_payload) == {
        "slow_git": ["plugins/shipwright-alpha/tests/test_slow.py"]}
    assert mod.plugin_args(gated) == ["-p", "shipwright_f0_marks"]


def test_apply_leaves_a_unit_alone_when_the_marker_runs(tmp_path):
    unit = Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests")
    (same,) = mod.apply_gates([unit], [GATE], mod.decide([GATE], None, "x"), tmp_path)
    assert same is unit and mod.plugin_args(same) == []


def test_apply_refuses_to_override_an_addopts_marker_expression(tmp_path):
    root = _plugin_project(tmp_path, addopts="-m 'not slow'")
    unit = Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests")
    with pytest.raises(SuiteConfigError, match="addopts"):
        mod.apply_gates([unit], [GATE], mod.decide([GATE], frozenset()), root)


@pytest.mark.parametrize("name, body", [
    ("pytest.ini", "[pytest]\naddopts = -m smoke\n"),
    ("tox.ini", "[pytest]\naddopts = -msmoke\n"),
    ("setup.cfg", "[tool:pytest]\naddopts = -q -m smoke\n"),
])
def test_apply_refuses_an_ini_marker_expression_too(tmp_path, name, body):
    root = _plugin_project(tmp_path)
    (root / "plugins" / "shipwright-alpha" / name).write_text(body, encoding="utf-8")
    unit = Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests")
    with pytest.raises(SuiteConfigError, match="addopts"):
        mod.apply_gates([unit], [GATE], mod.decide([GATE], frozenset()), root)


def test_apply_refuses_a_marker_expression_from_the_environment(tmp_path, monkeypatch):
    root = _plugin_project(tmp_path)
    monkeypatch.setenv("PYTEST_ADDOPTS", "-m smoke")
    unit = Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests")
    with pytest.raises(SuiteConfigError, match="addopts"):
        mod.apply_gates([unit], [GATE], mod.decide([GATE], frozenset()), root)


def test_apply_allows_addopts_without_a_marker_expression(tmp_path):
    root = _plugin_project(tmp_path, addopts="-v --tb=short --maxfail=3")
    unit = Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests")
    (gated,) = mod.apply_gates([unit], [GATE], mod.decide([GATE], frozenset()), root)
    assert gated.markers == ("-m", "not slow_git") and gated.gate_payload == ""
