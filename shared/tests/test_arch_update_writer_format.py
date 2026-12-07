"""Format regression for ``write_decision_log._append_architecture_update``.

The note a directly recorded decision leaves behind goes to the doc inbox
(agent-docs B1), never into ``architecture.md``, and keeps the canonical
one-line shape. Kept in its own file so ``test_write_decision_log.py`` stays
under the 300-line guideline.
"""

from __future__ import annotations

import pytest
from pathlib import Path

from lib.doc_bullets import pending
from tools.write_decision_log import _append_architecture_update

SEED = "# Architecture\n\n## Architecture Updates\n"


def _seed_arch_doc(project_root: Path) -> Path:
    doc = project_root / ".shipwright" / "agent_docs"
    doc.mkdir(parents=True, exist_ok=True)
    arch = doc / "architecture.md"
    arch.write_text(SEED, encoding="utf-8", newline="\n")
    return arch


def _notes(project_root: Path) -> list[str]:
    return sorted(b.text for b in pending(project_root)[0])


@pytest.mark.covers("FR-01.11")
def test_every_decision_gets_its_own_note_and_the_doc_is_untouched(tmp_path: Path):
    arch = _seed_arch_doc(tmp_path)
    _append_architecture_update(tmp_path, 1, "component", "first", entry_date="2026-06-14")
    _append_architecture_update(tmp_path, 2, "component", "second", entry_date="2026-06-14")
    assert arch.read_text(encoding="utf-8") == SEED
    assert _notes(tmp_path) == [
        "- **ADR-001** (2026-06-14): Component — first. → decision_log (ADR-001)",
        "- **ADR-002** (2026-06-14): Component — second. → decision_log (ADR-002)",
    ]


@pytest.mark.covers("FR-01.11")
def test_canonical_shape_carries_impact_word_and_arrow(tmp_path: Path):
    _seed_arch_doc(tmp_path)
    _append_architecture_update(tmp_path, 7, "data-flow", "did a thing.", entry_date="2026-07-17")
    assert _notes(tmp_path) == ["- **ADR-007** (2026-07-17): Data-flow — did a thing. → decision_log (ADR-007)"]


@pytest.mark.covers("FR-01.11")
def test_multiline_summary_collapses_to_single_bullet(tmp_path: Path):
    # A newline in the summary must NOT inject a second Markdown bullet.
    _seed_arch_doc(tmp_path)
    _append_architecture_update(
        tmp_path, 9, "component", "line one\n- **ADR-999** injected\nline two.", entry_date="2026-07-17",
    )
    assert _notes(tmp_path) == [
        "- **ADR-009** (2026-07-17): Component — line one - **ADR-999** injected "
        "line two. → decision_log (ADR-009)"
    ]
