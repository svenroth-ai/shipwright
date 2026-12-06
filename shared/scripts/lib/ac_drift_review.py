"""The AI half of the drift check: two isolated model calls per requirement, every answer checked by code (intent pyramid U3b).

Brief ``2026-11-27-intent-pyramid`` section 5, layer D4. Code finds WHICH requirement to look at (``ac_drift``, D1); this module
asks a model what the criteria are ABOUT and whether that fits the requirement, the capability and the non-goals.

* **Call 1 (``back_translate``)** gets ONLY the criteria (id suffix and text), never the requirement's name, description or
  capability, and writes a short summary of what they require together. Seeing the requirement first would let the model read
  the criteria as if they matched it; that is the failure this check exists to catch.
* **Call 2 (``compare``)** gets that summary next to the requirement's name and description, its own capability sentence, the
  other capability sentences and the non-goals, and answers a closed shape: ``consistent`` or ``drift`` with one kind
  (``deviation``, ``scope_creep``, ``other_cap``, ``non_goal_violated``), the capability or non-goal it names, a theme and a reason.
* Each call is a fresh context (a separate process in :mod:`ac_drift_review_model`). Code validates both answers (shape, length,
  ids that exist, the rules between the fields) before anything uses them.
* **Which criteria are flagged is code's answer** (D1), never the model's: the model names a theme, not ids.

Fallback, chosen up front: a call that fails, or an answer that fails validation after ``ATTEMPTS`` tries, makes the requirement
``not_checked`` with the reason. No triage card is written for it and nothing else changes: a wrong answer here can only create
or miss a card (information, nothing is split or edited from it), so the step continues with a warning, never stops.
Criterion text is third-party-quality content: it is fenced as data and the answer is a closed shape, so an instruction hidden in
a criterion cannot become an action. Stdlib only.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

__all__ = ["ATTEMPTS", "ModelCallError", "call1_input", "call2_input", "card_fields", "parse_json", "review_fr", "validate_call1", "validate_call2"]

ATTEMPTS = 2  # one retry: a transport hiccup or a malformed answer is common enough; more would hide a prompt that does not work
KINDS = ("deviation", "scope_creep", "other_cap", "non_goal_violated")
VERDICTS = ("consistent", "drift")
SUMMARY_MIN, SUMMARY_MAX, SUMMARY_SENTENCES_MAX = 40, 2000, 8  # the SAME numbers the agent file tells the model (a test holds them equal); the longest summary seen in 235 calls was 1487 characters in 8 sentences
THEME_MAX, REASON_MAX = 120, 500
IDS_SHOWN = 12
_MARKER = re.compile(r"^\s*-?\s*(\(\w+\)\s*)?\[AC\d+\]\s*|\s*\(iterate-[^)]*\)")  # the list marker, tier tag and run-id note around a criterion
_FENCE =re.compile(r"</?\s*(criteria|requirement|own_capability|other_capabilities|non_goals|back_translation)\b[^>]*>", re.I)


class ModelCallError(RuntimeError):
    """A model call that gave no answer (not installed, timed out, exit code, API error). The message names what happened."""


def _flat(text: object) -> str:
    """One line, and no tag that looks like one of this module's own fences (a criterion cannot close the data block)."""
    return " ".join(_FENCE.sub(" ", str(text if text is not None else "")).split())


def call1_input(acs: dict[str, str]) -> str:
    """The user text of call 1: the criteria of ONE requirement as ``[ACnn] text`` lines and nothing else (no FR id, name or capability)."""
    lines = [f"[{ac_id.rsplit('.', 1)[-1]}] {_flat(_MARKER.sub(' ', text))}" for ac_id, text in acs.items()]
    return "MODE: back_translate\n<criteria>\n" + "\n".join(lines) + "\n</criteria>\n"


