"""Slow lanes are derived from the code, never trusted (iterate-2026-11-29-ci-parallel-groups).

The doubt review showed two holes: a lane key that no longer complements its root's normal run
(a new `and not network` in addopts would leave those tests in neither lane), and a deselect
the addopts parser could not see (list-form addopts, pytest.ini, -k). Both now fail the plan.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.ci_test_groups as runner  # noqa: E402
from scripts.lib import ci_groups as cg  # noqa: E402
from scripts.lib import ci_markers as cm  # noqa: E402

_REPO_ROOT = Path(__file__).resolve().parents[4]


@pytest.mark.parametrize("gating, lane, ok", [
    ("not slow", "slow", True),
    ("not slow and not cross_plugin", "slow or cross_plugin", True),
    ("not (slow or cross_plugin)", "cross_plugin or slow", True),
    ("not slow and not network", "slow", False),          # network tests would run nowhere
    ("not slow", "slow or cross_plugin", False),            # cross_plugin tests would run twice
    ("not slow and not cross_plugin", "slow", False),
])
@pytest.mark.covers("FR-01.17/AC08")
def test_complements_is_an_exact_truth_table_check(gating, lane, ok):
    assert cm.complements(gating, lane) is ok


@pytest.mark.covers("FR-01.17/AC08")
def test_a_marker_expression_outside_the_grammar_is_refused():
    with pytest.raises(cm.MarkerError):
        cm.complements("not slow; __import__('os')", "slow")


@pytest.mark.parametrize("expr", ["slow cross_plugin", "not (slow", "slow and", "", "()", "or slow", "slow)"])
@pytest.mark.covers("FR-01.17/AC08")
def test_valid_tokens_in_an_invalid_order_are_a_marker_error_not_a_crash(expr):
    with pytest.raises(cm.MarkerError, match="marker expression"):
        cm.parse(expr)


@pytest.mark.parametrize("expr, env, want", [
    ("a or b and c", {"a": False, "b": True, "c": False}, False),   # and binds tighter than or
    ("not a and b", {"a": False, "b": True}, True),                 # not binds tighter than and
    ("not (a or b)", {"a": False, "b": True}, False),
    ("not not a", {"a": True}, True),
])
@pytest.mark.covers("FR-01.17/AC08")
def test_the_parser_keeps_pytests_precedence(expr, env, want):
    pred, names = cm.parse(expr)
    assert pred(env) is want and names == sorted(env)


@pytest.mark.parametrize("pyproject, expected", [
    ('addopts = "-v --tb=short -m \'not slow\'"', "not slow"),
    ('addopts = ["-v", "-m", "not slow"]', "not slow"),              # list form
    ('addopts = "-m a -m \'not b\'"', "not b"),                      # last -m wins, as in pytest
    ('addopts = "-v --tb=short"', None),
])
@pytest.mark.covers("FR-01.17/AC08")
def test_addopts_marker_reads_what_pytest_would(tmp_path, pyproject, expected):
    (tmp_path / "pyproject.toml").write_text(f"[tool.pytest.ini_options]\n{pyproject}\n", encoding="utf-8")
    assert cm.addopts_marker(tmp_path) == expected


@pytest.mark.parametrize("files", [
    {"pyproject.toml": '[tool.pytest.ini_options]\naddopts = "-k not_slow"\n'},
    {"pyproject.toml": '[tool.pytest.ini_options]\naddopts = "--ignore=tests/slow"\n'},
    {"pytest.ini": "[pytest]\naddopts = -m 'not slow'\n"},
    {"setup.cfg": "[tool:pytest]\naddopts = -m 'not slow'\n"},
])
@pytest.mark.covers("FR-01.17/AC08")
def test_a_config_shape_the_parser_cannot_read_fails_closed(tmp_path, files):
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    with pytest.raises(cm.MarkerError):
        cm.addopts_marker(tmp_path)


@pytest.mark.covers("FR-01.17/AC08")
def test_the_plan_refuses_a_lane_that_stopped_complementing_its_root():
    cfg = cg.load(_REPO_ROOT)
    roots = runner.discover(_REPO_ROOT)
    gating = {r: runner.gating_marker(_REPO_ROOT, r) for r in roots}
    assert cm.lane_problems(cfg.slow_lane, cfg.lane_exempt, gating) == [], "today's map is exact"
    drifted = {**gating, "integration-tests": "not slow and not network"}
    assert any("integration-tests" in p for p in cm.lane_problems(cfg.slow_lane, cfg.lane_exempt, drifted))
    narrowed = {**gating, "plugins/shipwright-grade/tests": "not empirical and not flaky"}
    assert any("lane_exempt[plugins/shipwright-grade/tests]" in p
               for p in cm.lane_problems(cfg.slow_lane, cfg.lane_exempt, narrowed))
