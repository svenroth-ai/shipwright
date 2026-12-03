"""Opt-in reproduction of the pilot's 13 pinned files / 30 failing tests (campaign dfp-generator, G5).

Tagged ``covers_none("tooling")`` (infrastructure class): it is skipped unless SHIPWRIGHT_REPRODUCE_PINS is set, and the keystone AC gate
rejects an AC whose only evidence is a skipped test. AC78 is covered by the enabled tests in the sibling files.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / "scripts"))

from lib import conversion_pins  # noqa: E402
from shared.tests.test_conversion_p0_fixture import PINS, ROOT, _pinned, needs_commit  # noqa: E402


pytestmark = pytest.mark.covers_none("tooling")  # proves no product requirement; opt-in tool reproduction


@needs_commit
@pytest.mark.skipif(not os.environ.get("SHIPWRIGHT_REPRODUCE_PINS"), reason="opt-in: builds a worktree and runs 13 test files (about 30 s)")
def test_breaking_the_prose_reproduces_the_pilots_13_files_and_30_tests():
    d, view = _pinned()
    missed = set(PINS["pinned_files"]) - set(conversion_pins.seed(d, view))   # the grep seed is only a first guess
    assert missed == {"integration-tests/test_multi_session_removal_residue.py"}
    rep = conversion_pins.break_and_run(d, ROOT, only_files=sorted(PINS["pinned_files"]))
    assert (rep["files"], rep["tests"]) == (13, 30)
    assert {f: len(t) for f, t in rep["pinned_files"].items()} == PINS["pinned_files"]   # same files under the same roots
