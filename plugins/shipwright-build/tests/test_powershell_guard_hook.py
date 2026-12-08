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
    "git commit -m @'\ndocs: never use git reset --hard, it's destructive\n'@",
    'git commit -m "mention `"git reset --hard`""',
    r"Get-ChildItem C:\ -Recurse",
])
def test_harmless_powershell_commands_run(tmp_path, command):
    result = _hook(command, tmp_path)
    assert result.returncode == 0, result.stderr


DELETE_BLOCKED = [
    "Remove-Item -Recurse -Force C:\\",
    "remove-item C:/ -r",
    r"ri -Rec -Path C:\*",
    r"del -LiteralPath $HOME -Recurse",
    "rm ~ -Recurse -Force",
    r"rd $env:USERPROFILE\ -recurse",
    r"rmdir -Recurse ${HOME}\*",
    "erase -r \\",
    r"Remove-Item -Recurse -Path:D:\ -Force",
    r"Remove-Item .\build, C:\ -Recurse",
    r"$null = Remove-Item ~\ -Recurse",
    r"Remove-Item ~\project\.. -Recurse",
    "Remove-Item \u2013Recurse C:\\",
    "Get-Date; Remove-Item $env:SystemDrive\\ -Recurse",
]
DELETE_ALLOWED = [
    r"Remove-Item -Recurse -Force .\dist",
    r"Remove-Item -Recurse C:\work\project\node_modules",
    r"Remove-Item ~\project\dist -Recurse",
    r"Remove-Item .\dist\* -Recurse",
    r"Remove-Item -Recurse ..\sibling\dist",
    r'Remove-Item -Recurse "$PWD\..\sibling"',
    r"Remove-Item -Recurse -Force .\dist *>$null",
    "# Remove-Item -Recurse C:\\ later",
    "Remove-Item * -Recurse",
    r"Remove-Item C:\ -Recurse:$false",
    r"Remove-Item C:\temp\file.txt",
    'Write-Output "Remove-Item -Recurse C:\\"',
]


@pytest.mark.covers("FR-01.05/AC15")
@pytest.mark.parametrize("command", DELETE_BLOCKED)
def test_recursive_delete_of_root_or_home_is_blocked(tmp_path, command):
    result = _hook(command, tmp_path)
    assert result.returncode == 2, result.stderr
    assert "BLOCKED" in result.stderr


@pytest.mark.covers("FR-01.05/AC15")
@pytest.mark.parametrize("command", DELETE_ALLOWED)
def test_other_deletes_run(tmp_path, command):
    result = _hook(command, tmp_path)
    assert result.returncode == 0, result.stderr


@pytest.mark.covers("FR-01.05/AC15")
@pytest.mark.parametrize("command", ["Remove-Item * -Recurse", r"Remove-Item .\ -Recurse -Force"])
def test_a_relative_target_is_read_from_the_working_folder(tmp_path, command):
    assert _hook(command, Path.home()).returncode == 2
    assert _hook(command, tmp_path).returncode == 0


@pytest.mark.covers("FR-01.05/AC15")
def test_the_payload_folder_wins_over_the_hook_folder(tmp_path):
    payload = {"tool_name": "PowerShell", "cwd": str(Path.home()),
               "tool_input": {"command": "Remove-Item * -Recurse -Force"}}
    result = subprocess.run([_bash(), str(SCRIPT)], input=json.dumps(payload), cwd=str(tmp_path),
                            capture_output=True, text=True, encoding="utf-8")
    assert result.returncode == 2, result.stderr


@pytest.mark.covers("FR-01.05/AC15")
def test_a_filter_pattern_is_not_a_target(tmp_path):
    assert _hook(r"Remove-Item .\dist -Recurse -Exclude ~", tmp_path).returncode == 0


@pytest.mark.covers("FR-01.05/AC14")
@pytest.mark.parametrize("command", ["rm -rf `\n /", "rm `\n -rf ~"])
def test_continued_commands_reach_every_check(tmp_path, command):
    assert _hook(command, tmp_path).returncode == 2


@pytest.mark.covers("FR-01.05/AC15")
def test_the_literal_home_folder_is_protected(tmp_path):
    assert _hook(f"Remove-Item -Recurse '{Path.home()}'", tmp_path).returncode == 2


@pytest.mark.covers("FR-01.05/AC14")
@pytest.mark.parametrize("command", [
    "git push --force origin main", "git reset --hard", "git commit --no-verify -m x",
    "rm -rf /", "psql -c 'DROP DATABASE x'",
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


@pytest.mark.covers("FR-01.05/AC14", "FR-01.05/AC15")
@pytest.mark.parametrize("degraded", ["no-translator", "no-interpreter"])
@pytest.mark.parametrize("command,expected", [
    ("git push `\n --force origin main", 2),
    ("git reset `\n --hard", 2),
    ("{git reset --hard}", 2),
    ("Remove-Item -Recurse -Force C:\\", 2),
    (r"remove-item $HOME\* -r", 2),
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
    assert _hook("Remove-Item -Recurse C:/", tmp_path, tool="Bash").returncode == 0


@pytest.mark.covers("FR-01.05/AC14")
def test_registration_covers_both_shell_tools():
    config = json.loads((HOOKS_DIR.parents[1] / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    entry = next(e for e in config["hooks"]["PreToolUse"]
                 if any("validate_command.sh" in h["command"] for h in e["hooks"]))
    assert entry["matcher"] == "Bash|PowerShell"
