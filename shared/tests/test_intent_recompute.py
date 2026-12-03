"""U2b-2: the recompute-equality gate, the question hash and writer version, and the stale-lock takeover.

In-process, stdlib only. The questions here are built by the real builders (``lang="en"|"de"``), so the gate runs for real; the
pointer refusals (main checkout, finished run) are in ``test_intent_confirmation_active_root.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lib import intent_confirmation as ic
from lib.intent_confirmation_rule import evaluate
from lib.intent_parser import format_intent, parse_intent
from lib.intent_question import GROUPS, diff_questions, group_questions
from lib.intent_recompute import question_sha256, recompute_problem
from shared.tests._intent_confirmation_fixtures import hook
from shared.tests._intent_question_helpers import SAMPLE, make_doc, records_for

pytestmark = pytest.mark.covers("FR-01.11/AC73", "FR-01.11/AC77", "FR-01.11/AC78", "FR-01.11/AC79")


def _de(doc):
    return {e["id"]: {"name": e.get("name") and f"{e['name']} auf Deutsch", "text": f"Deutscher Text zu {e['id']}."}
            for key in GROUPS.values() for e in doc[key]}


def _stand(doc):
    return "Stand v1 · " + ic.short_digest(doc)


def _q(group="capabilities", lang="en", doc=None):
    doc = doc or parse_intent(SAMPLE)
    return group_questions(doc, _stand(doc), group, None, lang, _de(doc) if lang == "de" else None)[0]


def _record(q, text=SAMPLE, answer="Accept", de=None):
    (rec,) = records_for([q], text, {q["question"]: answer}, rendered=False, de=de)   # never turn a preview into text: the gate is the subject
    return rec


def test_the_unchanged_builder_output_is_verified_and_carries_the_question_hash():
    q = _q()
    rec = _record(q)
    assert rec["verified"] and rec["verify_note"] == "" and rec["question_sha256"] == question_sha256(q["question"])
    assert rec["writer"] == ic.WRITER and ic.is_verified(rec)


def test_a_question_that_differs_by_one_character_is_not_verified_and_the_reason_names_question_text():
    q = _q()
    changed = {**q, "question": q["question"].replace("main things", "main thing")}
    rec = _record(changed)
    assert not rec["verified"] and "recompute mismatch in question_text" in rec["verify_note"]
    assert rec["question_sha256"] == question_sha256(changed["question"])       # the hash is of what was asked, not of what was expected


def test_prose_that_inverts_the_meaning_is_refused_even_with_every_element_line_intact():
    doc = make_doc(ngs=["Not a hosting platform.", "Not an IDE."])
    text = format_intent(doc)
    q = _q("non_goals", doc=doc)
    wrong = {**q, "question": q["question"].replace("Haken Sie an", "Tick").replace("Tick the ones that hold; an unticked one is dropped.",
                                                                                   "Tick the ones that are WRONG.")}
    assert wrong["question"] != q["question"]
    rec = _record(wrong, text, q["options"][0]["label"])
    assert not rec["verified"] and "question_text" in rec["verify_note"]


@pytest.mark.parametrize("field,edit", [
    ("header", lambda q: {**q, "header": "Intent: NGs" if q["header"] != "Intent: NGs" else "Intent"}),
    ("multiSelect", lambda q: {**q, "multiSelect": True}),
    ("options", lambda q: {**q, "options": [{**q["options"][0], "description": "Changed."}, *q["options"][1:]]}),
    ("options", lambda q: {**q, "options": [{**q["options"][0], "label": "Reject"}, *q["options"][1:]]}),
    ("options", lambda q: {**q, "options": [{**o, "preview": "x"} for o in q["options"]]}),
    ("options", lambda q: {**q, "options": list(reversed(q["options"]))}),
])
def test_every_other_field_is_compared_and_named(field, edit):
    q = _q()
    rec = _record(edit(q), answer=q["options"][0]["label"] if field != "options" else "Accept")
    assert not rec["verified"] and f"recompute mismatch in {field}" in rec["verify_note"], rec["verify_note"]


def test_a_multi_select_for_an_id_that_is_not_a_non_goal_is_refused_with_the_field_named():
    q = _q()
    pick = {**q, "multiSelect": True, "options": [{"label": "CAP-01 Collection", "description": "Keep recipes."},
                                                   {"label": "CAP-02 Pantry search", "description": "Find a recipe."}]}
    assert "multiSelect" in recompute_problem(pick, SAMPLE, None)
    rec = _record(pick, answer="CAP-01 Collection")
    assert not rec["verified"] and "recompute mismatch in multiSelect" in rec["verify_note"]
    assert recompute_problem({**pick, "options": []}, SAMPLE, None).startswith("recompute mismatch in multiSelect")


def test_a_pick_list_of_non_goals_is_verified_and_a_changed_one_is_not():
    doc = make_doc(ngs=["Not a hosting platform.", "Not an IDE.", "Not a CRM."])
    text = format_intent(doc)
    q = _q("non_goals", doc=doc)
    assert q["multiSelect"] and _record(q, text, q["options"][0]["label"])["verified"]
    assert not _record({**q, "multiSelect": False}, text, q["options"][0]["label"])["verified"]


def test_the_stand_line_must_hold_the_files_digest_and_exactly_once():
    q = _q()
    stale = {**q, "question": q["question"].replace(ic.short_digest(parse_intent(SAMPLE)), "000000")}
    assert "Stand line" in recompute_problem(stale, SAMPLE, None)
    twice = {**q, "question": q["question"] + "\n" + _stand(parse_intent(SAMPLE))}
    assert "Stand line" in recompute_problem(twice, SAMPLE, None)
    assert recompute_problem({**q, "question": q["question"].replace("Stand v1", "Stand v7")}, SAMPLE, None) is None   # vN is a reading aid, the six hex characters bind
    assert recompute_problem(q, "no front matter", None).startswith("recompute mismatch: intent.md is unparseable")


def test_a_german_question_is_bound_to_the_committed_sidecar_and_needs_it():
    doc = parse_intent(SAMPLE)
    q = _q(lang="de", doc=doc)
    assert _record(q, de=_de(doc))["verified"]
    assert recompute_problem(q, SAMPLE, None) is not None                                    # no sidecar: no German line can be rebuilt
    other = {**_de(doc), "CAP-01": {"name": "Sammlung", "text": "Etwas ganz anderes."}}
    assert recompute_problem(q, SAMPLE, json.dumps(other)) is not None                     # another translation than the one shown
    assert recompute_problem(q, SAMPLE, "not json") is not None


def test_the_change_flow_question_is_recomputed_around_its_old_text_and_notes():
    old = parse_intent(SAMPLE)
    new = json.loads(json.dumps(old))
    new["capabilities"][0]["text"] = "Keep and tag recipes in a personal collection."
    text = format_intent(new)
    stand = _stand(new)
    (q,) = diff_questions(old, new, stand, ["CAP-01"], {"CAP-01": {"included": "tagging now"}}, None, "en")
    assert _record(q, text, "Take the new version")["verified"]
    (de_q,) = diff_questions(old, new, stand, ["CAP-01"], None, None, "de", _de(new))
    assert _record(de_q, text, "Neue Fassung übernehmen", de=_de(new))["verified"]
    swapped = {**q, "question": q["question"].replace("Which version should stand?", "Which version should go?")}
    assert "question_text" in _record(swapped, text, "Take the new version")["verify_note"]
    relabelled = {**q, "options": [{**q["options"][0], "description": "Use the old text."}, q["options"][1]]}
    assert "recompute mismatch in options" in _record(relabelled, text, "Take the new version")["verify_note"]
    assert "recompute mismatch" in _record({**q, "question": "CAP-09 was changed. Which version should stand?\n" + stand}, text)["verify_note"]


def test_a_record_of_an_older_writer_or_without_the_question_hash_is_read_as_unverified(tmp_path):
    text = SAMPLE.replace("[confirmed]", "[assumption]")
    text = text.replace("Keep recipes in a personal collection. [assumption]", "Keep recipes in a personal collection. [confirmed]")
    doc = parse_intent(text)
    q = group_questions(doc, _stand(doc), "capabilities", None, "en")[0]
    good = _record(q, text)
    assert good["verified"] and evaluate(text, _written(tmp_path / "a", good)) == []
    old = {k: v for k, v in good.items() if k != "question_sha256"}
    for i, bad in enumerate(({**old}, {**good, "writer": "intent_confirmation_hook/1"}, {**old, "writer": "intent_confirmation_hook/1"},
                             {**good, "question_sha256": "abc"})):
        problems = evaluate(text, _written(tmp_path / f"case{i}", bad))
        assert any("CAP-01: latest record is not verified" in p for p in problems), (bad.get("writer"), problems)
    assert not any("not written by the confirmation hook" in p for p in evaluate(text, _written(tmp_path / "o", {**good, "writer": "intent_confirmation_hook/1"})))


def _written(root: Path, rec: dict) -> dict:
    ic.append_records(root, "s1", "t1", [rec])
    return {p.name: p.read_text(encoding="utf-8") for p in (root / ic.CONFIRM_DIR_REL).glob("*.jsonl")}


def _git(root, *argv):
    import subprocess
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", *argv], check=True, capture_output=True)


def test_the_hook_reads_the_sidecar_as_committed_never_the_working_copy_and_records_the_hash(tmp_path):
    _git(tmp_path, "init", "-q")
    plan = tmp_path / ".shipwright" / "planning"
    plan.mkdir(parents=True)
    (plan / "intent.md").write_text(SAMPLE, encoding="utf-8", newline="\n")
    doc = parse_intent(SAMPLE)
    sidecar = plan / "intent.de.json"
    sidecar.write_text(json.dumps(_de(doc), ensure_ascii=False), encoding="utf-8")
    q = _q(lang="de", doc=doc)
    base = {"hook_event_name": "PostToolUse", "tool_name": "AskUserQuestion", "session_id": "s1", "cwd": str(tmp_path),
            "tool_input": {"questions": [q]}, "tool_response": {"answers": {q["question"]: "Annehmen"}}}

    def last():
        return json.loads([ln for p in (tmp_path / ic.CONFIRM_DIR_REL).glob("*.jsonl") for ln in p.read_text(encoding="utf-8").splitlines()][-1])

    hook.handle_payload({**base, "tool_use_id": "toolu_0"})               # the sidecar exists only in the working tree: not committed
    assert not last()["verified"] and "recompute mismatch" in last()["verify_note"]
    _git(tmp_path, "add", ".shipwright/planning/intent.de.json")
    _git(tmp_path, "commit", "-q", "-m", "sidecar")
    hook.handle_payload({**base, "tool_use_id": "toolu_1"})
    rec = last()
    assert rec["verified"] and rec["question_sha256"] == question_sha256(q["question"]) and rec["writer"] == "intent_confirmation_hook/2"
    edited = {**_de(doc), "CAP-01": {"name": "Sammlung", "text": "Etwas ganz anderes."}}
    sidecar.write_text(json.dumps(edited, ensure_ascii=False), encoding="utf-8")      # an edit of the working copy changes nothing
    hook.handle_payload({**base, "tool_use_id": "toolu_2"})
    assert last()["verified"]
    _git(tmp_path, "commit", "-q", "-am", "edited sidecar")                            # only a commit changes what the gate accepts
    hook.handle_payload({**base, "tool_use_id": "toolu_3"})
    assert not last()["verified"]


def test_an_unreadable_sidecar_is_named():
    q = _q(lang="de")
    assert "German sidecar is unreadable" in recompute_problem({**q, "question": q["question"] + "x"}, SAMPLE, "[1]")


def test_multi_select_must_be_exactly_the_expected_boolean_and_the_old_line_must_be_the_same_element():
    q = _q()
    for odd in ("false", None, 0, "true"):
        assert "multiSelect" in recompute_problem({**q, "multiSelect": odd}, SAMPLE, None)
    assert "multiSelect" in recompute_problem({k: v for k, v in q.items() if k != "multiSelect"}, SAMPLE, None)
    old = parse_intent(SAMPLE)
    new = json.loads(json.dumps(old))
    new["capabilities"][0]["text"] = "Keep and tag recipes in a personal collection."
    (dq,) = diff_questions(old, new, _stand(new), ["CAP-01"], None, None, "en")
    foreign = {**dq, "question": dq["question"].replace("OLD CAP-01 Collection", "OLD CAP-02 Collection")}
    assert recompute_problem(foreign, format_intent(new), None) is not None


def test_a_committed_sidecar_that_is_not_utf8_gives_none_not_a_crash(tmp_path):
    _git(tmp_path, "init", "-q")
    (tmp_path / "x.json").write_bytes(b"\xff\xfe\x00bad")
    _git(tmp_path, "add", "x.json")
    _git(tmp_path, "commit", "-q", "-m", "x")
    from lib.intent_recompute import committed_sidecar
    assert committed_sidecar(tmp_path, "x.json") is None and committed_sidecar(tmp_path, "missing.json") is None


def test_an_information_line_of_a_change_question_may_not_hold_an_element_line():
    """Doubt review: a verbatim element line in the notes was counted as shown and confirmed another element with one click."""
    old = parse_intent(SAMPLE)
    new = json.loads(json.dumps(old))
    new["capabilities"][0]["text"] = "Keep and tag recipes in a personal collection."
    text = format_intent(new)
    other = "- CAP-02 Pantry search: Find a recipe by what is in the pantry. [assumption]"
    (q,) = diff_questions(old, new, _stand(new), ["CAP-01"], {"CAP-01": {"included": other}}, None, "en")
    assert "recompute mismatch in question_text" in _record(q, text, "Take the new version")["verify_note"]
    (own,) = diff_questions(old, new, _stand(new), ["CAP-01"], {"CAP-01": {"moves": "FR-01.02 and FR-01.03"}}, None, "en")
    assert _record(own, text, "Take the new version")["verified"]
