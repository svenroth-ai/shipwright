"""The test section of a conversion campaign's final report (campaign dfp-binding, unit G13): counts before and after, every removal the review proposed and
what became of it, what was kept, and who approved each change of a frozen file. ``section`` is pure; ``tools/conversion_wave_final_tests`` gathers the facts.

An undone removal is shown as such, never as a removal; a test left for later carries its reason, and one left although it still qualified is marked.
"""

from __future__ import annotations

__all__ = ["section"]

_CLASSES = (("bound", "carries a rule marker"), ("gate_or_hook", "tests a gate or hook"), ("uncertain", "use cannot be read from the code"),
            ("module_anchored", "next to a marked test"), ("candidate", "placed by no rule"), ("orphan", "its code is gone"))
_KEPT = {"keep": "kept", "later": "left for later"}


def _unbound(counts: dict) -> tuple[int, int]:
    bound = counts["classes"]["bound"] - counts["covered_but_skipped"]
    return bound, counts["tests"] - bound


def _outcome(row: dict, problems: list[str]) -> str:
    """The words for one proposed removal; contradictions between the record and the tree are problems."""
    where = f"{row['row']} (unit {row['unit']})"
    if row["status"] is None:
        problems.append(f"{where}: the review proposed this removal but the loop holds no unit for it")
        return "no unit found"
    if row["status"] != "merged":
        return f"not done: the unit is {row['status']}" + (" and was released" if row["released"] else "")
    rec = row["recorded"]
    if not isinstance(rec, dict) or rec.get("outcome") not in ("removed", "later") or rec.get("test") != row["test"]:
        problems.append(f"{where}: merged without a readable row naming its test (removed/{row['row']}.json)")
        return "unknown"
    note = " ".join(str(rec.get("note") or "").split())[:200].replace("|", "/").replace("`", "'")
    if rec["outcome"] == "later":
        if row["absent_at_merge"] and not row.get("absent_before"):
            problems.append(f"{where}: recorded as left for later, but the test was not there after the merge")
        mark = " (it still qualified: the unit gave up)" if rec.get("cause") == "runner_gave_up" else ""
        return f"left for later{mark}: {note}"
    if not row["absent_at_merge"]:
        problems.append(f"{where}: recorded as removed, but the test was still there after the merge")
        return "recorded as removed, still there"
    if row.get("absent_before"):
        problems.append(f"{where}: recorded as removed, but the test was already gone before this unit's merge")
        return "not removed by this unit: it was already gone"
    return "undone: the test is back" if row["present_now"] else "removed"


def section(facts: dict) -> tuple[list[str], list[str]]:
    """``(lines, problems)`` for ``conversion_final.render``."""
    problems: list[str] = list(facts.get("problems") or [])
    out: list[str] = []
    if facts.get("not_run"):
        out += ["", "## Tests", "", "The review of unbound tests did not run: it removed no test."]
    elif facts.get("ran"):
        words = [(r, _outcome(r, problems)) for r in facts["removals"]]
        gone = sum(w == "removed" for _r, w in words)
        undone = sum(w.startswith("undone") for _r, w in words)
        later = sum(w.startswith("left for later") or w.startswith("not done") for _r, w in words) + sum(k["outcome"] == "later" for k in facts["kept"])
        out += ["", "## Tests", ""]
        before, after = facts.get("before"), facts.get("after")
        if before and after:
            b_bound, b_unbound = _unbound(before["counts"])
            a_bound, a_unbound = _unbound(after["counts"])
            out += [f"Before: the plugin's tests at {before['commit'][:9]}. After: at {after['commit'][:9]}.", "", "| | Before | After |", "|---|---|---|",
                    f"| tests | {before['counts']['tests']} | {after['counts']['tests']} |", f"| bound to a rule | {b_bound} | {a_bound} |",
                    f"| not bound to a rule | {b_unbound} | {a_unbound} |"]
            out += [f"| of all: {words_} | {before['counts']['classes'][c]} | {after['counts']['classes'][c]} |" for c, words_ in _CLASSES]
            out += [""]
        out += [f"Removed: {gone}. Left for later: {later}. Undone after removal: {undone}."]
        if words:
            out += ["", "| Test the review proposed to remove | What happened | Pull request |", "|---|---|---|",
                    *[f"| {r['row']}: `{r['test']}` | {w} | {r['pr']} |" for r, w in words]]
        if facts["kept"]:
            out += ["", "Tests the review did not propose to remove:",
                    *[f"- `{k['test']}`: {_KEPT.get(k['outcome'], k['outcome'])} ({k['cause']})" for k in facts["kept"]]]
        problems += [f"after the removals no running test exercises {m}" for m in facts.get("lonely") or []]
    problems += [f"a test of the plugin is gone and no approved removal explains it: {t}" for t in facts.get("unexplained") or []]
    if facts.get("replaced"):
        if not (facts.get("not_run") or facts.get("ran")):
            out += ["", "## Tests"]   # a campaign without the review still reports what moved or was retired, under its own heading
        out += ["", "Tests that moved, were replaced or were retired during the conversion (a retirement was approved at gate 1):", *[f"- `{t.rsplit(' (', 1)[0]}` ({t.rsplit(' (', 1)[1]}" for t in facts["replaced"]]]
    if facts.get("deltas"):
        out += ["", "## Changes of frozen files", "", "Each approved change with what approved it (lines marked EXCEPTION first):",
                *[f"- {line}" for line in facts["deltas"]]]
    return out, problems
