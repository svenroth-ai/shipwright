"""The short summary the project phase ends with: one line per capability plus the page link (intent pyramid U4, brief section 6a).

Built by code from ``intent.md`` and the FR table's ``Capability`` column, never by the agent: the person reads the same numbers the
page and the audit show. The page itself is rendered to ``.shipwright/runtime/intent-page.md`` (generated, never committed).
"""

from __future__ import annotations

from lib.intent_page import Context

PAGE_RELPATH = ".shipwright/runtime/intent-page.md"
_LINE_MAX = 110


def _short(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def render_summary(doc: dict, ctx: Context, link: str) -> str:
    """``Intent of <product>`` + one line per CAP (name, FR count, first words of its sentence) + counts + the link; no AC text."""
    per_cap: dict[str | None, int] = {}
    for fr in ctx.frs:
        per_cap[fr.cap] = per_cap.get(fr.cap, 0) + 1
    caps = doc["capabilities"]
    lines = [f"Intent of {doc['product']}: {len(caps)} capabilities, {len(doc['scenarios'])} key scenarios, {len(doc['non_goals'])} non-goals."]
    for cap in caps:
        n = per_cap.get(cap["id"], 0)
        count = f" ({n} requirement{'' if n == 1 else 's'})" if ctx.frs else ""      # before Step 6 there are none yet: no "(0 requirements)" to misread
        lines.append(_short(f"- {cap['id']} {cap['name']}{count}: {cap['text']}", _LINE_MAX))
    open_els = sum(1 for k in ("intent", "non_goals", "capabilities", "scenarios") for e in doc[k] if e["status"] != "confirmed")
    lines.append(f"{open_els} element(s) still assumption (you decide, the AI does not).")
    lines.append(f"Read the page: {link}")
    return "\n".join(lines) + "\n"


__all__ = ["PAGE_RELPATH", "render_summary"]
