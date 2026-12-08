"""Aggregator does not duplicate the run_id entry as a second ADR-NNN note.

Canonical anchor = run_id (iterate-2026-07-17-arch-doc-refresh-harden): the
iterate flow hand-writes a run_id-keyed bullet at F2 (F11's
``check_architecture_documented`` enforces its presence), so folding the drop at
release must NOT add a second ``ADR-NNN`` note for the same change. The
ADR<->run_id mapping still lands in ``decision_log.md`` via ``format_entry``'s
``**Run-ID:**`` line. An undocumented drop and the direct path
(``append_decision``) leave one canonical note in the doc inbox, never a line in
``architecture.md`` (agent-docs B1).
"""

from __future__ import annotations

import pytest
from pathlib import Path

from lib.doc_bullets import pending
from tools.aggregate_decisions import aggregate
from tools.write_decision_drop import write_decision_drop
from tools.write_decision_log import DECISION_LOG_HEADER, append_decision


def _seed(tmp_path: Path, arch_body: str = "") -> tuple[Path, Path]:
    ad = tmp_path / ".shipwright" / "agent_docs"
    ad.mkdir(parents=True, exist_ok=True)
    dlog = ad / "decision_log.md"
    dlog.write_text(DECISION_LOG_HEADER, encoding="utf-8")
    arch = ad / "architecture.md"
    arch.write_text(
        "# Architecture\n\n## Architecture Updates\n" + arch_body, encoding="utf-8"
    )
    return dlog, arch


def _notes(root: Path) -> list[str]:
    return [b.text for b in pending(root)[0]]


@pytest.mark.covers("FR-01.11")
def test_documented_run_id_appends_zero_arch_lines(tmp_path: Path):
    run_id = "iterate-2026-07-17-example"
    # The F2 run_id bullet is ALREADY present in architecture.md.
    dlog, arch = _seed(
        tmp_path,
        f"- **{run_id}** (2026-07-17): Component — did a thing. "
        f"→ decision_log (Run-ID)\n",
    )
    before = arch.read_text(encoding="utf-8")
    write_decision_drop(
        tmp_path, run_id=run_id, section="Iterate — x", title="Refactor",
        context="c", decision="d", consequences="k",
        architecture_impact="component", supersedes="none", kind="decision",
    )
    aggregate(tmp_path)
    after = arch.read_text(encoding="utf-8")
    # architecture.md is byte-unchanged and no note was added.
    assert after == before, after
    assert _notes(tmp_path) == []
    assert "ADR-" not in after.split("## Architecture Updates", 1)[1]
    # But the ADR + Run-ID linkage DID land in decision_log.md.
    dl = dlog.read_text(encoding="utf-8")
    assert "ADR-001" in dl
    assert f"**Run-ID:** {run_id}" in dl


@pytest.mark.covers("FR-01.11")
def test_undocumented_run_id_leaves_one_canonical_note(tmp_path: Path):
    run_id = "iterate-2026-07-17-orphan"
    _, arch = _seed(tmp_path, "")  # run_id NOT present -> fallback note
    before = arch.read_text(encoding="utf-8")
    write_decision_drop(
        tmp_path, run_id=run_id, section="Iterate — x", title="Orphan change",
        context="c", decision="d", consequences="k",
        architecture_impact="component", supersedes="none", kind="decision",
    )
    aggregate(tmp_path)
    assert arch.read_text(encoding="utf-8") == before
    [note] = _notes(tmp_path)
    assert note.startswith("- **ADR-001**")
    assert "Component — Orphan change. → decision_log (ADR-001)" in note


@pytest.mark.covers("FR-01.11")
def test_direct_path_leaves_one_canonical_note(tmp_path: Path):
    _, arch = _seed(tmp_path, "")
    before = arch.read_text(encoding="utf-8")
    append_decision(
        tmp_path, section_ref="Build — x", commit_hash="abc",
        context="c", decision="Did a direct thing.", consequences="ok",
        title="Direct thing", architecture_impact="component",
    )
    assert arch.read_text(encoding="utf-8") == before
    [note] = _notes(tmp_path)
    assert "Component — Direct thing. → decision_log (ADR-001)" in note


@pytest.mark.covers("FR-01.11")
def test_run_id_only_in_prose_still_gets_a_note(tmp_path: Path):
    # The run_id appears only in PROSE (a Data Flow line), not as an entry of the
    # update list, so the release still leaves a note (no whole-file match).
    run_id = "iterate-2026-07-17-prose-only"
    ad = tmp_path / ".shipwright" / "agent_docs"
    ad.mkdir(parents=True, exist_ok=True)
    (ad / "decision_log.md").write_text(DECISION_LOG_HEADER, encoding="utf-8")
    (ad / "architecture.md").write_text(
        f"# A\n\n## Data Flow\nThe {run_id} change reworked the widget.\n\n"
        "## Architecture Updates\n",
        encoding="utf-8",
    )
    write_decision_drop(
        tmp_path, run_id=run_id, section="Iterate — x", title="Prose only",
        context="c", decision="d", consequences="k",
        architecture_impact="component", supersedes="none", kind="decision",
    )
    aggregate(tmp_path)
    [note] = _notes(tmp_path)
    assert "Component — Prose only. → decision_log (ADR-001)" in note
