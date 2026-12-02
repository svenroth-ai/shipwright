"""A phase that waits for an outside event: the CLI and the master's Stop hook (U5).

Split out of ``test_single_session_waiting.py`` (bloat hygiene); the tests are
unchanged and reuse its helpers, like ``test_single_session_waiting_u6.py``.
"""
from __future__ import annotations

import json
import sys

import pytest

from .test_single_session_waiting import (  # the helpers of U5's tests (they put scripts/lib on the path)
    PR, _HOOK, _apply, _cfg, _dispatch, _ok, _orchestrator, _run_to_changelog, _stop_banner, _wait, _waiting,
)
from orchestrator import create_config  # noqa: E402
from orchestrator_pkg.single_session_recovery import resume_run  # noqa: E402
from phase_task_lifecycle import recover_phase_task  # noqa: E402
from single_session.loop_state import load_loop_state, save_loop_state  # noqa: E402


@pytest.mark.covers("FR-01.01/AC39")
def test_cli_apply_and_next_exit_zero_for_waiting(tmp_project):
    _run_to_changelog(tmp_project)
    d = _dispatch(tmp_project)
    path = tmp_project / "result.json"
    path.write_text(json.dumps(_waiting()), encoding="utf-8")
    applied = _orchestrator(tmp_project, "single-session-apply", "--phase-task-id",
                            d["phaseTaskId"], "--session-uuid", d["sessionUuid"],
                            "--version", str(d["version"]), "--result-json", str(path))
    assert applied.returncode == 0, applied.stderr
    nxt = _orchestrator(tmp_project, "single-session-next")
    assert nxt.returncode == 0 and json.loads(nxt.stdout)["action"] == "waiting"


@pytest.mark.covers("FR-01.01/AC39")
def test_stop_hook_names_the_waiting_pull_request(tmp_project):
    _run_to_changelog(tmp_project)
    d, _ = _wait(tmp_project)
    banner = _stop_banner(tmp_project)
    assert "PIPELINE WAITING" in banner and PR in banner
    assert "mark-phase-failed" in banner and "--force-status failed" not in banner  # the closed-without-merge escape (U6)

    # a hand-edited link with an escape sequence never reaches the terminal
    state = load_loop_state(tmp_project)
    state["waiting"]["prUrl"] = PR + "\x1b[2J"
    save_loop_state(tmp_project, state)
    banner = _stop_banner(tmp_project)
    assert "PIPELINE WAITING" in banner and "\x1b" not in banner

    # a stale hold (the task was recovered) is not reported
    recover_phase_task(tmp_project, phase_task_id=d["phaseTaskId"])
    assert "PIPELINE WAITING" not in _stop_banner(tmp_project)


@pytest.mark.covers("FR-01.01/AC39")
def test_a_task_of_another_phase_cannot_be_held(tmp_project):
    """The contract checks the phase the result names; apply checks the task's own phase."""
    create_config("full_app", "python-plugin-monorepo", "guided", "none", tmp_project,
                  mode="single_session")
    d = _dispatch(tmp_project)
    assert d["phase"] == "project"
    refused = _apply(tmp_project, d, _waiting())  # the result claims "changelog"
    assert refused["ok"] is False and refused["reason"] == "waiting_phase_mismatch"
    assert "waiting" not in (load_loop_state(tmp_project) or {})


def _hook_module():
    import importlib.util

    spec = importlib.util.spec_from_file_location("master_stop_check_u5", _HOOK)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.covers("FR-01.01/AC39")
def test_stop_hook_in_process_reports_a_hold_and_not_a_released_one(tmp_project, capsys):
    hook = _hook_module()
    assert hook._PR_URL_RE.pattern == __import__(
        "single_session.result_contract", fromlist=["PR_URL_RE"]).PR_URL_RE.pattern
    _run_to_changelog(tmp_project)
    _wait(tmp_project)
    assert hook.run(tmp_project) == 0
    assert "PIPELINE WAITING" in capsys.readouterr().err

    resume_run(tmp_project, confirm=True)  # released, version not yet rotated
    assert hook.run(tmp_project) == 0
    assert "PIPELINE WAITING" not in capsys.readouterr().err

    state = load_loop_state(tmp_project)
    state["waiting"] = {**state["waiting"], "released": False, "version": "x"}
    save_loop_state(tmp_project, state)
    assert hook._waiting_task(tmp_project, _cfg(tmp_project)) is None  # unreadable version
    (tmp_project / ".shipwright" / "run_loop_state.json").write_text("{", encoding="utf-8")
    assert hook._waiting_task(tmp_project, _cfg(tmp_project)) is None  # unreadable file


@pytest.mark.covers("FR-01.01/AC39")
def test_the_held_dispatch_cannot_finish_the_phase_without_resume_and_a_rerun(tmp_project):
    """Doubt review: an ok (or failing) result for the dispatch that reported waiting is
    refused, before and after Resume; only the next dispatch can finish the phase."""
    _run_to_changelog(tmp_project)
    d, _ = _wait(tmp_project)
    for result in (_ok(), {**_ok(), "ok": False, "reason": "gave up"}):
        refused = _apply(tmp_project, d, result)
        assert refused["ok"] is False and refused["reason"] == "held_for_outside_event"
    resume_run(tmp_project, confirm=True)
    assert _apply(tmp_project, d, _ok())["reason"] == "held_for_outside_event"
    task = next(t for t in _cfg(tmp_project)["phase_tasks"] if t["phaseTaskId"] == d["phaseTaskId"])
    assert task["status"] == "in_progress"
    assert not any(t["phase"] == "deploy" for t in _cfg(tmp_project)["phase_tasks"])
    assert _apply(tmp_project, _dispatch(tmp_project), _ok())["ok"] is True
