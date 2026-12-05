"""The ``intent`` block of ``enrichment.json`` (campaign intent-pyramid, U5).

Adopt reads code, so everything it writes about intent is what EXISTS, not what is
WANTED: every element lands as ``assumption`` and a person confirms (or changes) it
later through the confirmation dialogs. This module is the validating, pure side:

* :func:`validate_intent_block` — the strict shape of the optional block, so a
  malformed one fails loud before any artifact is written (same stance as the rest
  of ``enrichment_schema``);
* :func:`shared_intent_parser` — the shared ``lib/intent_parser.py``, loaded WITHOUT
  leaving a ``lib`` package behind (ADR-045: adopt has its own ``lib``, and the shared
  parser imports ``lib.intent_markup``).

The block (every list optional except ``intent``; texts are plain one-line sentences
in the characters ``intent.md`` allows, and name no id)::

    {"intent": ["what the product is, for whom, which problem"],
     "non_goals": ["what the code clearly does not try to be"],
     "capabilities": [{"name": "Take orders", "text": "...", "routes": ["/orders"]}],
     "scenarios": [{"text": "A customer ...", "routes": ["/orders", "/pay"]}]}

``routes`` name features of the same enrichment; they are how the Capability column
and the ``## Scenario paths`` table are filled (links live on the spec side, never in
``intent.md``).
"""

from __future__ import annotations

import importlib
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

INTENT_REL = ".shipwright/planning/intent.md"
_SENTINEL = "_shipwright_adopt_intent_parser"
_KEYS = ("intent", "non_goals", "capabilities", "scenarios")
#: An id (or a status word) inside a text: links live on the AI side, so a text names none.
_ID_IN_TEXT = re.compile(r"(?:^|[^A-Za-z])(?:FR-[0-9]+[.][0-9]+|CAP-[0-9]+|SCN-[0-9]+|INT-[0-9]+|NG-[0-9]+)")


def shared_intent_parser() -> ModuleType:
    """``shared/scripts/lib/intent_parser.py``, imported against the SHARED ``lib`` and then forgotten.

    The shared parser does ``from lib.intent_markup import ...``. Adopt's own ``lib`` would
    answer that import, so the ``lib`` entries are set aside, the shared package is imported
    and every ``lib`` entry is put back; only the loaded module is kept (under a sentinel).
    """
    cached = sys.modules.get(_SENTINEL)
    if cached is not None:
        return cached
    shared = Path(__file__).resolve().parents[4] / "shared" / "scripts"
    if not (shared / "lib" / "intent_parser.py").is_file():
        raise ImportError(f"shared intent parser not found under {shared} - this plugin needs the shipwright `shared/` tree alongside it")

    def own() -> list[str]:
        return [k for k in sys.modules if k == "lib" or k.startswith("lib.")]

    saved = {k: sys.modules.pop(k) for k in own()}
    sys.path.insert(0, str(shared))
    try:
        module = importlib.import_module("lib.intent_parser")
    finally:
        sys.path.remove(str(shared))
        for k in own():
            del sys.modules[k]
        sys.modules.update(saved)
    sys.modules[_SENTINEL] = module
    return module


def normalize(text: str) -> str:
    """One line, single spaces: what a text looks like in ``intent.md``."""
    return " ".join(str(text).split())


def _problem(text: Any, what: str) -> str | None:
    if not isinstance(text, str) or not normalize(text):
        return f"{what} must be a non-empty string"
    clean = normalize(text)
    hidden = shared_intent_parser().element_text_problem(clean)
    if hidden is not None:
        return f"{what} is not plain text ({hidden}): {clean[:60]!r}"
    if _ID_IN_TEXT.search(clean):
        return f"{what} names an id (links live on the spec side, never in intent.md): {clean[:60]!r}"
    return None


def _routes_problem(routes: Any, what: str, *, required: bool) -> str | None:
    if not isinstance(routes, list) or not all(isinstance(r, str) and r.strip() for r in routes):
        return f"{what}.routes must be a list of route strings"
    return f"{what}.routes must not be empty" if required and not routes else None


def validate_intent_block(block: Any) -> None:
    """Raise ``ValueError`` (naming the element) when the ``intent`` block breaks its shape."""
    if not isinstance(block, dict):
        raise ValueError(f"must be an object; got {type(block).__name__}")
    unknown = sorted(set(block) - set(_KEYS))
    if unknown:
        raise ValueError(f"unknown key(s) {unknown}; allowed: {list(_KEYS)}")
    if not isinstance(block.get("intent"), list) or not block["intent"]:
        raise ValueError("`intent` is required: at least one sentence on what the product is for (an intent.md without one breaks its schema)")
    problems: list[str | None] = []
    for key in ("intent", "non_goals"):
        items = block.get(key, [])
        if not isinstance(items, list):
            raise ValueError(f"`{key}` must be a list")
        problems += [_problem(t, f"{key}[{i}]") for i, t in enumerate(items)]
    names: set[str] = set()
    texts: set[str] = set()
    for key, required_routes in (("capabilities", True), ("scenarios", True)):
        items = block.get(key, [])
        if not isinstance(items, list):
            raise ValueError(f"`{key}` must be a list")
        for i, item in enumerate(items):
            where = f"{key}[{i}]"
            if not isinstance(item, dict):
                raise ValueError(f"{where} must be an object")
            problems.append(_problem(item.get("text"), f"{where}.text"))
            problems.append(_routes_problem(item.get("routes", []), where, required=required_routes))
            if key == "scenarios" and isinstance(item.get("text"), str):
                if normalize(item["text"]).casefold() in texts:
                    problems.append(f"{where}.text repeats another scenario: {normalize(item['text'])[:60]!r}")
                texts.add(normalize(item["text"]).casefold())
            if key == "capabilities":
                name = item.get("name")
                problems.append(_problem(name, f"{where}.name") or (f"{where}.name must not contain ':'" if ":" in str(name) else None))
                if isinstance(name, str) and normalize(name).casefold() in names:
                    problems.append(f"{where}.name repeats another capability name: {name!r}")
                names.add(normalize(str(name)).casefold())
    first = next((p for p in problems if p), None)
    if first is not None:
        raise ValueError(first)


__all__ = ["INTENT_REL", "normalize", "shared_intent_parser", "validate_intent_block"]
