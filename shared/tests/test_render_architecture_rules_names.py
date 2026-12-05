"""``render_architecture_rules.py``: the profile name is checked before anything is read or written.

Split out of ``test_render_architecture_rules.py`` (bloat hygiene); the tests are
unchanged. A profile name from the flag, the run config or the environment must
match the safe pattern, and skill prose never puts a project value inside double
quotes in a command that runs the tool.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from shared.tests._architecture_rules_fixtures import RULES, _run, _scaffold, rar
from shared.tests.profile_test_fixtures import proj_dir, write_profile
from shared.tests.profile_test_fixtures import profile_project, profile_user_dir  # noqa: F401

pytestmark = [pytest.mark.covers("FR-01.26/AC16"), pytest.mark.covers("FR-01.26/AC17")]


@pytest.mark.parametrize("name", ['a"b', "a$(touch x)", "a`id`", "../x", "a/b", "a\\b", "Upper", "-lead", "a b", "a;b", "a"+chr(10)+"b"],
                         ids=["quote", "subshell", "backtick", "dotdot", "slash", "backslash", "upper", "dash-lead", "space", "semicolon", "newline"])
def test_unsafe_profile_names_are_refused_before_anything_happens(project, capsys, name):
    path = _scaffold(project)
    before = path.read_bytes()
    code, out, err = _run(project, capsys, "--profile=" + name)
    assert code == 4 and "must match" in err and out == "" and "[profile]" not in err
    assert path.read_bytes() == before


def test_unsafe_name_from_the_run_config_is_refused_too(project, capsys):
    (project / "shipwright_run_config.json").write_text(json.dumps({"profile": "a$(id)"}), encoding="utf-8")
    path = _scaffold(project)
    before = path.read_bytes()
    assert _run(project, capsys)[0] == 4 and path.read_bytes() == before


def test_sentinel_and_hyphenated_names_stay_valid(project, capsys):
    path = _scaffold(project)
    assert _run(project, capsys, "--profile", "generic")[0] == 0
    assert "no architecture rules declared" in path.read_text(encoding="utf-8").lower()


def test_name_comes_from_the_environment_and_is_checked_there_too(project, capsys, monkeypatch):
    write_profile(proj_dir(project), "demo-stack", architecture_rules=RULES[1:2])
    path = _scaffold(project)
    monkeypatch.setenv(rar.ENV_PROFILE, "demo-stack")
    assert _run(project, capsys)[0] == 0 and "**judge**" in path.read_text(encoding="utf-8")
    monkeypatch.setenv(rar.ENV_PROFILE, "a$(id)")
    before = path.read_bytes()
    assert _run(project, capsys)[0] == 4 and path.read_bytes() == before


def test_no_name_anywhere_is_exit_2(project, capsys, monkeypatch):
    monkeypatch.delenv(rar.ENV_PROFILE, raising=False)
    _scaffold(project)
    assert _run(project, capsys, "--profile=")[0] == 2


def test_skill_prose_never_interpolates_project_values_inside_double_quotes():
    """The shell expands a placeholder before the tool can check it: no project-supplied value may sit
    inside double quotes in a command that runs the render tool."""
    root = Path(__file__).resolve().parents[2] / "plugins"
    hits = []
    for md in root.glob("*/skills/**/*.md"):
        for line in md.read_text(encoding="utf-8").splitlines():
            if "render_architecture_rules.py" not in line or "uv run" not in line:
                continue
            hits.append(md.name)
            for quoted in re.findall(r'"[^"]*"', line):
                assert "{project_root}" not in quoted and "{profile_name}" not in quoted, (md.name, line)
    assert "project-scaffolding.md" in hits  # the scan found the command it guards
