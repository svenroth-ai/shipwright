"""U2b-4: the confirmation hook reads its payload as UTF-8, whatever the console code page is.

Found at the first live Stop 2 dialog: ``json.load(sys.stdin)`` decoded the UTF-8 payload with cp1252, the German question
arrived garbled and the recompute gate marked every record unverified. The hook runs here as a real subprocess with a cp1252 console.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest

from lib import intent_confirmation as ic
from lib.intent_parser import parse_intent
from shared.tests._intent_confirmation_fixtures import _HOOK, hook
from shared.tests._intent_question_helpers import SAMPLE
from shared.tests.test_intent_recompute import _git

pytestmark = pytest.mark.covers("FR-01.11/AC98", "FR-01.11/AC99")


def _german_project(tmp_path):
    """A git project with intent.md and a COMMITTED German sidecar full of umlauts; returns the German question and its payload."""
    _git(tmp_path, "init", "-q")
    plan = tmp_path / ".shipwright" / "planning"
    plan.mkdir(parents=True)
    (plan / "intent.md").write_text(SAMPLE, encoding="utf-8", newline="\n")
    doc = parse_intent(SAMPLE)
    de = {e["id"]: {"name": f"{e['name']} für Küche" if e.get("name") else None, "text": f"Größe und Übersicht zu {e['id']}: äöüß."}
          for key in ("capabilities", "non_goals", "intent", "scenarios") for e in doc[key]}
    (plan / "intent.de.json").write_text(json.dumps(de, ensure_ascii=False), encoding="utf-8")
    _git(tmp_path, "add", ".shipwright/planning")
    _git(tmp_path, "commit", "-q", "-m", "sidecar")
    from lib.intent_question import group_questions
    q = group_questions(doc, "Stand v1 · " + ic.short_digest(doc), "capabilities", None, "de", de)[0]
    assert "·" in q["question"] and any(c in q["question"] for c in "äöüß")      # the probe really carries non-ASCII text
    payload = {"hook_event_name": "PostToolUse", "tool_name": "AskUserQuestion", "tool_use_id": "toolu_1", "session_id": "s1",
               "cwd": str(tmp_path), "tool_input": {"questions": [q]}, "tool_response": {"answers": {q["question"]: q["options"][0]["label"]}}}
    return payload


def _run_hook(stdin: bytes):
    env = {k: v for k, v in os.environ.items() if k != "PYTHONUTF8"}
    env["PYTHONIOENCODING"] = "cp1252"          # a Windows console: stdin text would decode as cp1252
    return subprocess.run([sys.executable, str(_HOOK)], input=stdin, capture_output=True, env=env, timeout=120)


def _records(root):
    d = root / ic.CONFIRM_DIR_REL
    return [json.loads(ln) for p in sorted(d.glob("*.jsonl")) for ln in p.read_text(encoding="utf-8").splitlines()] if d.is_dir() else []


def test_a_german_question_with_umlauts_and_the_middle_dot_is_verified_under_a_cp1252_console(tmp_path):
    payload = _german_project(tmp_path)
    res = _run_hook(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    assert res.returncode == 0, res.stderr
    (rec,) = _records(tmp_path)
    assert rec["verified"], rec["verify_note"]
    assert rec["action"] == "accept" and rec["answer_label"] == "Annehmen"      # the German answer label is read, not 'unknown'


def test_the_same_payload_read_with_the_wrong_code_page_is_not_verified(tmp_path):
    """The control: this is what the hook did before U2b-4 (UTF-8 bytes decoded as cp1252)."""
    payload = _german_project(tmp_path)
    garbled = json.loads(json.dumps(payload, ensure_ascii=False).encode("utf-8").decode("cp1252", errors="replace"))
    hook.handle_payload(garbled)
    (rec,) = _records(tmp_path)
    assert not rec["verified"]


def test_bytes_that_are_not_utf8_record_nothing_and_do_not_crash(tmp_path):
    payload = _german_project(tmp_path)
    bad = json.dumps(payload, ensure_ascii=False).encode("cp1252", errors="replace")      # umlauts as single latin-1 style bytes
    with pytest.raises(UnicodeDecodeError):
        bad.decode("utf-8")
    res = _run_hook(bad)
    assert res.returncode == 0 and res.stdout == b""
    assert b"not valid UTF-8" in res.stderr
    assert _records(tmp_path) == []


def test_the_guard_denies_a_write_into_the_record_folder_under_a_cp1252_console(tmp_path):
    _german_project(tmp_path)
    guard = {"hook_event_name": "PreToolUse", "tool_name": "Write", "cwd": str(tmp_path), "session_id": "s1",
             "tool_input": {"file_path": str(tmp_path / ".shipwright" / "intent-confirmations.d" / "x.jsonl"), "content": "Größe · äöü Á \U0001F44D"}}      # Á and the thumbs-up hold the bytes 0x81 / 0x8D, which cp1252 cannot decode: the old hook failed open on them
    res = _run_hook(json.dumps(guard, ensure_ascii=False).encode("utf-8"))
    assert res.returncode == 0
    assert json.loads(res.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
