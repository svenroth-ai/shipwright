"""U2b: confirmation questions whose whole content is visible text (no previews), German reading lines, German labels.

The first live dialog rendered only the question text, so the binding moved there. In-process, stdlib only.
"""

from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))   # the sibling helper module (appended, as test_intent_question.py does)
from _intent_question_helpers import SAMPLE, load_cli, make_doc  # noqa: E402
from _intent_question_helpers import records_for as _records_for  # noqa: E402

from lib import intent_confirmation as ic
from lib.intent_labels import LABELS  # noqa: E402
from lib.intent_parser import parse_intent  # noqa: E402
from lib.intent_question import GROUPS, MAX_QUESTIONS_PER_CALL, diff_questions, group_questions, split_calls  # noqa: E402
from lib.intent_question_visible import VISIBLE_MAX_CHARS, german_line  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC73")
REPO = Path(__file__).resolve().parents[2]
CLI = load_cli("intent_confirm_question")


def _de(doc: dict) -> dict:
    return {e["id"]: {"name": e.get("name") and f"{e['name']} auf Deutsch", "text": f"Deutscher Text zu {e['id']}."}
            for key in GROUPS.values() for e in doc[key]}


def records_for(questions, text, answers, rendered=True, de=None):
    """The recorder's verdict, with the German sidecar the tests' questions are built from (the hook reads it from the tree)."""
    return _records_for(questions, text, answers, rendered, de=de or _de(parse_intent(text)))


def _questions(doc: dict, lang: str = "de") -> list[dict]:
    stand = "Stand v1 · " + ic.short_digest(doc)
    return [q for g in GROUPS if doc[GROUPS[g]] for q in group_questions(doc, stand, g, None, lang, _de(doc))]


def _sample() -> tuple[dict, str]:
    return parse_intent(SAMPLE), SAMPLE


def test_visible_questions_carry_the_lines_in_the_question_text_and_no_preview():
    doc, _ = _sample()
    for q in _questions(doc):
        assert "preview" not in q and all("preview" not in o for o in q["options"])
        assert any(ln.startswith("- ") for ln in q["question"].splitlines())
        assert any(ln.startswith("Stand v1 · ") for ln in q["question"].splitlines())


@pytest.mark.parametrize("lang,accept", [("de", "Annehmen"), ("en", "Accept")])
def test_the_recorder_verifies_every_visible_question_with_no_preview_at_all(lang, accept):
    doc, text = _sample()
    qs = _questions(doc, lang)
    answers = {q["question"]: (accept if not q["multiSelect"] else q["options"][0]["label"]) for q in qs}
    recs = records_for(qs, text, answers)
    assert len(recs) == len(qs) and all(r["verified"] for r in recs), [r["verify_note"] for r in recs]
    covered = {e["id"] for r in recs for e in r["elements"]}
    assert covered == {e["id"] for key in GROUPS.values() for e in doc[key]}
    assert {r["action"] for r in recs if r["answer_label"] == accept} <= {"accept"}


def test_a_german_reject_is_a_reject_and_an_unknown_german_label_confirms_nothing():
    doc, text = _sample()
    q = next(q for q in _questions(doc) if q["header"] == "Intent")
    (rec,) = records_for([q], text, {q["question"]: "Ablehnen"})
    assert rec["action"] == "reject" and rec["verified"]
    odd = {**q, "options": [{"label": "Ja gern", "description": "x"}, {"label": "Ablehnen", "description": "y"}]}
    (rec,) = records_for([odd], text, {odd["question"]: "Ja gern"})
    assert not rec["verified"] and "outside the registry" in rec["verify_note"]
    assert LABELS["Annehmen"] == "accept" and LABELS["Ablehnen"] == "reject" and LABELS["Accept"] == "accept"


