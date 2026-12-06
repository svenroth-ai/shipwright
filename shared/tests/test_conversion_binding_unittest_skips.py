"""Binding analysis: ``unittest.skip`` and friends are static skips like the pytest ones (campaign dfp-binding, G12, carry-over b from the G11 reviews)."""

from __future__ import annotations

import pytest

from shared.tests.conversion_binding_helpers import analyse, build, by_test

pytestmark = pytest.mark.covers("FR-01.11/AC110")
COVER = 'import unittest\nimport pytest\n\n\n{deco}@pytest.mark.covers("FR-09.01/AC01")\ndef test_x():\n    assert 1\n'


def _skip(tmp_path, deco: str):
    build(tmp_path, {"test_x.py": COVER.format(deco=deco)})
    return by_test(analyse(tmp_path))["test_x.py::test_x"]["skip"]


@pytest.mark.parametrize("deco", ['@unittest.skip("later")\n', '@unittest.skipIf(True, "no")\n', '@unittest.skipUnless(False, "no")\n'])
def test_a_constant_unittest_skip_on_a_marked_test_is_static(tmp_path, deco):
    assert _skip(tmp_path, deco) == "static"


@pytest.mark.parametrize("deco", ['@unittest.skipIf(False, "no")\n', '@unittest.skipUnless(True, "no")\n', ""])
def test_a_condition_that_never_skips_is_no_skip(tmp_path, deco):
    assert _skip(tmp_path, deco) is None


def test_an_unknown_unittest_condition_is_conditional(tmp_path):
    assert _skip(tmp_path, '@unittest.skipIf(__import__("os").name == "nt", "win")\n') == "conditional"
