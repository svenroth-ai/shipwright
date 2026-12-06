"""The chain from capability to test, for the requirements in scope (campaign dfp-binding, unit G11).

Three links, each read from the repository (through the view, so a pinned fixture works): requirement -> capability (the ``Capability``
column of the spec's requirement table and the capabilities of ``intent.md``, the same reading as audit group P and ``ac_drift_review_inputs``,
rebuilt here over shared libraries only), acceptance criterion -> test (a ``covers("FR/ACnn")`` marker on a test that is not statically
skipped), acceptance criterion -> key scenario (information only).

What blocks (``blocking``): a scope requirement without a capability when ``intent.md`` exists (also an ``intent.md`` that does not parse or has no
capabilities or no ``Capability`` column), and an acceptance criterion without a test that is not statically skipped. Without ``intent.md`` the
capability link is "not applicable". An FR-level ``covers("FR")`` or another FR's marker binds a test but covers no criterion here. Definition
scenarios (``S1``..) are a different thing and are not read here. Pure over the view and the unit list.
"""

from __future__ import annotations

import re

from lib import conversion_coverage
from lib.fr_table_reader import read_fr_rows
from lib.intent_parser import INTENT_RELPATH, parse_intent
from lib.scenario_paths import id_tokens, parse_scenario_paths

__all__ = ["chain", "covering_tests", "gaps", "intent_state"]

_AC_ID = re.compile(r"^(FR-\d+\.\d+)[/.](AC\d+)$")
_PLANNING = ".shipwright/planning"


def _specs(view) -> list[str]:
    return [t for s in view.list_dir(_PLANNING) if s != "iterate" for t in [view.read(f"{_PLANNING}/{s}/spec.md")] if t]


def _fr_caps(texts: list[str], caps: set[str]) -> tuple[dict[str, str], bool]:
    """``({FR: its one valid CAP}, a Capability column exists)``: an FR with no valid single CAP is in no CAP (audit group P's rule)."""
    live: dict[str, list[tuple[str, bool]]] = {}
    for t in texts:
        for row in read_fr_rows(t):
            if not row.removed:
                live.setdefault(row.id, []).append((row.capability_cell, row.capability_from_named_col))
    column = any(named for cells in live.values() for _c, named in cells)
    out: dict[str, str] = {}
    for fid, cells in live.items():
        values = {cell for cell, named in cells if named}
        if len(values) > 1 or not all(named for _c, named in cells):
            continue
        tokens = id_tokens(next(iter(values)))
        if len(tokens) == 1 and tokens[0] in caps:
            out[fid] = tokens[0]
    return out, column


def _intent(view, texts: list[str]) -> tuple[str, dict]:
    """``(state, {"caps", "scenarios", "fr_caps", "paths"})`` with state none | malformed | no_capability_column | ok."""
    raw = view.read(INTENT_RELPATH)
    if raw is None:
        return "none", {}
    try:
        doc = parse_intent(raw)
    except ValueError:
        return "malformed", {}
    caps = {el["id"] for el in doc["capabilities"]}
    fr_caps, column = _fr_caps(texts, caps)
    paths = {}
    for t in texts:
        for row in parse_scenario_paths(t):
            paths.setdefault(row.scn, set()).update(row.frs)
    data = {"caps": sorted(caps), "scenarios": sorted(el["id"] for el in doc["scenarios"]), "fr_caps": fr_caps, "paths": paths}
    return ("ok" if caps and column else "no_capability_column"), data


def _normal(tag: str) -> tuple[str, str | None]:
    m = _AC_ID.match(tag.strip())
    return (m.group(1), m.group(2)) if m else (tag.strip(), None)


