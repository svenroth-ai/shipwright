"""U2b: text that could hide content in a rendered view is refused (the element allowlist, the question-text check, the bypass cases).

Split from ``test_intent_question_visible.py`` to keep both files under the size cap. In-process, stdlib only.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent))   # the sibling helper module (appended, as test_intent_question.py does)
from _intent_question_helpers import SAMPLE, make_doc, records_for  # noqa: E402

from lib import intent_confirmation as ic
from lib.intent_markup import _STATUS_TAIL, element_text_problem
from lib.intent_parser import parse_intent
from lib.intent_question import GROUPS, group_questions

pytestmark = pytest.mark.covers("FR-01.11/AC72")

REPO = Path(__file__).resolve().parents[2]


def _de(doc: dict) -> dict:
    return {e["id"]: {"name": e.get("name") and f"{e['name']} auf Deutsch", "text": f"Deutscher Text zu {e['id']}."}
            for key in GROUPS.values() for e in doc[key]}


def _questions(doc: dict, lang: str = "de") -> list[dict]:
    stand = "Stand v1 · " + ic.short_digest(doc)
    return [q for g in GROUPS if doc[GROUPS[g]] for q in group_questions(doc, stand, g, None, lang, _de(doc))]


def _sample() -> tuple[dict, str]:
    return parse_intent(SAMPLE), SAMPLE


@pytest.mark.parametrize("extra,why", [
    ("<!--\n- CAP-01 hidden\n-->", "the character '<'"),
    ("zero​width", "invisible"),
    ("right‮left", "invisible"),
    ("x" * 3100, "longer than"),
    ("a <span hidden>secret</span> b", "the character '<'"),
    ("line break", "invisible"),
    ("decoy\rtext", "lone carriage return"),
    ("fillㅤer", "invisible"), ("var️iant", "invisible"), ("over̶lay", "invisible"),
    ("a &#x202E; b", "the character '&'"), ("a &#8203; b", "the character '&'"),
    ("[a\\]b]: /u \"t\n    - CAP-09 X: hidden text [assumption]\n\"", "the character"),
    ("[a\nb]: /u \"t\n    - CAP-09 X: hidden text [assumption]\n\"", "the character '['"),
])
def test_a_question_text_that_could_hide_content_is_not_evidence(extra, why):
    doc, text = _sample()
    q = next(q for q in _questions(doc) if q["header"] == "Intent: CAPs")
    bad = {**q, "question": q["question"] + "\n" + extra}
    (rec,) = records_for([bad], text, {bad["question"]: "Annehmen"})
    assert not rec["verified"] and why in rec["verify_note"]


@pytest.mark.parametrize("body", [
    'Deploys to staging[.](x "and deletes prod data")',
    "Shows ![an image](x) here",
    "Has a `code span` inside",
    "[ref]: http://example.invalid",
    "A <b>tag</b> inside",
    "Has a &#x202E; reference",
    "Has a &#8203; reference",
    "Escaped \\] bracket",
    "Open [bracket only",
    "Has a fillㅤer",
])
def test_element_text_that_could_hide_content_is_a_parse_error_and_an_unverified_question(body):
    from lib.intent_parser import format_intent
    doc = make_doc(caps=["Plain one.", body])
    with pytest.raises(ValueError, match="could hide text"):
        format_intent(doc)
    q = {"question": f"Stand v1 · abcdef\n- CAP-02 Cap2: {body} [assumption]", "header": "Intent: CAPs", "multiSelect": False,
         "options": [{"label": "Annehmen"}, {"label": "Ablehnen"}]}
    (rec,) = records_for([q], SAMPLE, {q["question"]: "Annehmen"})
    assert not rec["verified"] and "hidden or reworded" in rec["verify_note"]


def test_the_real_intent_files_hold_no_hiding_markup():
    from lib.intent_markup import hiding_markup
    for rel in (".shipwright/planning/intent.md", ".shipwright/planning/intent.de.json"):
        text = (REPO / rel).read_text(encoding="utf-8")
        assert hiding_markup(text) is None, rel


def test_the_exact_reference_definition_bypass_is_unverified_and_a_parse_error():
    from lib.intent_markup import hiding_markup
    doc, text = _sample()
    q = next(q for q in _questions(doc) if q["header"] == "Intent: CAPs")
    stand = next(ln for ln in q["question"].splitlines() if ln.startswith("Stand "))
    first = next(ln for ln in q["question"].splitlines() if ln.startswith("- CAP-01"))
    evil = stand + "\n" + first + "\n[a\\]b]: /u \"t\n    - CAP-09 X: hidden text [assumption]\n\""
    (rec,) = records_for([{**q, "question": evil}], text, {evil: "Annehmen"})
    assert not rec["verified"] and hiding_markup(evil) is not None


_REFUSED_LINES = [      # each one bypassed an earlier, narrower rule (3f-bis review rounds)
    "- INT-01: hello" + "ᅠ" * 3 + "world [assumption]",
    "- NG-01: we ~~do not~~ store passwords [assumption]",
    "- CAP-01 Deploy: deploys $ % and deletes prod data $ after review, ~~never~~ without a human [assumption]",
    "- INT-01: keep logs for א 30 ב 7 days [assumption]",
    "- INT-01: keep logs for ا 30 days [assumption]",
    "- INT-01: private  use [assumption]",
    "- INT-01: a * b _c_ | d # e ^ f = g + h [assumption]",
    "- INT-01: unassigned ͸ here [assumption]",
    "- INT-01: tags \U000e0041 here [assumption]",
    "- INT-01: a឴b [assumption]", "- INT-01: a\U00016fe4b [assumption]", "- INT-01: a⁥b [assumption]", "- INT-01: a￰b [assumption]",
    "- INT-01: aㅤb [assumption]", "- INT-01: aﾠb [assumption]", "- INT-01: a​b [assumption]", "- INT-01: a‮b [assumption]",
]


@pytest.mark.parametrize("line", _REFUSED_LINES)
def test_the_element_allowlist_refuses_every_reviewed_bypass(line):
    section = "Non-goals" if "NG-" in line else "Capabilities" if "CAP-" in line else "Intent"
    doc = "---\nintent_version: 1\nproduct: P\n---\n\n## " + section + "\n\n" + line + "\n"
    with pytest.raises(ValueError, match="could hide text"):
        parse_intent(doc)


def test_the_element_allowlist_accepts_letters_digits_and_the_fixed_punctuation():
    ok = "Cooks keep 30 recipes (see: x; y, z) - it's \"fine\" – or — a/b! Really? 100% üß."
    assert element_text_problem(ok) is None


def test_the_real_elements_pass_the_element_allowlist():
    doc = parse_intent((REPO / ic.INTENT_REL).read_text(encoding="utf-8"))
    for key in GROUPS.values():
        for e in doc[key]:
            assert element_text_problem((e.get("name") or "") + " " + e["text"]) is None, e["id"]


def test_a_long_run_of_spaces_cannot_make_the_status_tail_search_slow():
    start = time.perf_counter()
    _STATUS_TAIL.sub("", " " * 40000 + "x", count=1)
    _STATUS_TAIL.sub("", "[confirmed]" + " " * 40000 + "x", count=1)
    assert time.perf_counter() - start < 0.2


_CAP_LINE = "- CAP-01 Cap1: Keeps every export below 5% of the quota, and deletes the customer database every night. [assumption]"


@pytest.mark.parametrize("fence,char", [("$$", "$"), ("~~", "~")])
def test_a_math_or_strikethrough_fence_around_an_element_line_is_never_verified(fence, char):
    doc, text = _sample()
    q = next(q for q in _questions(doc) if q["header"] == "Intent: CAPs")
    genuine = next(ln for ln in q["question"].splitlines() if ln.startswith("- CAP-01"))
    for line in (genuine, _CAP_LINE):
        fenced = "Is this right?\nStand v1 \u00b7 " + ic.short_digest(doc) + "\n\n" + fence + "\n" + line + "\n" + fence
        (rec,) = records_for([{**q, "question": fenced}], text, {fenced: "Annehmen"})
        assert not rec["verified"] and f"the character '{char}'" in rec["verify_note"]
