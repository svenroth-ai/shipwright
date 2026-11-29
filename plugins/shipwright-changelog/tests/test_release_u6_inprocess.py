"""U6 (D113(7)) in process, with an injected runner: the driven run's waiting pass of close-phase and verify, push-tag's unreadable
host in a driven run, and prepare's resume answer. End to end on real git: ``test_release_pipeline_waits_e2e.py``."""

from __future__ import annotations

import json

import pytest

from lib import release_prepare, release_runstate
from .test_release_cli import Fake
from .test_release_p4_cli import GOOD, VERSION, close, rec, seed, verify_with
from .test_release_p5 import MERGED, ask, feature

pytestmark = pytest.mark.covers("FR-01.09/AC11")
PR = "https://github.com/o/r/pull/7"
DRIVEN = {"mode": "pipeline", "on_trunk": False, "pr_url": PR, "branch": "release/x", "autonomy": "guided"}
WAITING = {**GOOD, "verify-remote-tag": {"stdout": ""}, "verify-merged": {"exit": 1}, "verify-base": {"stdout": "origin/main\n"}}


def _view(state: str) -> dict:
    return {"verify-pr-state": {"stdout": json.dumps({"state": state})}}


def test_the_waiting_pass_passes_while_the_pr_is_open_and_names_it_by_number(tmp_path, plugin_root):
    fake = Fake(**WAITING, **_view("OPEN"))
    checks = verify_with(tmp_path, plugin_root, fake, DRIVEN, status="waiting", note="waits for the PR merge")
    assert all(c["ok"] for c in checks.values()), checks
    assert fake.argv("verify-pr-state")[-3:] == ["7", "--json", "state"]


@pytest.mark.parametrize(("state", "detail"), [("MERGED", "merged already"), ("CLOSED", "closed without a merge"), ("", "unknown")])
def test_the_waiting_pass_fails_when_the_host_does_not_say_open(tmp_path, plugin_root, state, detail):
    answers = _view(state) if state else {"verify-pr-state": {"exit": 1}}
    check = verify_with(tmp_path, plugin_root, Fake(**WAITING, **answers), DRIVEN, status="waiting", note="w")["pr_state"]
    assert check["ok"] is False and detail in check["detail"], check


def test_the_waiting_pass_fails_once_the_release_is_on_the_base(tmp_path, plugin_root):
    fake = Fake(**{**WAITING, "verify-merged": {"exit": 0}}, **_view("OPEN"))
    check = verify_with(tmp_path, plugin_root, fake, DRIVEN, status="waiting", note="w")["pr_state"]
    assert check["ok"] is False and "does not wait" in check["detail"]


def test_a_release_that_does_not_wait_cannot_close_as_waiting(tmp_path, plugin_root):
    state = {"mode": "standalone", "on_trunk": False, "pr_url": PR, "autonomy": "autonomous"}
    check = verify_with(tmp_path, plugin_root, Fake(**GOOD), state, status="waiting", note="w")["release_page"]
    assert check["ok"] is False and "does not wait" in check["detail"]


