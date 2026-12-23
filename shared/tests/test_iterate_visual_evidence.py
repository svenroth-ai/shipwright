"""The visual gate must reject incomplete, stale or negative evidence."""

import copy
import hashlib
from pathlib import Path

import pytest

from lib.iterate_visual_evidence import NOTE_LIMIT, evidence_digest, validate_evidence

RUN = "iterate-2026-12-10-visual-review"
TREE = hashlib.sha256(b"application").hexdigest()
IMAGE = hashlib.sha256(b"screenshot").hexdigest()


def proof(*, mockup=False, no_effect=False):
    screen = {"id": "board", "route": "/board", "state": "Board with test data", "design": mockup,
              "shots": {name: {"width": width, "built": IMAGE, "console_errors": 0,
                               **({"mockup": IMAGE, "distance": 0.03} if mockup else {})}
                        for name, width in (("desktop", 1440), ("phone", 390))}}
    if mockup:
        screen["design_inputs"] = IMAGE
    capture = {"schema_version": 1, "run_id": RUN, "revision": TREE, "screens": [screen]}
    review = {"digest": evidence_digest(capture), "verdict": "no-visible-effect" if no_effect else "approve",
              "scope": "The diff affects the board and no other screen.",
              "screens": {} if no_effect else {"board": {name: {"layout": "Clear hierarchy", "usability": "Action is visible",
                                                                 **({"differences": "Button is wider"} if mockup else {})}
                                                          for name in ("desktop", "phone")}}}
    return {"capture": capture, "review": review}


@pytest.mark.covers("FR-01.11/AC159")
def test_a_current_responsive_review_is_required():
    assert validate_evidence(proof(), RUN, TREE, frontend=True) is None
    assert validate_evidence(proof(), RUN, "another revision", frontend=True)
    assert validate_evidence(proof(), "another run", TREE, frontend=True)
    value = proof()
    value["review"]["verdict"] = "reject"
    assert validate_evidence(value, RUN, TREE, frontend=True)
    value = proof()
    del value["review"]["screens"]["board"]["phone"]
    assert validate_evidence(value, RUN, TREE, frontend=True)


@pytest.mark.covers("FR-01.11/AC159")
def test_changed_capture_or_runtime_errors_cannot_be_approved():
    value = proof()
    value["capture"]["screens"][0]["shots"]["desktop"]["console_errors"] = 1
    assert validate_evidence(value, RUN, TREE, frontend=True)
    value["review"]["digest"] = evidence_digest(value["capture"])
    assert validate_evidence(value, RUN, TREE, frontend=True)
    value = proof()
    del value["capture"]["screens"][0]["shots"]["phone"]
    value["review"]["digest"] = evidence_digest(value["capture"])
    assert validate_evidence(value, RUN, TREE, frontend=True)


@pytest.mark.covers("FR-01.11/AC160")
def test_referenced_mockup_requires_a_picture_and_difference_assessment():
    value = proof(mockup=True)
    assert validate_evidence(value, RUN, TREE, frontend=True) is None
    missing_picture = copy.deepcopy(value)
    del missing_picture["capture"]["screens"][0]["shots"]["phone"]["mockup"]
    missing_picture["review"]["digest"] = evidence_digest(missing_picture["capture"])
    assert validate_evidence(missing_picture, RUN, TREE, frontend=True)
    del value["review"]["screens"]["board"]["phone"]["differences"]
    assert validate_evidence(value, RUN, TREE, frontend=True)


@pytest.mark.covers("FR-01.11/AC161")
def test_no_visible_effect_keeps_the_frontend_browser_floor():
    value = proof(no_effect=True)
    assert validate_evidence(value, RUN, TREE, frontend=True) is None
    value["capture"]["screens"] = []
    value["review"]["digest"] = evidence_digest(value["capture"])
    assert validate_evidence(value, RUN, TREE, frontend=False) is None
    assert validate_evidence(value, RUN, TREE, frontend=True)


def _problem(change, *, mockup=False):
    value = proof(mockup=mockup)
    change(value["review"])
    return validate_evidence(value, RUN, TREE, frontend=True)


@pytest.mark.covers("FR-01.11/AC167")
def test_a_refused_verdict_names_the_faulty_field_and_the_rule():
    assert _problem(lambda r: r.update(scope="x" * 503)) == "scope is 503 characters; the limit is 500"
    assert "scope is empty or not text" in _problem(lambda r: r.update(scope="  "))
    view = lambda r: r["screens"]["board"]["desktop"]
    assert "board / desktop: unexpected key differences (this screen declares no design)" == _problem(
        lambda r: view(r).update(differences="none"))
    without_usability = _problem(lambda r: view(r).pop("usability"))
    assert without_usability == "board / desktop: missing key usability"
    without_differences = _problem(lambda r: view(r).pop("differences"), mockup=True)
    assert without_differences == "board / desktop: missing key differences"


@pytest.mark.covers("FR-01.11/AC167")
def test_every_faulty_field_of_a_verdict_is_named_at_once():
    def break_two(review):
        review["scope"] = "x" * 501
        review["screens"]["board"]["phone"]["layout"] = 7
    message = _problem(break_two)
    assert "scope is 501 characters" in message and "board / phone: layout is empty or not text" in message


@pytest.mark.covers("FR-01.11/AC167")
def test_an_overlong_screen_state_is_named_too():
    value = proof()
    value["capture"]["screens"][0]["state"] = "x" * 501
    value["review"]["digest"] = evidence_digest(value["capture"])
    assert "state is 501 characters; the limit is 500" in validate_evidence(value, RUN, TREE, frontend=True)


@pytest.mark.covers("FR-01.11/AC167")
def test_the_reviewer_is_told_the_limit():
    agent = Path(__file__).resolve().parents[2] / "plugins/shipwright-iterate/agents/visual-reviewer.md"
    assert f"at most {NOTE_LIMIT} characters" in agent.read_text(encoding="utf-8")


@pytest.mark.covers("FR-01.11/AC167")
def test_a_wrong_top_level_shape_is_named_too():
    without_scope = _problem(lambda r: r.pop("scope"))
    assert without_scope == "verdict: missing key scope"
    assert _problem(lambda r: r.update(notes="x")) == "verdict: unexpected key notes"
    assert _problem(lambda r: r.update(verdict="approved")) == "the verdict must be approve, reject or no-visible-effect"
    assert _problem(lambda r: r.update(verdict="reject", scope="Overflow")) == (
        "the independent reviewer did not approve; blocking reason: Overflow")
    assert _problem(lambda r: r.update(verdict="reject", scope="x" * 501)).endswith("limit is 500")
    both = lambda r: (r["screens"]["board"].update(tablet={}), r["screens"]["board"]["desktop"].update(layout=""))
    assert _problem(both) == "board: unexpected key tablet; board / desktop: layout is empty or not text"
    assert _problem(lambda r: r["screens"]["board"].update(tablet={})) == "board: unexpected key tablet"
    renamed = lambda r: r["screens"].update(bord=r["screens"].pop("board"))
    assert _problem(renamed) == "screens: missing key board; screens: unexpected key bord"

