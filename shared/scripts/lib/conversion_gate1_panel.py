"""The panel section of the gate-1 document (campaign dfp-binding, unit G12): what three reviewers said about the tests no rule places.

Read-only information for the operator, drawn from the sealed ``panel.json`` the panel unit left. It asks nothing: test rows are never put to the
operator (the operator judges content, not tests); only a kept test that needs a new promise became a finding, listed in the findings section. Plain
words; the terms it uses are explained in the glossary. Pure.
"""

from __future__ import annotations

from lib.conversion_panel_resolve import LATER_CAUSES, breakdown

__all__ = ["section"]

_SHOWN = 12
_CAUSE_WORDS = {
    "not_eligible": "a check says the test must stay (a frozen file, the last test of some code, named by a workflow, or in doubt)",
    "authorization_off": "no recorded permission to send the test to the outside reviewers",
    "over_budget": "the call budget was used up",
    "screen": "the secret screen refused to send the test",
    "tool_use": "a reviewer's program tried to do more than answer, so its answer was thrown away",
    "missing_voice": "a reviewer did not answer, answered late, was refused or answered outside the format",
    "split": "the three reviewers did not all say remove or all say keep",
}


def section(panel: dict | None, applies: bool) -> list[str]:
    """Section lines (``## 7a``), or a short note when the panel did not run or did not exist for this campaign."""
    head = ["## 7a. The panel for tests no rule places", ""]
    if not applies:
        return head + ["The panel did not exist when this campaign started; nothing below applies, and no test is proposed for removal.", ""]
    if not panel:
        return head + ["The panel was not run (its unit did not finish). Nothing below applies, and no test is proposed for removal.", ""]
    resolved = panel.get("resolved", {})
    counts = breakdown(resolved)
    auth = panel.get("authorization") or {}
    out = head + ["Read only, nothing to answer. Tests that no rule places (they claim no promise, guard no gate, and reach no code a promise test reaches) were put to three reviewers, "
                  "one at a time and each once. A test is proposed for removal only when all three say remove and the checks pass again later; every other case leaves it in place."]
    out += ["", f"- {len(resolved)} test(s) were put to the panel.", f"- {counts['remove']} proposed for removal (all three agree; the removal itself waits for a second check on the merged code).",
            f"- {counts['keep']} to keep (all three agree), {counts['needs_promise']} of them with a finding because the test protects behaviour no promise states.",
            f"- {sum(counts['later'].values())} left in place for now:"]
    out += [f"  - {n} because {_CAUSE_WORDS[c]}" for c in LATER_CAUSES if (n := counts["later"][c])]
    out += ["", ("Outside reviewers: allowed" + (f" by {auth['confirmed_by']}, at most {auth.get('call_budget')} calls." if auth.get("confirmed_by") else ".")) if auth.get("on")
            else f"Outside reviewers: off ({auth.get('why') or 'not asked'}); every test therefore stays."]
    removals = sorted((r["id"], t) for t, r in resolved.items() if r["outcome"] == "remove")
    if removals:
        out += ["", "Proposed for removal: " + ", ".join(f"{i} ({t})" for i, t in removals[:_SHOWN]) + (f" and {len(removals) - _SHOWN} more" if len(removals) > _SHOWN else "") + "."]
    return out + [""]
