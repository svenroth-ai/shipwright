"""The spawn guard as Claude Code runs it: a subprocess fed the PreToolUse payload of a campaign runner."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parent.parent / "scripts" / "hooks" / "runner_spawn_guard.py"


def _spawn(cwd: Path, kind: str) -> str:
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Agent", "cwd": str(cwd), "agent_id": "it1",
               "agent_type": "shipwright-iterate:sub-iterate-runner", "tool_input": {"subagent_type": kind}}
    env = {k: v for k, v in os.environ.items() if k != "SHIPWRIGHT_RUNNER_SPAWN_GUARD"}
    done = subprocess.run([sys.executable, str(GUARD)], input=json.dumps(payload), cwd=cwd, env=env,
                          capture_output=True, text=True, timeout=60, check=True)
    return done.stdout


@pytest.mark.covers("FR-01.11/AC159")
def test_a_runner_gets_three_visual_reviews_and_no_fourth(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=60)
    for _ in range(3):
        assert _spawn(tmp_path, "shipwright-iterate:visual-reviewer") == ""
    decision = json.loads(_spawn(tmp_path, "shipwright-iterate:visual-reviewer"))["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny"
    assert "visual_review_blocked:" in decision["permissionDecisionReason"]
    assert list((tmp_path / ".shipwright" / "runtime" / "runner-spawns").glob("it1.json"))
