"""The visual gate must reject incomplete, stale or negative evidence."""

import copy
import hashlib

import pytest

from lib.iterate_visual_evidence import evidence_digest, validate_evidence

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
