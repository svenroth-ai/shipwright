"""The skill text says where the grading script runs (FR-01.18/AC01, finding F-12).

The script is started by its plugin path with ``uv run --project``, which leaves the working
folder alone, so it runs in the folder the session is in: "." is the project to grade, not the
plugin folder. The text says so, and says what a relative path means there. What such a path
does for a ``name/name`` with no folder (finding F-15) is only described, not changed.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

import grade

pytestmark = pytest.mark.covers("FR-01.18/AC01")

_SKILL = Path(__file__).resolve().parents[1] / "skills/grade/SKILL.md"
_COMMAND_START = 'uv run --project "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/tools/grade.py" <path-or-url>'


def _usage() -> str:
    text = _SKILL.read_text(encoding="utf-8")
    start = text.index("\n## Usage")
    end = text.find("\n## ", start + 1)
    return text[start:] if end == -1 else text[start:end]


def test_usage_runs_in_project_folder():
    usage = _usage()
    command = next(line for line in usage.splitlines() if line.startswith("uv run"))
    assert command.startswith(_COMMAND_START), "the command no longer starts the script by its plugin path with --project and a required target"
    assert "--directory" not in usage and "cd " not in usage, "the usage section moves the run into another folder"
    assert "From the plugin directory" not in usage, "the text sends the user to the plugin folder"
    flat = " ".join(usage.split())
    for phrase in ("runs in the folder the session is in", "`.` is that project", "a relative path is read from that folder",
                   "not in the plugin folder", "no such folder exists is read as a GitHub shorthand"):
        assert phrase in flat, f"the usage section no longer says: {phrase!r}"


def test_dot_grades_the_folder_the_command_runs_in(well_run_repo: Path, monkeypatch, capsys):
    monkeypatch.chdir(well_run_repo)
    assert grade.run([".", "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["target_display"] == well_run_repo.name


def test_a_relative_path_is_read_from_the_folder_the_command_runs_in(well_run_repo: Path, monkeypatch, capsys):
    monkeypatch.chdir(well_run_repo.parent)
    assert grade.run([well_run_repo.name, "--format", "json", "--no-clone"]) == 0
    assert json.loads(capsys.readouterr().out)["target_display"] == well_run_repo.name


def test_an_existing_name_slash_name_folder_wins_over_the_github_shorthand(well_run_repo: Path, tmp_path: Path, monkeypatch, capsys):
    nested = tmp_path / "owner" / "repo"
    nested.parent.mkdir()
    subprocess.run(["git", "clone", "--quiet", str(well_run_repo), str(nested)], check=True)
    monkeypatch.chdir(tmp_path)
    assert grade.run(["owner/repo", "--format", "json", "--no-clone"]) == 0
    assert json.loads(capsys.readouterr().out)["target_display"] == "repo"