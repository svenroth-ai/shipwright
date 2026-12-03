"""U2a1: recorded human confirmation of intent.md elements (hook, guard, chain, F11 rule).

All in-process: the hook is loaded by file path and driven with payloads shaped like the ones Claude Code sends
(tool_input with previews, tool_response with ``answers`` keyed by question text, as recorded in transcripts).
No subprocess, no git: the F11 wrapper's git reads are replaced at the module seam.
"""

from __future__ import annotations

import json

import pytest

from lib import intent_confirmation as ic
from lib.intent_confirmation_rule import evaluate
from lib.intent_parser import parse_intent
from shared.tests._intent_confirmation_fixtures import verifier_only  # noqa: F401  (a fixture, used through usefixtures)
from shared.tests._intent_confirmation_fixtures import (
    CAP1, INT1, NG1, NG2, confirm, drops, hook, intent, one, payload, preview, put,
)

pytestmark = pytest.mark.covers("FR-01.11/AC44")  # the confirmation check joins the one set of checks every way of finishing a change runs (CLAIM_CHECKS)
pytestmark = [pytestmark, pytest.mark.usefixtures("verifier_only")]


@pytest.fixture
def root(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".shipwright/planning").mkdir(parents=True)
    return tmp_path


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
    assert rec["verified"] is False and "NG-02 offered but not shown" in rec["verify_note"]


def test_change_flow_old_text_in_another_shape_does_not_unverify(root):
    text = intent(CAP1, status="assumption")
    shown = "OLD " + CAP1.format(s="assumption").replace("deployed", "shipped").removeprefix("- ") + chr(10) + preview(text, "CAP-01")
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
