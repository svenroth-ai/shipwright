"""Read a reviewer's own SubagentStop transcript (no shared ``lib`` imports)."""
from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path


def transcript_path(payload: object) -> str | None:
    if not isinstance(payload, dict):
        return None
    if any(key in payload for key in ("agent_transcript_path", "agent_id", "agent_type")):
        value = payload.get("agent_transcript_path")
    else:
        # Older hook callers supplied the reviewer transcript under this key.
        value = payload.get("transcript_path")
    return value if isinstance(value, str) and value.strip() else None


def _message(entry: dict) -> dict:
    nested = entry.get("message")
    if isinstance(nested, dict):
        # API request snapshots can duplicate messages; they are not turns.
        if entry.get("type", nested.get("role")) not in ("user", "assistant"):
            return {}
        return nested
    return entry


def _blocks(message: dict) -> list[dict]:
    content = message.get("content")
    return [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []


def entry_text(message: dict) -> str:
    content = message.get("content")
    if isinstance(content, str):
        return content
    return "\n".join(block["text"] for block in _blocks(message)
                     if block.get("type") == "text" and isinstance(block.get("text"), str))


def last_assistant_reply(entries: list[dict], accepts: Callable[[str], bool]) -> str | None:
    """A handback survives later commentary, not a newer actual reply."""
    seen_text = False
    for message in reversed(entries):
        if message.get("role") != "assistant":
            continue
        text = entry_text(message)
        for block in reversed(_blocks(message)):
            if block.get("type") == "tool_use" and block.get("name") == "SubagentHandback":
                handback = block.get("input")
                reply = handback.get("message") if isinstance(handback, dict) else None
                if isinstance(reply, str) and accepts(reply):
                    return reply
                return text if not seen_text and accepts(text) else None
        if text.strip() and not seen_text:
            if accepts(text):
                return text
            seen_text = True
    return None


def last_handback_message(entries: list[dict]) -> str | None:
    """The reviewer's own last ``SubagentHandback`` ``input.message``, byte-unchanged.

    Final turn only: the walk stops at the last real user prompt (a tool result is
    not one), so a round-1 handback never answers a resumed reviewer's round 2.
    Returns ``""`` for a latest handback that is blank or malformed: it hides an
    earlier one, and the caller then falls back to the final text, not to the earlier verdict."""
    refused: set[str] = set()  # handbacks the harness answered with an error: not delivered
    for message in reversed(entries):
        if message.get("role") == "user" and entry_text(message).strip():
            return None
        if message.get("role") == "user":
            refused |= {str(b["tool_use_id"]) for b in _blocks(message)
                        if b.get("type") == "tool_result" and b.get("is_error") is True and b.get("tool_use_id") is not None}
        if message.get("role") != "assistant":
            continue
        for block in reversed(_blocks(message)):
            if block.get("type") == "tool_use" and block.get("name") == "SubagentHandback" \
                    and (block.get("id") is None or str(block["id"]) not in refused):
                handback = block.get("input")
                reply = handback.get("message") if isinstance(handback, dict) else None
                return reply if isinstance(reply, str) else ""  # the latest handback the harness did not refuse
    return None


def read_transcript_with_retry(path: str, accepts: Callable[[str], bool]) -> list[dict]:
    """Wait briefly for an async flush; never recover from a truncated tail."""
    entries: list[dict] = []
    for delay in (0, 0.05, 0.1, 0.2):
        if delay:
            time.sleep(delay)
        try:
            lines = [line for line in Path(path).read_bytes().split(b"\n") if line.strip()]
            entries = []
            for index, line in enumerate(lines):
                try:
                    value = json.loads(line)
                except ValueError:
                    if index == len(lines) - 1:
                        raise  # The last complete reply might still be arriving.
                    continue
                if isinstance(value, dict):
                    entries.append(_message(value))
        except (OSError, ValueError):
            entries = []
            continue
        if last_assistant_reply(entries, accepts):
            return entries
    return entries
