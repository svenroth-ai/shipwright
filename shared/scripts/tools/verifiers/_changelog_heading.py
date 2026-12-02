"""CHANGELOG.md version-heading lookup behind the changelog-phase Sonder-Checks.

Split out of :mod:`tools.verifiers.changelog_checks` (bloat hygiene) with
behaviour unchanged; ``changelog_checks`` imports it by name, so existing
imports of ``_extract_latest_version_from_changelog`` from there keep working.
The git-tag lookups stay in ``changelog_checks`` (tests patch its
``subprocess`` attribute).
"""

from __future__ import annotations

import re
from pathlib import Path

from .common import find_changelog


_VERSION_HEADING_RE = re.compile(
    r"^##\s+\[(v?\d+\.\d+\.\d+[^\]]*)\]",
    re.MULTILINE,
)


def _extract_latest_version_from_changelog(project_root: Path) -> str | None:
    """Return the first non-``Unreleased`` version heading in
    ``CHANGELOG.md``, or None if not present.

    Scans top-down and picks the first ``## [vX.Y.Z]`` header after
    any ``[Unreleased]`` block — i.e. the most recently released
    version. Case-insensitive on the ``v`` prefix (both ``v1.2.3`` and
    ``1.2.3`` work; we normalise to include ``v``).
    """
    changelog = find_changelog(project_root)
    if changelog is None:
        return None
    try:
        content = changelog.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None

    for m in _VERSION_HEADING_RE.finditer(content):
        version = m.group(1).strip()
        if version.lower() == "unreleased":
            continue
        if not version.lower().startswith("v"):
            version = "v" + version
        return version
    return None
