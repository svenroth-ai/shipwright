"""The test-tag gate's infrastructure class: correcting a stand-in tag (FR-01.11/AC55).

Split out of ``test_tag_binding_infra_class.py`` (bloat hygiene); the tests are
unchanged. A requirement-tagged test re-declared as infrastructure is a CORRECTION
only while its requirement (and every criterion) keeps another linked test, and a
move or rename cannot slip that rule.
"""

from __future__ import annotations

import pytest

from shared.tests._tag_binding_infra_fixtures import F, MARK, PROBE, TID, _kinds, _manifest, _run

pytestmark = pytest.mark.covers("FR-01.11/AC55")


def _corrected(extra_links=(), acs=None, base_catalog=frozenset({F})):
    base_files, head_files = {F: PROBE}, {F: MARK + PROBE}
    return _run(_manifest(links=[TID, *extra_links], acs=acs), _manifest([TID], links=list(extra_links), acs=acs),
                base_files, head_files, base_catalog)


def test_a_stand_in_correction_is_accepted_when_the_requirement_keeps_a_test():
    other = "tests/test_real.py::test_real"
    v = _corrected(extra_links=[other])
    assert v.findings == [] and v.infra == {TID}
    assert any("drops stand-in tag" in w for w in v.warnings)


def test_a_correction_that_orphans_the_requirement_is_refused():
    v = _corrected()
    assert _kinds(v) == [("bad-infra-class", TID)] and "no other linked test" in v.findings[0][2]


def test_a_correction_that_orphans_one_criterion_is_refused():
    other = "tests/test_real.py::test_real"
    v = _corrected(extra_links=[other], acs={"AC01": [TID]})
    assert _kinds(v) == [("bad-infra-class", TID)] and "AC01" in v.findings[0][2]


def test_a_plain_tag_removal_still_fails():
    v = _run(_manifest(links=[TID]), _manifest([TID]), {F: PROBE}, {F: PROBE})
    assert _kinds(v) == [("tag-removed", TID)]


def test_a_tagged_test_moved_into_a_catalog_file_with_the_marker_is_a_correction():
    other = "tests/test_real.py::test_real"
    old_file = "shared/tests/test_old_home.py"
    old_id = f"{old_file}::test_probe"
    v = _run(_manifest(links=[old_id, other]), _manifest([TID], links=[other]),
             {old_file: PROBE}, {old_file: "", F: MARK + PROBE}, frozenset({F, old_file}))
    assert v.findings == [] and v.infra == {TID}


def test_a_moved_tagged_test_whose_old_path_is_outside_the_catalog_is_refused():
    other = "tests/test_real.py::test_real"
    old_file = "shared/tests/test_old_home.py"
    old_id = f"{old_file}::test_probe"
    v = _run(_manifest(links=[old_id, other]), _manifest([TID], links=[other]),
             {old_file: PROBE}, {old_file: "", F: MARK + PROBE})
    assert _kinds(v) == [("bad-infra-class", TID)]


def test_a_renamed_and_edited_stand_in_cannot_slip_the_correction_rule():
    """The tagged test vanishes and a differently named, differently bodied marked test appears: identity
    matching finds no origin, so the lost requirement is what refuses it."""
    marked = MARK + "def test_probe2():\n    assert 1\n"
    v = _run(_manifest(links=[TID]), _manifest([f"{F}::test_probe2"]), {F: PROBE}, {F: marked})
    assert ("bad-infra-class", f"{F}::test_probe2") in _kinds(v) and v.infra == set()
    assert any("no linked test left" in why for k, _t, why in v.findings if k == "bad-infra-class")
    assert {"lost-link", "lost-link-uncovered"} <= {k for k, _t, _w in v.findings}  # the lost-link pass sees it too


def test_retiring_a_stand_in_beside_a_covered_requirement_leaves_only_its_lost_link():
    """The infra pass raises nothing; the retired stand-in's tag is a lost link the lost-link pass accounts for."""
    other = "tests/test_real.py::test_real"
    marked = MARK + "def test_probe2():\n    assert 1\n"
    v = _run(_manifest(links=[TID, other]), _manifest([f"{F}::test_probe2"], links=[other]),
             {F: PROBE}, {F: marked})
    assert _kinds(v) == [("lost-link", f"{TID}::FR-01.11")] and v.infra == {f"{F}::test_probe2"}
