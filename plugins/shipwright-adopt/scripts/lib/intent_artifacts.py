"""What adopt writes about intent (campaign intent-pyramid, U5): plan first, write after the spec.

Two calls bracket the spec write in ``generate_adoption_artifacts``:

1. :func:`plan_intent` (after the FR ids exist, before the spec is written) turns the
   enrichment's ``intent`` block into an ``intent.md`` document and stamps each feature
   with its ``capability`` id, so the FR table gets its ``Capability`` column and the
   spec its ``## Scenario paths`` table (both AI-owned, both on the spec side).
2. :func:`finish_intent` (after the spec) writes ``intent.md``, the "is it meant to be
   like this?" questions and the element counts in ``derived-catalogue.json``.

**Everything lands as ``assumption``.** Adopt derives what the code does; whether that is
what is wanted is a human decision made later in the confirmation dialogs, so this module
never writes ``confirmed`` and never writes ``.shipwright/intent-confirmations.d/``.
**An existing ``intent.md`` is never rewritten:** it may hold confirmed elements, whose text
and status only the confirmation and change flows may touch. A re-adopt then reuses its ids
(matched by capability name and scenario text) for the column and the paths, and writes no
file.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:  # tool context: lib/ is on sys.path
    from intent_enrichment import INTENT_REL, normalize, shared_intent_parser
except ImportError:  # test / package context
    from lib.intent_enrichment import INTENT_REL, normalize, shared_intent_parser  # type: ignore[no-redef]

QUESTIONS_REL = ".shipwright/adopt/intent-questions.json"
CATALOGUE_REL = ".shipwright/adopt/derived-catalogue.json"
CAVEAT = ("Derived from code: this is what exists, not what is wanted. Every element is an assumption "
          "until a person confirms it in the confirmation dialogs.")
NOTE = ("Snapshot taken at adoption. Ask only the elements still marked assumption in intent.md "
        "now; `questions_for` in intent_artifacts.py derives the same list from the file.")
#: Labels are the registry words of ``shared/scripts/lib/intent_labels.py`` (accept / edit / reject).
OPTIONS = ("Yes, intended", "Is so, should be different", "Don't know, stays an assumption")
_ASK = {
    "intent": "From the code, the product looks like this: “{text}”. Is it meant to be like this?",
    "non_goals": "The code does not try to do this: “{text}”. Should it stay that way?",
    "capabilities": "The code lets a user do this: “{text}”. Is it meant to be like this?",
    "scenarios": "The code supports this way of using it: “{text}”. Is it meant to be like this?",
}
_SECTIONS = ("intent", "non_goals", "capabilities", "scenarios")
_PREFIX = {"intent": "INT", "non_goals": "NG", "capabilities": "CAP", "scenarios": "SCN"}


@dataclass
class IntentPlan:
    status: str = "none"          # none | planned | preserved_existing | unreadable_existing
    doc: dict | None = None
    paths: list[tuple[str, list[str]]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    assigned: int = 0
    unassigned: int = 0


def _route_key(route: str) -> str:
    return "/" if route == "/" else route.rstrip("/")


def _fresh_doc(product: str, block: dict) -> dict:
    doc: dict[str, Any] = {"intent_version": 1, "product": normalize(product), **{k: [] for k in _SECTIONS}}
    for key in _SECTIONS:
        for n, item in enumerate(block.get(key, []), start=1):
            element = {"id": f"{_PREFIX[key]}-{n:02d}", "status": "assumption",
                       "text": normalize(item if isinstance(item, str) else item["text"])}
            if key == "capabilities":
                element["name"] = normalize(item["name"])
            doc[key].append(element)
    return doc


def plan_intent(project_root: Path, project_name: str, block: Any, features: list[dict[str, Any]]) -> IntentPlan:
    """Build the plan and set ``capability`` on every feature (``""`` = no capability). ``block`` None = nothing to do."""
    plan = IntentPlan()
    if not block:
        plan.warnings.append("no `intent` block in enrichment.json: intent.md, the Capability column and the scenario paths were not written")
        return plan
    existing = Path(project_root) / INTENT_REL
    if existing.is_file():
        try:
            plan.doc = shared_intent_parser().parse_intent(existing.read_text(encoding="utf-8"))
        except ValueError as exc:
            plan.status = "unreadable_existing"
            plan.warnings.append(f"existing intent.md does not parse, left untouched and no Capability column written: {exc}")
            return plan
        plan.status = "preserved_existing"
    else:
        plan.status, plan.doc = "planned", _fresh_doc(project_name, block)

    cap_ids = {normalize(c["name"]).casefold(): c["id"] for c in plan.doc["capabilities"]}
    scn_ids = {normalize(s["text"]).casefold(): s["id"] for s in plan.doc["scenarios"]}
    by_route = {_route_key(k): f for f in features for k in (f.get("route"), f.get("url")) if k}
    for f in features:
        f["capability"] = ""
    for cap in block.get("capabilities", []):
        cap_id = cap_ids.get(normalize(cap["name"]).casefold())
        if cap_id is None:
            plan.warnings.append(f"capability {cap['name']!r} is not in the existing intent.md: its features stay unassigned")
            continue
        for route in cap.get("routes", []):
            feat = by_route.get(_route_key(route))
            if feat is None:
                plan.warnings.append(f"capability {cap['name']!r}: no feature has the route {route!r}")
            elif feat["capability"]:
                plan.warnings.append(f"route {route!r} is claimed by two capabilities ({feat['capability']} kept, {cap_id} ignored)")
            else:
                feat["capability"] = cap_id
    for scn in block.get("scenarios", []):
        scn_id = scn_ids.get(normalize(scn["text"]).casefold())
        frs = [by_route[k]["fr_id"] for r in scn["routes"] if (k := _route_key(r)) in by_route]
        if scn_id is None:
            plan.warnings.append(f"scenario {normalize(scn['text'])[:50]!r} is not in the existing intent.md: no path written")
        elif frs:
            plan.paths.append((scn_id, list(dict.fromkeys(frs))))
        else:
            plan.warnings.append(f"scenario {scn_id} names no route that has a feature: it has no path")
    plan.assigned = sum(1 for f in features if f["capability"])
    plan.unassigned = len(features) - plan.assigned
    if plan.unassigned:
        plan.warnings.append(f"{plan.unassigned} requirement(s) name no capability (audit group P, P1): list their routes under a capability")
    return plan


def questions_for(doc: dict) -> list[dict[str, Any]]:
    """One plain question per element that is not confirmed yet, in file order."""
    out = []
    for key in _SECTIONS:
        for el in doc[key]:
            if el["status"] == "confirmed":
                continue
            out.append({"element": el["id"], "group": key, "text": el["text"],
                        "question": _ASK[key].format(text=el["text"]), "options": list(OPTIONS)})
    return out


def _counts(doc: dict) -> dict[str, int]:
    elements = [el for key in _SECTIONS for el in doc[key]]
    confirmed = sum(1 for el in elements if el["status"] == "confirmed")
    return {"elements": len(elements), "confirmed": confirmed, "assumption": len(elements) - confirmed}


def finish_intent(project_root: Path, plan: IntentPlan) -> dict[str, Any]:
    """Write what the plan decided (after the spec) and return the report for the handoff banner."""
    report: dict[str, Any] = {"status": plan.status, "warnings": plan.warnings}
    if plan.doc is None:
        return report
    root = Path(project_root)
    if plan.status == "planned":
        target = root / INTENT_REL
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(shared_intent_parser().format_intent(plan.doc).encode("utf-8"))
        report["path"] = INTENT_REL
    counts = _counts(plan.doc)
    questions = questions_for(plan.doc)
    out = root / QUESTIONS_REL
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"schema_version": 1, "caveat": CAVEAT, "note": NOTE, "questions": questions, "unmatched": plan.warnings}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    catalogue = root / CATALOGUE_REL
    if catalogue.is_file():  # the counts ride beside the requirement counts; the reader ignores keys it does not know
        doc = json.loads(catalogue.read_text(encoding="utf-8"))
        doc["intent"] = {**counts, "caveat": CAVEAT}
        catalogue.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    report.update(counts, questions=len(questions), questions_path=QUESTIONS_REL,
                  assigned_frs=plan.assigned, unassigned_frs=plan.unassigned, scenario_paths=len(plan.paths))
    return report


__all__ = ["CAVEAT", "IntentPlan", "finish_intent", "plan_intent", "questions_for"]
