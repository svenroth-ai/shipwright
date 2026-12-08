"""A forced push run by a command substitution or a nested shell (real hook, real bash)."""

import importlib.util
import io
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "hooks" / "validate_command.sh"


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


def _validate(command: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [_bash(), str(SCRIPT)],
        input=json.dumps({"tool_input": {"command": command}}),
        capture_output=True, text=True, encoding="utf-8", timeout=60,
    )


@pytest.mark.covers("FR-01.05/AC09")
@pytest.mark.parametrize("command", [
    'echo "$(git push -f origin main)"',
    'x="`git push --force origin main`"',
    'git commit -m "$(git push -f origin main)"',
    "cat <<EOF\n$(git push -f origin main)\nEOF",
    'echo "$(bash -c \'git push -f origin main\')"',
    'echo "a $(true && git push origin +main) b"',
    'echo "$(echo "$(git push -f origin main)")"',
    "bash -c 'echo \"$(git push -f origin main)\"'",
    "eval 'echo \"$(git push -f origin main)\"'",
    "bash <<EOF\ngit push -f origin main\nEOF",
    "sh -s <<'EOF'\ngit push --force origin main\nEOF",
    "bash -o errexit <<'EOF'\necho \"$(git push -f origin main)\"\nEOF",
    "bash -s one <<'EOF'\ngit push -f origin main\nEOF",
    # many nested levels must not stall the hook (a timeout would not block)
    "eval " * 40 + "true; git push -f origin main",
    # unreadable for the second reader: the coarse check decides
    'echo "$(git push -f origin main',
])
def test_a_push_run_by_a_substitution_or_nested_shell_is_blocked(command):
    result = _validate(command)
    assert result.returncode == 2, command
    assert "BLOCKED" in result.stderr


@pytest.mark.covers("FR-01.05/AC09")
@pytest.mark.parametrize("command", [
    "echo '$(git push -f origin main)'",
    "cat <<'EOF'\n$(git push -f origin main)\nEOF",
    'echo "\\$(git push -f origin main)"',
    'echo "$(git push -f origin feature/x)"',
    "bash -n <<'EOF'\necho \"$(git push -f origin main)\"\nEOF",
])
def test_substitution_text_that_runs_no_forced_push_is_allowed(command):
    result = _validate(command)
    assert result.returncode == 0, (command, result.stderr)


def _in_process(monkeypatch, command: str) -> int:
    """The guard module itself: the subprocess runs above are invisible to coverage."""
    spec = importlib.util.spec_from_file_location("force_push_guard", SCRIPT.parent / "force_push_guard.py")
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    stdin = type("Stdin", (), {"buffer": io.BytesIO(command.encode("utf-8"))})()
    monkeypatch.setattr(guard.sys, "stdin", stdin)
    return guard.main()


@pytest.mark.covers("FR-01.05/AC09")
@pytest.mark.parametrize("command,expected", [
    ('echo "$(git push -f origin main)"', 3),
    ("bash -c 'echo \"$(git push -f origin main)\"'", 3),
    ("eval 'echo \"$(git push -f origin main)\"'", 3),
    ("bash <<EOF\ngit push -f origin main\nEOF", 3),
    ("bash -s one <<'EOF'\ngit push -f origin main\nEOF", 3),
    ("bash -o errexit <<'EOF'\necho \"$(git push -f origin main)\"\nEOF", 3),
    ("bash -e <<'EOF'\necho \"$(git push -f origin main)\"\nEOF", 3),
    ("bash -n <<'EOF'\necho \"$(git push -f origin main)\"\nEOF", 0),
    ("bash run.sh <<'EOF'\necho \"$(git push -f origin main)\"\nEOF", 0),
    ("echo '$(git push -f origin main)'", 0),
    ("FOO=1", 0),
    ('echo "$(git status', 4),
])
def test_the_second_reading_in_process(monkeypatch, command, expected):
    assert _in_process(monkeypatch, command) == expected, command


@pytest.mark.covers("FR-01.05/AC09")
@pytest.mark.parametrize("prefix", [
    "bash -c 'echo \"' ; ",
    "eval 'echo \"' ; ",
])
def test_unreadable_nested_text_does_not_hide_a_later_push(tmp_path, prefix):
    """A bare push is judged by the checkout: the coarse check alone would miss it."""
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.email=t@example.com", "-c", "user.name=t",
                    "commit", "-q", "--allow-empty", "-m", "x"], check=True, capture_output=True)
    result = _validate(prefix + f"git -C '{tmp_path.as_posix()}' push -f")
    assert result.returncode == 2, result.stderr
