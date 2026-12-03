"""Shared setup for the U2a1 intent-confirmation tests: the hook loaded by file path, intent.md builders, payloads."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from lib import intent_confirmation as ic
from lib.intent_parser import parse_intent

_HOOK = Path(__file__).resolve().parents[2] / "plugins/shipwright-iterate/scripts/hooks/intent_confirmation_hook.py"
_spec = importlib.util.spec_from_file_location("intent_confirmation_hook_under_test", _HOOK)
hook = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = hook          # register before exec (the loader rule)
_spec.loader.exec_module(hook)

HEAD = '---\nintent_version: 1\nproduct: "Demo"\n---\n'
CAP1 = "- CAP-01 Pipeline: Take a description to a deployed app. [{s}]"
INT1 = "- INT-01: Ship software faster with control. [{s}]"
NG1, NG2 = "- NG-01: Not a hosting provider. [{s}]", "- NG-02: Not an IDE. [{s}]"


def intent(*lines: str, status: str = "confirmed") -> str:
    sections = {"INT": "Intent", "NG": "Non-goals", "CAP": "Capabilities"}
    out, last = HEAD, None
    for ln in lines:
        sec = sections[ln[2:].split("-")[0]]
        if sec != last:
            out += f"\n## {sec}\n"
            last = sec
        out += ln.format(s=status) + "\n"
    return out


def preview(text: str, *ids: str) -> str:
    lines = [ln for ln in text.splitlines() if any(ln.startswith(f"- {i}") for i in ids)]
    return "Stand v1 · " + ic.short_digest(parse_intent(text)) + "\n" + "\n".join(lines)


def payload(event, root, tuid="toolu_1", session="s1", text=None, ids=("CAP-01",), answer="Accept", header="Intent: CAPs",
            multi=False, options=("Accept", "Reject"), previews=True, prev=None):
    shown = (prev if prev is not None else preview(text, *ids)) if previews else "Is this right?"
    q = {"question": shown, "header": header, "multiSelect": multi, "options": [{"label": o} for o in options]}      # the question text is what the human certainly saw
    p = {"hook_event_name": event, "tool_name": "AskUserQuestion", "tool_use_id": tuid, "session_id": session,
         "cwd": str(root), "tool_input": {"questions": [q]}}
    if event == "PostToolUse":
        p["tool_response"] = {"questions": [], "answers": {shown: answer}, "annotations": {}}
    return p


def put(root, text):
    (root / ic.INTENT_REL).write_text(text, encoding="utf-8")


def drops(root):
    d = root / ic.CONFIRM_DIR_REL
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(d.glob("*.jsonl"))} if d.is_dir() else {}


def one(root):
    (text,) = drops(root).values()
    return text


def confirm(root, text, **kw):
    put(root, text)
    hook.handle_payload(payload("PostToolUse", root, text=text, **kw))


@pytest.fixture
def verifier_only(monkeypatch):
    """These tests drive the verifier, the chain and the F11 rule with ad hoc question shapes no builder makes; the recompute gate
    (U2b-2) has its own file, ``test_intent_recompute.py``, with questions built by the real builders."""
    monkeypatch.setattr(ic, "recompute_problem", lambda *_a, **_k: None)
