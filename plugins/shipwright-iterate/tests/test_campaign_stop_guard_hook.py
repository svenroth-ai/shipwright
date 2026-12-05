"""Stop-hook boundary test for the campaign guard (FR-01.11 AC100): a real subprocess
over a temporary campaign built with the REAL session lock, so the lock writer, the
unit state and the guard compose. No model, no PR, no permission change."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
HOOK = REPO_ROOT / "plugins" / "shipwright-iterate" / "scripts" / "hooks" / "campaign_stop_guard.py"
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))

from lib import campaign_session_lock as lock  # noqa: E402

SESSION = "sess-hook"
RUN = "iterate-2026-12-05-campaign-hook"
pytestmark = pytest.mark.covers("FR-01.11/AC100")


def _campaign(tmp_path: Path, units: list[dict], owner: str = SESSION, finalized: bool = False) -> Path:
    main = tmp_path / "main"
    wt = main / ".worktrees" / "campaign-hook"
    (wt / ".shipwright").mkdir(parents=True)
    lock.acquire(wt, session_id=owner)
    (wt / ".shipwright" / "loop_state.json").write_text(
        json.dumps({"loop_id": "L", "kind": "sub_iterate", "units": units, **({"finalized": True} if finalized else {})}), "utf-8")
    ptr = main / ".shipwright" / "iterate_active"
    ptr.mkdir(parents=True)
    (ptr / f"{SESSION}.json").write_text(json.dumps({
        "run_id": RUN, "slug": "campaign-hook", "branch": "iterate/campaign-hook",
        "worktree_path": str(wt), "main_root": str(main), "session_id": SESSION,
        "created_at": datetime.now(timezone.utc).isoformat()}), "utf-8")
    return main


def _run(main: Path, tmp_path: Path, *, bg=None, env_extra=None, stdin: str | None = None, session: str = SESSION):
    transcript = tmp_path / "t.jsonl"
    transcript.write_text(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": "Bash", "input": {}}]}}) + "\n", "utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("SHIPWRIGHT_")}
    env.update(env_extra or {})
    payload = stdin if stdin is not None else json.dumps({
        "session_id": session, "transcript_path": str(transcript), "background_tasks": bg or []})
    proc = subprocess.run([sys.executable, str(HOOK)], cwd=main, env=env, input=payload,
                          capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr
    return (json.loads(proc.stdout) if proc.stdout.strip() else None), proc.stderr


def test_open_campaign_blocks_and_names_next_step(tmp_path):
    main = _campaign(tmp_path, [{"id": "U1", "status": "pending"}])
    out, _ = _run(main, tmp_path)
    assert out["decision"] == "block" and "U1" in out["reason"]


def test_inflight_runner_waits_and_returned_runner_continues(tmp_path):
    main = _campaign(tmp_path, [{"id": "U1", "status": "running"}])
    out, err = _run(main, tmp_path, bg=[{"id": "agent-1"}])
    assert out is None and "waiting-background" in err
    out, _ = _run(main, tmp_path, bg=[])
    assert out and "U1" in out["reason"]


def test_terminal_campaign_stops_and_other_session_is_not_held(tmp_path):
    main = _campaign(tmp_path, [{"id": "U1", "status": "merged", "merged_commit": "a" * 40}], finalized=True)
    out, err = _run(main, tmp_path)
    assert out is None and "campaign-terminal" in err
    main2 = _campaign(tmp_path / "other", [{"id": "U1", "status": "pending"}], owner="somebody-else")
    out, _ = _run(main2, tmp_path / "other")
    assert out is None


def test_runner_unit_and_bad_input_never_trap(tmp_path):
    main = _campaign(tmp_path, [{"id": "U1", "status": "pending"}])
    out, _ = _run(main, tmp_path, env_extra={"SHIPWRIGHT_LOOP_ID": "L"})
    assert out is not None  # an exported loop id is no exemption: ownership is the only test
    out, _ = _run(main, tmp_path, session="a-runner-session")
    assert out is None  # a runner has its own session id, which no lock names
    out, _ = _run(main, tmp_path, stdin="not json")
    assert out is None


def test_standalone_and_campaign_guards_registered_together_agree(tmp_path):
    """Both Stop hooks fire on the same payload: the standalone guard stands down for a campaign invocation
    (by design), the campaign guard holds it; neither interferes with the other's decision."""
    standalone = REPO_ROOT / "plugins" / "shipwright-iterate" / "scripts" / "hooks" / "iterate_stop_guard.py"
    main = _campaign(tmp_path, [{"id": "U1", "status": "pending"}])
    transcript = tmp_path / "t.jsonl"
    transcript.write_text(json.dumps({"type": "user", "message": {"content": (
        "<command-message>x</command-message><command-name>/shipwright-iterate:iterate</command-name>"
        "<command-args>--campaign hook --autonomous</command-args>")}}) + "\n", "utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("SHIPWRIGHT_")}
    env["SHIPWRIGHT_ITERATE_STOP_GUARD_GH"] = "0"
    payload = json.dumps({"session_id": SESSION, "transcript_path": str(transcript), "background_tasks": []})
    outs = {}
    for name, script in (("standalone", standalone), ("campaign", HOOK)):
        proc = subprocess.run([sys.executable, str(script)], cwd=main, env=env, input=payload,
                              capture_output=True, text=True, check=False)
        assert proc.returncode == 0, proc.stderr
        outs[name] = json.loads(proc.stdout) if proc.stdout.strip() else None
    assert outs["standalone"] is None
    assert outs["campaign"] and outs["campaign"]["decision"] == "block"


def test_real_loop_state_writer_is_what_the_guard_reads(tmp_path):
    """Contract: loop_state.json comes from the real autonomous_loop.py (init, then next claims U1), so a
    format change in the writer breaks this test instead of silently switching the guard off."""
    main = _campaign(tmp_path, [{"id": "placeholder", "status": "merged"}])
    wt = main / ".worktrees" / "campaign-hook"
    state = wt / ".shipwright" / "loop_state.json"
    state.unlink()
    units = tmp_path / "units.json"
    units.write_text(json.dumps({"sub_iterates": [{"id": "U1", "slug": "u1"},
                                                  {"id": "U2", "slug": "u2", "depends_on": ["U1"]}]}), "utf-8")
    loop = REPO_ROOT / "shared" / "scripts" / "lib" / "autonomous_loop.py"
    for argv in (["init", "--state", str(state), "--units-from", str(units), "--kind", "sub_iterate",
                  "--branch-strategy", "serial"], ["next", "--state", str(state)]):
        proc = subprocess.run([sys.executable, str(loop), *argv], cwd=wt, capture_output=True, text=True, check=False)
        assert proc.returncode == 0, proc.stderr
    out, _ = _run(main, tmp_path)
    assert out and out["decision"] == "block" and "U1" in out["reason"]  # U1 is claimed (in_progress), nothing running


def test_both_guards_are_registered_as_stop_hooks_and_exactly_one_decides(tmp_path):
    """hooks.json registers both; for a plain autonomous iterate (no campaign lock) only the standalone guard
    acts, for an owning campaign session only the campaign guard does."""
    hooks = json.loads((REPO_ROOT / "plugins" / "shipwright-iterate" / "hooks" / "hooks.json").read_text("utf-8"))
    cmds = [h["command"] for g in hooks["hooks"]["Stop"] for h in g["hooks"]]
    assert any("iterate_stop_guard.py" in c for c in cmds) and any("campaign_stop_guard.py" in c for c in cmds)
    main = _campaign(tmp_path, [{"id": "U1", "status": "pending"}], owner="a-different-session")
    out, _ = _run(main, tmp_path)
    assert out is None  # no lock of this session: the campaign guard never acts
