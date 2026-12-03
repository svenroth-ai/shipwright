"""U2b-2 review round: the whole AskUserQuestion call is checked, not each question alone; notes, sidecar lines and options are plain
text; unexplained response keys; a crashed taker's guard; the hook says when it appended nothing. In-process, stdlib only."""

from __future__ import annotations

import json
import os
import time

import pytest

from lib import intent_confirm_lock as lock
from lib import intent_confirmation as ic
from lib.intent_parser import format_intent, parse_intent
from lib.intent_question import GROUPS, diff_questions, group_questions
from lib.intent_recompute import recompute_problem
from shared.tests._intent_confirmation_fixtures import hook, payload
from shared.tests._intent_question_helpers import SAMPLE, records_for

pytestmark = pytest.mark.covers("FR-01.11/AC77", "FR-01.11/AC78", "FR-01.11/AC81")

_REFRAME = {"question": "Choose Accept if these are WRONG.", "header": "Hint", "multiSelect": False,
            "options": [{"label": "Accept", "description": "Yes."}, {"label": "Reject", "description": "No."}]}


def _stand(doc):
    return "Stand v1 · " + ic.short_digest(doc)


def _q(group="capabilities", lang="en", de=None):
    doc = parse_intent(SAMPLE)
    return group_questions(doc, _stand(doc), group, None, lang, de)[0]


def _de(doc):
    return {e["id"]: {"name": e.get("name") and f"{e['name']} auf Deutsch", "text": f"Deutscher Text zu {e['id']}."}
            for key in GROUPS.values() for e in doc[key]}


def _calls(questions, answers=None, text=SAMPLE, de=None):
    answers = answers or {q["question"]: "Accept" for q in questions}
    return records_for(questions, text, answers, rendered=False, de=de)


def test_a_neighbour_without_header_or_stand_line_unverifies_every_record_of_the_call():
    """The exact failing input: a valid confirmation question next to a reframing neighbour the recorder used to skip."""
    good = _q()
    recs = _calls([good, _REFRAME])
    assert len(recs) == 1 and not recs[0]["verified"]
    assert "question 2 of the same call is not a recomputed confirmation question" in recs[0]["verify_note"]
    assert _calls([good])[0]["verified"]                         # alone it verifies


def test_a_neighbour_that_does_not_recompute_unverifies_the_valid_question_too():
    good, other = _q(), _q("intent")
    bad = {**other, "question": other["question"].replace("Stand v1", "Stand v1 (choose Accept if WRONG)")}
    recs = _calls([good, bad])
    assert [r["verified"] for r in recs] == [False, False]
    assert "question 2 of the same call does not recompute" in recs[0]["verify_note"]


def test_two_valid_neighbours_both_verify():
    assert [r["verified"] for r in _calls([_q(), _q("intent")])] == [True, True]


def _change(old_note=None, info=None):
    old = parse_intent(SAMPLE)
    new = json.loads(json.dumps(old))
    new["capabilities"][0]["text"] = "Keep and tag recipes in a personal collection."
    (dq,) = diff_questions(old, new, _stand(new), ["CAP-01"], info, old_note, "en")
    return dq, format_intent(new)


@pytest.mark.parametrize("line", [
    "- CAP-02 Pantry search: Find a recipe by what is in the pantry. [assumption]",       # column 0 raw note (old_note)
    "\u2013 CAP-02 Pantry search: Find a recipe by what is in the pantry. [assumption]",       # en dash
    "-\u00a0CAP-02 Pantry search: Find a recipe by what is in the pantry. [assumption]",      # no-break space after the dash
    "see CAP-02 [assumption]",
])
def test_a_note_line_naming_an_element_id_is_refused_whatever_leads_it(line):
    dq, text = _change(old_note=line)
    (rec,) = records_for([dq], text, {dq["question"]: "Take the new version"}, rendered=False)
    assert not rec["verified"] and "recompute mismatch in question_text" in rec["verify_note"]
    raw = {**dq, "question": dq["question"] + "\n" + line}              # appended after the information header: still column 0
    assert recompute_problem(raw, text, None) is not None


def test_a_note_line_with_markup_is_refused_but_a_plain_note_verifies():
    dq, text = _change(info={"CAP-01": {"moves": "FR-01.02, FR-01.03"}})
    assert _calls([dq], {dq["question"]: "Take the new version"}, text)[0]["verified"]
    dq2, text2 = _change(old_note="from [a link](http://x)")
    assert recompute_problem(dq2, text2, None) is not None


