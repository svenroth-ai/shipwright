"""R1e-2 (BRIEF 12.c): the run plugin meets two copies of the run config.

The Stop check never blocks on a layout fault (it says so on stderr); the Brief-package guard FAILS CLOSED:
a run config nobody can read may record a package, so it refuses with the fix text.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "lib"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts" / "hooks"))
sys.path.append(str(Path(__file__).resolve().parents[3] / "shared" / "testkit"))
import layout_states as ls  # noqa: E402

import master_stop_check  # noqa: E402
from orchestrator_pkg import brief_resume_guard  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")


def test_the_stop_check_passes_and_says_why(tmp_path, capsys):
    ls.two_copies(tmp_path, "run_config")
    assert master_stop_check.run(tmp_path) == 0
    assert "both_copies" in capsys.readouterr().err


def test_the_brief_guard_fails_closed_with_the_fix_text(tmp_path):
    ls.two_copies(tmp_path, "run_config")
    refusal, _ = brief_resume_guard.check(tmp_path)
    assert refusal and refusal["refused"] and refusal["code"] == "layout_error" and "both_copies" in refusal["message"]


def test_without_the_shared_intake_two_copies_still_refuse(tmp_path, monkeypatch):
    """No shared tree to verify with: fail CLOSED, because a run config nobody can read may record a package."""
    ls.two_copies(tmp_path, "run_config")
    monkeypatch.setattr(brief_resume_guard, "_BDI", tmp_path / "missing_intake.py")
    refusal, _ = brief_resume_guard.check(tmp_path)
    assert refusal and refusal["code"] == "layout_error" and "both_copies" in refusal["message"]


def test_an_unfinished_move_stops_the_stop_check_from_judging_and_says_why(tmp_path, capsys):
    ls.unfinished_move(tmp_path)
    assert master_stop_check.run(tmp_path) == 0
    assert "incomplete_migration" in capsys.readouterr().err
