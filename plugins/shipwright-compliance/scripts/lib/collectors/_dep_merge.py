"""One row per package: the final merge of the dependency inventory (U6d).

A package is identified by ecosystem + canonical name + version. The same package used as
a runtime and as a development dependency, or in several workspaces, is ONE row. The two
facts that differ between its uses are merged separately, never taken from one record
wholesale:

* **scope**: ``runtime`` when any use is a runtime use, else ``dev``;
* **license evidence**: a resolved license beats ``unknown`` (installed, declares none),
  which beats ``NOT_INSTALLED``; two different resolved licenses keep the alphabetically
  first (a stated limit: no conflict is surfaced, and the license scan is per package
  name, so it only arises for npm workspaces).

The result does not depend on the input order. Every surface (the markdown summary, the
CycloneDX file, the dashboard counts) reads this one list; none deduplicates on its own.
"""

from __future__ import annotations

import re

from ._license_const import NOT_INSTALLED, UNKNOWN_LICENSE
from ._types import DependencyInfo

_SEPARATORS = re.compile(r"[-_.]+")


def canonical_name(name: str, ecosystem: str = "pypi") -> str:
    """The identity of a name: PEP 503 for pypi (``-``, ``_`` and ``.`` are one), only case-folded for
    npm (``lodash.merge`` and ``lodash-merge`` are two packages there)."""
    return _SEPARATORS.sub("-", name).lower() if ecosystem != "npm" else name.lower()


def _license_rank(value: str) -> int:
    return 2 if value not in (NOT_INSTALLED, UNKNOWN_LICENSE) else (1 if value == UNKNOWN_LICENSE else 0)


def _better_license(a: str, b: str) -> str:
    ra, rb = _license_rank(a), _license_rank(b)
    if ra != rb:
        return a if ra > rb else b
    return min(a, b) if ra == 2 else a


def merge_dependencies(deps: list[DependencyInfo]) -> tuple[list[DependencyInfo], int]:
    """``(rows, merged)``: ``merged`` is how many input rows were folded into an earlier one."""
    out: dict[tuple[str, str, str], DependencyInfo] = {}
    merged = 0
    for d in deps:
        key = (d.ecosystem, canonical_name(d.name, d.ecosystem), d.version)
        have = out.get(key)
        if have is None:
            out[key] = DependencyInfo(d.name, d.version, d.dep_type, d.license, d.ecosystem, d.declared)
            continue
        merged += 1
        have.dep_type = "runtime" if "runtime" in (have.dep_type, d.dep_type) else have.dep_type
        have.license = _better_license(have.license, d.license)
        have.declared = have.declared and d.declared       # one installed reading makes the version an installed one
        have.name = min(have.name, d.name)           # the spelling must not depend on the order either
    rows = sorted(out.values(), key=lambda r: (r.ecosystem, canonical_name(r.name, r.ecosystem), r.version))
    return rows, merged
