"""U7 (campaign dfp-changelog-followups), carried in from the U6 review: two refusal details.

* The ``loop_state_unreadable`` refusal of a WAITING result names the file and the recovery, like the one for an ok result
  (one shared constant).
* The Stop banner's fallback, when it prints no fail command, names the real cause: the ids, or a path a paste could misread.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from .test_single_session_waiting import _apply, _dispatch, _run_to_changelog, _waiting  # puts scripts/lib on the path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "hooks"))
import master_stop_check  # noqa: E402
from orchestrator_pkg import single_session_wait  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.01/AC39")


def test_a_waiting_result_on_an_unreadable_loop_state_names_the_file_and_the_recovery(tmp_project):
    _run_to_changelog(tmp_project)
    d = _dispatch(tmp_project)
    (tmp_project / ".shipwright" / "run_loop_state.json").write_text("{not json", encoding="utf-8")
    refused = _apply(tmp_project, d, _waiting())
    assert refused["ok"] is False and refused["reason"] == "loop_state_unreadable", refused
    assert refused["detail"] == single_session_wait.LOOP_STATE_UNREADABLE_DETAIL  # the same words as the ok-result refusal
    assert ".shipwright/run_loop_state.json" in refused["detail"] and "single-session-resume" in refused["detail"]


def test_the_banner_fallback_blames_the_path_when_the_path_is_the_cause():
    task = {"phaseTaskId": "ptk-1", "claimedBySessionUuid": "s-1", "version": 3, "phase": "changelog"}
    held = {"task": task, "pr_url": "https://github.com/o/r/pull/1"}
    banner = "\n".join(master_stop_check._waiting_lines(held, "C:/o/orchestrator.py", Path("C:/x$HOME/p")))
    assert "mark-phase-failed" not in banner
    assert "path holds characters" in banner and "ids in the run configuration" not in banner


def test_the_banner_fallback_blames_the_ids_when_an_id_is_the_cause():
    task = {"phaseTaskId": "ptk-1", "claimedBySessionUuid": "x; rm -rf ~", "version": 3, "phase": "changelog"}
    banner = "\n".join(master_stop_check._waiting_lines({"task": task, "pr_url": None}, "C:/o/orchestrator.py", Path("C:/p")))
    assert "ids in the run configuration are not plain values" in banner and "rm -rf" not in banner
