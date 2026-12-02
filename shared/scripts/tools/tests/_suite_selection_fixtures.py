"""Shared fixtures for the F0 unit-selection tests (split for bloat hygiene).

A small fake unit map (two plugins + the shared roots), the selection rules over it,
and an index builder. Used by ``test_suite_selection.py`` and
``test_suite_selection_real_map.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.suite_selection as mod  # noqa: E402
from scripts.tools.suite_selection_refs import RefIndex, tokens_of  # noqa: E402
from scripts.tools.suite_units import Unit  # noqa: E402

_REPO = Path(__file__).resolve().parents[4]
SHARED = ("shared/tests", "shared/scripts/tests", "shared/scripts/tools/tests", "integration-tests")
UNITS = [Unit("shipwright-alpha", "plugins/shipwright-alpha", "tests"),
         Unit("shipwright-beta", "plugins/shipwright-beta", "tests"),
         *(Unit(d, ".", d) for d in SHARED)]
RULES = mod.SelectionRules(("pyproject.toml", ".github/**") + mod.SELF_PATHS,
                           ("integration-tests",), SHARED, SHARED)


def _index(unit_texts: dict[str, list[tuple[str, str]]], shared_code: dict[str, str]) -> RefIndex:
    idx = RefIndex({u.id: [tokens_of(t, rel) for rel, t in unit_texts.get(u.id, [])]
                    for u in UNITS},
                   {rel: tokens_of(t, rel) for rel, t in shared_code.items()})
    idx.index_shared()
    return idx


EMPTY = _index({}, {})