def test_a_forged_or_edited_element_line_still_fails():
    doc, text = _sample()
    q = next(q for q in _questions(doc) if q["header"] == "Intent: CAPs")
    forged = {**q, "question": q["question"].replace("Keep recipes in a personal collection.", "Delete every recipe.")}
    (rec,) = records_for([forged], text, {forged["question"]: "Annehmen"})
    assert not rec["verified"] and "CAP-01 differs from the file" in rec["verify_note"]
    wrong_digest = {**q, "question": q["question"].replace(ic.short_digest(doc), "000000")}
    (rec,) = records_for([wrong_digest], text, {wrong_digest["question"]: "Annehmen"})
    assert not rec["verified"] and "digest" in rec["verify_note"]
    no_stand = {**q, "question": "\n".join(ln for ln in q["question"].splitlines() if not ln.startswith("Stand"))}
    (rec,) = records_for([no_stand], text, {no_stand["question"]: "Annehmen"})
    assert not rec["verified"] and "no digest line" in rec["verify_note"]
    no_lines = {**q, "question": "\n".join(ln for ln in q["question"].splitlines() if not ln.startswith("- "))}
    (rec,) = records_for([no_lines], text, {no_lines["question"]: "Annehmen"})
    assert not rec["verified"]
    foreign = parse_intent(text.replace("Keep recipes in a personal collection.", "Keep recipes anywhere."))
    (rec,) = records_for([q], ic_text(foreign), {q["question"]: "Annehmen"})
    assert not rec["verified"]


def ic_text(doc: dict) -> str:
    from lib.intent_parser import format_element
    head = f"---\nintent_version: 1\nproduct: {doc['product']}\n---\n"
    out = head
    for title, key in (("Intent", "intent"), ("Non-goals", "non_goals"), ("Capabilities", "capabilities"), ("Key scenarios", "scenarios")):
        out += f"\n## {title}\n\n" + "".join(format_element(e) + "\n" for e in doc[key])
    return out


def test_the_german_line_is_bound_to_the_committed_sidecar_a_changed_translation_does_not_verify():
    doc, text = _sample()
    q = next(q for q in _questions(doc) if q["header"] == "Intent: CAPs")
    reworded = {**q, "question": q["question"].replace("Deutscher Text zu CAP-01.", "Etwas ganz anderes.")}
    (rec,) = records_for([reworded], text, {reworded["question"]: "Annehmen"})
    assert not rec["verified"] and "recompute mismatch in question_text" in rec["verify_note"]      # since U2b-2 the German line is bound to the committed sidecar


def test_german_text_is_required_and_may_not_pose_as_an_element_line():
    doc, _ = _sample()
    stand = "Stand v1 · " + ic.short_digest(doc)
    with pytest.raises(ValueError, match="no German text for CAP-02"):
        group_questions(doc, stand, "capabilities", None, "de", {"CAP-01": {"text": "x"}})
    with pytest.raises(ValueError, match="dash"):
        german_line(doc["intent"][0], {"INT-01": {"text": "- INT-01: sneaky [confirmed]"}})
    with pytest.raises(ValueError, match="lang is de or en"):
        group_questions(doc, stand, "intent", None, "fr", {})


def test_dialog_limits_hold_and_a_big_group_is_split_not_cut():
    doc = make_doc(caps=[f"Capability sentence number {i} " + "word " * 60 for i in range(1, 9)])
    stand = "Stand v1 · " + ic.short_digest(doc)
    qs = group_questions(doc, stand, "capabilities", None, "de", _de(doc))
    assert len(qs) >= 2 and all(len(q["question"]) <= VISIBLE_MAX_CHARS for q in qs)
    lines = [ln for q in qs for ln in q["question"].splitlines() if ln.startswith("- CAP-")]
    assert len(lines) == 8 and len(set(lines)) == 8                      # nothing lost, nothing doubled
    for q in qs:
        assert 2 <= len(q["options"]) <= 4 and len(q["header"]) <= 12
    for call in split_calls(qs):
        assert len(call["questions"]) <= MAX_QUESTIONS_PER_CALL


