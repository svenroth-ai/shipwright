"""The one eligibility evaluator for removing a test (campaign dfp-binding, unit G12; shared with the wave unit G13).

``evaluate(definition, view)`` works the class of every test out again from the source of ``view`` (never from a stored ``binding.json``: a stale or
edited file proves nothing) and says, for each ``candidate``, whether removing it is allowed. A test is **eligible** only when all of these hold:

1. its class is ``candidate`` (the rules of ``conversion_binding``; a marked test, a gate or hook test, an orphan and anything in doubt never is one);
2. no workflow, conftest or scenario index names its file, its module or its id;
3. it is not in the freeze test's ``REQUIRED`` set, not pinned by a ``golden.lock.json`` and not locked by a ``promise.lock.json`` (the latter two are read
   when they exist: the conversion's own lock units come later, and the wave unit runs this check again on the merge tree);
4. it is not the last test of any plugin module it reaches: after the removal each such module keeps another test that is not statically skipped
   (candidates already accepted in this pass count as removed, so two removals cannot empty one module between them);
5. its own source gives no reason to doubt (``conversion_eligibility_source``: a read relative to ``__file__``, a generic project file, a glob over source
   files, an imported decorator on an unmarked test).

A time-out or an unparsable test file makes every test ineligible, never eligible. ``evaluate`` reads and parses only; it imports and runs nothing.
Returns plain data: ``{"candidates": {id: {"eligible", "reasons", "file"}}, "counts", "timed_out"}``; ``binding`` holds the analysis it worked from.
"""

from __future__ import annotations

import posixpath

from lib.conversion_binding import analyse
from lib.conversion_binding_modules import Index
from lib.conversion_eligibility_source import frozen_files, locked_tests, named_by, naming_texts, source_doubts

__all__ = ["evaluate", "reaching"]


def reaching(rows: list[dict], idx: Index) -> dict[str, set[str]]:
    """``{plugin module: ids of the tests that exercise it and still run}``: a test that is skipped (for good, on some hosts, or in a way the scan cannot read) is not counted as exercising the module, an orphan is no test."""
    by_module: dict[str, set[str]] = {}
    reach_of: dict[str, set[str]] = {}
    for row in rows:
        if row["class"] == "orphan" or row["skip"] in ("static", "conditional", "unreadable"):
            continue
        f = row["file"]
        if f not in reach_of:
            reach_of[f] = set(idx.reach(f)["plugin"]) if idx.scan(f) is not None and idx.scan(f).ok else set()
        for m in reach_of[f]:
            by_module.setdefault(m, set()).add(row["id"])
    return by_module


def evaluate(definition: dict, view, orphans=(), time_bound: float = 120.0, pinned=(), only: str | None = None, **kw) -> dict:
    """The eligibility of every candidate of ``definition``'s plugin in ``view`` (see the module text). ``pinned``: the test files T0's ``pins.json`` records as pinning the skill prose.
    ``only`` (G13, the merge tree): judge that one test alone, with no other candidate assumed gone, so two removal units merged in either order each see the tree as it is."""
    idx = Index(view, definition["plugin_root"], definition["test_roots"])
    data = analyse(definition, view, orphans=orphans, time_bound=time_bound, index=idx, **kw)
    rows = data["tests"]
    files = sorted(idx.files)
    frozen, locked, texts = frozen_files(view, files), locked_tests(view, files), naming_texts(view, files)
    by_module = reaching(rows, idx)
    pinned_set = set(pinned)
    gone: set[str] = set()   # candidates accepted so far in this pass: they count as removed for the later ones
    out: dict[str, dict] = {}
    for row in sorted((r for r in rows if r["class"] == "candidate" and only in (None, r["id"])), key=lambda r: r["id"]):
        tid, f = row["id"], row["file"]
        reasons: list[str] = []
        if data["timed_out"]:
            reasons.append("the analysis ran out of time")
        if f in frozen or any(posixpath.dirname(f) == posixpath.dirname(x) and posixpath.basename(x) == "golden.lock.json" for x in frozen):
            reasons.append("a frozen file (freeze test, golden lock or promise lock)")
        if f in pinned_set:
            reasons.append("pins the skill prose (pins.json): its removal is a prose decision, not a panel one")
        if tid in locked:
            reasons.append("locked by a promise lock")
        named = named_by(texts, tid)
        if named:
            reasons.append("named by " + ", ".join(named[:3]) + (" and others" if len(named) > 3 else ""))
        sc = idx.scan(f)
        if sc is not None and sc.ok:
            lonely = sorted(m for m in idx.reach(f)["plugin"] if not (by_module.get(m, set()) - gone - {tid}))
            if lonely:
                reasons.append("the last test of " + ", ".join(posixpath.basename(m) for m in lonely[:3]) + (" and others" if len(lonely) > 3 else ""))
        reasons += source_doubts(view.read(f), tid, bool(row["covers"] or row["scenarios"] or row.get("dead_covers")))
        out[tid] = {"eligible": not reasons, "reasons": reasons, "file": f}
        if not reasons:
            gone.add(tid)
    return {"candidates": out, "counts": {"candidates": len(out), "eligible": sum(v["eligible"] for v in out.values())},
            "timed_out": data["timed_out"], "binding_counts": data["counts"], "version": data["version"], "tests": rows}