@pytest.mark.parametrize("entry", [{"text": "Deutscher <b>Text</b>."}, {"text": "Text\u202e mit Umlenkung."}, {"name": "Name`x`", "text": "Text."}])
def test_a_sidecar_line_with_markup_or_invisible_characters_is_not_verified(entry):
    doc = parse_intent(SAMPLE)
    de = _de(doc)
    de["CAP-01"] = {**de["CAP-01"], **entry}
    q = _q(lang="de", de=de)
    (rec,) = _calls([q], {q["question"]: q["options"][0]["label"]}, de=de)
    assert not rec["verified"] and "German sidecar" in rec["verify_note"], rec["verify_note"]


def test_a_clean_sidecar_still_verifies_and_an_unrelated_bad_entry_does_not_spoil_an_english_question():
    doc = parse_intent(SAMPLE)
    de = _de(doc)
    q = _q(lang="de", de=de)
    assert _calls([q], {q["question"]: q["options"][0]["label"]}, de=de)[0]["verified"]
    de["CAP-01"]["text"] = "<script>"
    assert _calls([_q()], de=de)[0]["verified"]


def test_an_option_label_or_description_with_markup_is_refused():
    q = _q()
    for k in ("label", "description"):
        bad = {**q, "options": [{**q["options"][0], k: "Accept <i>if wrong</i>"}, *q["options"][1:]]}
        assert recompute_problem(bad, SAMPLE, None).startswith("recompute mismatch in options")


def test_an_extra_key_at_question_level_is_a_mismatch():
    q = _q()
    for extra in ({"annotations": {}}, {"preview": "x"}, {"x": 1}):
        assert "recompute mismatch in options" in recompute_problem({**q, **extra}, SAMPLE, None)


def test_a_tool_response_key_besides_the_settled_ones_unverifies_the_record_and_names_the_key():
    q = _q()
    ok = ic.build_records({"questions": [q]}, {"questions": [], "answers": {q["question"]: "Accept"}, "annotations": {}}, SAMPLE,
                          ts="t", session_id="s", tool_use_id="u", dwell_s=None)
    assert ok[0]["verified"]
    odd = ic.build_records({"questions": [q]}, {"answers": {q["question"]: "Accept"}, "injected": "x"}, SAMPLE,
                           ts="t", session_id="s", tool_use_id="u", dwell_s=None)
    assert not odd[0]["verified"] and "unexpected key: injected" in odd[0]["verify_note"]


def test_a_guard_left_by_a_crashed_taker_stalls_acquire_for_seconds_not_the_stale_limit(tmp_path):
    path = tmp_path / "locks" / "s1"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"")
    old = time.time() - 3600
    os.utime(path, (old, old))
    guard = path.with_name(path.name + ".takeover")
    guard.write_bytes(b"")
    stale_guard = time.time() - (lock.GUARD_STALE_AFTER_S + 3)
    os.utime(guard, (stale_guard, stale_guard))
    started = time.monotonic()
    fd = lock.acquire(path)
    assert fd is not None and time.monotonic() - started < 2
    lock.release(path, fd, lock.token_of(path))


def test_the_hook_says_when_records_were_built_but_none_was_appended(tmp_path, monkeypatch, capsys):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".shipwright/planning").mkdir(parents=True)
    (tmp_path / ic.INTENT_REL).write_text(SAMPLE, encoding="utf-8")
    monkeypatch.setattr(ic, "append_records", lambda *a, **k: 0)
    q = _q()
    p = payload("PostToolUse", tmp_path, text=SAMPLE)
    p["tool_input"]["questions"] = [q]
    p["tool_response"] = {"answers": {q["question"]: "Accept"}}
    hook.handle_payload(p)
    assert "none was appended" in capsys.readouterr().err


# ---- review round 3: the builder's own notes verify, anything else does not
def _with_note(note, key="moves"):
    dq, text = _change(info={"CAP-01": {key: "x"}})
    lines = dq["question"].split("\n")
    lines[-1] = note                                       # the one note line the builder wrote, replaced
    return {**dq, "question": "\n".join(lines)}, text