def test_non_goals_are_a_pick_list_with_german_labels_and_unticked_ones_are_dropped_candidates():
    doc = make_doc(ngs=["Not a hosting platform.", "Not an IDE.", "Not a CRM."])
    stand = "Stand v1 · " + ic.short_digest(doc)
    (q,) = group_questions(doc, stand, "non_goals", None, "de", _de(doc))
    assert q["multiSelect"] and q["header"] == "Intent: NGs" and "preview" not in q
    assert all(o["label"].startswith("NG-0") and "Deutscher Text" in o["description"] for o in q["options"])
    text = ic_text(doc)
    (rec,) = records_for([q], text, {q["question"]: q["options"][0]["label"] + ", " + q["options"][1]["label"]})
    assert rec["verified"] and [e["selected"] for e in rec["elements"]] == [True, True, False]


@pytest.mark.covers("FR-01.11/AC101")
def test_a_long_non_goal_stays_in_the_pick_list_because_its_full_text_is_in_the_question():
    long_text = "Not a plain code generator: code is generated automatically, but only inside the guardrails of the tool (plan, tests, checks and review), and you still own the intent and the check of what comes out, every time."
    assert len(long_text) > 200
    doc = make_doc(ngs=[long_text, "Not an IDE.", long_text.replace("plain code generator", "hosting platform")])
    stand = "Stand v1 · " + ic.short_digest(doc)
    for lang, de in (("de", _de(doc)), ("en", None)):
        (q,) = group_questions(doc, stand, "non_goals", None, lang, de)
        assert q["multiSelect"] and len(q["options"]) == 3 and long_text in q["question"]       # ticked, not Accept / Reject


def test_the_change_flow_in_visible_text_verifies_and_shows_old_as_information():
    old = parse_intent(SAMPLE)
    new = json.loads(json.dumps(old))
    new["capabilities"][0]["text"] = "Keep and tag recipes in a personal collection."
    stand = "Stand v1 · " + ic.short_digest(new)
    (q,) = diff_questions(old, new, stand, ["CAP-01"], {"CAP-01": {"included": "CAP-01"}}, None, "de", _de(new))
    assert "preview" not in q["options"][0] and q["options"][0]["label"] == "Neue Fassung übernehmen"
    assert "ALT CAP-01 Collection: Keep recipes in a personal collection. [confirmed]" in q["question"]
    assert "- CAP-01 Collection: Keep and tag recipes in a personal collection. [confirmed]" in q["question"].splitlines()
    (rec,) = records_for([q], ic_text(new), {q["question"]: "Neue Fassung übernehmen"})
    assert rec["verified"] and rec["action"] == "accept"
    (rec,) = records_for([q], ic_text(new), {q["question"]: "Alte Fassung behalten"})
    assert rec["action"] == "reject"


def test_the_real_shipwright_intent_builds_and_verifies_in_two_english_or_three_german_dialogs():
    text = (REPO / ic.INTENT_REL).read_text(encoding="utf-8")
    doc = parse_intent(text)
    stand = "Stand v1 · " + ic.short_digest(doc)
    de = json.loads((REPO / ".shipwright/planning/intent.de.json").read_text(encoding="utf-8"))
    qs = [q for g in GROUPS for q in group_questions(doc, stand, g, None, "de", de)]
    calls = split_calls(qs)
    # The panel cuts a question at 2000 characters (measured 2026-12-05), so the bilingual form of the 33-element Shipwright intent
    # needs three dialogs; the default single-language (English) form still fits the two dialogs the Project phase promises.
    assert len(calls) <= 3 and all(len(q["question"]) <= VISIBLE_MAX_CHARS for q in qs)
    qs_en = [q for g in GROUPS for q in group_questions(doc, stand, g, None, "en", None)]
    assert len(split_calls(qs_en)) <= 2 and all(len(q["question"]) <= VISIBLE_MAX_CHARS for q in qs_en)
    answers = {q["question"]: ("Annehmen" if not q["multiSelect"] else ", ".join(o["label"] for o in q["options"])) for q in qs}
    recs = records_for(qs, text, answers, de=de)
    assert all(r["verified"] for r in recs), [r["verify_note"] for r in recs]
    assert {e["id"] for r in recs for e in r["elements"]} == {e["id"] for key in GROUPS.values() for e in doc[key]}
    assert all(e["id"] in de for key in GROUPS.values() for e in doc[key])          # every element has its German line