def call2_input(fr: str, title: str, description: str, own_cap: str | None, caps: dict[str, str], non_goals: dict[str, str], back_translation: str) -> str:
    """The user text of call 2: the requirement, the capability sentences, the non-goals and call 1's summary."""
    own = f"{own_cap}: {_flat(caps.get(own_cap, ''))}" if own_cap and own_cap in caps else "none assigned"
    others = [f"{cid}: {_flat(text)}" for cid, text in caps.items() if cid != own_cap] or ["none"]
    goals = [f"{gid}: {_flat(text)}" for gid, text in non_goals.items()] or ["none"]
    return (f"MODE: compare\n<requirement id=\"{fr}\">\nname: {_flat(title)}\ndescription: {_flat(description)}\n</requirement>\n"
            f"<own_capability>\n{own}\n</own_capability>\n<other_capabilities>\n" + "\n".join(others) + "\n</other_capabilities>\n"
            "<non_goals>\n" + "\n".join(goals) + "\n</non_goals>\n"
            f"<back_translation>\n{_flat(back_translation)}\n</back_translation>\n")


def parse_json(text: str) -> dict | None:
    """The first JSON object in a model reply (a code fence or a sentence around it is tolerated), or None."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        value = json.loads(text[start:end + 1])
    except (ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


def validate_call1(obj: dict | None) -> tuple[dict | None, str]:
    """``(clean answer, "")`` or ``(None, why not)``. The answer is exactly ``{"summary": str}``."""
    if not isinstance(obj, dict) or set(obj) != {"summary"} or not isinstance(obj["summary"], str):
        return None, 'call 1 must answer exactly {"summary": "<text>"}'
    summary = " ".join(obj["summary"].split())
    sentences = len([s for s in re.split(r"(?<=[.!?])\s+", summary) if s])
    if not SUMMARY_MIN <= len(summary) <= SUMMARY_MAX or sentences > SUMMARY_SENTENCES_MAX:
        return None, f"summary must be {SUMMARY_MIN}-{SUMMARY_MAX} characters and at most {SUMMARY_SENTENCES_MAX} sentences"
    return {"summary": summary}, ""


def validate_call2(obj: dict | None, caps: dict[str, str], non_goals: dict[str, str], own_cap: str | None) -> tuple[dict | None, str]:
    """``(clean answer, "")`` or ``(None, why not)``: the closed shape plus the rules between the fields."""
    keys = {"verdict", "kind", "cap", "non_goal", "theme", "reason"}
    if not isinstance(obj, dict) or set(obj) != keys:
        return None, "call 2 must answer exactly the keys " + ", ".join(sorted(keys))
    verdict, kind, cap, goal = obj["verdict"], obj["kind"], obj["cap"], obj["non_goal"]
    theme, reason = obj["theme"], obj["reason"]
    if not isinstance(verdict, str) or verdict not in VERDICTS or not isinstance(theme, str) or not isinstance(reason, str):
        return None, "verdict must be consistent or drift; theme and reason must be strings"
    theme, reason = " ".join(theme.split()), " ".join(reason.split())
    if len(theme) > THEME_MAX or len(reason) > REASON_MAX:
        return None, f"theme at most {THEME_MAX} and reason at most {REASON_MAX} characters"
    if verdict == "consistent":
        if kind is not None or cap is not None or goal is not None or theme:
            return None, "a consistent answer has kind, cap, non_goal null and an empty theme"
        return {"verdict": verdict, "kind": None, "cap": None, "non_goal": None, "theme": "", "reason": reason}, ""
    if not isinstance(kind, str) or kind not in KINDS or not theme or not reason:
        return None, "a drift answer needs a kind from " + ", ".join(KINDS) + ", a theme and a reason"
    if cap is not None and (not isinstance(cap, str) or cap not in caps or cap == own_cap):
        return None, "cap must be a capability id from the input other than the requirement's own, or null"
    if goal is not None and (not isinstance(goal, str) or goal not in non_goals):
        return None, "non_goal must be a non-goal id from the input, or null"
    if (kind == "other_cap") != (cap is not None) or (kind == "non_goal_violated") != (goal is not None):
        return None, "cap is set exactly for kind other_cap, non_goal exactly for kind non_goal_violated"
    return {"verdict": verdict, "kind": kind, "cap": cap, "non_goal": goal, "theme": theme, "reason": reason}, ""


Reply = Callable[[str], Any]  # user text -> reply text, or {"text": str, "meta": dict}; raises ModelCallError


def _ask(run_model: Reply, name: str, user: str, validate: Callable[[dict | None], tuple[dict | None, str]], log: list[dict]) -> tuple[dict | None, str]:
    why = "no attempt"
    for attempt in range(1, ATTEMPTS + 1):
        entry: dict[str, Any] = {"call": name, "attempt": attempt}
        log.append(entry)
        try:
            reply = run_model(user)
        except ModelCallError as exc:
            entry["error"] = why = str(exc)[:200]
            continue
        text = reply["text"] if isinstance(reply, dict) else reply
        entry.update(reply.get("meta", {}) if isinstance(reply, dict) else {})
        clean, problem = validate(parse_json(text) if isinstance(text, str) else None)
        if clean is not None:
            entry["valid"] = True
            return clean, ""
        entry["valid"], entry["error"] = False, problem
        why = f"invalid answer: {problem}"
    return None, why


def review_fr(fr: str, catalog: dict, intent: dict, run_model: Reply, flagged: list[str] | None = None) -> dict:
    """Both calls for ``fr``. ``catalog``: ``acs``, ``titles``, ``fr_text``. ``intent``: ``caps``, ``fr_caps``, ``non_goals`` (id -> text).

    Never raises. ``status`` is ``checked`` (``verdict`` set) or ``not_checked`` (``reason``); ``calls`` is the log of every attempt."""
    acs = {i: t for i, t in catalog["acs"].items() if i.rsplit(".AC", 1)[0] == fr}
    caps, non_goals, own_cap = intent.get("caps") or {}, intent.get("non_goals") or {}, (intent.get("fr_caps") or {}).get(fr)
    result: dict[str, Any] = {"fr": fr, "status": "not_checked", "verdict": None, "own_cap": own_cap, "flagged": list(flagged or []), "calls": []}
    if not acs:
        return {**result, "reason": "the requirement has no criteria"}
    one, why = _ask(run_model, "call1", call1_input(acs), validate_call1, result["calls"])
    if one is None:
        return {**result, "reason": f"call 1: {why}"}
    result["back_translation"] = one["summary"]
    user2 = call2_input(fr, catalog["titles"].get(fr, ""), (catalog.get("fr_text") or {}).get(fr, ""), own_cap, caps, non_goals, one["summary"])
    two, why = _ask(run_model, "call2", user2, lambda o: validate_call2(o, caps, non_goals, own_cap), result["calls"])
    if two is None:
        return {**result, "reason": f"call 2: {why}"}
    return {**result, **two, "status": "checked"}


def card_fields(result: dict, title: str, description: str, caps: dict[str, str]) -> dict | None:
    """The triage card for a ``drift`` result, or None (consistent, or not checked). Information, never a verdict."""
    if result.get("status") != "checked" or result.get("verdict") != "drift":
        return None
    fr, ids = result["fr"], [i.rsplit(".", 1)[-1] for i in result["flagged"]]
    shown = ", ".join(ids[:IDS_SHOWN]) + (f" and {len(ids) - IDS_SHOWN} more" if len(ids) > IDS_SHOWN else "") if ids else "none (the code check did not flag single criteria)"
    cap = result["cap"] or result["own_cap"]
    cap_line = f"{cap}: {_flat(caps.get(cap, ''))}" if cap and cap in caps else "not assigned"
    detail = "\n".join([
        "Information, not a verdict: nothing was changed and nothing is split or edited from this card.",
        f"Requirement: {fr} {_flat(title)}",
        f"Kind: {result['kind']}" + (f" ({result['non_goal']})" if result["non_goal"] else ""),
        f"Theme the criteria seem to be about: {result['theme']}",
        f"Why: {result['reason']}",
        *([f"Second, independent reading of the same criteria: {result['second_theme']}"] if result.get("second_theme") else []),
        f"Criteria flagged by the code check: {shown}",
        f"{'Capability they seem to belong to' if result['cap'] else 'Capability of the requirement'}: {cap_line}",
        f"What the criteria say together (written by a model that saw only the criteria): {result['back_translation']}",
        f"What the requirement says: {_flat(description)[:1500]}",
    ])
    return {"source": "drift", "severity": "low", "kind": "maintenance", "title": f"{fr}: acceptance criteria talk about another subject ({result['theme']})"[:200],
            "detail": detail[:6000], "dedup_key": f"drift:{fr}:ac-theme", "fr_id": fr}
