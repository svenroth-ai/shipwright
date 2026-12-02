"""The "what changed for you" block F12 prints (campaign intent-pyramid U2c, brief section 6a view 2).

Built by code from the run's spec-impact record (``spec_impact``, ``affected_frs``, ``new_frs``, the justification), the
FR table titles and the change level of :mod:`lib.intent_change_level`. One to three terminal lines, never an AC diff:

* ``spec_impact: none`` and no element moved: ONE line ("nothing about what the product does").
* FRs moved: a header naming their capabilities, then one plain sentence per FR (added, changed or removed); more FRs than
  fit are folded into a last "and N more" line.
* a CAP, SCN, intent or non-goal element changed: a last line with the page link and "needs your confirmation".

Without ``intent.md`` the header says capabilities are not applicable. Titles come from the FR table's Name column only.
"""

from __future__ import annotations

import re
from pathlib import Path

from lib.fr_table_reader import read_fr_rows
from lib.planning_discovery import iter_spec_files

MAX_LINES = 3
_TITLE_MAX = 70
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_CAP_ID = re.compile(r"CAP-[0-9]+")
_NO_LINK = "run intent_render.py for the read page"


def _short(text: str, limit: int = _TITLE_MAX) -> str:
    one = " ".join(_CONTROL.sub(" ", str(text)).split())          # no escape sequence reaches the terminal
    return one if len(one) <= limit else one[: limit - 1].rstrip() + "…"


def load_fr_index(project_root: Path | str) -> dict[str, dict]:
    """``{FR id: {title, cap, removed}}`` over every product spec; an active row wins over a removed one."""
    index: dict[str, dict] = {}
    root = Path(project_root) / ".shipwright" / "planning"
    for spec in iter_spec_files(root, guard="is_dir", sort=True, include_iterate=False, require="is_file"):
        try:
            content = spec.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for row in read_fr_rows(content):
            if row.id in index and not index[row.id]["removed"]:
                continue
            found = _CAP_ID.search(row.capability_cell or "")
            index[row.id] = {"title": _short(row.name) or "(no name)", "cap": found.group(0) if found else None, "removed": row.removed}
    return index


def _ids(value) -> list[str]:
    return [v for v in value if isinstance(v, str) and v] if isinstance(value, list) else []


def build_block(event: dict, level: dict, fr_index: dict[str, dict], caps: dict[str, str] | None = None,
                page_link: str | None = None) -> list[str]:
    """The lines to print (1 to 3). ``caps`` maps CAP id to its name; ``None`` means ``intent.md`` is not applicable."""
    new = _ids(event.get("new_frs"))
    changed = [f for f in _ids(event.get("affected_frs")) if f not in new]
    asked = set(level.get("needs_question", [])) | set(level.get("removed", [])) | set(level.get("demoted", []))      # an element added as an assumption needs no confirmation
    human = [e for e in level.get("elements", []) if e["level"] in ("cap_scn", "intent") and e["id"] in asked]
    if event.get("spec_impact") == "none" and not human:      # the record says none: one line, whatever FRs it lists
        new, changed = [], []
    if not new and not changed and not human:
        why = event.get("spec_impact_justification") or event.get("none_reason")
        line = "What changed for you: nothing about what the product does" + (f" ({_short(why, 100)})." if why else ".")
        return [line + " Note: a spec file changed but the record names no FR." if level.get("spec_changed") else line]

    rows = [(f, "added") for f in new]
    for fid in changed:
        rows.append((fid, "removed" if fr_index.get(fid, {}).get("removed") else "changed"))
    cap_ids = sorted({fr_index[f]["cap"] for f, _ in rows if f in fr_index and fr_index[f]["cap"]} |
                     {e["id"] for e in human if e["id"].startswith("CAP-")})
    if caps is None:
        scope = "capabilities: not applicable, no intent declared"
    elif cap_ids:
        scope = "capability " + ", ".join(f"{_short(c, 20)} {_short(caps[c], 60)}" if c in caps else _short(c, 20) for c in cap_ids)
    else:
        scope = "no capability assigned"
    lines = [f"What changed for you ({scope}):"]
    confirm = None
    if human:
        ids = ", ".join(_short(e["id"], 20) for e in human)
        confirm = f"Needs your confirmation: {ids} (page: {_short(page_link, 200) if page_link else _NO_LINK})."
    slots = MAX_LINES - 1 - (1 if confirm else 0)
    shown = rows if len(rows) <= slots else rows[: max(slots - 1, 0)]
    for fid, verb in shown:
        info = fr_index.get(fid)
        lines.append(f"- {_short(fid, 20)} {info['title'] if info else '(title not found)'}: {verb}.")
    if len(shown) < len(rows) and slots > 0:
        lines.append(f"- and {len(rows) - len(shown)} more requirement(s) (see the spec).")
    if confirm:
        lines.append(confirm)
    return lines[:MAX_LINES]


__all__ = ["MAX_LINES", "build_block", "load_fr_index"]
