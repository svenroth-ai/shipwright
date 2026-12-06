"""Which requirements a change touches (intent pyramid U3b): the set the drift reviewer runs on after every change.

Three sources, in this priority order, merged per requirement with the reason of each:

* ``spec``: the requirement's criteria were added, reworded or removed, its name or description changed, or it is new (old catalog
  against new catalog, both read by ``ac_catalog``);
* ``event``: the iterate's recorded impact (``affected_frs``, ``new_frs`` of the F5b extras);
* ``mention``: an FR id in an added or removed line of the change outside ``.shipwright/`` (a test marker such as ``FR-01.04/AC03``,
  a code comment). Everything under ``.shipwright/`` is Shipwright's own record and mentions requirements in bulk, so it never counts.

Only requirements that exist in the new catalog and have criteria are returned. The list is capped (:data:`MAX_FRS`) so a change
that names many requirements cannot run up an unbounded bill; the requirements over the cap are reported, never silently dropped.
A requirement the change does not touch is not reached: a drift that already sits in an untouched requirement waits until someone
touches it (or a manual ``--fr`` run). Pure functions, stdlib only.
"""

from __future__ import annotations

import re

__all__ = ["MAX_FRS", "from_diff", "from_event", "from_specs", "select"]

MAX_FRS = 12
_FR = re.compile(r"\bFR-\d+\.\d+\b")
SOURCES = ("spec", "event", "mention")


def _frs_of(ac_ids) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for ac_id in ac_ids:
        out.setdefault(ac_id.rsplit(".AC", 1)[0], set()).add(ac_id)
    return out


def from_specs(old: dict | None, new: dict) -> dict[str, list[str]]:
    """``{FR: [reasons]}`` for the requirements whose criteria or text differ between the two catalogs (``old`` None: every requirement is new)."""
    old = old or {"acs": {}, "titles": {}, "fr_text": {}}
    old_acs, new_acs = old.get("acs") or {}, new.get("acs") or {}
    old_by, new_by = _frs_of(old_acs), _frs_of(new_acs)
    out: dict[str, list[str]] = {}
    for fr in new.get("titles") or {}:
        reasons = []
        if fr not in (old.get("titles") or {}):
            reasons.append("new requirement")
        else:
            added = new_by.get(fr, set()) - old_by.get(fr, set())
            removed = old_by.get(fr, set()) - new_by.get(fr, set())
            changed = {i for i in new_by.get(fr, set()) & old_by.get(fr, set()) if new_acs[i] != old_acs[i]}
            reasons += [f"{len(added)} criteria added"] if added else []
            reasons += [f"{len(changed)} criteria reworded"] if changed else []
            reasons += [f"{len(removed)} criteria removed"] if removed else []
            if (new["titles"].get(fr), (new.get("fr_text") or {}).get(fr)) != ((old.get("titles") or {}).get(fr), (old.get("fr_text") or {}).get(fr)):
                reasons.append("name or description changed")
        if reasons:
            out[fr] = reasons
    return out


def from_event(event: dict | None) -> dict[str, list[str]]:
    """``{FR: ["named in the iterate record"]}`` from the F5b extras (``affected_frs``, ``new_frs``)."""
    out: dict[str, list[str]] = {}
    for key in ("affected_frs", "new_frs"):
        for fr in (event or {}).get(key) or []:
            if isinstance(fr, str) and _FR.fullmatch(fr):
                out[fr] = ["named in the iterate record"]
    return out


def from_diff(diff_text: str) -> dict[str, list[str]]:
    """``{FR: ["named in the diff"]}`` from the added and removed lines of a unified diff (file headers are not lines of the change)."""
    out: dict[str, list[str]] = {}
    in_header = False   # between "diff --git" and the first "@@" the +++/--- lines are file names; after it every +/- line is content
    for line in diff_text.splitlines():
        if line.startswith("diff --git"):
            in_header = True
        elif line.startswith("@@"):
            in_header = False
        elif not in_header and line[:1] in ("+", "-"):
            for fr in _FR.findall(line):
                out[fr] = ["named in the diff"]
    return out


def select(spec: dict[str, list[str]], event: dict[str, list[str]], mention: dict[str, list[str]], new: dict, limit: int = MAX_FRS) -> dict:
    """``{"frs": [{"fr", "sources", "why"}], "over_limit": [FR ids]}``: merged, only requirements with criteria, best source first, capped at ``limit``."""
    have = set(_frs_of(new.get("acs") or {}))
    merged: dict[str, dict] = {}
    for source, found in zip(SOURCES, (spec, event, mention)):
        for fr in sorted(found):
            if fr in have:
                entry = merged.setdefault(fr, {"fr": fr, "sources": [], "why": []})
                entry["sources"].append(source)
                entry["why"] += found[fr]
    ordered = sorted(merged.values(), key=lambda e: (SOURCES.index(e["sources"][0]), e["fr"]))
    return {"frs": ordered[:limit], "over_limit": [e["fr"] for e in ordered[limit:]]}
