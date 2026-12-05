"""Inventory of every reader of ``.shipwright/compliance/test-evidence.md`` (intent pyramid U6a2).

The file is read by name (existence, freshness header, snapshot lists, adopt seeding), and by the
Command Center WebUI (a separate repository, which lists it and skips it silently when it is
missing). Dropping or renaming it is therefore a cross-repo change: this pin names every
Shipwright reader, so a rename or removal fails here first instead of in a verifier at
runtime. Each entry must still name the file (`churn_merge` builds the name from a stem). `pr_review_skip_safety.py`, named by the spec, names the file only in a comment (split over two lines, so it is not pinned here) and is not a body reader; the list is the inventory the ADR records.
"""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

#: Reader -> the literal it must still carry. Body-reading is never needed: all of them use the
#: path or the provenance header, which the reshaped report keeps.
READERS = {
    "plugins/shipwright-run/scripts/lib/phase_validators_late.py": "test-evidence.md",
    "shared/scripts/test_evidence_phase_source.py": "test-evidence.md",
    "shared/scripts/tools/verifiers/iterate_compliance.py": "test-evidence.md",
    "shared/scripts/tools/verifiers/test_evidence_phase.py": "test-evidence.md",
    "plugins/shipwright-compliance/scripts/audit/audit_staleness.py": "test-evidence.md",
    "plugins/shipwright-compliance/scripts/lib/_control_block.py": "test-evidence.md",
    "plugins/shipwright-compliance/scripts/lib/compliance_report.py": "test-evidence.md",
    "plugins/shipwright-adopt/scripts/lib/dry_run_reporter.py": "test-evidence.md",
    "shared/scripts/lib/churn_merge.py": "test-evidence",
    "plugins/shipwright-compliance/scripts/lib/test_evidence.py": "test-evidence.md",
}


@pytest.mark.covers("FR-01.10")
@pytest.mark.parametrize("rel,literal", sorted(READERS.items()))
def test_reader_still_names_the_file(rel: str, literal: str):
    path = ROOT / rel
    assert path.is_file(), f"reader moved or removed: {rel}"
    assert literal in path.read_text(encoding="utf-8")


@pytest.mark.covers("FR-01.10")
def test_the_file_is_still_a_derived_markdown_snapshot():
    from lib.derived_snapshots import DERIVED_MDS  # noqa: PLC0415 - shared/scripts/lib

    assert ".shipwright/compliance/test-evidence.md" in DERIVED_MDS
