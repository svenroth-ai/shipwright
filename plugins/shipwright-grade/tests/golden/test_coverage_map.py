"""P8 on the unchanged skill: inventory, prose and criteria are all covered, and a gap is reported."""

from __future__ import annotations

import copy

import golden_trace as gt
import pytest

from . import oracle
from . import coverage_check as cov
from .scenarios import SCENARIOS

pytestmark = pytest.mark.covers("FR-01.18")

_RUNS = [f"{s.id}/{r['label']}" for s in SCENARIOS.values() for r in s.runs]


def test_every_inventory_section_names_a_scenario():
    assert cov.check_p8a(cov.coverage_map(), SCENARIOS) == []


def test_every_command_and_conditional_of_the_pinned_prose_is_mapped():
    assert cov.check_p8b(cov.coverage_map(), _RUNS) == []


def test_every_criterion_is_judged_and_declared():
    assert len(cov.spec_acs()) == 9
    declared = [ac for s in SCENARIOS.values() for ac in s.acs]
    assert cov.check_p8c(declared, oracle.JUDGES) == []


def test_the_pinned_prose_is_the_one_the_map_was_written_for():
    assert gt.file_sha256(cov.PIN_PATH) == cov.coverage_map()["pinned_sha256"]


def test_a_dropped_entry_and_an_invented_one_are_both_reported():
    mapping = copy.deepcopy(cov.coverage_map())
    del mapping["lines"]["97"], mapping["inventory"]["Shipwright Grade > Usage"]
    mapping["lines"]["1"] = {"replayed": ["S9/none"]}
    assert len(cov.check_p8b(mapping, _RUNS)) == 3
    assert len(cov.check_p8a(mapping, SCENARIOS)) == 1
    assert cov.check_p8c([], []) != []
    invented = [*cov.spec_acs(), "FR-01.18/AC99"]
    assert cov.check_p8c(invented, cov.spec_acs()) == ["FR-01.18/AC99: not a criterion of the spec"]
