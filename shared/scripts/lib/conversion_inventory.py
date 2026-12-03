"""The conversion inventory checker (campaign dfp-generator, unit G5; restored from the retired check_skill_inventory.py).

One data file per plugin campaign lists what the prose holds and where it goes. Driven by the plugin's definition: the
prose files come from ``prose_inputs`` minus ``prose_exclude``, the truth-table axes from ``truth_table_axes``; nothing here
names a plugin. Anchors are file + heading path + content hash, sources cite a heading or a needle, never a line number
(the retired checker pinned lines by hand and each prose edit re-pinned three files, FINDINGS D29): a content edit is a
stale hash that ``refresh`` re-pins, a moved section costs nothing.

Data file (JSON)::

    {"sections": [{"file", "path", "hash", "class", "target", "parts"?}],
     "truth_table": {"questions": [...], "cells": [{"axes": {axis: value}, "question", "behaviour", "source": [{"file", "heading"}]}]},
     "subprocess_map": [{"id", "file", "needle", "plan"}]}

``check`` returns one line per problem (empty = consistent). Reads only; ``refresh`` returns a new dict and the caller writes it.
"""

from __future__ import annotations

import itertools
import re

from lib.conversion_definition_prose import prose_files
from lib.conversion_sections import live_anchors

__all__ = ["check", "expected_cells", "refresh", "live_sections"]

CLASSES = {"judgement", "ask", "mechanic", "rationale", "method", "reference", "runtime-input", "unclassified"}
SECTION_CLASSES = CLASSES | {"mixed"}   # mixed: the section carries several instructions, each listed under "parts"
TARGET_RE = re.compile(r"^(keep|adr|delete|cli:[a-z][a-z-]*|pack:[a-z][a-z-]*)$")
PLANS = {"seam", "offline", "impossible", "none-needed"}
BEHAVIOURS = {"asks", "auto-accepts", "skips", "merges", "stays-open", "no-question", "not-applicable", "contradicted"}


def live_sections(definition: dict, view) -> dict[tuple[str, str], str]:
    """``{(file, heading path): hash}`` of the plugin's prose, as the view holds it."""
    return live_anchors({rel: view.read(rel) or "" for rel in prose_files(definition, view)})


def expected_cells(definition: dict, questions: list[str]) -> set[tuple]:
    """Every cell ``(axis values in axis order..., question)`` the definition's axes and the question list demand."""
    axes = definition["truth_table_axes"]
    values = [axes[a] for a in sorted(axes)]
    return {(*combo, q) for combo in itertools.product(*values) for q in questions}


def _target_problems(cls, target: str, where: str) -> list[str]:
    out = []
    if not TARGET_RE.match(target or ""):
        out.append(f"inventory: unknown target {target!r} at {where}")
    if cls == "runtime-input" and target != "keep":
        out.append(f"inventory: runtime-input must be keep, got {target!r} at {where}")
    if cls == "mechanic" and target in ("delete", "adr"):
        out.append(f"inventory: a mechanic cannot be {target!r} at {where}")
    return out


def _section_problems(inv: dict, live: dict) -> list[str]:
    errs: list[str] = []
    listed: set[tuple[str, str]] = set()
    for i, e in enumerate(inv.get("sections", [])):
        if not e.get("file") or not e.get("path"):
            errs.append(f"inventory: entry #{i} lacks file or path")
            continue
        key, where = (e["file"], e["path"]), f"{e['file']} :: {e['path']}"
        if key in listed:
            errs.append(f"inventory: duplicate anchor {where}")
        listed.add(key)
        if key not in live:
            errs.append(f"inventory: orphan entry (no such section) {where}")
        elif live[key] != e.get("hash"):
            errs.append(f"inventory: stale hash {where} (live {live[key]}, recorded {e.get('hash')})")
        cls, target = e.get("class"), e.get("target", "")
        if cls == "unclassified":
            errs.append(f"inventory: unclassified {where}")
        elif cls not in SECTION_CLASSES:
            errs.append(f"inventory: unknown class {cls!r} at {where}")
        if (cls == "mixed") != bool(e.get("parts")):
            errs.append(f"inventory: class mixed and parts disagree at {where}")
        errs += _target_problems(cls, target, where)
        for part in e.get("parts", []):
            if part.get("class") not in CLASSES - {"unclassified"}:
                errs.append(f"inventory: bad part class {part.get('class')!r} ({part.get('what')!r}) at {where}")
            errs += _target_problems(part.get("class"), part.get("target", ""), f"{where} (part {part.get('what')!r})")
    errs += [f"inventory: section not inventoried {f} :: {p}" for f, p in sorted(set(live) - listed)]
    return errs


