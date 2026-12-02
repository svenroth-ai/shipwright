"""R1e-2 (BRIEF 12.c): the warning follow-ups read no results from a snapshot that exists twice, and say so."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "lib"))
sys.path.append(str(Path(__file__).resolve().parents[3] / "shared" / "testkit"))
import layout_states as ls  # noqa: E402

import warning_followups  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")


def test_two_copies_of_the_snapshot_read_as_no_results_and_are_said(tmp_path, capsys):
    ls.two_copies(tmp_path, "test_results")
    assert warning_followups._read_results(tmp_path) == {}
    assert "both_copies" in capsys.readouterr().err
