"""Routing-SSoT guards for the notes about the agent docs.

The impact -> (target doc, section) mapping is defined once in
``lib.architecture_doc.IMPACT_TARGETS`` and consumed by the oracle (F11 gate +
Group-F detective), the producer (``write_decision_log``), and the F2.md
instruction. These tests pin producer + instruction to the SSoT so the three
cannot silently diverge. (The state of this repo's own docs is checked in
``shared/tests/test_agent_docs_this_repo.py``.)
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_REPO_ROOT / "shared" / "scripts"))
sys.path.insert(0, str(_REPO_ROOT / "shared" / "scripts" / "tools"))

import write_decision_log  # noqa: E402
from lib.architecture_doc import IMPACT_TARGETS, REAL_IMPACTS  # noqa: E402

# --- routing SSoT: producer matches IMPACT_TARGETS --------------------------


def _seed_doc(proj: Path, filename: str, header: str) -> None:
    doc = proj / ".shipwright" / "agent_docs"
    doc.mkdir(parents=True, exist_ok=True)
    (doc / filename).write_text(f"# {filename}\n\n{header}\n", encoding="utf-8")


@pytest.mark.covers("FR-01.11")
@pytest.mark.parametrize("impact", sorted(REAL_IMPACTS))
def test_writer_routes_per_impact_targets(tmp_path: Path, impact: str):
    """write_decision_log._append_architecture_update leaves a doc-inbox note for
    the file IMPACT_TARGETS prescribes, and changes no document. This pins the
    producer's routing to the SSoT by behavior (no source coupling needed)."""
    filename, _header = IMPACT_TARGETS[impact]
    proj = tmp_path / "proj"
    # Seed BOTH docs so a mis-route would still find a writable target.
    _seed_doc(proj, "architecture.md", "## Architecture Updates")
    _seed_doc(proj, "conventions.md", "## Convention Updates")
    doc = proj / ".shipwright" / "agent_docs"
    before = {n: (doc / n).read_bytes() for n in ("architecture.md", "conventions.md")}

    note = write_decision_log._append_architecture_update(proj, 7, impact, "summary")
    assert Path(note).name.startswith(f"{filename[:-3]}--ADR-007--")
    assert {n: (doc / n).read_bytes() for n in before} == before


def test_writer_ignores_none_impact(tmp_path: Path):
    proj = tmp_path / "proj"
    _seed_doc(proj, "architecture.md", "## Architecture Updates")
    assert write_decision_log._append_architecture_update(proj, 7, "none", "x") is None


# --- routing SSoT: F2.md instruction matches IMPACT_TARGETS ------------------


def _f2_text() -> str:
    f2 = (
        _REPO_ROOT / "plugins" / "shipwright-iterate" / "skills" / "iterate"
        / "references" / "F2.md"
    )
    return f2.read_text(encoding="utf-8", errors="ignore")


def test_f2_documents_canonical_routing():
    """F2.md must name each impact's canonical target section so the agent
    hand-appends to the same place the producer + oracle expect."""
    text = _f2_text()
    # convention → conventions.md ## Convention Updates
    assert "## Convention Updates" in text
    assert "conventions.md" in text
    # component / data-flow → architecture.md ## Architecture Updates
    assert "## Architecture Updates" in text
    assert "architecture.md" in text
