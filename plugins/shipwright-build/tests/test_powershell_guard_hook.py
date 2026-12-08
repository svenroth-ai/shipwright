"""PowerShell payloads through the registered command guard (real hook, real bash)."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

HOOKS_DIR = Path(__file__).resolve().parent.parent / "scripts" / "hooks"
SCRIPT = HOOKS_DIR / "validate_command.sh"


def _bash() -> str:
    if os.name == "nt":
        git = shutil.which("git")
        if git:
            candidate = Path(git).resolve().parent.parent / "bin" / "bash.exe"
            if candidate.is_file():
                return str(candidate)
    resolved = shutil.which("bash")
    if resolved:
        return resolved
    if os.environ.get("CI", "").lower() in ("true", "1"):
        raise AssertionError("bash is required in CI; install Git Bash / bash")
    pytest.skip("bash is required to exercise shell hook behavior")
    raise AssertionError("pytest.skip() must not return")


def _hook(command, cwd, tool="PowerShell", script=SCRIPT, path_prefix=None):
    env = {**os.environ, "CLAUDE_PROJECT_DIR": str(cwd)}
    if path_prefix:
        env["PATH"] = str(path_prefix) + os.pathsep + env.get("PATH", "")
    return subprocess.run(
        [_bash(), str(script)],
        input=json.dumps({"tool_name": tool, "tool_input": {"command": command}}),
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(cwd), env=env,
    )


GIT_BLOCKED = [
    "git push --force origin main",
    "git push `\n  --force origin main",
    "GIT push -f origin main",
    "git reset `\n  --hard",
    "if ($true) {git reset --hard}",
    r'& "C:\Program Files\Git\cmd\git.exe" reset --hard',
    r"& 'C:\Program Files\Git\cmd\git.exe' push -f origin main",
    r'git commit -m "path C:\x\" ; git reset --hard',
    'git commit -m "x`\\" ; git reset --hard ; echo "y`\\"',
    'Write-Output "$(git reset --hard)"',
    'iex "git reset --hard"',
    'Write-Output @"\n$(git reset --hard)\n"@',
    "git reset ‘--hard’",
    "git commit --no-verify -m x",
    'Write-Output "$(git push -f origin main)"',
    'Write-Output @"\n$(git push --force origin main)\n"@',
]


@pytest.mark.covers("FR-01.05/AC14")
@pytest.mark.parametrize("command", GIT_BLOCKED)
def test_powershell_git_commands_are_blocked_with_a_reason(tmp_path, command):
    result = _hook(command, tmp_path)
    assert result.returncode == 2, result.stderr
    assert "BLOCKED" in result.stderr


@pytest.mark.covers("FR-01.05/AC14")
@pytest.mark.parametrize("command", [
    "git status",
    "git push origin feature/x",
    "Write-Output '$(git push -f origin main)'",
    "Write-Output @'\n$(git push -f origin main)\n'@",
    "git commit -m @'\ndocs: never use git reset --hard, it's destructive\n'@",
    'git commit -m "mention `"git reset --hard`""',
    r"Get-ChildItem C:\ -Recurse",
])
def test_harmless_powershell_commands_run(tmp_path, command):
    result = _hook(command, tmp_path)
    assert result.returncode == 0, result.stderr


@pytest.mark.covers("FR-01.05")
@pytest.mark.parametrize("tool,command", [
    ("PowerShell", "Remove-Item -Recurse -Force C:\\"),
    ("PowerShell", "rm ~ -Recurse -Force"),
    ("Bash", "rm -rf /"),
    ("Bash", "rm -rf ~/scratch"),
])
def test_the_guard_keeps_no_delete_rule(tmp_path, tool, command):
    """Critical-path removals are checked by the host application, not by this hook."""
    result = _hook(command, tmp_path, tool=tool)
    assert result.returncode == 0, result.stderr


@pytest.mark.covers("FR-01.05/AC14")
def test_continued_commands_reach_every_check(tmp_path):
    # outside quotes: inside single quotes PowerShell keeps the backtick as text
    assert _hook("Invoke-Sql DROP `\n DATABASE x", tmp_path).returncode == 2


@pytest.mark.covers("FR-01.05/AC14")
@pytest.mark.parametrize("command", [
    "git push --force origin main", "git reset --hard", "git commit --no-verify -m x",
    "psql -c 'DROP DATABASE x'",
])
@pytest.mark.parametrize("tool", ["Bash", "PowerShell"])
def test_every_block_sends_its_reason_on_stderr(tmp_path, tool, command):
    result = _hook(command, tmp_path, tool=tool)
    assert result.returncode == 2
    assert "BLOCKED" in result.stderr


def _without_translator(tmp_path):
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    for name in ("validate_command.sh", "force_push_guard.py", "git_bypass_guard.py", "shell_commands.py"):
        shutil.copy(HOOKS_DIR / name, hooks / name)
    return hooks / "validate_command.sh"


def _no_interpreter(tmp_path):
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    for name in ("python3", "python", "py", "uv"):
        (stubs / name).write_text("#!/bin/sh\nexit 1\n", encoding="utf-8", newline="\n")
        (stubs / name).chmod(0o755)
    return stubs


@pytest.mark.covers("FR-01.05/AC14")
@pytest.mark.parametrize("degraded", ["no-translator", "no-interpreter"])
@pytest.mark.parametrize("command,expected", [
    ("git push `\n --force origin main", 2),
    ("git reset `\n --hard", 2),
    ("{git reset --hard}", 2),
    (r"Remove-Item -Recurse .\dist", 0),
    ("git status", 0),
])
def test_coarse_check_when_the_rewrite_cannot_run(tmp_path, degraded, command, expected):
    options = ({"script": _without_translator(tmp_path)} if degraded == "no-translator"
               else {"path_prefix": _no_interpreter(tmp_path)})
    result = _hook(command, tmp_path, **options)
    assert result.returncode == expected, result.stderr


@pytest.mark.covers("FR-01.05/AC14")
def test_a_bash_command_is_not_rewritten(tmp_path):
    """In Bash a backtick is a substitution: the PowerShell reading must not apply."""
    assert _hook("echo `git reset --hard`", tmp_path, tool="Bash").returncode == 2


@pytest.mark.covers("FR-01.05/AC14")
def test_registration_covers_both_shell_tools():
    config = json.loads((HOOKS_DIR.parents[1] / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    entry = next(e for e in config["hooks"]["PreToolUse"]
                 if any("validate_command.sh" in h["command"] for h in e["hooks"]))
    assert entry["matcher"] == "Bash|PowerShell"
