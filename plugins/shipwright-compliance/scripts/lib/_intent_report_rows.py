"""Per-scenario and per-capability rows of the intent report (intent pyramid U6b): the counts, by code.

Split out of ``intent_report`` (a module stays under its size limit); the definitions are in its
docstring. A pure function of the parsed ``intent.md`` and the RTM rows.
"""

from __future__ import annotations

from ._rtm_capability_view import _UNASSIGNED


def scenarios(doc: dict, rows) -> list[dict]:
    members: dict[str, list] = {}
    for r in rows:
        for scn in r.scenarios:
            members.setdefault(scn, []).append(r)
    out = []
    for scn in doc["scenarios"]:
        path = members.get(scn["id"], [])
        out.append({
            "id": scn["id"], "text": scn["text"], "declared_status": scn["status"],
            "frs": [r.req.id for r in path],
            "capabilities": sorted({r.capability for r in path if r.capability != _UNASSIGNED}),
            "proven": bool(path) and all(r.ok for r in path),
            "blocking": [r.req.id for r in path if not r.ok],
        })
    return out


def _status_token(status: str) -> str:
    """The RTM status without the markdown link an open finding carries (``Open finding -> [..](..)``)."""
    return status.split(" →", 1)[0].strip()


def capabilities(doc: dict, rows, scenarios: list[dict]) -> list[dict]:
    out = []
    for cap in doc["capabilities"]:
        frs = [r for r in rows if r.capability == cap["id"]]
        through = [s for s in scenarios if cap["id"] in s["capabilities"]]
        gaps = [{"kind": "fr", "id": r.req.id, "detail": _status_token(r.status)} for r in frs if not r.ok]
        gaps += [{"kind": "scenario", "id": s["id"], "detail": "not every requirement on its path is tested"}
                 for s in through if not s["proven"]]
        if not through:
            gaps.append({"kind": "no_scenario", "id": cap["id"], "detail": "no key scenario passes through it"})
        out.append({
            "id": cap["id"], "name": cap.get("name", ""), "text": cap["text"], "declared_status": cap["status"],
            "frs_total": len(frs), "frs_tested": sum(r.ok for r in frs),
            "scenarios_total": len(through), "scenarios_proven": sum(s["proven"] for s in through),
            "open_gaps": len(gaps), "gaps": gaps,
        })
    return out


__all__ = ["capabilities", "scenarios"]
