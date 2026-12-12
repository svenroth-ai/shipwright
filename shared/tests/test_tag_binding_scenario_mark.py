"""Binding a test to a scenario is classifying it, not editing it: the test-tag gate must not count
every test of a file as edited because the file gained ``pytestmark = pytest.mark.scenario(...)``
(intent-pyramid U8a, FR-01.31/AC104). A look-alike mark still counts as a behavioural change."""

from __future__ import annotations

import pytest

from tools.verifiers._tag_binding_py import py_shapes

pytestmark = pytest.mark.covers("FR-01.31/AC104")

BODY = "\n\ndef test_x():\n    assert 1\n"


def _digest(head: str) -> str:
    shapes = py_shapes("import pytest\n" + head + BODY, "test_x", anonymise=False)
    assert shapes is not None and len(shapes) == 1
    return shapes[0][0]


@pytest.mark.parametrize("head,plain", [
    ('pytestmark = pytest.mark.scenario("SCN-03")\n', ""),
    ('pytestmark = [pytest.mark.covers("FR-01.11/AC01"), pytest.mark.scenario("SCN-05")]\n',
     'pytestmark = pytest.mark.covers("FR-01.11/AC01")\n')])
def test_a_scenario_mark_does_not_change_the_shape_of_a_test(head, plain):
    assert _digest(head) == _digest(plain)


def test_a_look_alike_or_another_mark_still_changes_the_shape():
    base = _digest("")
    assert _digest("pytestmark = pytest.mark.skip\n") != base
    assert _digest('pytestmark = mark.scenario("SCN-03")\n') != base
