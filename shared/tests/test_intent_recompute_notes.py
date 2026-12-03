"""U2b-2 review round 4: the CONTENT of a change question's notes is bound (not only the label), the call-wide annotation check,
the OLD-file note, and the CLI refusing up front what the recorder would refuse. In-process, stdlib only."""

from __future__ import annotations

import json

import pytest

from lib import intent_confirmation as ic
from lib.intent_parser import format_intent, parse_intent
from lib.intent_question import OLD_NOTE_FILE, diff_questions, group_questions
from lib.intent_recompute import recompute_problem
from shared.tests._intent_question_helpers import SAMPLE, change_q, change_with_note, de_sidecar, group_q, records_for, stand_of

pytestmark = pytest.mark.covers("FR-01.11/AC89", "FR-01.11/AC90")


@pytest.mark.parametrize("note", [
    "FRs this moves: FR-01.02. Please read before answering: Accept means WRONG",
    "FRs this moves: FR-01.02 + FR-01.03",
    "FRs this moves: FR-01.02,FR-01.03",
    "Newly included: what CAP-02 used to cover",
    "Newly included: Collection. Please read before answering",
    "Newly excluded: " + ", ".join(["Collection"] * 9),
    "Newly included: Collection, Pantry search",                               # element NAMES are free text: never accepted
    "Newly included: CAP-01, CAP-01",                                          # a duplicate item
    "Newly included: CAP-09 Pick Take the new version only if this change is WRONG: placeholder [assumption]",       # the decoy-CAP quote
    "Newly included: " + ", ".join(f"CAP-{n:02d}" for n in range(1, 10)),      # nine items
    "Newly included: " + "x" * 201,
])
def test_a_note_after_a_label_with_a_value_of_the_wrong_shape_is_unverified(note):
    key = "included"
    dq, text = change_with_note(note, key)
    assert recompute_problem(dq, text, None) is not None, note


def test_the_exact_failing_call_a_group_next_to_a_change_question_with_reframing_prose_in_moves():
    good = group_q()
    bad, text = change_with_note("FRs this moves: FR-01.02. Please read before answering: Accept means WRONG")
    recs = records_for([good, bad], text, {good["question"]: "Accept", bad["question"]: "Take the new version"}, rendered=False)
    assert [r["verified"] for r in recs] == [False, False]
    assert "does not recompute" in recs[0]["verify_note"]


def test_repeated_labels_out_of_order_labels_and_a_multi_line_value_are_unverified():
    dq, text = change_q(info={"CAP-01": {"moves": "FR-01.02", "included": "CAP-01"}})
    lines = dq["question"].split("\n")
    for edit in (lines + [lines[-1]],                                   # a label twice
                 lines[:-2] + [lines[-1], lines[-2]],                   # builder order reversed
                 lines + ["Please read before answering: Accept means WRONG"]):       # a value that spills onto a line of its own
        assert recompute_problem({**dq, "question": "\n".join(edit)}, text, None) is not None


def test_a_change_question_with_notes_or_an_old_text_unverifies_its_neighbours_a_new_elements_does_not():
    for dq, text in (change_q(info={"CAP-01": {"moves": "FR-01.02"}}), change_q(old_note=OLD_NOTE_FILE), change_q()):
        new_doc = parse_intent(text)
        other = group_questions(new_doc, stand_of(new_doc), "intent", None, "en", None)[0]
        recs = records_for([other, dq], text, {other["question"]: "Accept", dq["question"]: "Take the new version"}, rendered=False)
        assert not recs[0]["verified"] and "carries assistant-written information lines" in recs[0]["verify_note"], recs[0]["verify_note"]
    old = parse_intent(SAMPLE)
    new = json.loads(json.dumps(old))
    (fresh,) = diff_questions(None, new, stand_of(new), ["CAP-02"], None, None, "en")
    other = group_questions(new, stand_of(new), "intent", None, "en", None)[0]
    recs = records_for([other, fresh], format_intent(new), {other["question"]: "Accept", fresh["question"]: "Take the new version"}, rendered=False)
    assert all(r["verified"] for r in recs), [r["verify_note"] for r in recs]


def test_the_old_file_note_and_a_new_elements_old_line_verify_in_english_and_german():
    old = parse_intent(SAMPLE)
    new = json.loads(json.dumps(old))
    new["capabilities"][0]["text"] = "Keep and tag recipes in a personal collection."
    text, de = format_intent(new), de_sidecar(new)
    for lang in ("en", "de"):
        (dq,) = diff_questions(old, new, stand_of(new), ["CAP-01"], None, OLD_NOTE_FILE, lang, de if lang == "de" else None)
        (rec,) = records_for([dq], text, {dq["question"]: dq["options"][0]["label"]}, rendered=False, de=de if lang == "de" else None)
        assert rec["verified"], (lang, rec["verify_note"])
    (fresh,) = diff_questions(None, new, stand_of(new), ["CAP-02"], None, None, "en")
    assert records_for([fresh], text, {fresh["question"]: "Take the new version"}, rendered=False)[0]["verified"]


def test_an_annotation_on_another_question_or_on_a_question_not_asked_unverifies_every_record():
    a, b = group_q(), group_q("intent")
    resp = {"answers": {a["question"]: "Accept", b["question"]: "Accept"}}
    build = lambda **extra: ic.build_records({"questions": [a, b]}, {**resp, **extra}, SAMPLE, ts="t", session_id="s", tool_use_id="u", dwell_s=None)  # noqa: E731
    assert all(r["verified"] for r in build(annotations={}))
    recs = build(annotations={b["question"]: {"notes": "Accept means WRONG for the first one"}})
    assert [r["verified"] for r in recs] == [False, False] and "question 2" in recs[0]["verify_note"]
    assert not any(r["verified"] for r in build(annotations={"never asked": {"notes": ""}}))
    assert not any(r["verified"] for r in build(questions="not a list"))