def test_cli_default_is_english_without_the_sidecar_and_german_with_it(tmp_path, capsys):
    root = tmp_path
    (root / ".shipwright/planning").mkdir(parents=True)
    (root / ic.INTENT_REL).write_text(SAMPLE, encoding="utf-8", newline="\n")
    out = io.BytesIO()
    assert CLI.main(["intent", "--project-root", str(root)], out=out) == 0           # the invocation callers had before U2b still works
    assert "Accept" in out.getvalue().decode("utf-8")
    assert CLI.main(["intent", "--project-root", str(root), "--lang", "de"], out=io.BytesIO()) == 1
    assert "needs the German texts" in capsys.readouterr().err
    doc = parse_intent(SAMPLE)
    (root / ".shipwright/planning/intent.de.json").write_text(json.dumps(_de(doc)), encoding="utf-8")
    out = io.BytesIO()
    assert CLI.main(["intent", "--project-root", str(root)], out=out) == 0
    payload = json.loads(out.getvalue().decode("utf-8"))
    assert b"\r" not in out.getvalue() and "Annehmen" in out.getvalue().decode("utf-8")
    assert "preview" not in payload["questions"][0]["options"][0]
    out = io.BytesIO()
    assert CLI.main(["intent", "--project-root", str(root), "--lang", "en"], out=out) == 0 and "Accept" in out.getvalue().decode("utf-8")


def test_a_contradicting_line_mid_sentence_in_the_question_text_still_fails():
    doc, text = _sample()
    q = next(q for q in _questions(doc) if q["header"] == "Intent: CAPs")
    lie = {**q, "question": q["question"] + "\nSo gesagt: - CAP-01 Collection: Delete every recipe. [assumption]"}
    (rec,) = records_for([lie], text, {lie["question"]: "Annehmen"})
    assert not rec["verified"] and "CAP-01 differs from the file" in rec["verify_note"]


def test_a_preview_cannot_supply_what_the_visible_question_text_lacks():
    doc, text = _sample()
    q = next(q for q in _questions(doc) if q["header"] == "Intent: CAPs")
    keep = [ln for ln in q["question"].splitlines() if not ln.startswith("- CAP-01")]       # the question drops one canonical line...
    hidden = next(ln for ln in q["question"].splitlines() if ln.startswith("- CAP-01"))
    forged = {**q, "question": "\n".join(keep), "preview": hidden}                      # ...and a preview the panel may not render supplies it
    (rec,) = records_for([forged], text, {forged["question"]: "Annehmen"}, rendered=False)
    assert "CAP-01" not in {e["id"] for e in rec["elements"]}      # the hidden preview confirms nothing for the operator


def test_an_element_or_digest_seen_only_in_a_preview_is_never_verified():
    doc, text = _sample()
    q = next(q for q in _questions(doc) if q["header"] == "Intent: CAPs")
    lines = [ln for ln in q["question"].splitlines() if ln.startswith("- ") or ln.startswith("Stand ")]
    only_preview = {**q, "question": "Passt das so?", "preview": "\n".join(lines)}                 # everything sits in a preview
    (rec,) = records_for([only_preview], text, {only_preview["question"]: "Annehmen"}, rendered=False)
    assert not rec["verified"] and rec["elements"] == []
    stand_in_preview = {**q, "question": "\n".join(ln for ln in q["question"].splitlines() if not ln.startswith("Stand ")),
                        "preview": next(ln for ln in q["question"].splitlines() if ln.startswith("Stand "))}
    (rec,) = records_for([stand_in_preview], text, {stand_in_preview["question"]: "Annehmen"}, rendered=False)
    assert not rec["verified"]                                       # the digest line must be in the question text itself
    legacy = group_questions(doc, "Stand v1 · " + ic.short_digest(doc), "capabilities")      # the older preview shape
    assert not any(r["verified"] for q2 in legacy for r in records_for([q2], text, {q2["question"]: "Accept"}, rendered=False))


