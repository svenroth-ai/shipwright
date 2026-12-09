"""The coarse check of the command hook must read a LARGE command whole: `echo | grep -q` under pipefail
failed the pipe when grep stopped at its first match, so a long command with a force-push was let through."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[1] / "scripts" / "hooks" / "validate_command.sh"
pytestmark = pytest.mark.covers("FR-01.05/AC09")


def _bash():
    found = shutil.which("bash")
    if found is None:
        if os.environ.get("CI", "").lower() in ("true", "1"):
            raise AssertionError("bash is required in CI")
        pytest.skip("bash is required for this test")
    return found


def _run_hook(tmp_path, command):
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    shutil.copy(HOOK, hooks / "validate_command.sh")
    for name in ("force_push_guard.py", "git_bypass_guard.py"):
        (hooks / name).write_text("raise SystemExit(4)\n", encoding="utf-8")  # cannot decide: the coarse check applies
    (tmp_path / ".git").mkdir()
    return subprocess.run([_bash(), str(hooks / "validate_command.sh")], input=json.dumps({"tool_input": {"command": command}}),
                          capture_output=True, text=True, encoding="utf-8", cwd=tmp_path,
                          env={**os.environ, "CLAUDE_PROJECT_DIR": str(tmp_path)})


def _large(first_line):
    return first_line + "\n" + "echo padding line to make the command large\n" * 8000


def test_a_large_command_with_a_force_push_to_main_is_stopped_every_time(tmp_path):
    codes = set()
    for i in range(6):
        run = tmp_path / f"r{i}"
        run.mkdir()
        result = _run_hook(run, _large("git push --force origin main"))
        assert "force-push guard unavailable, used the coarse fallback check" in result.stderr
        codes.add(result.returncode)
    assert codes == {2}


def test_a_large_command_that_drops_a_database_is_stopped_every_time(tmp_path):
    codes = set()
    for i in range(6):
        run = tmp_path / f"r{i}"
        run.mkdir()
        codes.add(_run_hook(run, _large("psql -c 'DROP DATABASE app'")).returncode)
    assert codes == {2}


def test_a_large_command_without_a_force_push_still_runs(tmp_path):
    assert _run_hook(tmp_path, _large("git status")).returncode == 0
