"""The reshaped ``test-evidence.md`` still satisfies every reader that consumes it (intent pyramid U6a2).

The file stays at its path with its provenance header: the WebUI lists it by name and the
verifiers read the header, never the body. This pins the three things readers rely on
against the REAL generator output: the path, the header, and the phase stamp round trip.
The reader inventory itself (which file names the path) is pinned in
``shared/tests/test_test_evidence_readers_inventory.py``.
"""

from __future__ import annotations


import pytest
import sys
from pathlib import Path

from scripts.lib.data_collector import ComplianceData, RequirementInfo, WorkEvent
from scripts.lib.test_evidence import generate, generate_file

_SHARED = Path(__file__).resolve().parents[3] / "shared" / "scripts"
if str(_SHARED) not in sys.path:
    sys.path.insert(0, str(_SHARED))
from source_state import strip_banner  # noqa: E402
from test_evidence_phase_source import (  # noqa: E402
    PhaseRunSource,
    parse_phase_source,
    stamp_phase_source,
    strip_phase_source,
)


def _data(tmp_path: Path) -> ComplianceData:
    data = ComplianceData(project_root=tmp_path, timestamp="2026-12-05T00:00:00Z", run_id="run-1")
    data.requirements = [RequirementInfo(id="FR-01.01", text="Login works", priority="Must", split="01-auth")]
    data.work_events = [WorkEvent(
        id="evt-aaaa1111", timestamp="2026-12-05T10:00:00Z", source="iterate", description="x",
        tests_passed=10, tests_total=10, affected_frs=["FR-01.01"],
    )]
    return data


@pytest.mark.covers("FR-01.10")
def test_file_is_written_at_the_path_the_readers_name(tmp_path: Path):
    path = generate_file(tmp_path, _data(tmp_path))
    assert path == tmp_path / ".shipwright" / "compliance" / "test-evidence.md"
    assert path.read_text(encoding="utf-8").startswith("# Test Evidence Report\n")


@pytest.mark.covers("FR-01.10")
def test_provenance_header_precedes_every_section(tmp_path: Path):
    lines = generate(_data(tmp_path)).splitlines()
    first_section = next(i for i, l in enumerate(lines) if l.startswith("## "))
    header = "\n".join(lines[:first_section])
    assert "Generated: 2026-12-05T00:00:00Z" in header
    assert "Source-State: run=run-1" in header


@pytest.mark.covers("FR-01.10")
def test_header_readers_do_not_depend_on_the_body(tmp_path: Path):
    """Replace everything below the header with unrelated text: the header consumers still work."""
    path = generate_file(tmp_path, _data(tmp_path))
    stamp_phase_source(path, PhaseRunSource("test", "run-xyz"))
    text = path.read_text(encoding="utf-8")
    header, _, _ = text.partition("\n## ")
    mutated = header + "\n## Anything\n\nNot the generated body.\n"
    assert parse_phase_source(mutated, "test") == PhaseRunSource("test", "run-xyz")
    assert "Generated: 2026-12-05T00:00:00Z" in mutated and "Source-State: run=run-1" in mutated


@pytest.mark.covers("FR-01.10")
def test_phase_stamp_round_trips_and_staleness_ignores_it(tmp_path: Path):
    path = generate_file(tmp_path, _data(tmp_path))
    stamp_phase_source(path, PhaseRunSource("test", "run-xyz"))
    text = path.read_text(encoding="utf-8")
    assert parse_phase_source(text, "test") == PhaseRunSource("test", "run-xyz")
    stripped = strip_phase_source(text)
    assert "Test-Evidence-Phase" not in stripped
    assert "Source-State" not in strip_banner(stripped)
