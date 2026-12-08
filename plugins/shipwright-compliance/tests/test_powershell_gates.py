"""The commit and deploy gates read PowerShell commands (real hook processes)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

if str(Path(__file__).parent) not in sys.path:  # sibling support module; tests/ is no package root
    sys.path.insert(0, str(Path(__file__).parent))
from rtm_hook_test_support import (  # noqa: E402
    collector_manifest, commit_all, hook_env, init_repo, write_manifest)
from rtm_hook_test_support import scrub_git_env  # noqa: E402,F401 - autouse
from test_security_gate import write_ci_security  # noqa: E402

HOOKS_DIR = Path(__file__).parent.parent / "scripts" / "hooks"


def _run(hook: str, command: str, cwd: Path, tmp_path: Path, tool: str = "PowerShell"):
    return subprocess.run(
        [sys.executable, str(HOOKS_DIR / hook)],
        input=json.dumps({"tool_name": tool, "tool_input": {"command": command}, "cwd": str(cwd)}),
        capture_output=True, text=True, encoding="utf-8", cwd=str(cwd), env=hook_env(tmp_path),
        timeout=60,
    )


def _repo(path: Path, passing: int) -> Path:
    path.mkdir()
    init_repo(path)
    write_manifest(path, collector_manifest(passing, 10, executed_rest="fail"))
    commit_all(path)
    return path


@pytest.mark.covers("FR-01.10/AC28")
@pytest.mark.parametrize("template", [
    "git -C {repo} commit -m x",
    "git -C '{repo}' commit -m x",
    "git -C {repo} `\n  commit -m x",
    "git -C {repo} commit -m @'\nit's done\n'@",
])
def test_commit_gate_measures_the_repo_a_powershell_command_names(tmp_path, template):
    """``{repo}`` is a native path: backslashes on Windows."""
    low, here = _repo(tmp_path / "low", 1), _repo(tmp_path / "here", 10)
    result = _run("check_rtm_coverage.py", template.format(repo=low), here, tmp_path)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "BLOCKED (check_rtm_coverage)" in result.stderr


@pytest.mark.covers("FR-01.10/AC28")
@pytest.mark.parametrize("command", ["vercel `\n  deploy", r"& .\deploy.ps1", "& {vercel}"])
def test_deploy_gate_holds_a_powershell_deploy(tmp_path, command):
    write_ci_security(tmp_path, critical=1)
    result = _run("check_security_scan.py", command, tmp_path, tmp_path)
    assert result.returncode == 2, result.stdout + result.stderr
    assert "BLOCKED (check_security_scan)" in result.stderr


@pytest.mark.covers("FR-01.10/AC28")
@pytest.mark.parametrize("command", [
    "git commit -m @'\nit's the deploy note\n'@",
    'git commit -m @"\nRelease "deploy" notes\n"@',
    'git commit -m "Fix ""vercel"" step"',
])
def test_deploy_word_inside_a_powershell_string_is_prose(tmp_path, command):
    write_ci_security(tmp_path, critical=1)
    assert _run("check_security_scan.py", command, tmp_path, tmp_path).returncode == 0


@pytest.mark.covers("FR-01.10/AC28")
def test_rewrite_unavailable_keeps_the_command_and_says_so(monkeypatch, capsys, tmp_path):
    sys.path.insert(0, str(HOOKS_DIR.parent / "lib"))
    import shell_payload

    monkeypatch.setattr(shell_payload, "SOURCE", tmp_path / "missing.py")
    payload = {"tool_name": "PowerShell", "tool_input": {"command": "git commit `\n -m x"}}
    assert shell_payload.command_of(payload) == "git commit `\n -m x"
    assert "rewrite unavailable" in capsys.readouterr().err