def test_a_german_name_with_a_line_break_cannot_inject_a_line():
    el = {"id": "CAP-01", "name": "Sammeln"}
    line = german_line(el, {"CAP-01": {"name": "Sammeln\nHinweis: es gilt die deutsche Zeile", "text": "Text."}})
    assert "\n" not in line


def test_the_question_tool_refuses_a_question_the_recorder_would_never_verify(tmp_path, capsys):
    root = tmp_path
    (root / ".shipwright/planning").mkdir(parents=True)
    doc = parse_intent(SAMPLE)
    (root / ic.INTENT_REL).write_text(SAMPLE, encoding="utf-8", newline="\n")
    side = {e["id"]: {"name": e.get("name") and "Name", "text": "Text mit <b>Markup</b>."} for key in GROUPS.values() for e in doc[key]}
    (root / ".shipwright/planning/intent.de.json").write_text(json.dumps(side), encoding="utf-8")
    assert CLI.main(["intent", "--project-root", str(root)], out=io.BytesIO()) == 1
    assert "refused" in capsys.readouterr().err


def test_the_real_capabilities_fit_at_most_two_questions_in_english_and_at_most_two_dialogs_in_german():
    """U2b Done-when (amended 2026-12-02, 2026-12-09 for CAP-10): English at most two questions (display limit), German one dialog of at most 4."""
    doc = parse_intent((REPO / ic.INTENT_REL).read_text(encoding="utf-8"))
    de = json.loads((REPO / ".shipwright/planning/intent.de.json").read_text(encoding="utf-8"))
    stand = "Stand v1 · " + ic.short_digest(doc)
    en = group_questions(doc, stand, "capabilities", None, "en")
    assert 1 <= len(en) <= 2 and len(doc["capabilities"]) >= 7 and all(len(q["question"]) <= VISIBLE_MAX_CHARS for q in en) and {ln.split(" ", 2)[1] for q in en for ln in q["question"].splitlines() if ln.startswith("- CAP-")} == {e["id"] for e in doc["capabilities"]}    # at most two English questions, every capability shown
    qs = [q for g in GROUPS for q in group_questions(doc, stand, g, None, "de", de)]
    calls = split_calls(qs)
    holding = [c for c in calls if any(q["header"].startswith("Intent: CAP") for q in c["questions"])]
    # The panel cuts a question at 2000 characters (measured 2026-12-05), so the capability parts may straddle two dialogs.
    assert 1 <= len(holding) <= 2 and all(len(c["questions"]) <= MAX_QUESTIONS_PER_CALL for c in holding)
    caps = {ln.split(" ", 2)[1] for c in holding for q in c["questions"] for ln in q["question"].splitlines() if ln.startswith("- CAP-")}
    assert caps == {e["id"] for e in doc["capabilities"]}


def test_an_indented_element_line_is_never_counted_as_shown():
    doc, text = _sample()
    q = next(q for q in _questions(doc) if q["header"] == "Intent: CAPs")
    indented = "\n".join(("    " + ln) if ln.startswith("- ") else ln for ln in q["question"].splitlines())
    (rec,) = records_for([{**q, "question": indented}], text, {indented: "Annehmen"})
    assert not rec["verified"] and rec["elements"] == []              # a line inside a link title or code block is no list item


def test_a_multi_select_with_an_unticked_never_shown_candidate_is_unverified():
    doc = parse_intent(SAMPLE)
    stand = "Stand v1 · " + ic.short_digest(doc)
    q = next(q for q in group_questions(doc, stand, "non_goals", True, "en") if q["multiSelect"])
    gone = q["options"][-1]["label"]
    lines = [ln for ln in q["question"].splitlines() if not ln.startswith("- " + gone.split()[0])]
    cut = {**q, "question": "\n".join(lines)}                      # one offered candidate's line is missing from the question text
    answer = q["options"][0]["label"]                                # the missing one stays unticked
    (rec,) = records_for([cut], SAMPLE, {cut["question"]: answer})
    assert not rec["verified"] and gone.split()[0] in rec["verify_note"]
