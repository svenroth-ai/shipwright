"""Inventory of every reader of ``change-history.md`` and ``sbom.md`` (intent pyramid U6d).

Both files keep their path with a short body: the Command Center WebUI (a separate repository)
lists them by name in the Ship's Log, skips a missing one silently, and its e2e fixtures seed
both. Dropping or renaming either is therefore a cross-repo change, and this pin names every
Shipwright reader so that a rename fails here first instead of in a verifier at runtime.

The readers do not all ignore the body: ``shared/tests/_real_producer_fixtures.py`` asserts the
row ``| Total commits | 2 |`` in ``change-history.md`` and the package name in ``sbom.md`` (kept:
the stub still carries the AI attribution table, the folded table still lists every package);
``audit_staleness.py`` compares the body with a fresh render; ``compliance_refresh`` judges the
size of the regenerated body against the committed one (``CONTENT_FLOOR_RATIO``, see
``docs/hooks-and-pipeline.md``). The rest use the path or the provenance header.
"""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

#: Reader -> the literal it must still carry.
CHANGE_HISTORY_READERS = {
    "plugins/shipwright-run/scripts/lib/phase_validators_late.py": "change-history.md",
    "shared/scripts/tools/verifiers/infrastructure_checks.py": "change-history.md",
    "plugins/shipwright-compliance/scripts/audit/audit_staleness.py": "change-history.md",
    "plugins/shipwright-compliance/scripts/lib/compliance_report.py": "change-history.md",
    "plugins/shipwright-adopt/scripts/lib/dry_run_reporter.py": "change-history.md",
    "plugins/shipwright-security/scripts/lib/pr_review_skip_safety.py": "change-history.md",
    "shared/scripts/lib/compliance_refresh.py": "change-history.md",
    "shared/scripts/lib/artifact_migrations.py": "change-history.md",
    "shared/tests/_real_producer_fixtures.py": "change-history.md",
}
SBOM_READERS = {
    "plugins/shipwright-run/scripts/lib/phase_validators_late.py": "sbom.md",
    "shared/scripts/tools/verifiers/infrastructure_checks.py": "sbom.md",
    "plugins/shipwright-compliance/scripts/audit/audit_staleness.py": "sbom.md",
    "plugins/shipwright-compliance/scripts/audit/group_e.py": "sbom",
    "plugins/shipwright-compliance/scripts/lib/compliance_report.py": "sbom.md",
    "plugins/shipwright-compliance/scripts/tools/update_compliance.py": "sbom",
    "plugins/shipwright-adopt/scripts/lib/dry_run_reporter.py": "sbom.md",
    "plugins/shipwright-security/scripts/lib/pr_review_skip_safety.py": "sbom.md",
    "shared/scripts/lib/compliance_refresh.py": "sbom.md",
    "shared/scripts/lib/churn_merge.py": "sbom",
    "shared/tests/_real_producer_fixtures.py": "sbom.md",
}


@pytest.mark.covers("FR-01.10/AC21")
@pytest.mark.parametrize("rel,literal", sorted(CHANGE_HISTORY_READERS.items()))
def test_change_history_reader_still_names_the_file(rel: str, literal: str):
    path = ROOT / rel
    assert path.is_file(), f"reader moved or removed: {rel}"
    assert literal in path.read_text(encoding="utf-8")


@pytest.mark.covers("FR-01.10/AC22")
@pytest.mark.parametrize("rel,literal", sorted(SBOM_READERS.items()))
def test_sbom_reader_still_names_the_file(rel: str, literal: str):
    path = ROOT / rel
    assert path.is_file(), f"reader moved or removed: {rel}"
    assert literal in path.read_text(encoding="utf-8")


@pytest.mark.covers("FR-01.10/AC21")
def test_both_files_are_still_derived_markdown_snapshots_and_the_cyclonedx_file_is_beside_them():
    from lib.derived_snapshots import DERIVED_MDS, DERIVED_SNAPSHOTS, SBOM_CDX  # noqa: PLC0415 - shared/scripts/lib

    assert ".shipwright/compliance/change-history.md" in DERIVED_MDS
    assert ".shipwright/compliance/sbom.md" in DERIVED_MDS
    assert SBOM_CDX in DERIVED_SNAPSHOTS
    assert SBOM_CDX.rsplit("/", 1)[0] == ".shipwright/compliance"


@pytest.mark.covers("FR-01.10/AC22")
def test_the_cyclonedx_file_is_ignored_by_both_gitignore_copies():
    for rel in (".gitignore", "shared/templates/shipwright-gitignore.template"):
        lines = (ROOT / rel).read_text(encoding="utf-8").splitlines()
        assert "/.shipwright/compliance/sbom.cdx.json" in lines, rel
