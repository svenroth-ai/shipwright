"""U2a1: recorded human confirmation of intent.md elements (hook, guard, chain, F11 rule).

All in-process: the hook is loaded by file path and driven with payloads shaped like the ones Claude Code sends
(tool_input with previews, tool_response with ``answers`` keyed by question text, as recorded in transcripts).
No subprocess, no git: the F11 wrapper's git reads are replaced at the module seam.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from lib import intent_confirmation as ic
from lib.intent_confirmation_rule import evaluate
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
    q = {"question": "Is this right?", "header": header, "multiSelect": multi, "options": [{"label": o} for o in options]}
    if previews:
        q["preview"] = prev if prev is not None else preview(text, *ids)
    p = {"hook_event_name": event, "tool_name": "AskUserQuestion", "tool_use_id": tuid, "session_id": session,
         "cwd": str(root), "tool_input": {"questions": [q]}}
    if event == "PostToolUse":
        p["tool_response"] = {"questions": [], "answers": {"Is this right?": answer}, "annotations": {}}
    return p


pytestmark = pytest.mark.covers("FR-01.11/AC44")  # the confirmation check joins the one set of checks every way of finishing a change runs (CLAIM_CHECKS)


@pytest.fixture
def root(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".shipwright/planning").mkdir(parents=True)
    return tmp_path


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


def test_hook_record_is_verified_and_f11_is_green(root):
    text = intent(INT1, CAP1)
    confirm(root, text, ids=("INT-01", "CAP-01"))
    (line,) = one(root).splitlines()
    rec = json.loads(line)
    assert (rec["verified"], rec["action"], rec["mode"], rec["dwell_s"], rec["prev_record_sha256"]) == (True, "accept", "full", None, None)
    assert {e["id"] for e in rec["elements"]} == {"INT-01", "CAP-01"} and rec["group"] == "caps"
    assert evaluate(text, drops(root)) == []


def test_one_question_one_record_despite_fan_out(root):
    text = intent(CAP1)
    put(root, text)
    for _ in range(12):
        hook.handle_payload(payload("PostToolUse", root, text=text))
    assert len(one(root).splitlines()) == 1


def test_assumption_needs_no_record_but_confirmed_without_one_is_red():
    assert evaluate(intent(CAP1, status="assumption"), {}) == []
    assert "CAP-01: confirmed with no recorded confirmation" in evaluate(intent(CAP1), {})


def test_hand_written_record_is_red():
    # proves the NAIVE forgery is caught; a hand-written line with a copied writer and a recomputed chain is the
    # documented residual risk (tamper-evident, not tamper-proof)
    text = intent(CAP1)
    sha = ic.element_hash(parse_intent(text)["capabilities"][0])
    forged = json.dumps({"ts": "2026-01-01T00:00:00.000000Z", "verified": True, "action": "accept", "prev_record_sha256": None,
                         "elements": [{"id": "CAP-01", "sha256": sha}]})
    assert any("not written by the confirmation hook" in p for p in evaluate(text, {"x.jsonl": forged + "\n"}))


def test_hash_mismatch_and_cap_rename_are_red(root):
    text = intent(CAP1)
    confirm(root, text)
    assert any("hash mismatch" in p for p in evaluate(text.replace("Pipeline", "Factory"), drops(root)))   # name is hashed
    assert any("hash mismatch" in p for p in evaluate(text.replace("deployed", "tested"), drops(root)))


def test_broken_chain_is_red(root):
    text = intent(INT1, CAP1)
    confirm(root, text, tuid="a", ids=("INT-01",))
    confirm(root, text, tuid="b", ids=("CAP-01",))
    first, second = one(root).splitlines()
    assert evaluate(text, {"s1.x.jsonl": first + "\n" + second + "\n"}) == []
    assert any("chain broken" in p for p in evaluate(text, {"s1.x.jsonl": second + "\n"}))              # first record deleted
    edited = first.replace("accept", "xccept") + "\n" + second + "\n"
    assert any("chain broken" in p for p in evaluate(text, {"s1.x.jsonl": edited}))


def test_preview_that_does_not_match_the_file_is_unverified_and_red(root):
    text = intent(CAP1)
    confirm(root, text, prev=preview(text, "CAP-01").replace("deployed app", "deployed app and more"))
    rec = json.loads(one(root))
    assert rec["verified"] is False and "differs from the file" in rec["verify_note"]
    assert any("not verified" in p for p in evaluate(text, drops(root)))


def test_status_shown_must_equal_the_status_on_disk(root):
    text = intent(CAP1, status="assumption")
    confirm(root, text, prev=preview(text, "CAP-01").replace("[assumption]", "[confirmed]"))
    assert json.loads(one(root))["verified"] is False


def test_ticked_candidate_not_shown_in_the_preview_is_unverified(root):
    text = intent(NG1, NG2)
    confirm(root, text, ids=("NG-01",), multi=True, options=("NG-01 hosting", "NG-02 ide"), answer="NG-02 ide", header="Intent: NGs")
    rec = json.loads(one(root))
    assert rec["verified"] is False and "NG-02 ticked but not shown" in rec["verify_note"]


def test_change_flow_old_text_in_another_shape_does_not_unverify(root):
    text = intent(CAP1, status="assumption")
    shown = "OLD " + CAP1.format(s="assumption").replace("deployed", "shipped") + chr(10) + preview(text, "CAP-01")
    confirm(root, text, prev=shown, answer="Take the new version", options=("Take the new version", "Keep the old one"))
    assert json.loads(one(root))["verified"] is True


def test_intent_question_without_an_intent_file_is_not_recorded(root):
    hook.handle_payload(payload("PostToolUse", root, header="Intent", prev="what do you want?"))
    assert drops(root) == {}


def test_torn_tail_and_nested_record_files_fail_closed(root):
    text = intent(CAP1)
    confirm(root, text)
    path = next((root / ic.CONFIRM_DIR_REL).glob("*.jsonl"))
    path.write_bytes(path.read_bytes().rstrip(b"\n"))
    hook.handle_payload(payload("PostToolUse", root, tuid="toolu_9", text=text))
    assert len(path.read_bytes().splitlines()) == 1                       # nothing appended onto the torn line
    assert any("directly in" in p for p in evaluate(text, {"sub/x.jsonl": one(root)}))


def test_wrong_digest_is_unverified(root):
    text = intent(CAP1)
    confirm(root, text, prev="Stand v1 · 000000\n" + CAP1.format(s="confirmed"))
    assert json.loads(one(root))["verified"] is False


def test_unparseable_intent_is_cannot_verify_never_clean(root):
    good = intent(CAP1)
    bad = good + "garbage line\n"
    confirm(root, good)
    put(root, bad)
    hook.handle_payload(payload("PostToolUse", root, tuid="toolu_2", text=good))
    last = json.loads(one(root).splitlines()[-1])
    assert last["verified"] is False and "cannot verify" in last["verify_note"]
    assert evaluate(bad, drops(root))[0].startswith("cannot verify")


def test_edit_answer_needs_a_following_change_flow_record(root):
    text = intent(CAP1)
    confirm(root, text, answer="make it shorter", tuid="a")           # free text is an edit
    assert json.loads(one(root))["action"] == "edit"
    assert any("edit" in p for p in evaluate(text, drops(root)))
    confirm(root, text, tuid="b")                                       # the change flow, accepted
    assert evaluate(text, drops(root)) == []


def test_reject_is_red_and_registry_maps_labels(root):
    text = intent(CAP1)
    confirm(root, text, answer="Reject")
    assert any("not an accept" in p for p in evaluate(text, drops(root)))
    assert [ic.LABELS[k] for k in ("Accept", "Keep the old one", "Is so, should be different")] == ["accept", "reject", "edit"]
    assert ic.LABELS.get("Sure") is None


def test_two_sessions_in_parallel_merge_cleanly(root):
    text = intent(INT1, CAP1)
    confirm(root, text, tuid="a", session="branch-a", ids=("INT-01",))
    confirm(root, text, tuid="b", session="branch-b", ids=("CAP-01",))
    files = drops(root)
    assert len(files) == 2 and all(n.startswith(("branch-a.", "branch-b.")) for n in files) and evaluate(text, files) == []


def test_one_session_in_two_worktrees_writes_two_files_and_the_union_is_clean(tmp_path):
    text = intent(INT1, CAP1)
    wt_a, wt_b = tmp_path / "wt-a", tmp_path / "wt-b"
    for wt in (wt_a, wt_b):
        (wt / ".git").mkdir(parents=True)
        (wt / ".shipwright/planning").mkdir(parents=True)
    confirm(wt_a, text, tuid="a", session="same", ids=("INT-01",))
    confirm(wt_b, text, tuid="b", session="same", ids=("CAP-01",))
    fa, fb = drops(wt_a), drops(wt_b)
    assert len(fa) == len(fb) == 1 and set(fa).isdisjoint(fb)
    assert all(n.startswith("same.") for n in (*fa, *fb))
    assert evaluate(text, {**fa, **fb}) == []


def test_multi_select_unticked_candidate_must_be_absent(root):
    text = intent(NG1, NG2)
    confirm(root, text, ids=("NG-01", "NG-02"), multi=True, options=("NG-01 hosting", "NG-02 ide"),
            answer="NG-01 hosting", header="Intent: NGs")
    assert any("NG-02" in p and "unticked" in p for p in evaluate(text, drops(root)))
    assert evaluate(intent(NG1), drops(root)) == []                    # dropped from the file: clean


def test_question_without_preview_confirms_nothing_while_previews_exist(root):
    text = intent(CAP1)
    confirm(root, text, previews=False)           # an agent cannot pick the weaker mode per question
    rec = json.loads(one(root))
    assert rec["mode"] == "full" and rec["verified"] is False and rec["elements"] == []
    assert any("no recorded confirmation" in p for p in evaluate(text, drops(root)))


def test_digest_only_fallback_is_weaker_but_accepted_when_digest_and_chain_hold(root, monkeypatch):
    monkeypatch.setattr(ic, "PREVIEWS_IN_PAYLOAD", False)
    text = intent(CAP1)
    confirm(root, text, previews=False)
    rec = json.loads(one(root))
    assert rec["mode"] == "digest_only" and rec["verified"] is False
    assert evaluate(text, drops(root)) == []
    assert any("another version" in p for p in evaluate(text.replace("deployed", "tested"), drops(root)))


def test_multi_select_names_only_its_candidates_and_prefix_labels_do_not_collide(root, monkeypatch):
    monkeypatch.setattr(ic, "PREVIEWS_IN_PAYLOAD", False)        # digest-only: still only the offered candidates
    text = intent(INT1, NG1, NG2)
    confirm(root, text, multi=True, options=("NG-01 x", "NG-01 x and y", "NG-02 z"), answer="NG-01 x and y", header="Intent: NGs",
            previews=False)
    rec = json.loads(one(root))
    assert {e["id"]: e["selected"] for e in rec["elements"]} == {"NG-01": True, "NG-02": False}
    assert not any("INT-01" in p for p in evaluate(text, drops(root)) if "unticked" in p)


def test_dwell_comes_from_the_transcript_tail_and_is_null_when_unfindable(root, tmp_path):
    text = intent(CAP1)
    put(root, text)
    tr = tmp_path / "t.jsonl"
    asked = {"type": "assistant", "timestamp": "2026-11-29T10:00:00.000Z",
             "message": {"content": [{"type": "tool_use", "id": "toolu_1", "name": "AskUserQuestion"}]}}
    tr.write_text("\n".join(["x" * 50, json.dumps(asked), json.dumps({"type": "user", "timestamp": "2026-11-29T10:00:30Z"})]) + "\n")
    t0 = 1795946400.0                                                           # 2026-11-29T10:00:00Z
    assert hook.dwell_seconds({"transcript_path": str(tr)}, "toolu_1", t0 + 12.5) == 12.5
    assert hook.dwell_seconds({"transcript_path": str(tr)}, "toolu_9", t0) is None
    assert hook.dwell_seconds({"transcript_path": str(tmp_path / "missing")}, "toolu_1", t0) is None
    assert hook.dwell_seconds({}, "toolu_1", t0) is None
    hook.handle_payload({**payload("PostToolUse", root, text=text), "transcript_path": str(tr)}, clock=lambda: t0 + 7.0)
    assert json.loads(one(root))["dwell_s"] == 7.0


def test_unticked_candidate_must_be_absent_whatever_its_status(root):
    text = intent(NG1, NG2)
    confirm(root, text, ids=("NG-01", "NG-02"), multi=True, options=("NG-01 hosting", "NG-02 ide"),
            answer="NG-01 hosting", header="Intent: NGs")
    assumed = text.replace("NG-02: Not an IDE. [confirmed]", "NG-02: Not an IDE. [assumption]")
    assert any("NG-02" in p and "unticked" in p for p in evaluate(assumed, drops(root)))
    assert any("NG-02" in p and "unticked" in p for p in evaluate(text, drops(root)))


@pytest.mark.parametrize("options,ok", [
    (("Accept", "Reject"), True),
    (("Accept", "Keep the old one", "Edit"), True),
    (("Accept", "Edit"), False),                  # no reject offered
    (("Accept", "Reject", "Maybe later"), False), # a label outside the registry
    (("Accept",), False),
])
def test_single_select_question_shape_needs_registry_labels_and_a_reject(root, options, ok):
    text = intent(CAP1)
    confirm(root, text, options=options)
    rec = json.loads(one(root))
    assert rec["verified"] is ok and (ok or "question shape" in rec["verify_note"])
    assert (evaluate(text, drops(root)) == []) is ok


def test_non_intent_question_writes_nothing(root):
    put(root, intent(CAP1))
    hook.handle_payload(payload("PostToolUse", root, header="Color", prev="pick one"))
    assert drops(root) == {}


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


def test_f11_check_scope_and_verdict(monkeypatch):
    from tools.verifiers import intent_confirmation_check as chk
    text = intent(CAP1)
    monkeypatch.setattr(chk, "git_context", lambda *_: "work_tree")
    monkeypatch.setattr(chk, "_iterate_changed_paths", lambda *_: ["src/a.py"])
    assert chk.check_intent_confirmation(Path("."), "r", "c").severity == "skipped"
    monkeypatch.setattr(chk, "_iterate_changed_paths", lambda *_: [ic.INTENT_REL])
    monkeypatch.setattr(chk, "_show", lambda *_: text)
    monkeypatch.setattr(chk, "_branch_base_commit", lambda *_: "")
    monkeypatch.setattr(chk, "_drop_files", lambda *_: {})
    res = chk.check_intent_confirmation(Path("."), "r", "c")
    assert res.is_failure and res.severity == "error" and "no recorded confirmation" in res.detail
    monkeypatch.setattr(chk, "_show", lambda *_: text + "junk\n")
    assert "cannot verify" in chk.check_intent_confirmation(Path("."), "r", "c").detail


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


def test_digest_only_record_is_red_while_previews_are_in_the_payload(root, monkeypatch):
    text = intent(CAP1)
    monkeypatch.setattr(ic, "PREVIEWS_IN_PAYLOAD", False)
    confirm(root, text, previews=False)
    monkeypatch.setattr(ic, "PREVIEWS_IN_PAYLOAD", True)
    assert any("digest-only record" in p for p in evaluate(text, drops(root)))


def test_append_after_a_crlf_checkout_keeps_the_chain(root):
    text = intent(INT1, CAP1)
    confirm(root, text, tuid="a", ids=("INT-01",))
    path = next((root / ic.CONFIRM_DIR_REL).glob("*.jsonl"))
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))          # what autocrlf does on checkout
    confirm(root, text, tuid="b", ids=("CAP-01",))
    assert evaluate(text, {"f.jsonl": path.read_bytes().decode().replace("\r\n", "\n")}) == []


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