def _truth_table_problems(tt: dict, definition: dict, live: dict, view) -> list[str]:
    errs: list[str] = []
    names = sorted(definition["truth_table_axes"])
    expected = expected_cells(definition, tt.get("questions", []))
    seen: set[tuple] = set()
    for cell in tt.get("cells", []):
        axes = cell.get("axes") or {}
        key = (*(axes.get(a) for a in names), cell.get("question"))
        if key in seen:
            errs.append(f"truth table: duplicate cell {key}")
        seen.add(key)
        if key not in expected:
            errs.append(f"truth table: unknown cell {key}")
        if cell.get("behaviour") not in BEHAVIOURS:
            errs.append(f"truth table: unknown behaviour {cell.get('behaviour')!r} at {key}")
        sources = cell.get("source")
        if not sources or not isinstance(sources, list):
            errs.append(f"truth table: cell {key} cites no source (a list of {{file, heading}})")
            continue
        for s in sources:
            f, h = (s or {}).get("file"), (s or {}).get("heading")
            if not f or not h:
                errs.append(f"truth table: cell {key} has a source without file or heading")
            elif not view.exists(f):
                errs.append(f"truth table: source file missing {f} at {key}")
            elif not any(lf == f and (lp == h or lp.startswith(h + " > ")) for lf, lp in live):
                errs.append(f"truth table: no section {h!r} in {f} at {key}")
    errs += [f"truth table: missing cell {k}" for k in sorted(expected - seen, key=str)]
    return errs


def _subprocess_problems(entries: list, view) -> list[str]:
    errs: list[str] = []
    for e in entries:
        where = e.get("id") or "?"
        text = view.read(e["file"]) if e.get("file") else None
        if text is None:
            errs.append(f"subprocess map: {where}: file missing {e.get('file')!r}")
        elif not e.get("needle") or e["needle"] not in text:
            errs.append(f"subprocess map: {where}: needle {e.get('needle')!r} no longer in {e['file']}")
        if e.get("plan") not in PLANS:
            errs.append(f"subprocess map: {where}: unknown plan {e.get('plan')!r}")
    return errs


def check(inv: dict, definition: dict, view) -> list[str]:
    live = live_sections(definition, view)
    errs = _section_problems(inv, live)
    if "truth_table" in inv:
        errs += _truth_table_problems(inv["truth_table"], definition, live, view)
    elif definition["truth_table_axes"]:
        errs.append("truth table: the definition declares axes but the data file has no truth_table")
    errs += _subprocess_problems(inv.get("subprocess_map", []), view)
    return errs


def refresh(inv: dict, definition: dict, view) -> dict:
    """A copy of ``inv`` with every live hash re-pinned and every new section added as ``unclassified`` (the re-pin is mechanical)."""
    live = live_sections(definition, view)
    sections, known = [], set()
    for e in inv.get("sections", []):
        key = (e.get("file"), e.get("path"))
        known.add(key)
        sections.append({**e, "hash": live[key]} if key in live else dict(e))
    for (f, p), h in sorted(live.items()):
        if (f, p) not in known:
            sections.append({"file": f, "path": p, "hash": h, "class": "unclassified", "target": "keep"})
    return {**inv, "sections": sections}
