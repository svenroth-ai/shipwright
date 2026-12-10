"""The versioned Iterate visual review receipt, shared by the writer and F11.

The receipt contains no screenshots, raw console output, local paths or URLs
with credentials. The review references the exact structured capture it saw.
This is provenance for a cooperative workflow, not a signature or protection
against a party that can rewrite both the capture and the review.
"""

from __future__ import annotations

import hashlib
import json
import math
import re

SCHEMA_VERSION = 1
VIEWPORTS = {"desktop": (1440, 900), "phone": (390, 844)}
_SHA = re.compile(r"[0-9a-f]{64}\Z")
SCREEN_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}\Z")


def is_digest(value: object) -> bool:
    return isinstance(value, str) and _SHA.fullmatch(value) is not None


def evidence_digest(capture: dict) -> str:
    encoded = json.dumps(capture, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(encoded.encode("ascii")).hexdigest()


def _note(value: object) -> bool:
    return isinstance(value, str) and 0 < len(value) <= 500 and bool(value.strip())


def _compare_shot(shot: object, width: int, design: bool) -> str | None:
    fields = {"width", "built", "console_errors"} | ({"mockup", "distance"} if design else set())
    if not isinstance(shot, dict) or set(shot) != fields:
        return "a capture is missing its screenshot, console or design evidence"
    if shot["width"] != width or not is_digest(shot["built"]):
        return "a built screenshot is missing or at the wrong width"
    if type(shot["console_errors"]) is not int or shot["console_errors"] != 0:
        return "the browser reported console errors or the console was not checked"
    if design:
        distance = shot["distance"]
        if (not is_digest(shot["mockup"]) or type(distance) not in (float, int)
                or not 0 <= distance <= 1 or not math.isfinite(distance)):
            return "a declared design could not be compared"
    return None


def _screen_problem(screen: object) -> str | None:
    if (not isinstance(screen, dict) or set(screen) - {"design_ref", "design_inputs"} != {"id", "route", "state", "design", "shots"}
            or not isinstance(screen["id"], str) or not SCREEN_ID.fullmatch(screen["id"])
            or not _note(screen["state"]) or not _note(screen["route"])
            or not screen["route"].startswith("/") or screen["route"].startswith("//")
            or "?" in screen["route"] or "#" in screen["route"]
            or type(screen["design"]) is not bool):
        return "invalid screen identity, route, state or mockup marker"
    if "design_ref" in screen and (not screen["design"] or not is_digest(screen["design_ref"])):
        return "declared mockup must have a matching design comparison"
    if screen["design"] != ("design_inputs" in screen) or (
            screen["design"] and not is_digest(screen["design_inputs"])):
        return "a design comparison must identify the rendered design inputs"
    shots = screen["shots"]
    if not isinstance(shots, dict) or shots.keys() != VIEWPORTS.keys():
        return "both desktop and phone captures are required"
    for name, (width, _) in VIEWPORTS.items():
        if problem := _compare_shot(shots[name], width, screen["design"]):
            return f"{screen['id']} / {name}: {problem}"
    return None


def _review_problem(review: object, capture: dict, screens: dict[str, bool]) -> str | None:
    if not isinstance(review, dict) or set(review) != {"digest", "verdict", "scope", "screens"}:
        return "missing or malformed independent visual review"
    if review["digest"] != evidence_digest(capture):
        return "the reviewer verdict is not for this capture"
    if review["verdict"] not in ("approve", "no-visible-effect"):
        return "the independent reviewer did not approve"
    if not _note(review["scope"]):
        return "the reviewer has not explained the affected screen scope"
    checked = review["screens"]
    if review["verdict"] == "no-visible-effect":
        return None if checked == {} else "a no-visible-effect response must not carry layout approvals"
    if not screens or not isinstance(checked, dict) or checked.keys() != screens.keys():
        return "every affected screen must be reviewed"
    for screen_id, design in screens.items():
        views = checked[screen_id]
        if not isinstance(views, dict) or views.keys() != VIEWPORTS.keys():
            return f"{screen_id}: both desktop and phone must be reviewed"
        fields = {"layout", "usability"} | ({"differences"} if design else set())
        for name, judgment in views.items():
            if not isinstance(judgment, dict) or set(judgment) != fields or not all(map(_note, judgment.values())):
                return f"{screen_id} / {name}: missing layout, usability or design assessment"
    return None


def validate_evidence(value: object, run_id: str, revision: str, *, frontend: bool) -> str | None:
    """Return the blocking problem, or None for complete current evidence."""
    if not isinstance(value, dict) or set(value) != {"capture", "review"}:
        return "missing or malformed visual evidence"
    capture = value["capture"]
    if (not isinstance(capture, dict) or set(capture) != {"schema_version", "run_id", "revision", "screens"}
            or type(capture["schema_version"]) is not int or capture["schema_version"] != SCHEMA_VERSION):
        return "unsupported visual evidence version or shape"
    if capture["run_id"] != run_id or capture["revision"] != revision or not is_digest(revision):
        return "the visual evidence belongs to another run or stale application revision"
    if not isinstance(capture["screens"], list) or (frontend and not capture["screens"]):
        return "frontend changes require running browser and screenshot evidence"
    screens = {}
    for screen in capture["screens"]:
        if problem := _screen_problem(screen):
            return problem
        if screen["id"] in screens:
            return f"duplicate visual screen id {screen['id']}"
        screens[screen["id"]] = screen["design"]
    return _review_problem(value["review"], capture, screens)
