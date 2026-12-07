"""From the answers of the three voices to one outcome per candidate (campaign dfp-binding, unit G12).

``remove`` only when all three voices say ``remove`` **and** the eligibility check passes; ``keep`` only when all three say ``keep``; everything else is
``later``, with the cause named: ``not_eligible`` (the evaluator said no, before or at the end), ``authorization_off`` (no committed yes: no external
voice was asked), ``over_budget``, ``screen`` (the content screen refused the dossier), ``tool_use`` (a voice's program did more than answer, so its answer was thrown away), ``missing_voice`` (a voice is missing, late, refused or off
schema) or ``split``. A ``keep`` where any voice set ``needs_promise`` also yields a finding for the operator; nothing else does. The code reads only
the verdict blocks: whatever else a reply said is not used. Pure functions.
"""

from __future__ import annotations

from lib.conversion_panel_record import VOICES

__all__ = ["LATER_CAUSES", "breakdown", "finding_titles", "resolve"]

LATER_CAUSES = ("not_eligible", "authorization_off", "over_budget", "screen", "tool_use", "missing_voice", "split")


def _cause(answers: dict[str, dict]) -> str | None:
    """Why the panel has no full vote (``None`` when all three voices gave a verdict)."""
    causes = {a["cause"] for a in answers.values() if a["cause"]}
    for named in ("authorization_off", "over_budget", "screen", "tool_use"):
        if named in causes:
            return named
    return "missing_voice" if causes or len(answers) < len(VOICES) else None


def resolve(rec: dict, fresh: dict[str, dict], auth_on: bool) -> dict[str, dict]:
    """``{test id: {"id", "outcome", "cause", "needs_promise"}}``; ``fresh`` is the evaluator's answer for the same tree (``{id: {"eligible"}}``)."""
    out: dict[str, dict] = {}
    for tid, cand in sorted(rec["candidates"].items()):
        answers = {a["voice"]: a for a in rec["answers"] if a["test"] == tid}
        row = {"id": cand["id"], "outcome": "later", "cause": None, "needs_promise": False}
        verdicts = {v: a["verdict"] for v, a in answers.items() if a["verdict"]}
        if not cand.get("eligible") or not fresh.get(tid, {}).get("eligible"):
            row["cause"] = "not_eligible"
        elif not auth_on:   # a screened test says so first: the permission being off must not hide that its text was never sendable
            row["cause"] = "screen" if cand.get("screen") or any(a["cause"] == "screen" for a in answers.values()) else "authorization_off"
        elif (cause := _cause(answers)) is not None:
            row["cause"] = cause
        else:
            said = {v["disposition"] for v in verdicts.values()}
            if said == {"remove"}:
                row["outcome"] = "remove"
            elif said == {"keep"}:
                row["outcome"], row["needs_promise"] = "keep", any(v["needs_promise"] for v in verdicts.values())
            else:
                row["cause"] = "split"
        out[tid] = row
    return out


def breakdown(resolved: dict[str, dict]) -> dict:
    """Counts for the gate-1 document: per outcome, and the ``later`` rows per cause."""
    later = [r for r in resolved.values() if r["outcome"] == "later"]
    return {"remove": sum(r["outcome"] == "remove" for r in resolved.values()), "keep": sum(r["outcome"] == "keep" for r in resolved.values()),
            "later": {c: sum(r["cause"] == c for r in later) for c in LATER_CAUSES}, "needs_promise": sum(r["needs_promise"] for r in resolved.values())}


def finding_titles(rec: dict, resolved: dict[str, dict]) -> list[tuple[str, str]]:
    """``(test id, finding title)`` for every kept test that a voice says protects behaviour no criterion states."""
    return [(tid, f"Panel {r['id']}: the test `{tid}` is kept, and the panel says it protects behaviour that no promise states; a promise for it is a content decision")
            for tid, r in sorted(resolved.items()) if r["outcome"] == "keep" and r["needs_promise"]]
