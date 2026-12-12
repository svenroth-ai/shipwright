"""Nonzero-exit classification for the Opus CLI leg: structured JSON on stdout
(``error_max_turns`` + ``stop_reason=tool_use``) with empty stderr must surface
safe error fields, never raw review text."""

import json
import sys
from pathlib import Path

import pytest

_LIB_DIR = Path(__file__).resolve().parents[1] / "scripts" / "lib"
if str(_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(_LIB_DIR))

import external_review_opus_leg as legs  # noqa: E402

_CONFIG = {"models": {"claude_cli": "claude-opus-5-5"}, "claude_cli": {"max_retries": 2}}


class _Proc:
    def __init__(self, returncode, stdout="", stderr=""):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


def _run(monkeypatch, proc):
    monkeypatch.setattr(legs, "is_claude_cli_available", lambda: (True, ""))
    monkeypatch.setattr(legs.shutil, "which", lambda _n: "/usr/bin/claude")
    calls = []

    def _fake(cmd, **_k):
        calls.append(cmd)
        return proc

    monkeypatch.setattr(legs.subprocess, "run", _fake)
    return legs.review_claude_cli("c", "x", "sys", "user", _CONFIG), calls


@pytest.mark.covers("FR-01.29/AC30")
def test_launcher_uses_empty_tools_set_not_allowed_tools(monkeypatch):
    _, calls = _run(monkeypatch, _Proc(0, json.dumps({"result": "ok"})))
    argv = calls[0]
    assert argv[argv.index("--tools") + 1] == ""
    assert "--allowedTools" not in argv


@pytest.mark.covers("FR-01.29/AC30")
def test_exit_1_with_json_error_on_stdout_and_empty_stderr_is_classified(monkeypatch):
    out = json.dumps({
        "is_error": True, "subtype": "error_max_turns", "stop_reason": "tool_use",
        "terminal_reason": "max_turns", "result": "SECRET REVIEW TEXT", "messages": ["SECRET TRANSCRIPT"],
    })
    result, calls = _run(monkeypatch, _Proc(1, out, ""))
    assert result["status"] == "error" and len(calls) == 1
    for needle in ("error_max_turns", "stop_reason=tool_use", "is_error=True", "terminal_reason=max_turns"):
        assert needle in result["reason"]
    assert "SECRET" not in result["reason"]


@pytest.mark.covers("FR-01.29/AC30")
def test_exit_nonzero_with_non_json_stdout_falls_back_to_stderr(monkeypatch):
    result, _ = _run(monkeypatch, _Proc(2, "garbage", "line one\nauth expired\n"))
    assert "auth expired" in result["reason"]


from external_review_opus_errors import exit_detail  # noqa: E402


@pytest.mark.covers("FR-01.29/AC30")
@pytest.mark.parametrize("stdout,stderr,expected", [
    ("[]", "boom\n", "boom"),
    ('"str"', "boom\n", "boom"),
    ("{}", "boom\n", "boom"),
    ('{"subtype": {"x": 1}, "stop_reason": 1.5}', "boom\n", "boom"),
    ('{"subtype": "' + "a" * 200 + '"}', "", ""),
    ('{"subtype": "leaked review text here", "is_error": "yes"}', "e", "e"),
    ('{"subtype": "error_max_turns", "is_error": true}', "", "subtype=error_max_turns, is_error=True"),
    ("", "", ""),
])
@pytest.mark.covers("FR-01.29/AC30")
def test_exit_detail_edge_cases(stdout, stderr, expected):
    assert exit_detail(_Proc(1, stdout, stderr)) == expected