def test_close_phase_waiting_writes_no_phase_history_returns_the_block_and_keeps_the_owner(tmp_path, plugin_root, monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_RUN_ID", "run-other")  # 3f-bis review: the owner is prepare's context runId, never the variable
    seed(tmp_path, **DRIVEN, run_id="run-u6")
    fake = Fake(**WAITING, **_view("OPEN"), **{"tree-status": {"stdout": ""}})
    code, out = close(tmp_path, plugin_root, fake, release_status="waiting", release_url=None, release_note="waits for the PR merge")
    assert code == 0 and out["waiting"] == {"reason": "waiting_for_merge", "pr_url": PR}, out
    assert out["written"] == ["dashboard", "handoff"] and "phase-history" not in fake.keys()
    assert next(c for c in out["verify"] if c["name"] == "waiting_link")["ok"] is True
    stored = release_runstate.stored(tmp_path, VERSION)
    assert stored["waiting_for_merge"] is True and stored["run_id"] == "run-u6"


def test_close_phase_waiting_refuses_a_link_that_is_not_a_plain_address(tmp_path, plugin_root, monkeypatch):
    monkeypatch.delenv("SHIPWRIGHT_RUN_ID", raising=False)
    seed(tmp_path, **{**DRIVEN, "pr_url": PR + "/[x](y)"})
    fake = Fake(**WAITING, **_view("OPEN"), **{"tree-status": {"stdout": ""}})
    code, out = close(tmp_path, plugin_root, fake, release_status="waiting", release_url=None, release_note="w")
    assert code == 1 and "waiting" not in out and not next(c for c in out["verify"] if c["name"] == "waiting_link")["ok"]
    assert not release_runstate.stored(tmp_path, VERSION).get("waiting_for_merge")


def test_push_tag_in_a_driven_run_retries_when_the_host_cannot_be_read(tmp_path, plugin_root):
    feature(tmp_path, mode="pipeline", waiting_for_merge=True)
    code, out = ask(tmp_path, plugin_root, Fake(**MERGED, **{"verify-merged": {"exit": 1}, "push-pr-view": {"exit": 1}}))
    assert code == 1 and out["reason"] == "merge_state_unknown" and "line" not in out
    assert release_runstate.stored(tmp_path, VERSION)["waiting_for_merge"] is True  # left as it was


def _prepare(tmp_path, plugin_root, run_id: str):
    fake = Fake(**{"context": {"stdout": json.dumps({"mode": "pipeline", "runId": run_id})}, "resume-tag": {"stdout": "a" * 40}})
    return release_prepare.prepare(rec(tmp_path, fake), plugin_root, phase_task_id="ptk-1")


def test_prepare_compares_the_owner_with_the_context_run_without_an_exported_run_id(tmp_path, plugin_root, monkeypatch):
    """3f-bis review (U6, HIGH): SKILL.md exports no run id for prepare; another run's dispatch must still stop."""
    monkeypatch.delenv("SHIPWRIGHT_RUN_ID", raising=False)
    feature(tmp_path, mode="pipeline", waiting_for_merge=True, run_id="run-a")
    code, out = _prepare(tmp_path, plugin_root, "run-b")
    assert code == 1 and out["reason"] == "waiting_release_other_run" and out["owner_run_id"] == "run-a", out
    assert _prepare(tmp_path, plugin_root, "run-a")[1]["status"] == "resume"


def test_a_redispatch_after_push_tag_marked_the_wait_resumes_the_same_run(tmp_path, plugin_root, monkeypatch):
    """3f-bis review (U6, MEDIUM): push-tag marks before close-phase; a failed close-phase must not orphan the run's release."""
    state = release_runstate.resolve(tmp_path, VERSION, tag_exists=False, run_id="run-a")  # prepare's first pass, no variable
    feature(tmp_path, mode="pipeline", run_id=state["run_id"])
    code, _ = ask(tmp_path, plugin_root, Fake(**MERGED, **{"verify-merged": {"exit": 1},
                                                          "push-pr-view": {"stdout": json.dumps({"state": "OPEN"})}}))
    assert code == 1 and release_runstate.stored(tmp_path, VERSION)["waiting_for_merge"] is True
    monkeypatch.setenv("SHIPWRIGHT_RUN_ID", "run-a")  # a phase-runner that exports the run id for the whole pass
    assert _prepare(tmp_path, plugin_root, "run-a")[1]["status"] == "resume"


def test_push_tag_marks_a_closed_driven_release_and_names_what_to_clean_up(tmp_path, plugin_root):
    feature(tmp_path, mode="pipeline", waiting_for_merge=True)
    code, out = ask(tmp_path, plugin_root, Fake(**MERGED, **{"verify-merged": {"exit": 1},
                                                             "push-pr-view": {"stdout": json.dumps({"state": "CLOSED"})}}))
    stored = release_runstate.stored(tmp_path, VERSION)
    assert code == 1 and out["reason"] == "pr_closed_unmerged" and stored["pr_closed_unmerged"] is True
    assert stored["waiting_for_merge"] is False and release_runstate.state_path(tmp_path).as_posix() in out["detail"]


def test_prepare_answers_resume_before_the_setup_script(tmp_path, plugin_root, monkeypatch):
    monkeypatch.delenv("SHIPWRIGHT_RUN_ID", raising=False)
    feature(tmp_path, mode="pipeline", waiting_for_merge=True, run_id="run-1")
    fake = Fake(**{"context": {"stdout": json.dumps({"mode": "pipeline", "runId": "run-1"})}, "resume-tag": {"stdout": "a" * 40}})
    code, out = release_prepare.prepare(rec(tmp_path, fake), plugin_root, phase_task_id="ptk-1")
    assert code == 0 and out["status"] == "resume" and out["version"] == VERSION and "setup" not in fake.keys(), out