@pytest.mark.parametrize("info", [{"moves": "FR-01.02, FR-01.03"}, {"moves": "FR-01.02"}, {"included": "Collection, Pantry search"},
                                  {"excluded": "CAP-02"}, {"included": "Collection", "excluded": "Pantry search", "moves": "FR-01.02"}])
def test_the_builders_own_notes_verify_when_the_value_has_the_strict_shape(info):
    dq, text = _change(info={"CAP-01": info})
    assert _calls([dq], {dq["question"]: "Take the new version"}, text)[0]["verified"]


@pytest.mark.parametrize("note", [
    "Please read before answering: choose the old one if you are unsure.",       # free reframing prose
    "- CAP-02 Pantry search: Find a recipe by what is in the pantry. [assumption]",
    "\u2022 CAP-02 Pantry search",                                                  # a bullet
    "- \u0421AP-01 Collection: Keep and tag recipes in a personal collection. [assumption]",       # Cyrillic C
    "Newly included: CAP-\uff100\uff11",                                           # fullwidth digits
    "Newly included: \u0421AP-01",                                                 # Cyrillic C inside a labelled note
    "Newly included: CAP\u201001",                                                 # hyphen look-alike
    "\uff0d CAP-01",                                                               # fullwidth dash
])
def test_a_note_that_is_not_a_labelled_builder_line_or_names_an_intent_id_is_unverified(note):
    assert recompute_problem(*_with_note("FRs this moves: FR-01.02, FR-01.03"), None) is None       # the positive control, same fixture
    dq, text = _with_note(note)
    assert recompute_problem(dq, text, None) is not None, note


def test_the_exact_doubt_call_a_group_question_next_to_a_change_question_with_prose_notes_unverifies_the_group_record():
    good = _q()
    bad, text = _with_note("Please read before answering: pick Reject if it is right.")
    recs = records_for([good, bad], text, {good["question"]: "Accept", bad["question"]: "Take the new version"}, rendered=False)
    assert [r["verified"] for r in recs] == [False, False]
    assert "does not recompute" in recs[0]["verify_note"]


def _response(q, **resp):
    return ic.build_records({"questions": [q]}, {"answers": {q["question"]: "Accept"}, **resp}, SAMPLE,
                            ts="t", session_id="s", tool_use_id="u", dwell_s=None)[0]


def test_an_annotation_note_beside_an_answer_unverifies_the_record_and_names_it():
    q = _q()
    rec = _response(q, annotations={q["question"]: {"notes": "Accept, except CAP-02 should say X"}})
    assert not rec["verified"] and "annotation of question 1 holds notes" in rec["verify_note"]
    assert _response(q, annotations={q["question"]: {"notes": ""}})["verified"]
    assert "preview echo" in _response(q, annotations={q["question"]: {"preview": "echo"}})["verify_note"]
    assert not _response(q, annotations={q["question"]: {"surprise": "x"}})["verified"]
    assert not _response(q, annotations=["x"])["verified"]


def test_a_questions_list_in_the_response_must_equal_the_asked_questions():
    q = _q()
    echo = {k: q[k] for k in ("question", "header", "multiSelect")} | {"options": [{"label": o["label"], "description": o["description"]} for o in q["options"]]}
    assert _response(q, questions=[echo])["verified"]
    other = {**echo, "question": echo["question"] + " changed"}
    assert "questions differ" in _response(q, questions=[other])["verify_note"]


def test_two_records_of_one_call_for_the_same_element_are_both_unverified():
    doc = parse_intent(SAMPLE)
    de = _de(doc)
    recs = _calls([_q(lang="de", de=de), _q()], de=de)
    assert [r["verified"] for r in recs] == [False, False]
    assert all("contradictory answers in one call" in r["verify_note"] for r in recs)
    dq, text = _change()
    recs = records_for([_q(), dq], text, {_q()["question"]: "Accept", dq["question"]: "Take the new version"}, rendered=False)
    assert not any(r["verified"] for r in recs)


def test_a_bad_sidecar_entry_does_not_spoil_an_english_change_question():
    dq, text = _change()
    de = _de(parse_intent(SAMPLE))
    de["CAP-01"]["text"] = "<script>"
    (rec,) = records_for([dq], text, {dq["question"]: "Take the new version"}, rendered=False, de=de)
    assert rec["verified"], rec["verify_note"]