def chain(definition: dict, view, units: list[dict]) -> dict:
    """The chain data for ``definition``'s scope. ``units``: dicts with ``id``, ``covers``, ``scenarios`` and ``skip``."""
    frs, texts = definition["scope_frs"], _specs(view)
    state, intent = _intent(view, texts)
    fr_caps = intent.get("fr_caps", {})
    known_scn = set(intent.get("scenarios", []))
    acs: dict[str, dict] = {}
    for key in conversion_coverage.spec_ac_texts(view, frs):   # the same keys gate 1 reads (``ac_texts``): the two cannot drift apart
        acs[key] = {"tests": [], "skipped": [], "unreadable": [], "conditional": [], "scenarios": []}
    for u in units:
        for tag in u.get("dead_covers", ()):
            fr, ac = _normal(tag)
            if acs.get(f"{fr}/{ac}") is not None:
                acs[f"{fr}/{ac}"]["skipped"].append(u["id"])
        for tag in u["covers"]:
            fr, ac = _normal(tag)
            row = acs.get(f"{fr}/{ac}") if ac else None
            if row is None:
                continue
            if u["skip"] in ("static", "unreadable"):   # an unreadable marker may be a skip: it does not count as covering (and is named apart)
                row["skipped" if u["skip"] == "static" else "unreadable"].append(u["id"])
                continue
            row["tests"].append(u["id"])
            if u["skip"] == "conditional":
                row["conditional"].append(u["id"])
            row["scenarios"] = sorted(set(row["scenarios"]) | {s for s in u["scenarios"] if not known_scn or s in known_scn})
    for row in acs.values():
        for k in ("tests", "skipped", "unreadable", "conditional"):
            row[k] = sorted(set(row[k]))
    on_path = sorted({fr for fr in frs if any(fr in p for p in intent.get("paths", {}).values())})
    data = {"intent": state, "caps": intent.get("caps", []), "frs": {fr: {"capability": fr_caps.get(fr)} for fr in frs},
            "acs": acs, "acs_without_scenario": sorted(k for k, r in acs.items() if not r["scenarios"]), "frs_on_a_scenario_path": on_path}
    data["blocking"] = gaps(data)
    return data


def intent_state(view) -> str:
    """none | malformed | no_capability_column | ok, read from the present ``intent.md`` and specs (what ``chain`` stores as ``intent``)."""
    return _intent(view, _specs(view))[0]


def covering_tests(rows: list[dict], keys) -> dict[str, list[str]]:
    """``{criterion key: sorted ids of the tests that cover it and run}`` from the stored test rows of binding data: the same rule ``chain`` applies
    (a covering marker, not statically skipped, not unreadable; an orphan covers nothing), so gate 1 can check the stored chain against the rows."""
    out: dict[str, set[str]] = {k: set() for k in keys}
    for u in rows:
        if u.get("class") == "orphan" or u.get("skip") in ("static", "unreadable"):
            continue
        for tag in u.get("covers") or ():
            fr, ac = _normal(tag)
            if ac and f"{fr}/{ac}" in out:
                out[f"{fr}/{ac}"].add(u["id"])
    return {k: sorted(v) for k, v in out.items()}


def gaps(data: dict) -> list[str]:
    """What blocks gate 1, read from the chain data alone (``intent``, ``frs``, ``acs``): the one rule, used when the chain is built and again by
    gate 1 on a stored ``binding.json``, which is therefore never taken on its word. Raises ``ValueError`` on a chain of the wrong shape."""
    state, frs, acs = data.get("intent"), data.get("frs"), data.get("acs")
    if not isinstance(state, str) or not isinstance(frs, dict) or not isinstance(acs, dict):
        raise ValueError("the chain data is malformed")
    out: list[str] = []
    if state == "malformed":
        out.append(f"{INTENT_RELPATH} does not parse: the capability of each requirement cannot be read")
    elif state == "no_capability_column":
        out.append(f"{INTENT_RELPATH} has no capabilities or the spec has no Capability column: no requirement can be linked to a capability")
    for fr, row in frs.items():
        if state == "ok" and not (isinstance(row, dict) and row.get("capability")):
            out.append(f"{fr} names no capability (it must name exactly one capability of intent.md in the Capability column)")
    for key, row in sorted(acs.items()):
        if not isinstance(row, dict) or not isinstance(row.get("tests"), list):
            raise ValueError("the chain data is malformed")
        if not row["tests"]:
            parts = [f"{len(row[k])} {text}" for k, text in (("skipped", "skipped for good"), ("unreadable", "with a marker the scan cannot read, which may skip them")) if row.get(k)]
            out.append(f"{key} has no test that is not statically skipped (" + (" and ".join(parts) if parts else "no test") + ")")
    return out
