"""Pure render helpers for the SBOM summary (``sbom.md``) and the one license partition.

U6d (intent pyramid, brief section 6b): ``sbom.md`` is a short summary, at most
:data:`BODY_MAX_LINES` lines below its provenance header; the full inventory (every package
with its version, scope and license) is the CycloneDX file ``sbom.cdx.json``
(``sbom_cyclonedx.py``). Both are written from the same merged list. The summary counts EVERY
package and never claims "every license is resolved" while one is not (AR-04); each package
whose license is unknown, unverified or copyleft is an action item.

The partition (:func:`_classify`, :func:`is_copyleft`) and :func:`unresolved_count` stay the one
source for the dashboard's grade line and for ``shipwright-grade``.

**ASCII-only output.** The artifact is consumed by cp1252-default tooling and
``test_doc_is_ascii_even_with_fall2_deps`` asserts ``generate(...).encode("ascii")``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import sys
from pathlib import Path

from scripts.lib.collectors import NOT_INSTALLED, UNKNOWN_LICENSE

# markdown_table lives at shared/scripts (outside this plugin's ``lib/`` namespace, ADR-045).
_SHARED_SCRIPTS = str(Path(__file__).resolve().parents[4] / "shared" / "scripts")
if _SHARED_SCRIPTS not in sys.path:
    sys.path.insert(0, _SHARED_SCRIPTS)

if TYPE_CHECKING:
    from scripts.lib.collectors import DependencyInfo

_COPYLEFT_TOKENS = ("GPL", "AGPL", "LGPL", "MPL")
#: The summary body (everything below the provenance header), blank lines included.
BODY_MAX_LINES = 10
_ITEMS_SHOWN = 3
CYCLONEDX_FILE = "sbom.cdx.json"


def is_copyleft(license_str: str) -> bool:
    """True for GPL/AGPL/LGPL/MPL-family licenses (case-insensitive substring)."""
    upper = license_str.upper()
    return any(token in upper for token in _COPYLEFT_TOKENS)


def _classify(deps: list[DependencyInfo]):
    """Partition deps into (resolved, no_license, not_installed, copyleft)."""
    resolved = [d for d in deps if d.license not in (NOT_INSTALLED, UNKNOWN_LICENSE)]
    no_license = [d for d in deps if d.license == UNKNOWN_LICENSE]
    not_installed = [d for d in deps if d.license == NOT_INSTALLED]
    copyleft = [d for d in deps if is_copyleft(d.license)]
    return resolved, no_license, not_installed, copyleft


def unresolved_count(deps: list[DependencyInfo]) -> int:
    """The ONE unresolved-license count: declared-none plus not-installed.

    Every surface (the SBOM summary, the dashboard's Control Grade dependency-hygiene line)
    reads this -- none counts on its own.
    """
    _resolved, no_license, not_installed, _copyleft = _classify(deps)
    return len(no_license) + len(not_installed)


def _action_items(deps: list[DependencyInfo]) -> list[str]:
    """Every package that needs a decision, copyleft first, then declared-none, then not resolved."""
    _resolved, no_license, not_installed, copyleft = _classify(deps)
    by_name = lambda group: sorted(group, key=lambda d: (d.name, d.version))  # noqa: E731
    items = [f"{d.name} {d.version}: copyleft license {d.license}, review before distribution."
             for d in by_name(copyleft)]
    items += [f"{d.name} {d.version} ({d.dep_type}): ships no license metadata, declare or verify it."
              for d in by_name(no_license)]
    items += [f"{d.name} {d.version} ({d.dep_type}): license not resolved in this scan, verify it."
              for d in by_name(not_installed)]
    return items


def summary_body(deps: list[DependencyInfo], *, deduped: int = 0) -> list[str]:
    """The summary below the provenance header: at most :data:`BODY_MAX_LINES` lines."""
    if not deps:
        return ["No dependency manifests found (package.json, pyproject.toml)."]
    runtime = sum(1 for d in deps if d.dep_type == "runtime")
    resolved, _no_license, _not_installed, copyleft = _classify(deps)
    merged = f"; {deduped} duplicate entries merged" if deduped else ""
    items = _action_items(deps)
    shown = [f"- {text}" for text in items[:_ITEMS_SHOWN]]
    if len(items) > _ITEMS_SHOWN:
        shown.append(f"- +{len(items) - _ITEMS_SHOWN} more, listed in {CYCLONEDX_FILE}.")
    return [
        f"{len(deps)} packages ({runtime} runtime, {len(deps) - runtime} dev), each listed once per version{merged}.",
        f"Licenses: {len(resolved)} of {len(deps)} resolved, {unresolved_count(deps)} unresolved, "
        f"{len(copyleft)} copyleft.",
        "",
        "## Action items",
        *(shown or ["- none: every license is resolved and none is copyleft."]),
        "",
        f"Full table: folded below, and in {CYCLONEDX_FILE} (CycloneDX 1.5, written beside this file "
        "by every compliance run, not committed).",
    ]


def inventory_fold(deps: list[DependencyInfo]) -> list[str]:
    """Every package once, folded: the committed copy of the inventory (``sbom.cdx.json`` is not committed)."""
    if not deps:
        return []
    from markdown_table import escape_cell  # noqa: PLC0415 - shared/scripts is on sys.path (set above)

    rows = sorted(deps, key=lambda d: (d.dep_type != "runtime", d.name.lower(), d.version))
    return [
        "", f"<details><summary>All {len(deps)} packages</summary>", "",
        "| Package | Version | Scope | License |", "|---------|---------|-------|---------|",
        *(f"| {escape_cell(d.name)} | {escape_cell(d.version)} | {d.dep_type} | "
          f"{escape_cell('-' if d.license == NOT_INSTALLED else d.license)} |" for d in rows),
        "", "</details>",
    ]