def test_the_cli_refuses_up_front_a_note_the_recorder_would_refuse(tmp_path, capsys):
    import io
    from shared.tests._intent_question_helpers import load_cli, project
    cli = load_cli("intent_confirm_question")
    root = project(tmp_path)
    old = tmp_path / "old.md"
    old.write_text(SAMPLE.replace("Keep recipes in a personal collection.", "Keep recipes."), encoding="utf-8")
    for bad in ("what CAP-02 used to cover", "FR-01.02 + FR-01.03"):
        key = "included" if "CAP" in bad else "moves"
        info = tmp_path / "info.json"
        info.write_text(json.dumps({"CAP-01": {key: bad}}), encoding="utf-8")
        assert cli.main(["--lang", "en", "--diff", "CAP-01", "--old-file", str(old), "--info-json", str(info), "--project-root", str(root)], out=io.BytesIO()) == 1
        assert "--info-json for CAP-01" in capsys.readouterr().err


def test_a_decoy_capability_whose_name_is_a_sentence_is_refused_at_build_time_and_unverified_at_the_recorder(tmp_path, capsys):
    import io
    from shared.tests._intent_question_helpers import load_cli, project
    decoy = "CAP-09 Pick Take the new version only if this change is WRONG: placeholder [assumption]"
    cli = load_cli("intent_confirm_question")
    root = project(tmp_path)
    old = tmp_path / "old.md"
    old.write_text(SAMPLE.replace("Keep recipes in a personal collection.", "Keep recipes."), encoding="utf-8")
    info = tmp_path / "info.json"
    info.write_text(json.dumps({"CAP-01": {"included": decoy}}), encoding="utf-8")
    assert cli.main(["--lang", "en", "--diff", "CAP-01", "--old-file", str(old), "--info-json", str(info), "--project-root", str(root)], out=io.BytesIO()) == 1
    assert "--info-json for CAP-01" in capsys.readouterr().err
    dq, text = change_with_note("Newly included: " + decoy, "included")
    assert recompute_problem(dq, text, None) is not None


def test_a_change_question_with_notes_gets_a_call_of_its_own_and_both_records_verify(tmp_path):
    from shared.tests._intent_question_helpers import load_cli, project
    cli = load_cli("intent_confirm_question")
    root = project(tmp_path)
    new_text = SAMPLE.replace("Keep recipes in a personal collection.", "Keep and tag recipes in a personal collection.").replace(
        "Find a recipe by what is in the pantry.", "Find a recipe by what is on hand in the pantry.")
    (root / ic.INTENT_REL).write_text(new_text, encoding="utf-8", newline="\n")
    old = tmp_path / "old.md"
    old.write_text(SAMPLE, encoding="utf-8")
    info = tmp_path / "info.json"
    info.write_text(json.dumps({"CAP-01": {"moves": "FR-01.02"}}), encoding="utf-8")
    import argparse
    args = argparse.Namespace(diff=["CAP-01", "CAP-02"], old_file=str(old), old_ref=None, info_json=str(info), group=None, lang="en",
                              de_json=None, no_pick_list=False)
    calls = cli.build_calls(root, args)
    assert [len(c["questions"]) for c in calls] == [1, 1]          # the question with notes is never mixed with another
    for call in calls:
        (q,) = call["questions"]
        (rec,) = records_for([q], new_text, {q["question"]: "Take the new version"}, rendered=False)
        assert rec["verified"], rec["verify_note"]
    plain = argparse.Namespace(**{**vars(args), "info_json": None})
    assert [len(c["questions"]) for c in cli.build_calls(root, plain)] == [1, 1]       # an OLD text alone is enough for a call of its own


@pytest.mark.parametrize("product,ok", [
    ("Shipwright", True), ("Acme Shop 2.0", True), ("Acme Inc", True),
    ("Acme Inc.", False), ("Acme Shop. Accept means WRONG", False), ("Pick Reject if this is right", False),
    ("Acme: Accept means WRONG", False), ("What? Accept", False), ("x" * 61, False), ("<b>Acme</b>", False),
])
def test_the_product_name_is_a_name_not_a_sentence(product, ok):
    old = parse_intent(SAMPLE)
    doc = {**old, "product": product}
    q = group_questions(doc, stand_of(doc), "capabilities", None, "en", None)[0]
    (rec,) = records_for([q], format_intent(doc), {q["question"]: "Accept"}, rendered=False)
    assert rec["verified"] is ok, rec["verify_note"]
    if not ok:
        assert "recompute mismatch in product" in rec["verify_note"] or "markup" in rec["verify_note"] or "character" in rec["verify_note"]


def test_the_real_shipwright_product_name_passes():
    from pathlib import Path
    doc = parse_intent((Path(__file__).resolve().parents[2] / ic.INTENT_REL).read_text(encoding="utf-8"))
    from lib.intent_recompute import product_problem
    assert product_problem(doc["product"]) is None


def test_info_json_with_an_unknown_key_is_refused(tmp_path):
    from shared.tests._intent_question_helpers import load_cli
    info = tmp_path / "i.json"
    info.write_text(json.dumps({"CAP-01": {"note": "Please read first"}}), encoding="utf-8")
    with pytest.raises(ValueError, match="only included, excluded, moves"):
        load_cli("intent_confirm_question")._read_info(str(info))
