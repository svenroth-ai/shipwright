"""Who judges a waiting doc note, and the calls without tools (agent-docs B1b). No test calls a model."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.covers("FR-01.11")

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from lib import note_panel_voices as nv  # noqa: E402
from lib.external_review_config import load_review_config  # noqa: E402

KEY = {"OPENROUTER_API_KEY": "x"}


def _config(**external_review) -> dict:
    config = load_review_config()
    config["external_review"] = {**config["external_review"], **external_review}
    return config


def _names(config: dict, env: dict) -> tuple[list[str], bool]:
    voices, external = nv.roster(config, env)
    return [name for name, _send in voices], external


@pytest.mark.covers("FR-01.11/AC121")
@pytest.mark.parametrize("config, env, expected", [
    (_config(), KEY, ["claude", "gpt", "glm"]),
    (_config(gpt_leg={"provider": "codex"}), KEY, ["claude", "gpt", "glm"]),
    (_config(gpt_leg={"provider": "codex"}), {}, ["claude", "gpt", "claude-2"]),
    (_config(), {"OPENAI_API_KEY": "x"}, ["claude", "gpt", "claude-2"]),
    (_config(), {}, ["claude", "claude-2"]),
    (_config(feedback_iterations=0), KEY, ["claude", "claude-2"]),
    (_config(), {**KEY, "SHIPWRIGHT_REVIEW_GATEWAY_BASE_URL": "http://gateway"}, ["claude", "gateway", "claude-2"]),
    ({**_config(), "doc_note_panel": {"external": False}}, KEY, ["claude", "claude-2"]),
])
def test_the_voices_follow_the_configured_routes(config, env, expected):
    names, external = _names(config, env)
    assert names == expected and external == (expected != ["claude", "claude-2"])


def test_a_configured_gateway_never_answers_so_nothing_is_decided():
    voices = dict(nv.roster(_config(), {"SHIPWRIGHT_REVIEW_GATEWAY_BASE_URL": "http://gateway"})[0])
    assert voices["gateway"]("s", "u", 5)["status"] == "error"


def test_a_configured_codex_route_never_falls_back_to_openrouter(monkeypatch):
    monkeypatch.setattr(nv.legs, "is_codex_available", lambda env=None: (False, "codex CLI not found on PATH"))
    monkeypatch.setattr(nv.legs, "review_openrouter", lambda *a: pytest.fail("fell back"))
    voices = dict(nv.roster(_config(gpt_leg={"provider": "codex"}), KEY)[0])
    assert voices["gpt"]("s", "u", 5)["status"] == "error"


def _events(*items: dict) -> str:
    lines = [{"type": "thread.started"}, {"type": "turn.started"},
             *({"type": "item.completed", "item": item} for item in items), {"type": "turn.completed"}]
    return "\n".join(json.dumps(line) for line in lines)


NOTICE = {"type": "error", "message": "Code Mode is unavailable because code-mode host is disabled. x"}
ANSWER = {"type": "agent_message", "text": "{}"}


def test_a_plain_codex_answer_is_used():
    assert nv.read_codex_events(_events(NOTICE, {"type": "reasoning"}, ANSWER), "") == ("{}", "")


@pytest.mark.parametrize("stdout, stderr", [
    (_events({"type": "command_execution"}, ANSWER), ""),
    (_events({"type": "web_search"}, ANSWER), ""),
    (_events({"type": "mcp_tool_call"}, ANSWER), ""),
    (_events({"type": "collab_tool_call"}, ANSWER), ""),
    (_events({"type": "error", "message": "something else"}, ANSWER), ""),
    (_events(ANSWER), "ERROR codex_core::tools::router: error=code-mode host is disabled"),
    (_events(ANSWER) + "\nnot json", ""),
    (_events(ANSWER) + '\n{"type": "surprise"}', ""),
    (json.dumps({"type": "item.completed", "item": ANSWER}), ""),
])
def test_a_codex_answer_with_a_tool_call_or_anything_unknown_is_discarded(stdout, stderr):
    text, why = nv.read_codex_events(stdout, stderr)
    assert text is None and why


def test_codex_runs_without_tools_web_or_ambient_secrets(monkeypatch):
    seen = {}

    def run(argv, **kwargs):
        seen.update(argv=argv, env=kwargs["env"], cwd=kwargs["cwd"])
        return subprocess.CompletedProcess(argv, 0, _events(ANSWER), "")

    monkeypatch.setenv("OPENROUTER_API_KEY", "secret")
    monkeypatch.setattr(nv.legs, "is_codex_available", lambda env=None: (True, ""))
    monkeypatch.setattr(nv.legs, "_resolve_codex_binary", lambda: "codex")
    monkeypatch.setattr(nv.subprocess, "run", run)
    voices = dict(nv.roster(_config(gpt_leg={"provider": "codex"}), {})[0])
    assert voices["gpt"]("s", "u", 5) == {"status": "success", "feedback": "{}"}
    argv = " ".join(seen["argv"])
    for feature in ("shell_tool", "unified_exec", "code_mode_host", "multi_agent_v2", "apps", "plugins"):
        assert f"--disable {feature}" in argv
    assert 'web_search="disabled"' in argv and "--sandbox read-only" in argv and "--ignore-user-config" in argv
    assert "OPENROUTER_API_KEY" not in seen["env"] and seen["cwd"] != str(Path.cwd())


def test_the_claude_voice_uses_the_tool_less_leg_once_within_the_time_left(monkeypatch):
    seen = {}

    def leg(content, context, system, user, config):
        seen.update(content=content, settings=config["claude_cli"])
        return {"status": "success", "feedback": "{}"}

    monkeypatch.setattr(nv, "review_claude_cli", leg)
    voices = dict(nv.roster(_config(), {})[0])
    assert voices["claude"]("s", "notes", 42)["status"] == "success"
    assert seen == {"content": "notes", "settings": {"timeout_seconds": 42, "max_retries": 0}}


@pytest.mark.parametrize("env, name, expected", [
    (KEY, "glm", ("openrouter", "glm")),
    (KEY, "gpt", ("openrouter", "openai")),
    ({"OPENAI_API_KEY": "x"}, "gpt", ("direct", None)),
])
def test_the_chat_voices_use_the_existing_legs(monkeypatch, env, name, expected):
    monkeypatch.setattr(nv.legs, "review_openrouter", lambda c, x, s, u, config, key, t: {"got": ("openrouter", key)})
    monkeypatch.setattr(nv.legs, "review_openai", lambda c, x, s, u, config, t: {"got": ("direct", None)})
    assert dict(nv.roster(_config(), env)[0])[name]("s", "u", 5) == {"got": expected}
