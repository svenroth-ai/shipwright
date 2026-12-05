"""U2a1 intent confirmation: the guard on the record folder, the F11 check wrapper, and which option's preview counts.

Split from ``test_intent_confirmation.py`` (size cap); shared setup lives in ``_intent_confirmation_fixtures``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lib import intent_confirmation as ic
from lib.intent_parser import parse_intent
from shared.tests._intent_confirmation_fixtures import verifier_only  # noqa: F401  (a fixture, used through usefixtures)
from shared.tests._intent_confirmation_fixtures import (
    CAP1, confirm, drops, hook, intent, one, payload, preview, put,
)

pytestmark = pytest.mark.covers("FR-01.11/AC44")  # the confirmation check joins the one set of checks every way of finishing a change runs (CLAIM_CHECKS)
pytestmark = [pytestmark, pytest.mark.usefixtures("verifier_only")]


@pytest.fixture
def root(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".shipwright/planning").mkdir(parents=True)
    return tmp_path


@pytest.mark.parametrize("tool,inp,denied", [
    ("Write", {"file_path": "C:\\r\\.shipwright\\intent-confirmations.d\\s.jsonl"}, True),
    ("Edit", {"file_path": "/r/.shipwright/intent-confirmations.d/s.jsonl"}, True),
    ("Write", {"file_path": "/r/src/app.py"}, False),
    ("Write", {"file_path": "/r/foo/intent-confirmations.d/x"}, False),
    ("Edit", {"file_path": "C:\\r\\.shipwright\\intent-confirmations.d\\x"}, True),
    ("Bash", {"command": "echo x > foo/intent-confirmations.d/x"}, False),
    ("Bash", {"command": "rm -rf build/intent-confirmations.d"}, False),
    ("Bash", {"command": "echo x > .shipwright/intent-confirmations.d/x"}, True),
    ("Bash", {"command": "echo x > .shipwright/./intent-confirmations.d/x"}, True),
    ("Bash", {"command": "echo x > .shipwright/sub/../intent-confirmations.d/x"}, True),
    ("Bash", {"command": "echo x > .shipwright//intent-confirmations.d/x"}, True),
    ("Bash", {"command": "cd .shipwright && echo x > ./intent-confirmations.d/x"}, True),
    ("Bash", {"command": "git checkout HEAD~1 -- '*intent-confirmations.d*'"}, True),
    ("Bash", {"command": "git checkout HEAD~1 -- ':(glob)**/intent-confirmations.d/*'"}, True),
    ("Bash", {"command": "python -c \"from pathlib import Path; (Path('.shipwright') / 'intent-confirmations.d' / 's.jsonl').write_text('x')\""}, True),
    ("Bash", {"command": "python -c \"import os; open(os.path.join('.shipwright','intent-confirmations.d','s.jsonl'),'w').write('x')\""}, True),
    ("Bash", {"command": "ls foo/intent-confirmations.d/x"}, False),
    ("Bash", {"command": "rm foo/./intent-confirmations.d/x"}, False),
    ("Bash", {"command": "echo x >> .shipwright/intent-confirmations.d/s.jsonl"}, True),
    ("Bash", {"command": "rm -f .shipwright/intent-confirmations.d/s.jsonl"}, True),
    ("PowerShell", {"command": "Set-Content .shipwright/intent-confirmations.d/s.jsonl 'x'"}, True),
    ("Bash", {"command": "cd .shipwright && echo x >> intent-confirmations.d/s.jsonl"}, True),
    ("Bash", {"command": "git checkout HEAD~1 -- .shipwright/intent-confirmations.d/s.jsonl"}, True),
    ("Bash", {"command": "git -C wt checkout HEAD~1 -- .shipwright/intent-confirmations.d/s.jsonl"}, True),
    ("Bash", {"command": "git --no-pager -c core.x=1 --git-dir=g restore .shipwright/intent-confirmations.d/s.jsonl"}, True),
    ("Bash", {"command": "git -C wt add .shipwright/intent-confirmations.d/s.jsonl"}, False),
    ("Write", {"file_path": "C:/R/.Shipwright/Intent-Confirmations.D/s.jsonl"}, True),
    ("Bash", {"command": "echo x > \"C:/My Repos/r/.shipwright/intent-confirmations.d/s.jsonl\""}, True),
    ("Bash", {"command": "cat .shipwright/intent-confirmations.d/s.jsonl > /tmp/copy"}, False),
    ("Bash", {"command": "jq 'select(.ts > \"2026\")' .shipwright/intent-confirmations.d/s.jsonl"}, False),
    ("Bash", {"command": "python -c \"print(open('.shipwright/intent-confirmations.d/s.jsonl').read())\""}, False),
    ("Bash", {"command": "git commit -m 'guard denies rm and mv on .shipwright/intent-confirmations.d; a > b'"}, False),
    ("Bash", {"command": "python -c \"open('.shipwright/intent-confirmations.d/s.jsonl','w').write('x')\""}, True),
    ("Bash", {"command": "cat .shipwright/intent-confirmations.d/s.jsonl"}, False),
    ("Bash", {"command": "git add .shipwright/intent-confirmations.d/s.jsonl && git commit -m 'a > b'"}, False),
])
def test_guard_blocks_writes_to_the_confirmation_dir(root, tool, inp, denied):
    out = hook.handle_payload({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": inp, "cwd": str(root)})
    assert (out is not None and out["hookSpecificOutput"]["permissionDecision"] == "deny") is denied


def test_guard_bare_form_follows_the_cwd(root):
    def run(cwd, cmd):
        out = hook.handle_payload({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": str(cwd)})
        return out is not None
    (root / ".shipwright").mkdir(exist_ok=True)
    assert run(root / ".shipwright", "rm -rf intent-confirmations.d") is True
    assert run(root, "rm -rf intent-confirmations.d") is False


def test_f11_check_scope_and_verdict(monkeypatch, tmp_path):
    from tools.verifiers import intent_confirmation_check as chk
    text = intent(CAP1)
    here = tmp_path          # an empty project: the real checkout may hold record files of the run that is being built
    monkeypatch.setattr(chk, "git_context", lambda *_: "work_tree")
    monkeypatch.setattr(chk, "_iterate_changed_paths", lambda *_: ["src/a.py"])
    assert chk.check_intent_confirmation(here, "r", "c").severity == "skipped"
    monkeypatch.setattr(chk, "_iterate_changed_paths", lambda *_: [ic.INTENT_REL])
    monkeypatch.setattr(chk, "_show", lambda *_: text)
    monkeypatch.setattr(chk, "_branch_base_commit", lambda *_: "")
    monkeypatch.setattr(chk, "_drop_files", lambda *_: {})
    res = chk.check_intent_confirmation(here, "r", "c")
    assert res.is_failure and res.severity == "error" and "no recorded confirmation" in res.detail
    monkeypatch.setattr(chk, "_show", lambda *_: text + "junk\n")
    assert "cannot verify" in chk.check_intent_confirmation(here, "r", "c").detail


def test_f11_a_record_left_out_of_the_commit_reds_even_outside_the_scope(monkeypatch, root):
    from tools.verifiers import intent_confirmation_check as chk
    monkeypatch.setattr(chk, "git_context", lambda *_: "work_tree")
    monkeypatch.setattr(chk, "_iterate_changed_paths", lambda *_: ["src/a.py"])
    monkeypatch.setattr(chk, "_drop_files", lambda *_: {})
    assert chk.check_intent_confirmation(root, "r", "c").severity == "skipped"            # no record folder: out of scope
    text = intent(CAP1)
    confirm(root, text)                                                                   # a record the commit does not have
    res = chk.check_intent_confirmation(root, "r", "c")
    assert res.is_failure and "not in the commit" in res.detail


def test_f11_unreadable_base_and_unknown_diff_are_never_clean(monkeypatch):
    from tools.verifiers import intent_confirmation_check as chk
    monkeypatch.setattr(chk, "_branch_base_commit", lambda *_: "base")
    monkeypatch.setattr(chk, "_drop_files", lambda *_: None)
    monkeypatch.setattr(chk, "git_context", lambda *_: "work_tree")
    assert "cannot verify" in chk._append_only(Path("."), "head", {})[0]
    monkeypatch.setattr(chk, "_iterate_changed_paths", lambda *_: None)    # blind diff: evaluate anyway
    monkeypatch.setattr(chk, "_show", lambda *_: intent(CAP1))
    assert chk.check_intent_confirmation(Path("."), "r", "c").is_failure


def test_f11_record_files_are_append_only_against_the_base(monkeypatch):
    from tools.verifiers import intent_confirmation_check as chk
    base = {"s1.jsonl": "a" + chr(10) + "b" + chr(10), "s2.jsonl": "c" + chr(10)}
    monkeypatch.setattr(chk, "_branch_base_commit", lambda *_: "base")
    monkeypatch.setattr(chk, "_drop_files", lambda _r, c: base)
    grown = {"s1.jsonl": base["s1.jsonl"] + "z" + chr(10), "s2.jsonl": base["s2.jsonl"]}
    assert chk._append_only(Path("."), "head", grown) == []
    got = chk._append_only(Path("."), "head", {"s1.jsonl": "a" + chr(10)})
    assert any("shortened" in g for g in got) and any("s2.jsonl was deleted" in g for g in got)


def _two_option_payload(root, text, accept_preview, reject_preview, question="Is this right?"):
    p = payload("PostToolUse", root, text=text)
    q = p["tool_input"]["questions"][0]
    q.pop("preview", None)
    q["question"] = question
    q["options"] = [{"label": "Accept", "preview": accept_preview}, {"label": "Reject", "preview": reject_preview}]
    p["tool_response"]["answers"] = {question: "Accept"}
    return p


def test_a_match_in_an_option_the_human_did_not_pick_does_not_verify(root):
    text = intent(CAP1)
    put(root, text)
    hook.handle_payload(_two_option_payload(root, text, "Stand v1 · " + ic.short_digest(parse_intent(text)), preview(text, "CAP-01")))
    rec = json.loads(one(root))
    assert rec["verified"] is False and rec["elements"] == []


def test_question_text_that_contradicts_the_file_does_not_verify(root):
    text = intent(CAP1)
    put(root, text)
    lie = "Is this right? " + CAP1.format(s="assumption").replace("deployed", "shipped")
    hook.handle_payload(_two_option_payload(root, text, preview(text, "CAP-01"), "x", question=lie))
    assert json.loads(one(root))["verified"] is False


def test_duplicate_question_texts_in_one_call_do_not_verify(root):
    text = intent(CAP1)
    put(root, text)
    p = payload("PostToolUse", root, text=text)
    p["tool_input"]["questions"].append(dict(p["tool_input"]["questions"][0]))
    hook.handle_payload(p)
    assert all(json.loads(ln)["verified"] is False for ln in one(root).splitlines())


def test_f11_record_left_out_of_the_commit_is_red(root, monkeypatch):
    from tools.verifiers import intent_confirmation_check as chk
    text = intent(CAP1)
    confirm(root, text, tuid="a")
    committed = one(root)
    confirm(root, text, tuid="b", answer="Reject")                        # a later answer, never staged
    (name,) = drops(root)
    assert any("left out" in p for p in chk._worktree_drift(root, {name: committed}))
    assert chk._worktree_drift(root, {name: drops(root)[name]}) == []


def test_f11_outside_git_is_skipped_and_a_git_error_is_red(monkeypatch):
    from tools.verifiers import intent_confirmation_check as chk
    monkeypatch.setattr(chk, "git_context", lambda *_: "not_git")
    assert chk.check_intent_confirmation(Path("."), "r", "c").severity == "skipped"
    monkeypatch.setattr(chk, "git_context", lambda *_: "git_error")
    assert chk.check_intent_confirmation(Path("."), "r", "c").is_failure
