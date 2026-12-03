"""Heading sections of prose files (campaign dfp-generator, unit G5; restored from the retired check_skill_inventory.py).

A section runs from a heading line to the next heading of any level (fenced lines are never headings). Its anchor is
``file + heading path`` and its content hash; there are no line numbers (the retired checker pinned them by hand, FINDINGS D29).
"""

from __future__ import annotations

import hashlib
import re

__all__ = ["live_anchors", "parse_sections"]

_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
_FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_FENCE_CLOSE = re.compile(r"^\s{0,3}(`{3,}|~{3,})\s*$")


def _digest(lines: list[str]) -> str:
    text = "\n".join(line.rstrip() for line in lines).strip("\n")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def parse_sections(text: str) -> list[dict]:
    """Flat sections ``[{"path", "hash"}]``; a repeated heading path gets ``#2``, ``#3``; an empty preamble is dropped."""
    sections: list[dict] = []
    stack: list[tuple[int, str]] = []
    current: dict = {"path": "(preamble)", "lines": []}
    fence = None
    for raw in text.lstrip("\ufeff").replace("\r\n", "\n").split("\n"):
        marker = _FENCE.match(raw)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and _FENCE_CLOSE.match(raw):
                fence = None
        heading = None if fence is not None or marker else _HEADING.match(raw)
        if heading:
            sections.append(current)
            level, title = len(heading.group(1)), heading.group(2)
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
            current = {"path": " > ".join(t for _, t in stack), "lines": [raw]}
        else:
            current["lines"].append(raw)
    sections.append(current)
    seen: dict[str, int] = {}
    used: set[str] = set()
    out = []
    for sec in sections:
        if sec["path"] == "(preamble)" and not any(line.strip() for line in sec["lines"]):
            continue
        seen[sec["path"]] = seen.get(sec["path"], 0) + 1
        path = sec["path"] if seen[sec["path"]] == 1 else f"{sec['path']} #{seen[sec['path']]}"
        while path in used:   # a literal heading that looks like a generated suffix must not collide with it
            seen[sec["path"]] += 1
            path = f"{sec['path']} #{seen[sec['path']]}"
        used.add(path)
        out.append({"path": path, "hash": _digest(sec["lines"])})
    return out


def live_anchors(files: dict[str, str]) -> dict[tuple[str, str], str]:
    """``{(file, heading path): hash}`` of ``{repo-relative file: text}``."""
    return {(rel, s["path"]): s["hash"] for rel, text in files.items() for s in parse_sections(text)}
