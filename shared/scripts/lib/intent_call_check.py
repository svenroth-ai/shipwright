"""Whole-call checks of the confirmation recorder (campaign intent-pyramid, U2b-2 review rounds).

A dialog shows all the questions of one AskUserQuestion call at once, and the harness response may carry more than the answers.
Three things therefore spoil a record that looked clean on its own: a neighbouring question that is not a recomputed confirmation
question (reframing prose can sit there), a response that holds a key, an annotation or a question list the recorder cannot
explain, and two records of one call that answer for the same element. Each yields a reason that names it; the record is kept, unverified.
"""

from __future__ import annotations

from lib.intent_recompute import has_free_notes

#: The shape settled in U2a1 (``questions`` with previews stripped, ``answers``, ``annotations``); any other key is unexplained.
RESPONSE_KEYS = ("answers", "questions", "annotations")


def neighbour_problem(questions: list, problems: dict[int, str | None], index: int) -> str | None:
    """Why ANOTHER question of the same call spoils this one (``problems`` holds the recompute problem of every confirmation question)."""
    for i, other in enumerate(questions):
        if i == index:
            continue
        if not isinstance(other, dict) or i not in problems:
            return f"question {i + 1} of the same call is not a recomputed confirmation question"
        if problems[i]:
            return f"question {i + 1} of the same call does not recompute"
        if has_free_notes(other):      # defence in depth: assistant-written lines next to a question may colour how it is read
            return f"question {i + 1} of the same call carries assistant-written information lines"
    return None


def _shape(q: object) -> tuple:
    if not isinstance(q, dict):
        return (repr(q),)
    opts = q.get("options") if isinstance(q.get("options"), list) else []
    return (q.get("question"), q.get("header"), q.get("multiSelect"),
            tuple((o.get("label"), o.get("description")) if isinstance(o, dict) else repr(o) for o in opts))


def response_problem(tool_input: dict, tool_response: dict) -> str | None:
    """What in the tool response cannot be explained, for every record of the call: an unknown key, an annotation note or field (a
    free note next to a bare "Accept" could change what the answer means; a preview echo is unexplained too), an annotation of a
    question that was not asked, or a question list that differs from the one asked."""
    extra = sorted(str(k) for k in tool_response if k not in RESPONSE_KEYS)
    if extra:
        return f"the tool response holds an unexpected key: {', '.join(extra)}"
    notes = tool_response.get("annotations")
    if notes is not None and not isinstance(notes, dict):
        return "the tool response annotations are not an object"
    asked = [q.get("question") for q in tool_input.get("questions") or [] if isinstance(q, dict)]
    for text, note in (notes or {}).items():      # the whole call: a note on ANY question can recolour the others
        if text not in asked:
            return f"the tool response annotates a question that was not asked ({str(text)[:40]!r})"
        if not isinstance(note, dict):
            return f"the annotation of question {asked.index(text) + 1} is not an object"
        for key, value in note.items():
            if key != "notes" or value not in (None, ""):
                return f"the annotation of question {asked.index(text) + 1} holds {key}: a note, preview echo or unknown field next to the answer"
    echoed = tool_response.get("questions")
    if echoed is not None and not isinstance(echoed, list):
        return "the tool response questions are not a list"
    if echoed:       # an empty list is "not echoed"
        if [_shape(q) for q in echoed] != [_shape(q) for q in tool_input.get("questions") or []]:
            return "the tool response questions differ from the questions asked"
    return None


def mark_contradictions(records: list[dict]) -> list[dict]:
    """Records of one call that name the same element answer it more than once (a German and an English group, a group and a change
    question): each of them is unverified, because the human cannot be told to have meant one of them."""
    seen: dict[str, int] = {}
    for rec in records:
        for eid in {e["id"] for e in rec["elements"]}:
            seen[eid] = seen.get(eid, 0) + 1
    out = []
    for rec in records:
        twice = sorted(e for e in {e["id"] for e in rec["elements"]} if seen[e] > 1)
        note = f"contradictory answers in one call for {', '.join(twice)}"
        out.append({**rec, "verified": False, "verify_note": "; ".join(filter(None, [rec["verify_note"], note]))} if twice else rec)
    return out
