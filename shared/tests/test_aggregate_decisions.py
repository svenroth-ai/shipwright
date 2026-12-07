"""Tests for shared/scripts/tools/aggregate_decisions.py."""

from __future__ import annotations

import json

import pytest

from tools.aggregate_decisions import aggregate, drop_dir
from shared.tests._aggregate_decisions_fixtures import _drop, _log, _seed_log


def test_no_drops_is_noop(tmp_path):
    result = aggregate(tmp_path)
    assert result["aggregated"] == 0
    assert result["adr_numbers"] == []


@pytest.mark.covers("FR-01.09/AC05")
def test_aggregates_drops_into_decision_log(tmp_path):
    """Spec FR-01.09/AC05: two decision records developed in parallel (each
    keyed by run_id, not pre-assigned a number) get their sequential ADR
    numbers assigned at this ONE aggregation point, so they can never
    collide."""
    _seed_log(
        tmp_path,
        "# Decision Log\n\n### ADR-005: prior\n- **Date:** 2026-01-01\n",
    )
    _drop(tmp_path, "iterate-20260515-aaa")
    _drop(tmp_path, "iterate-20260515-bbb")
    result = aggregate(tmp_path)
    assert result["aggregated"] == 2
    assert result["adr_numbers"] == [6, 7]
    log_text = _log(tmp_path).read_text(encoding="utf-8")
    assert "### ADR-006:" in log_text
    assert "### ADR-007:" in log_text
    # run-id traceability line linking run-id ↔ ADR-NNN
    assert "**Run-ID:** iterate-20260515-aaa" in log_text
    assert "**Run-ID:** iterate-20260515-bbb" in log_text


def test_drops_deleted_after_aggregation(tmp_path):
    _seed_log(tmp_path, "# Decision Log\n")
    d1 = _drop(tmp_path, "iterate-20260515-aaa")
    aggregate(tmp_path)
    assert not d1.exists()


def test_dry_run_changes_nothing(tmp_path):
    _seed_log(tmp_path, "# Decision Log\n")
    d1 = _drop(tmp_path, "iterate-20260515-aaa")
    before = _log(tmp_path).read_text(encoding="utf-8")
    result = aggregate(tmp_path, dry_run=True)
    assert result["aggregated"] == 1
    assert result["dry_run"] is True
    assert d1.exists()  # drop NOT deleted under dry-run
    assert _log(tmp_path).read_text(encoding="utf-8") == before


def test_numbering_starts_at_one_for_empty_log(tmp_path):
    # No decision_log.md on disk at all.
    _drop(tmp_path, "iterate-20260515-aaa")
    result = aggregate(tmp_path)
    assert result["adr_numbers"] == [1]
    assert _log(tmp_path).exists()


def test_malformed_drop_recorded_but_others_processed(tmp_path):
    _seed_log(tmp_path, "# Decision Log\n")
    _drop(tmp_path, "iterate-20260515-good")
    bad = (
        tmp_path / ".shipwright" / "agent_docs" / "decision-drops" / "bad_001.json"
    )
    bad.write_text("{not json", encoding="utf-8")
    result = aggregate(tmp_path)
    assert result["aggregated"] == 1
    assert any("bad_001" in e for e in result["errors"])
    assert bad.exists()  # malformed drop left in place for the operator


def test_authoring_date_preserved(tmp_path):
    _seed_log(tmp_path, "# Decision Log\n")
    drop = _drop(tmp_path, "iterate-20260515-aaa")
    data = json.loads(drop.read_text(encoding="utf-8"))
    data["date"] = "2025-01-02"  # distinct from today
    drop.write_text(json.dumps(data), encoding="utf-8")
    aggregate(tmp_path)
    assert "**Date:** 2025-01-02" in _log(tmp_path).read_text(encoding="utf-8")


@pytest.mark.covers("FR-01.11")
def test_architecture_impact_goes_to_the_doc_inbox(tmp_path):
    _seed_log(tmp_path, "# Decision Log\n")
    arch = tmp_path / ".shipwright" / "agent_docs" / "architecture.md"
    arch.write_text("# Architecture\n", encoding="utf-8")
    _drop(tmp_path, "iterate-20260515-aaa", architecture_impact="component")
    aggregate(tmp_path)
    assert arch.read_text(encoding="utf-8") == "# Architecture\n"
    notes = list((arch.parent / "decision-drops" / "bullets").glob("architecture--ADR-001--*.md"))
    assert len(notes) == 1


def test_drop_dir_resolves_the_calling_checkout_not_main(git_origin_repo, make_worktree):
    """aggregate_decisions.drop_dir resolves against its OWN project_root —
    symmetric with write_decision_drop.drop_dir, so the producer and the
    consumer never disagree on where the drop files live. Since
    iterate-2026-08-08-track-decision-drops neither redirects to the main
    repo: the directory is tracked, so a worktree's own drops are exactly
    the ones not yet merged into main."""
    work, _ = git_origin_repo
    wt = make_worktree(work, "agg-wt")
    assert drop_dir(wt).resolve() == (
        wt / ".shipwright" / "agent_docs" / "decision-drops"
    ).resolve()
    assert drop_dir(wt).resolve() != (
        work / ".shipwright" / "agent_docs" / "decision-drops"
    ).resolve()
