"""The skill text keeps its section on the report's outside reader (FR-01.18/AC01, finding F-11).

Ten shared tests read that section (``shared/tests/test_cross_repo_contract_documented.py``),
but the conversion's search for tests that read the skill text covers this plugin's own
tests only and reports none. So the section is pinned here: it must keep what those tests
look for, and those tests must still be there. Thinning the skill keeps the section or
moves the ten tests with it.

The three other tests that name the skill text (``test_check_plugin_conversion_grade.py``,
``test_check_prompt_mechanics.py`` and ``test_check_prompt_mechanics_hardening.py``) read its
commands and its form, not this section, and are not part of the pin.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

pytestmark = pytest.mark.covers("FR-01.18/AC01")

_REPO = Path(__file__).resolve().parents[3]
_SKILL = _REPO / "plugins/shipwright-grade/skills/grade/SKILL.md"
_SHARED = _REPO / "shared/tests/test_cross_repo_contract_documented.py"
_HEADING = "Cross-repo contract"

# What the shared tests look for in the section, one entry per thing they assert.
_MARKERS = (
    "Command Center", "shipwright-webui", "requires a corresponding WebUI change", "half-empty card",
    "MAJOR", "MINOR", "schema_version", "origin/main", "frozen",
    "binds this side only", "receiving side's own requirement",
    "--no-clone", "network_enrichments", "left the machine",
)

# The ten shared tests that read the grade skill text: (class, test) as they stand today.
_SHARED_TESTS = (
    ("TestTheSkillPointsAtTheConsumer", "test_the_skill_itself_flags_the_contract"),
    ("TestSkillStatesTheContract", "test_it_has_a_cross_repo_contract_section"),
    ("TestSkillStatesTheContract", "test_it_names_the_consumer"),
    ("TestSkillStatesTheContract", "test_it_states_that_a_change_here_needs_a_change_there"),
    ("TestSkillStatesTheContract", "test_it_explains_the_failure_mode"),
    ("TestSkillStatesTheContract", "test_it_spells_out_the_version_semantics"),
    ("TestSkillStatesTheContract", "test_it_says_the_baseline_is_frozen_against_main"),
    ("TestSkillStatesTheContract", "test_it_states_the_contract_binds_this_side_only"),
    ("TestGradeDocumentsTheCloneCost", "test_target_resolution_is_stated_as_part_of_the_contract"),
    ("TestGradeDocumentsTheCloneCost", "test_the_network_receipt_is_named_load_bearing"),
)


def _section() -> str:
    text = _SKILL.read_text(encoding="utf-8")
    assert _HEADING in text, f"the skill text no longer has its {_HEADING!r} section: the shared contract tests read it"
    start = text.index(_HEADING)
    end = text.find("\n## ", start)   # the section runs to the next second-level heading
    return text[start:] if end == -1 else text[start:end]


def test_the_skill_text_keeps_the_contract_section_the_shared_tests_read():
    section = _section()
    missing = [m for m in _MARKERS if m not in section]
    assert not missing, f"the {_HEADING!r} section lost what the shared contract tests read: {missing}"
    assert "tempdir" in section or "throwaway" in section, "the section no longer says the target is cloned into a throwaway directory"


def test_the_ten_shared_tests_that_read_the_contract_section_are_still_there():
    tree = ast.parse(_SHARED.read_text(encoding="utf-8"))
    present = {(c.name, f.name) for c in tree.body if isinstance(c, ast.ClassDef)
               for f in c.body if isinstance(f, ast.FunctionDef)}
    gone = [pair for pair in _SHARED_TESTS if pair not in present]
    assert not gone, f"moved or removed without this pin: {gone}; move the pin with them"
    source = _SHARED.read_text(encoding="utf-8")
    for needle in ('GRADE_SKILL = _REPO_ROOT / "plugins/shipwright-grade/skills/grade/SKILL.md"',
                   "GRADE_CONTRACT = [GRADE_SKILL]", '[GRADE_SKILL, ADOPT_CONTRACT_REF]'):
        assert needle in source, f"the shared tests no longer read the grade skill text ({needle!r} is gone); move this pin with them"