"""The runner contract names fix-round renewal and forbids editing gate scripts."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "plugins/shipwright-iterate/agents/sub-iterate-runner.md"
REF = ROOT / "plugins/shipwright-iterate/skills/iterate/references/runner-fix-rounds-and-gates.md"
CAMPAIGN = ROOT / "plugins/shipwright-iterate/skills/iterate/references/campaign-mode.md"


@pytest.mark.covers("FR-01.28/AC168")
def test_runner_binds_fix_rounds_and_gate_scripts():
    text = RUNNER.read_text(encoding="utf-8")
    assert "append_iterate_entry.py --replace" in text
    assert "NEVER edits, stubs or skips a gate script" in text
    assert "runner-fix-rounds-and-gates.md" in text


@pytest.mark.covers("FR-01.28/AC167")
@pytest.mark.covers("FR-01.28/AC168")
def test_reference_covers_rounds_and_gates():
    text = REF.read_text(encoding="utf-8")
    for needle in ("Re-run F0", "build_test_results.py", "--replace", "never edits"):
        assert needle in text, needle


@pytest.mark.covers("FR-01.28/AC169")
def test_reference_ends_a_revoked_runner_without_reassigning_during_a_drain():
    text = REF.read_text(encoding="utf-8")
    for needle in ("lease_revoked", "new attempt", "`held -> pending`", "During a drain nothing is reassigned"):
        assert needle in text, needle
    assert "NEVER reclaimed" in " ".join(CAMPAIGN.read_text(encoding="utf-8").split())


@pytest.mark.covers("FR-01.28/AC169")
def test_orchestrator_reassigns_a_revoked_unit():
    assert "never continued by the same runner" in CAMPAIGN.read_text(encoding="utf-8")


@pytest.mark.covers("FR-01.28/AC167")
def test_replace_flag_exists_on_the_cli():
    tool = ROOT / "shared/scripts/tools/append_iterate_entry.py"
    assert '"--replace"' in tool.read_text(encoding="utf-8")
