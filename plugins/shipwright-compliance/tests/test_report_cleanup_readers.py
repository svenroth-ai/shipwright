"""The reshaped ``change-history.md`` and ``sbom.md`` still satisfy every reader that consumes them (U6d).

Both stay at their path with the provenance header; the WebUI lists them by name and the verifiers
read the header. The reader inventory (which file names the path) is pinned in
``shared/tests/test_report_cleanup_readers_inventory.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.lib import change_history, sbom_generator
from scripts.lib.collectors._types import CommitEntry, DependencyInfo
from scripts.lib.data_collector import ComplianceData

pytestmark = pytest.mark.covers("FR-01.10/AC22")


def _data(tmp_path: Path) -> ComplianceData:
    data = ComplianceData(project_root=tmp_path, timestamp="2026-12-05T00:00:00Z", run_id="run-1")
    data.commits = [CommitEntry("h1", "feat", None, "one", "2026-12-01", "Sven"),
                    CommitEntry("h2", "fix", None, "two", "2026-12-02", "Sven",
                                co_authors=("Claude Sonnet 5.5 <noreply@anthropic.com>",))]
    data.dependencies = [DependencyInfo("requests", "2.31.0", "runtime", "Apache-2.0", "pypi")]
    return data


def test_both_files_are_written_at_the_paths_the_readers_name(tmp_path: Path):
    data = _data(tmp_path)
    assert change_history.generate_file(tmp_path, data) == tmp_path / ".shipwright" / "compliance" / "change-history.md"
    assert sbom_generator.generate_file(tmp_path, data) == tmp_path / ".shipwright" / "compliance" / "sbom.md"
    assert (tmp_path / ".shipwright" / "compliance" / "sbom.cdx.json").is_file()


@pytest.mark.parametrize("make", [change_history.generate, sbom_generator.generate])
def test_the_provenance_header_precedes_every_section(tmp_path: Path, make):
    lines = make(_data(tmp_path)).splitlines()
    first_section = next(i for i, l in enumerate(lines) if l.startswith("## "))
    header = "\n".join(lines[:first_section])
    assert "Generated: 2026-12-05T00:00:00Z" in header and "Source-State: run=run-1" in header


def test_the_real_producer_markers_the_refresh_tests_look_for_survive(tmp_path: Path):
    """``shared/tests/_real_producer_fixtures.py``: ``| Total commits | 2 |`` and the package name."""
    data = _data(tmp_path)
    assert "| Total commits | 2 |" in change_history.generate(data)
    assert "requests" in sbom_generator.generate(data)


def test_the_stub_is_much_smaller_than_the_old_listing_so_the_release_floor_needs_allow_shrink(tmp_path: Path):
    """Pinned limit: the first release after U6d trips ``content_floor_violation`` for change-history.md once.

    A committed copy with a per-commit table is far above twice the stub, so the 50 percent floor refuses
    it unless the release passes ``--allow-shrink`` (the changelog drop and ``docs/hooks-and-pipeline.md``
    say so). When this stops being true the note in those documents must go.
    """
    from lib.compliance_refresh import content_floor_violation  # noqa: PLC0415 - shared/scripts/lib

    old = ("# Commit Change Log\n\n" + "\n".join(f"| 2026-12-01 | scope | change {i} | h{i} |" for i in range(80))).encode()
    new = change_history.generate(_data(tmp_path)).encode()
    assert content_floor_violation(old, new)
    assert content_floor_violation(old, new, allow_shrink=True) is None
