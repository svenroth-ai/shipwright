"""Compliance reads and writes the canonical ``.shipwright/`` layout.

Moved here from ``shared/tests/test_setup_writes_canonical.py`` (trg-c6eec31c):
from a shared/tests session these could not import compliance's ``scripts``
package (one test root per pytest process, ADR-044), so they never ran in CI.
"""
from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from scripts.lib.data_collector import collect_requirements

#: Every module that names where compliance documents are written.
_GENERATORS = (
    "scripts.lib.compliance_report",
    "scripts.lib.change_history",
    "scripts.lib.rtm_generator",
    "scripts.lib.sbom_generator",
    "scripts.lib.test_evidence",
    "scripts.audit.audit_staleness",
)


def _spec(fr: str, text: str) -> str:
    """A greenfield spec.md: an FR table under its heading, as the collector reads it."""
    return ("## Functional Requirements\n\n| ID | Text | Priority |\n|----|------|----------|\n"
            f"| {fr} | {text} | Must |\n")


@pytest.mark.covers("FR-01.10")
def test_compliance_collect_requirements_reads_canonical(tmp_path: Path) -> None:
    canonical = tmp_path / ".shipwright" / "planning" / "01-auth"
    canonical.mkdir(parents=True)
    (canonical / "spec.md").write_text(_spec("FR-01.01", "login required"), encoding="utf-8")

    legacy = tmp_path / "planning" / "01-stale"  # artifact-path-canon: legacy
    legacy.mkdir(parents=True)
    (legacy / "spec.md").write_text(_spec("FR-99.99", "should be ignored"), encoding="utf-8")

    fr_ids = {r.id for r in collect_requirements(tmp_path)}
    assert "FR-01.01" in fr_ids
    assert "FR-99.99" not in fr_ids, (
        "Compliance data_collector picked up a legacy planning/ FR - should read "  # artifact-path-canon: legacy
        "only from .shipwright/planning/."
    )


@pytest.mark.covers("FR-01.10")
@pytest.mark.parametrize("module", _GENERATORS)
def test_compliance_generators_write_under_dot_shipwright(module: str) -> None:
    """Every generator targets .shipwright/compliance/, never compliance/ at the root."""
    assert importlib.import_module(module).COMPLIANCE_DIR == ".shipwright/compliance"
