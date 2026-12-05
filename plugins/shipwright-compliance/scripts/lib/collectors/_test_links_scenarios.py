"""Scenario ids per FR for the ``test_links`` manifest (intent pyramid, U6a1).

Split out of ``_test_links_requirements`` so that module stays under the 300-line guideline.
"""

from __future__ import annotations

import re

from ._lib_loader import load_shared_lib

_SCN_RE = re.compile(r"^SCN-\d{2,}$")


def scenarios_by_requirement(entries) -> dict:
    """FR id -> sorted SCN ids, from every spec's ``## Scenario paths`` table.

    ``entries`` is ``[(spec_text, rel_spec_path), ...]``. A scenario path may cross specs,
    so the rows are merged across all of them; a token that is not a canonical ``SCN-nn``
    id is left out (audit group P reports it, the manifest does not carry it).
    """
    paths = load_shared_lib("scenario_paths")
    found: dict[str, set] = {}
    for text, _rel in entries:
        for scn, frs in paths.collect(paths.parse_scenario_paths(text)).items():
            if _SCN_RE.match(scn):
                for fr in frs:
                    found.setdefault(fr, set()).add(scn)
    return {fr: sorted(scns) for fr, scns in found.items()}


__all__ = ["scenarios_by_requirement"]
