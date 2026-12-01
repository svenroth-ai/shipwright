"""The read page and the capability map of ``intent.md`` (campaign intent-pyramid U2a2, brief sections 4 and 6a).

Both are rendered by code, never hand-written by the agent, and are pure functions of the files: no clock, no
random order, so two runs over the same tree are byte-identical.

* :func:`render_page` is the page a person reads before deciding in the terminal: every element with id, text and its
  status marker, the ``Stand vN <hex6>`` line that the confirmation question carries too, and the FR mapping greyed as
  information (never an option).
* :func:`render_detail` is the capability map (section 6a, view 1): one block per capability, one line per FR title,
  the scenarios whose path crosses it, a test count from ``test-traceability.json``. No AC text is unfolded.

An FR is assigned to a capability by the ``Capability`` column of its spec table (U1a); a row without it, or naming a
capability the file does not have, is listed under "Not assigned", never hidden.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import dataclass
from pathlib import Path

from lib.fr_table_reader import read_fr_rows
from lib.intent_parser import SECTIONS
from lib.planning_discovery import iter_spec_files
from lib.scenario_paths import collect, parse_scenario_paths

TRACEABILITY_REL = ".shipwright/compliance/test-traceability.json"
TITLE_MAX = 80
_CAP_RE = re.compile(r"CAP-[0-9]+")
_GREY = '<span style="color:#888">{}</span>'


_MD_SPECIAL = re.compile(r"([\\`*_~\[\]])")


def _esc(text: str) -> str:
    """Every string taken from a file is escaped before it reaches a page shown as Markdown or HTML: markup
    characters and the Markdown metacharacters (backslash, backtick, ``*``, ``_``, ``~``, brackets) render literally."""
    return _MD_SPECIAL.sub(r"\\\1", html.escape(text, quote=False))


@dataclass(frozen=True)
class FrLine:
    id: str
    title: str
    cap: str | None


@dataclass(frozen=True)
class Context:
    """What the map reads besides ``intent.md``: the FRs, the scenario paths, the test counts per FR."""

    frs: tuple[FrLine, ...] = ()
    paths: tuple[tuple[str, tuple[str, ...]], ...] = ()
    tests: tuple[tuple[str, tuple[tuple[str, int], ...]], ...] | None = None    # None = no traceability file


def _title(name: str) -> str:
    raw = " ".join(name.split()) or "(no name)"       # never the description: that is where acceptance-criterion text lives
    return raw if len(raw) <= TITLE_MAX else raw[: TITLE_MAX - 1].rstrip() + "…"


def load_context(project_root: Path | str) -> Context:
    root = Path(project_root)
    frs: dict[str, FrLine] = {}
    rows = []
    for spec in iter_spec_files(root / ".shipwright" / "planning", guard="is_dir", sort=True,
                                include_iterate=False, require="is_file"):
        try:
            content = spec.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for row in read_fr_rows(content):
            if not row.removed and row.id not in frs:
                found = _CAP_RE.search(row.capability_cell or "")
                frs[row.id] = FrLine(row.id, _title(row.name), found.group(0) if found else None)
        rows.extend(parse_scenario_paths(content))
    paths = tuple((scn, tuple(fr_ids)) for scn, fr_ids in sorted(collect(rows).items()))
    return Context(tuple(sorted(frs.values(), key=lambda f: f.id)), paths, _read_tests(root / TRACEABILITY_REL))


def _read_tests(path: Path):
    if not path.is_file():
        return None
    try:
        reqs = json.loads(path.read_text(encoding="utf-8")).get("requirements")
    except (OSError, ValueError, AttributeError):
        return None
    if not isinstance(reqs, dict):
        return None
    counts: dict[str, dict[str, int]] = {}
    for req in reqs.values():
        if isinstance(req, dict) and isinstance(req.get("id"), str) and req["id"] and isinstance(req.get("tests"), dict):
            per = counts.setdefault(str(req.get("id")), {})
            for layer, items in req["tests"].items():
                per[layer] = per.get(layer, 0) + (len(items) if isinstance(items, list) else 0)
    return tuple((fid, tuple(sorted((k, v) for k, v in per.items() if v))) for fid, per in sorted(counts.items()))


def _marker(status: str) -> str:
    return f"_({_esc(status)})_"


def _fr_ids_by_cap(ctx: Context) -> dict[str | None, list[str]]:
    out: dict[str | None, list[str]] = {}
    for fr in ctx.frs:
        out.setdefault(fr.cap, []).append(fr.id)
    return out


def render_page(doc: dict, stand: str, ctx: Context | None = None) -> str:
    ctx = ctx or Context()
    by_cap, scn_paths = _fr_ids_by_cap(ctx), dict(ctx.paths)
    out = [f"# {_esc(doc['product'])}", "", stand, "",
           "_Read this page, then decide in the terminal. Grey text is information only: it is never a question._", ""]
    for heading, (key, _kind) in SECTIONS.items():
        if not doc[key]:
            continue
        out += [f"## {heading}", ""]
        for el in doc[key]:
            name = f" {_esc(el['name'])}" if el.get("name") else ""
            out.append(f"- **{el['id']}{name}** {_marker(el['status'])}: {_esc(el['text'])}")     # the marker sits before the text: text cannot fake it
            linked = by_cap.get(el["id"]) if key == "capabilities" else scn_paths.get(el["id"]) if key == "scenarios" else None
            if linked:
                out.append("  " + _GREY.format(_esc(f"FRs (information): {', '.join(linked)}")))
        out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def _tests_text(counts: dict[str, int]) -> str:
    if not counts:
        return "no tests linked"
    return f"{sum(counts.values())} tests ({', '.join(f'{k} {v}' for k, v in sorted(counts.items()))})"


def render_detail(doc: dict, stand: str, ctx: Context) -> str:
    tests = None if ctx.tests is None else {fid: dict(pairs) for fid, pairs in ctx.tests}
    caps = {c["id"]: c for c in doc["capabilities"]}
    scenarios = {s["id"]: s for s in doc["scenarios"]}
    cap_of = {fr.id: fr.cap for fr in ctx.frs}

    def fr_line(fr: FrLine, suffix: str = "") -> str:
        extra = "" if tests is None else f" — {_tests_text(tests.get(fr.id, {}))}"
        return f"- {fr.id} {_esc(fr.title)}{extra}{suffix}"

    paths = dict(ctx.paths)
    out = [f"# {_esc(doc['product'])}: capability map", "", stand, "",
           "_Information view, built by code from intent.md, the spec tables, the scenario paths and the test links. "
           "Acceptance criteria are folded away. Nothing here is a question._", ""]
    if tests is None:
        out += ["_No test-traceability.json found: test counts are left out._", ""]
    for cid, cap in caps.items():
        mine = [fr for fr in ctx.frs if fr.cap == cid]
        crossing = [s for s, fr_ids in paths.items() if any(cap_of.get(f) == cid for f in fr_ids) and s in scenarios]
        out += [f"## {cid} {_esc(cap['name'])}", "", f"{_marker(cap['status'])} {_esc(cap['text'])}", ""]
        out += ["Scenarios: " + "; ".join(f"{_esc(s)} {_esc(scenarios[s]['text'])} (path {_esc(', '.join(paths[s]))})" for s in sorted(crossing)) if crossing
                else "Scenarios: none linked yet", ""]
        out += [fr_line(fr) for fr in mine] or ["(no FR assigned yet)"]
        out.append("")
    loose = [fr for fr in ctx.frs if fr.cap not in caps]
    if loose:
        out += ["## Not assigned to a capability", ""]
        out += [fr_line(fr, f" (names {fr.cap}, which intent.md does not have)" if fr.cap else "") for fr in loose]
        out.append("")
    no_path = [s for sid, s in scenarios.items() if not paths.get(sid)]
    if no_path:
        out += ["## Scenarios without a path", ""] + [f"{_esc(s['id'])} {_esc(s['text'])}" for s in no_path] + [""]
    unknown = [f"{_esc(sid)} (path {_esc(', '.join(fr_ids))})" for sid, fr_ids in paths.items() if sid not in scenarios]
    if unknown:
        out += ["## Scenario paths naming a scenario intent.md does not have", ""] + unknown + [""]
    return "\n".join(out).rstrip("\n") + "\n"


__all__ = ["Context", "FrLine", "load_context", "render_detail", "render_page"]
