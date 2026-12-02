"""R1e-2 (BRIEF 12.c): the worktree gate does not arm on a run config nobody can read, and says so."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "hooks"))
sys.path.append(str(Path(__file__).resolve().parents[3] / "shared" / "testkit"))
import layout_states as ls  # noqa: E402

import iterate_worktree_gate as gate  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")


def test_an_unreadable_run_config_is_not_eligible_and_the_gate_says_why(tmp_path, capsys):
    ls.two_copies(tmp_path, "run_config")
    assert gate._iterate_eligible(tmp_path) is False
    assert "both_copies" in capsys.readouterr().err
