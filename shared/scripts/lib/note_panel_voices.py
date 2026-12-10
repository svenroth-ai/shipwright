"""The voices that judge waiting doc notes: who is asked, and the calls without tools (agent-docs B1b).

``roster`` reads the project's configured external review routes and adds no destination:

* ``claude``  the local Claude CLI (``external_review_opus_leg``: no built-in tools, empty strict MCP config, no
  settings sources, one turn, an empty working directory);
* ``gpt``     the configured GPT route. ``codex`` runs ``codex exec`` with every tool feature and web search off and
  discards an answer whose event stream or log shows a tool call; it never falls back to another route. Otherwise the
  chat completion legs (no tools);
* ``glm``     OpenRouter with the zero-retention allowlist.

No external voice (no route configured, external review opted out or ``doc_note_panel.external: false``): two separate
``claude`` calls. Exactly one: a second ``claude`` call joins, so a decision with an outside voice always has three.
A configured voice that fails is a missing answer, never a smaller panel. ``send.unable()``, where present, says
beforehand why a voice cannot answer, so that no other voice is asked for nothing. A configured review gateway is a voice this
panel cannot call, so nothing is decided until ``doc_note_panel.external`` is false.

A voice is ``(name, send)`` with ``send(system, user, timeout) -> {"status", "feedback", "reason"}``.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Mapping

from lib import external_review_default_legs as legs
from lib.codex_review_home import refusal, review_env
from lib.codex_review_prompt import scrubbed_env
from lib.external_review_config import gpt_leg_provider
from lib.external_review_opus_leg import is_claude_cli_available, review_claude_cli
from lib.external_review_routes import gpt_leg_routes
from lib.external_review_routing import ReviewModelPolicyError, resolve_reviewer_model

__all__ = ["CODEX_FEATURES_OFF", "codex_argv", "read_codex_events", "roster"]

Voice = tuple[str, Callable[[str, str, float], dict]]
TASK = "The notes are in the content block on standard input. Reply with the one JSON object only."
# Probed on codex-cli 0.171.0: with these off no shell, file, web or sub-agent tool answers. ``functions.exec`` stays
# listed but has no host, and an attempt shows only in the log (``codex_core::tools``), so both streams are read.
CODEX_FEATURES_OFF = ("shell_tool", "unified_exec", "code_mode", "code_mode_host", "multi_agent", "multi_agent_v2",
                      "view_image", "image_generation", "apps", "plugins", "goals", "sleep_tool", "hooks",
                      "tool_suggest", "skill_search", "browser_use", "computer_use", "in_app_browser", "remote_plugin")
_START_NOTICE = "Code Mode is unavailable because code-mode host is disabled"
_QUIET_EVENTS = ("thread.started", "turn.started", "turn.completed")


def _claude(config: dict) -> Callable[[str, str, float], dict]:
    def send(system: str, user: str, timeout: float) -> dict:
        own = {**config, "claude_cli": {"timeout_seconds": timeout, "max_retries": 0}}
        return review_claude_cli(user, "", system, TASK, own)

    def unable() -> str:
        available, why = is_claude_cli_available()
        return "" if available else why or "claude CLI not available"
    send.unable = unable
    return send


def codex_argv(binary: str, model: str, folder: str) -> list[str]:
    off = [part for feature in CODEX_FEATURES_OFF for part in ("--disable", feature)]
    return [binary, "exec", "-m", model, "--json", "--skip-git-repo-check", "--sandbox", "read-only", "--ephemeral",
            "--ignore-user-config", "--ignore-rules", "--cd", folder, *off,
            "-c", 'web_search="disabled"', "-c", "agents.enabled=false", "-"]


def read_codex_events(stdout: str, stderr: str) -> tuple[str | None, str]:
    """``(final message, "")``, or ``(None, why)`` when anything but messages and reasoning happened."""
    if "codex_core::tools" in stderr:
        return None, "discarded: the log shows a tool call"
    final, completed = None, False
    for line in stdout.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
            kind, item = event["type"], event.get("item") or {}
            item_kind = item.get("type")
        except (ValueError, KeyError, TypeError, AttributeError):
            return None, "discarded: an event could not be read"
        if kind in _QUIET_EVENTS:
            completed = completed or kind == "turn.completed"
            continue
        if kind not in ("item.started", "item.updated", "item.completed"):
            return None, f"discarded: unexpected event {str(kind)[:40]!r}"
        if item_kind == "agent_message":
            if kind == "item.completed":
                final = str(item.get("text") or "")
        elif item_kind == "error" and str(item.get("message", "")).startswith(_START_NOTICE):
            continue
        elif item_kind != "reasoning":
            return None, f"discarded: the event stream shows {str(item_kind)[:40]!r}"
    if not completed or not (final or "").strip():
        return None, "no finished answer"
    return final, ""


def _codex(config: dict) -> Callable[[str, str, float], dict]:
    def checked_cli() -> tuple[str | None, dict[str, str], str]:
        selected, refused = review_env()
        if refused:
            return None, {}, refused
        # The shared resolver returns the full environment; this voice keeps its allowlist.
        env = {**scrubbed_env(), "CODEX_HOME": selected["CODEX_HOME"]}
        available, why = legs.is_codex_available(env=env)
        binary = legs._resolve_codex_binary() if available else None
        return binary, env, "" if binary else why or "codex CLI not found"

    def send(system: str, user: str, timeout: float) -> dict:
        binary, env, why = checked_cli()
        if not binary:
            return {"status": "error", "reason": why}
        try:
            model = resolve_reviewer_model(config, "openai", "codex")
        except ReviewModelPolicyError as exc:
            return {"status": "error", "reason": str(exc)}
        with tempfile.TemporaryDirectory(prefix="shipwright-note-voice-", ignore_cleanup_errors=True) as folder:
            if refused := refusal(Path(env["CODEX_HOME"])):
                return {"status": "error", "reason": refused}
            try:
                done = subprocess.run(codex_argv(binary, model, folder), input=f"{system}\n\n{user}", cwd=folder,
                                      capture_output=True, encoding="utf-8", errors="replace", timeout=timeout,
                                      env=env)
            except subprocess.TimeoutExpired:
                return {"status": "error", "reason": "codex timed out"}
            except OSError as exc:
                return {"status": "error", "reason": f"codex did not start: {exc}"}
        if done.returncode != 0:
            return {"status": "error", "reason": f"codex exited {done.returncode}"}
        text, why = read_codex_events(done.stdout or "", done.stderr or "")
        return {"status": "success", "feedback": text} if text else {"status": "error", "reason": why}

    def unable() -> str:
        _, _, why = checked_cli()
        return why
    send.unable = unable
    return send


def _chat(config: dict, reviewer: str, route: str) -> Callable[[str, str, float], dict]:
    def send(system: str, user: str, timeout: float) -> dict:
        if route == "direct":
            return legs.review_openai(user, "", system, "{CONTENT}", config, int(timeout))
        return legs.review_openrouter(user, "", system, "{CONTENT}", config, reviewer, int(timeout))
    return send


def _gateway(system: str, user: str, timeout: float) -> dict:
    return {"status": "error", "reason": "a review gateway cannot be used for doc notes; set doc_note_panel.external "
                                          "to false to have Claude reviewers decide"}


_gateway.unable = lambda: _gateway("", "", 0)["reason"]


def _external(config: dict, env: Mapping[str, str]) -> list[Voice]:
    if ((config.get("external_review") or {}).get("feedback_iterations", 1) == 0
            or (config.get("doc_note_panel") or {}).get("external") is False):
        return []
    if str(env.get("SHIPWRIGHT_REVIEW_GATEWAY_BASE_URL", "")).strip():
        return [("gateway", _gateway)]
    openrouter, openai = bool(env.get("OPENROUTER_API_KEY")), bool(env.get("OPENAI_API_KEY"))
    routes = gpt_leg_routes(config)
    voices: list[Voice] = []
    if (routes[0] if routes else gpt_leg_provider(config)) == "codex":
        voices.append(("gpt", _codex(config)))
    elif openrouter and (not routes or "openrouter" in routes):
        voices.append(("gpt", _chat(config, "openai", "openrouter")))
    elif openai and (not routes or "direct" in routes):
        voices.append(("gpt", _chat(config, "openai", "direct")))
    if openrouter:
        voices.append(("glm", _chat(config, "glm", "openrouter")))
    return voices


def roster(config: dict, env: Mapping[str, str] | None = None) -> tuple[list[Voice], bool]:
    """``(voices, has_external)``: two voices without an outside one, otherwise at least three (a gateway excepted,
    which never answers)."""
    external = _external(config, os.environ if env is None else env)
    first: list[Voice] = [("claude", _claude(config))]
    second: list[Voice] = [("claude-2", _claude(config))] if len(external) < 2 else []
    return first + external + second, bool(external)
