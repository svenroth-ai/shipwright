"""P8c and the orphan-trace guard, the two coverage checks that outlive the inventory (pilot unit P7)."""

from __future__ import annotations

import pytest

from . import oracle, scenario_index
from .scenario_core import GOLDEN_DIR

pytestmark = pytest.mark.covers("FR-01.09")  # a check of the golden-trace harness for the changelog pilot; no AC is claimed


def test_p8c_every_ac_of_fr_01_09_is_asserted_through_the_oracle():
    declared = {ac for scenario in scenario_index.all_scenarios().values() for ac in scenario.acs}
    assert scenario_index.check_p8c(declared, oracle.JUDGES) == []
    assert len(scenario_index.spec_acs()) == 16


def test_ac16_has_no_exemption_a_replay_scenario_declares_it_and_the_oracle_judges_it():
    """D116 (unit U8b): the replay runs the live merge line, so AC16 is asserted like every other AC. The exemption it had until the
    pinned prose was re-pinned (``UNIT_TESTED_UNTIL_U6``) is gone, and so is every other way to leave an AC out of P8c."""
    declared = {ac for scenario in scenario_index.all_scenarios().values() for ac in scenario.acs}
    assert "FR-01.09/AC16" in declared and "FR-01.09/AC16" in oracle.JUDGES
    assert scenario_index.JUDGEMENT_ONLY == {} and not hasattr(scenario_index, "UNIT_TESTED_UNTIL_U6")
    pinned = (GOLDEN_DIR / "pinned_prose" / "SKILL.md.pin").read_text(encoding="utf-8")
    assert "--match-head-commit {head}" in pinned and "gh pr merge --merge --delete-branch" not in pinned  # the pin names the live merge line


def test_p8c_goes_red_for_an_ac_no_scenario_declares_or_no_oracle_judges():
    declared = {ac for scenario in scenario_index.all_scenarios().values() for ac in scenario.acs} - {"FR-01.09/AC12"}
    problems = scenario_index.check_p8c(declared, oracle.JUDGES - {"FR-01.09/AC05"})
    assert any("AC12" in p for p in problems) and any("AC05" in p for p in problems)


def test_every_scenario_has_its_committed_traces_and_no_trace_is_orphaned():
    expected = {s.trace_name(layout) for s in scenario_index.all_scenarios().values() for layout in s.layouts}
    assert expected == {p.name for p in GOLDEN_DIR.glob("*.trace.json")}
