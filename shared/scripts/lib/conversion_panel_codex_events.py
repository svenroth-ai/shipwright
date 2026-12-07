"""What a ``codex exec --json`` run of the panel's GPT voice did, read from its event stream (campaign dfp-binding, unit Tq).

The answer is taken only when the stream shows text and nothing else: every item is an ``agent_message`` or a ``reasoning``, every event type is one of
the known ones, every line is a JSON object and exactly one turn completed. Anything else (a command, an MCP call, a web search, a file change, a spawned
agent, a type this code does not know) throws the answer away. This is the backstop, not the lock: a call that Codex refuses leaves no event at all, so
the program is given no tool in the first place (``conversion_panel_codex_preflight``). Pure function; the reason names types only, never content.
"""

from __future__ import annotations

import json

__all__ = ["parse_events"]

_TEXT_ITEMS = frozenset({"agent_message", "reasoning"})
_ITEM_EVENTS = frozenset({"item.started", "item.updated", "item.completed"})
#: ``error`` outside an item is a notice about the connection (a reconnect); the turn must still complete.
_OTHER_EVENTS = frozenset({"thread.started", "turn.started", "turn.completed", "turn.failed", "error"})


def _named(value: object) -> str:
    return "".join(c for c in str(value) if c.isalnum() or c in "._-")[:60] or "?"


def parse_events(stdout: str) -> tuple[str, str, str]:
    """``(answer, "", "")``, or ``("", cause, why)`` with cause ``tool_use`` (something happened besides text) or ``error`` (the stream is unusable)."""
    answer, completed, unusable = None, 0, ""
    for line in (stdout or "").split("\n"):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except (ValueError, RecursionError):
            unusable = unusable or "a line of the event stream is not JSON"
            continue
        if not isinstance(event, dict) or not isinstance(event.get("type"), str):
            unusable = unusable or "a line of the event stream is not an event"
            continue
        kind = event["type"]
        if kind in _ITEM_EVENTS:
            item = event.get("item")
            if not isinstance(item, dict) or not isinstance(item.get("type"), str):
                unusable = unusable or "an item event carries no item"
            elif item["type"] == "error":   # a notice of the program, not an action: no verdict either, but not named a violation
                unusable = unusable or "the program reported an error item"
            elif item["type"] not in _TEXT_ITEMS:
                return "", "tool_use", f"the program did more than answer: item {_named(item['type'])}"
            elif kind == "item.completed" and item["type"] == "agent_message":
                answer = item.get("text") if isinstance(item.get("text"), str) else None
        elif kind not in _OTHER_EVENTS:
            return "", "tool_use", f"the event stream holds an unknown event: {_named(kind)}"
        elif kind == "turn.completed":
            completed += 1
        elif kind == "turn.failed":
            unusable = unusable or "the turn failed"
    if not unusable and completed != 1:
        unusable = f"the stream shows {completed} completed turns, not one"
    if not unusable and not answer:
        unusable = "the stream holds no message"
    return ("", "error", unusable) if unusable else (answer, "", "")
