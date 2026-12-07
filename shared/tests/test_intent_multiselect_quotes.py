"""A multi-select answer as Claude Code sends it, and the wording of the accept-or-reject non-goal question.

Claude Code joins the chosen items of a multi-select with ", " and writes an item that holds ", " or a double quote as a
JSON string (read in the 2.1.337 client; one live answer to a non-goal pick-list showed the same shape). Typed "Other" text is
one more item and follows the same rule.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))   # the sibling helper module (appended, as test_intent_question.py does)
from _intent_question_helpers import make_doc, records_for  # noqa: E402

from lib import intent_confirmation as ic
from lib.intent_confirmation_rule import evaluate  # noqa: E402
from lib.intent_parser import format_intent  # noqa: E402
from lib.intent_question import group_questions  # noqa: E402

COMMA = "Not a tool, a host or an editor."
QUOTED = 'Not a "no code" builder.'
PLAIN = "Not an IDE."


def _item(label: str) -> str:
    """One item of a joined answer, as the client writes it."""
    return json.dumps(label, ensure_ascii=False) if ", " in label or '"' in label else label


def _pick_list(*texts: str) -> tuple[dict, str]:
    doc = make_doc(ngs=list(texts))
    (q,) = group_questions(doc, "Stand v1 · " + ic.short_digest(doc), "non_goals", None, "en", None)
    assert q["multiSelect"]
    return q, format_intent(doc)


def _record(q: dict, text: str, answer: str) -> dict:
    (rec,) = records_for([q], text, {q["question"]: answer})
    return rec


@pytest.mark.covers("FR-01.11/AC112")
@pytest.mark.parametrize("texts", [(COMMA, PLAIN), (COMMA, COMMA.replace("tool", "shop")), (QUOTED, PLAIN),
                                   (QUOTED.replace(".", ", ever."), COMMA, PLAIN)])
def test_every_ticked_item_in_quotes_is_a_selection_not_a_typed_comment(texts):
    q, text = _pick_list(*texts)
    labels = [o["label"] for o in q["options"]]
    assert any(_item(lab) != lab for lab in labels)                      # the case under test: at least one item arrives quoted
    rec = _record(q, text, ", ".join(_item(lab) for lab in labels))
    assert (rec["action"], rec["other_text"], rec["verified"]) == ("select", None, True), rec["verify_note"]
    assert [e["selected"] for e in rec["elements"]] == [True] * len(texts)
    assert rec["answer_label"] == " | ".join(labels)
    ticked_confirmed = "".join(ln.replace("[assumption]", "[confirmed]") if ln.startswith("- NG-") else ln
                               for ln in text.splitlines(keepends=True))      # the record covers the non-goals only
    assert evaluate(ticked_confirmed, {"s.jsonl": ic.dump({**rec, "prev_record_sha256": None}) + "\n"}) == []


@pytest.mark.covers("FR-01.11/AC112")
@pytest.mark.parametrize("comment", ["make it shorter", "shorter, please", 'drop the word "host"', '""', "", ])
def test_a_typed_comment_stays_a_comment_with_its_own_quotes(comment):
    q, text = _pick_list(COMMA, PLAIN)
    first, second = (o["label"] for o in q["options"])
    answer = ", ".join([_item(first), second] + ([_item(comment)] if comment else []))
    rec = _record(q, text, answer)
    expected = (_item(comment), "edit") if comment else (None, "select")
    assert (rec["other_text"], rec["action"]) == expected
    assert [e["selected"] for e in rec["elements"]] == [True, True]


@pytest.mark.covers("FR-01.11/AC112")
def test_quotes_a_person_typed_around_a_label_that_the_client_never_quotes_are_a_comment():
    q, text = _pick_list(PLAIN, "Not a CRM.")
    first, second = (o["label"] for o in q["options"])
    rec = _record(q, text, f'"{first}", {second}')                       # neither holds ", " nor a quote
    assert (rec["action"], rec["other_text"]) == ("edit", '""')        # an edit confirms nothing, whatever it marks as ticked
    assert [e["selected"] for e in rec["elements"]] == [True, True]


@pytest.mark.covers("FR-01.11/AC112")
def test_a_partial_tick_of_a_label_with_quotes_leaves_the_other_item_unticked():
    q, text = _pick_list(QUOTED, PLAIN)
    first = q["options"][0]["label"]
    rec = _record(q, text, _item(first))
    assert (rec["action"], rec["other_text"], [e["selected"] for e in rec["elements"]]) == ("select", None, [True, False])
    comment = _item('say "no", shorter')
    rec = _record(q, text, f"{_item(first)}, {comment}")
    assert (rec["action"], rec["other_text"]) == ("edit", comment)
    assert [e["selected"] for e in rec["elements"]] == [True, False]


@pytest.mark.covers("FR-01.11/AC112")
def test_the_answer_of_a_live_dialog_leaves_only_the_typed_comment():
    # labels and quoting copied from one answer the client sent to the German non-goal pick-list; the comment is replaced
    labels = ["NG-01 Kein Technik-Baukasten: Shipwright schreibt nicht v…",
              "NG-02 Kein selbstständiger Code-Automat, der ohne Sie läu…",
              "NG-03 Keine Hosting-Plattform: Shipwright veröffentlicht…",
              "NG-04 Kein Projektmanagement-Werkzeug: Der Eingangskorb e…"]
    sent = f'{labels[0]}, "{labels[1]}", {labels[2]}, {labels[3]}'
    assert ic._split_answer(sent, labels, True) == (labels, "")
    comment = r'" one remark, and\na second line  "'                     # the client sends a line break as backslash-n
    assert ic._split_answer(f"{sent}, {comment}", labels, True) == (labels, comment)


@pytest.mark.covers("FR-01.11/AC112")
def test_the_plain_joined_shape_without_quotes_is_still_a_selection():
    q, text = _pick_list(COMMA, PLAIN)
    rec = _record(q, text, ", ".join(o["label"] for o in q["options"]))
    assert (rec["action"], rec["other_text"]) == ("select", None)


@pytest.mark.covers("FR-01.11/AC113")
@pytest.mark.parametrize("lang,asks", [
    (None, "Should Demo deliberately NOT do or be the following?"),
    ("en", "Should Demo deliberately NOT do or be the following?"),
    ("de", "Soll Demo Folgendes ausdrücklich NICHT sein oder tun?"),
])
@pytest.mark.parametrize("texts,multi", [((PLAIN, "Not a CRM."), False), ((PLAIN,), None)])
def test_the_accept_or_reject_non_goal_question_does_not_ask_to_tick(lang, asks, texts, multi):
    doc = make_doc(ngs=list(texts))
    de = {e["id"]: {"text": f"Deutscher Text zu {e['id']}."} for e in doc["non_goals"]}
    (q,) = group_questions(doc, "Stand v1 · " + ic.short_digest(doc), "non_goals", multi, lang, de)
    assert not q["multiSelect"]
    head = q["question"].split("\nStand ")[0]
    assert head == asks


@pytest.mark.covers("FR-01.11/AC113")
@pytest.mark.parametrize("lang,word", [("en", "Tick the ones that hold"), ("de", "Haken Sie an")])
def test_the_pick_list_keeps_its_wording(lang, word):
    doc = make_doc(ngs=[PLAIN, "Not a CRM."])
    de = {e["id"]: {"text": f"Deutscher Text zu {e['id']}."} for e in doc["non_goals"]}
    (q,) = group_questions(doc, "Stand v1 · " + ic.short_digest(doc), "non_goals", None, lang, de)
    assert q["multiSelect"] and word in q["question"]
