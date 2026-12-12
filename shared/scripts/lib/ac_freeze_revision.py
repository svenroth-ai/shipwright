"""Decisions for replacing a frozen acceptance-criterion declaration."""
from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

from lib.ac_drift_review import ModelCallError
from lib.ac_drift_review_model import make_runner
from lib.ac_hold import load_key, question_sha, signature_ok

_REVIEW = """Compare the two acceptance criteria supplied as data. Are their preconditions,
trigger, outcomes, exceptions and constraints exactly equivalent? Do not infer missing
obligations. Use uncertain if the old text is ambiguous. Return only a JSON object with
verdict (equivalent, changed or uncertain) and reason (one short nonempty sentence)."""


def review_shape(old: str, new: str) -> str:
    """Return the reason from a fresh, tool-free review of this exact pair, or refuse."""
    try:
        reply = make_runner(_REVIEW, timeout=60)(json.dumps({"old_text": old, "new_text": new}, ensure_ascii=False))
        review = json.loads(reply["text"])
    except (ModelCallError, ValueError, KeyError, TypeError) as exc:
        raise ValueError("the independent wording review was unavailable or unusable; ask the operator") from exc
    if (not isinstance(review, dict) or set(review) != {"verdict", "reason"}
            or review["verdict"] != "equivalent" or not isinstance(review["reason"], str)
            or not review["reason"].strip() or len(review["reason"]) > 500):
        raise ValueError("the independent review did not confirm unchanged behaviour; ask the operator")
    return review["reason"].strip()


def replacement_question(root: str, run_id: str, raw: bytes, current: dict, items: list[dict]) -> dict:
    """Bind approval to this project, run instance, history and replacement."""
    scope = sha256(str(Path(root).resolve()).encode("utf-8") + b"\0" + raw).hexdigest()
    promise = {"seq": current["seq"], "old": current["items"], "new": items}
    options = {"1": {"choice": "yes"}, "2": {"choice": "no"}}
    kind = "replace-frozen"
    return {"item": 0, "kind": kind, "promise": promise, "options": options,
            "question": "Replace the frozen promises with the proposed ones? 1 Yes. 2 No.",
            "question_sha256": question_sha(f"{run_id}@{scope}", 0, kind, promise, options)}


def replacement_approved(question: dict, payload: object) -> bool:
    answers = payload.get("answers") if isinstance(payload, dict) else None
    if not isinstance(answers, list):
        return False
    key = load_key()
    return any(isinstance(a, dict) and a.get("item") == 0 and a.get("choice") == "yes" and a.get("text") == ""
               and a.get("question_sha256") == question["question_sha256"] and signature_ok(key, a) for a in answers)
