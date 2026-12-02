"""I11 - acceptance criteria that drift away from their requirement (intent pyramid U3a; advisory, sweep only, never red).

The code layers of the drift check (brief 2026-11-27-intent-pyramid, section 5), read from ``shared/scripts/lib/ac_drift.py`` and
``ac_drift_fit.py``:

* **D1** routes an FR whose criteria show a term burst the FR's own name and description never use, AND sit in a tight group
  that does not match them (>= 6 flagged and >= 25 %; every threshold in ``shared/config/ac_drift.json``);
* **D3** makes it ONE finding per FR: an FR that I10 (can still be split) names as well is reported once, with both evidences;
* **D2** (per criterion, nearest other FR / CAP / non-goal) only attaches to an FR that is already routed; the rest is a count.
  The CAP and non-goal parts need ``intent.md`` and the ``Capability`` column; without them they say "not applicable".

Information, never a verdict: no AI call, no ``fail``. A sibling of ``group_i`` (size limit); returns ``(status, detail)``.
"""

from __future__ import annotations

from pathlib import Path

from scripts.audit.audit_adapters import load_shared_lib

_PREVIEW_CAP = 5
_ACS_CAP = 6
_CAP_NA = {
    "none": "CAP and non-goal fit not applicable: no .shipwright/planning/intent.md",
    "unparsed": "CAP and non-goal fit not applicable: intent.md does not parse (see P0)",
    "partial": "CAP fit not applicable: no capabilities or no Capability column yet (non-goal fit applied)",
    "full": "",
}


def _intent_inputs(project_root: Path, parser) -> tuple[str, dict | None, dict | None, list | None]:
    """``(state, caps, fr_caps, non_goals)``: state is none / unparsed / partial (non-goals only) / full."""
    try:
        doc = parser.read_intent(project_root)
    except (ValueError, OSError):
        return "unparsed", None, None, None
    if doc is None:
        return "none", None, None, None
    from scripts.audit import group_p  # lazy: a fault in group P must not take Group I down at import
    non_goals = [el["text"] for el in doc["non_goals"]]  # needs neither capabilities nor the column
    live, _retired, _rows = group_p._read_specs(project_root)
    caps = {el["id"]: el["text"] for el in doc["capabilities"]}
    column_exists = any(named for cells in live.values() for _cell, named in cells)
    if not caps or not column_exists:
        return "partial", None, None, non_goals
    frs_of, _bad = group_p._assign(live, set(caps), column_exists)
    return "full", caps, {fr: cap for cap, frs in frs_of.items() for fr in frs}, non_goals


def _line(route: dict, evidence: dict[str, str]) -> str:
    shown = ", ".join(a.rsplit(".", 1)[1] for a in route["flagged"][:_ACS_CAP]) + (" ..." if len(route["flagged"]) > _ACS_CAP else "")
    d1 = (f"D1: {len(route['flagged'])} of {route['ac_count']} criteria flagged [{shown}], themes: {', '.join(route['themes'])}")
    return f"{route['fr']} ({d1}" + "".join(f"; {name}: {text}" for name, text in evidence.items() if name != "D1") + ")"


def drift_report(project_root: Path, i10_evidence: dict[str, str]) -> tuple[str, str]:
    """``(status, detail)`` for I11. Never raises: a fault anywhere is a skip of this one check, so I4/I5 still report."""
    try:
        return _drift_report(project_root, i10_evidence)
    except Exception as exc:  # noqa: BLE001 - advisory, never red
        return "skip", f"I11 broken (internal error): {type(exc).__name__}: {str(exc)[:120]}"


def _drift_report(project_root: Path, i10_evidence: dict[str, str]) -> tuple[str, str]:
    """``(status, detail)`` for I11. ``i10_evidence`` is ``{fr: text}`` from I10 (empty when I10 found nothing or could not run)."""
    try:
        catalog_lib, drift, fit, parser = (load_shared_lib(n) for n in ("ac_catalog", "ac_drift", "ac_drift_fit", "intent_parser"))
    except ImportError as exc:
        return "skip", f"I11 broken (cannot load its modules): {type(exc).__name__}: {str(exc)[:120]}"
    try:
        catalog = catalog_lib.load_catalog(project_root)
        if catalog.get("unparsed"):
            return "skip", "could not read: no spec.md at all, or a spec.md has text but no requirement this check can parse - nothing was examined"
        results = drift.analyse_frs(catalog["acs"], catalog["titles"], catalog.get("fr_text"))
        state, caps, fr_caps, non_goals = _intent_inputs(project_root, parser)
        d2 = fit.fit_report(catalog["acs"], catalog["titles"], catalog.get("fr_text"), caps, fr_caps, non_goals)
    except Exception as exc:  # noqa: BLE001 - advisory, never red: a fault here must not drop the other Group I findings
        return "skip", f"I11 broken (internal error): {type(exc).__name__}: {str(exc)[:120]}"
    routes = {r["fr"]: r for r in drift.routed(results)}
    d2_by_fr: dict[str, list[str]] = {}
    for r in d2:
        d2_by_fr.setdefault(r["fr"], []).append(f"{r['ac'].rsplit('.', 1)[1]} ({'/'.join(r['kinds'])})")
    merged = drift.merge_evidence(
        D1={fr: "routed" for fr in routes}, I10={fr: t for fr, t in i10_evidence.items() if fr in routes},
        D2={fr: f"{len(d2_by_fr[fr])} criteria fit elsewhere: {', '.join(d2_by_fr[fr][:_ACS_CAP])}" for fr in routes if fr in d2_by_fr},
    )
    lines = [_line(routes[m["fr"]], m["evidence"]) for m in merged]
    loose = sum(len(v) for fr, v in d2_by_fr.items() if fr not in routes)
    unassessed = len({drift.fr_of(a) for a in catalog["acs"]}) - len(results)
    tail = f"{unassessed} FR(s) not assessed (too few criteria, or no name and description; not clean); D2 (sweep only): {loose} further criteria in unrouted FRs fit another FR or CAP better" + (f"; {_CAP_NA[state]}" if _CAP_NA[state] else "")
    head = f"{len(lines)} FR(s) routed" + (": " + ", ".join(lines[:_PREVIEW_CAP]) if lines else "")
    more = f" (+{len(lines) - _PREVIEW_CAP} more)" if len(lines) > _PREVIEW_CAP else ""
    return "pass", f"advisory — {head}{more}; {tail}"
