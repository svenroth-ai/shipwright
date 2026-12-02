"""U6 (D113(7)) end to end: a driven (pipeline) release from a feature branch waits for its PR merge, then closes.

Real git with a bare remote, the ``gh`` stub, the real orchestrator and ``release.py``. Pass 1 leaves the tag local, pushes nothing and
returns the waiting block the master holds the phase on (U5). A re-dispatch while the PR is open answers ``resume`` and waits again,
with no second PR. After a squash merge the re-dispatch resumes at push-tag, which proves the merge commit and moves the tag onto it
(U3); the guard allows the push, the release page is made and close-phase passes every check (a driven close has seven: no
clean-tree check, F10), and the master's gate accepts it. A driven release on the trunk does not wait. A PR closed without a merge
stops the release, and the next driven prepare stops until a person cleans the abandoned release up.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from lib import release_commit, release_runstate

from .golden import conftest as golden  # first: it puts the testkit on the path
from .golden import scenario_support as ss  # noqa: I001
from .golden.driver_cli import CliDriver
from .golden.scenario_core import release_flow

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "hooks"))
import release_guard as rg  # noqa: E402

make_project, make_scratch, warm_uv = golden.make_project, golden.make_scratch, golden.warm_uv  # the harness fixtures, re-exported
pytestmark = pytest.mark.covers("FR-01.09/AC11")
VERSION, TAG = "1.3.0", "v1.3.0"
PUSH = f"git push origin refs/tags/{TAG}"


def _gh(s, *args: str):
    return s.run([*json.loads(s.env["SHIPWRIGHT_TEST_GH_ARGV_PREFIX"]), *args])


def _on_origin(s) -> str:
    return s.git("ls-remote", s.origin.as_posix(), f"refs/tags/{TAG}^{{}}").split("\t")[0]


def _apply(s, dispatch: dict, result: dict) -> dict:
    path = s.stub_state / f"result-{dispatch['phaseTaskId']}-{dispatch['version']}.json"
    path.write_text(json.dumps(result), encoding="utf-8")
    return ss.orchestrator(s, "single-session-apply", "--phase-task-id", dispatch["phaseTaskId"], "--session-uuid",
                           dispatch["sessionUuid"], "--version", str(dispatch["version"]), "--result-json", str(path))


def _waiting(block: dict) -> dict:
    """The phase-runner's result for a waiting pass: close-phase's ``waiting`` block, verbatim."""
    return {"ok": False, "phase": "changelog", "summary": "the release PR waits for its merge", "artifacts": [],
            "reason": "waiting_for_merge", "waiting": block}


def _redispatch(s) -> dict:
    """Resume (confirmed), then the next dispatch: the same changelog task again."""
    ss.orchestrator(s, "single-session-resume", "--confirm")
    return ss.orchestrator(s, "single-session-next")["dispatch"]


def _first_pass(make_project) -> tuple:
    box: dict = {}
    s = ss.ready_release(make_project, tagged=False, setup=lambda scratch: box.update(dispatch=ss.drive_to_changelog(scratch)))
    s.git("push", "-q", "origin", "main")  # the history on main reaches origin, as a real base would be
    driver = CliDriver()
    results = release_flow(driver, s, "guided", pipeline=True, close=True, phase_task_id=box["dispatch"]["phaseTaskId"])
    assert [r.step for r in results][-1] == "close-phase" and all(r.exit_code == 0 for r in results), [(r.step, r.exit_code) for r in results]
    return s, driver, box["dispatch"]


def _run_id(s) -> str:
    """The master's run id: the ``runId`` the dispatch context hands ``prepare``."""
    return json.loads((s.repo / "shipwright_run_config.json").read_text(encoding="utf-8"))["runId"]


def _other_run(s, run_id: str) -> str:
    """A later run of the master on the same checkout: only its ``runId`` differs. Returns the config as it was."""
    path = s.repo / "shipwright_run_config.json"
    before = path.read_text(encoding="utf-8")
    path.write_text(json.dumps({**json.loads(before), "runId": run_id}), encoding="utf-8")
    return before


def _cli(driver, s, *args: str) -> tuple[int, dict]:
    code, out = driver._release(s, *args)
    return code, {k: v for k, v in out.items() if k != "commands"}


def test_the_first_pass_leaves_the_tag_local_and_returns_the_waiting_block_the_master_holds(make_project):
    s, driver, dispatch = _first_pass(make_project)
    closed = driver.state["closed"]
    assert closed["status"] == "ok" and closed["waiting"] == {"reason": "waiting_for_merge", "pr_url": driver.state["pr_url"]}
    assert [c["name"] for c in closed["verify"] if not c["ok"]] == [] and "phase-history" not in closed["written"]
    assert s.git("rev-parse", f"{TAG}^{{commit}}") == release_commit.read_state(s.repo)["commit"] and _on_origin(s) == ""
    assert not s.gh_state()["releases"] and [p["state"] for p in s.gh_state()["prs"]] == ["open"]
    assert release_runstate.stored(s.repo, VERSION)["waiting_for_merge"] is True
    held = _apply(s, dispatch, _waiting(closed["waiting"]))
    assert held["ok"] is True and held["next"]["action"] == "waiting" and held["next"]["pr_url"] == driver.state["pr_url"], held


def test_a_redispatch_while_the_pr_is_open_resumes_and_waits_again_without_a_second_pr(make_project):
    s, driver, dispatch = _first_pass(make_project)
    _apply(s, dispatch, _waiting(driver.state["closed"]["waiting"]))
    again = _redispatch(s)
    assert again["phaseTaskId"] == dispatch["phaseTaskId"]
    code, out = _cli(driver, s, "prepare", "--phase-task-id", again["phaseTaskId"])
    assert code == 0 and out["status"] == "resume" and out["version"] == VERSION and out["pr_url"] == driver.state["pr_url"], out
    code, out = _cli(driver, s, "push-tag", "--version", VERSION)
    assert code == 1 and out["status"] == "waiting_for_merge"
    code, out = _cli(driver, s, "close-phase", "--version", VERSION, "--session-id", "s", "--release-status", "waiting",
                     "--release-note", "waits for the PR merge")
    assert code == 0 and out["waiting"]["pr_url"] == driver.state["pr_url"]
    assert len(s.gh_state()["prs"]) == 1 and _on_origin(s) == ""
    assert _cli(driver, s, "prepare", "--phase-task-id", again["phaseTaskId"])[1]["status"] == "resume"
    assert _apply(s, again, _waiting(out["waiting"]))["next"]["action"] == "waiting"
    state_file = s.stub_state / "state.json"  # the host cannot be read: a driven run retries, it does not wait
    good = state_file.read_text(encoding="utf-8")
    stub = json.loads(good)
    stub["prs"][0]["number"], stub["prs"][0]["head"] = 99, "elsewhere"
    state_file.write_text(json.dumps(stub), encoding="utf-8")
    code, out = _cli(driver, s, "push-tag", "--version", VERSION)
    assert code != 0 and out["reason"] == "merge_state_unknown" and _on_origin(s) == "", out
    assert release_runstate.stored(s.repo, VERSION)["waiting_for_merge"] is True
    state_file.write_text(good, encoding="utf-8")


def test_the_owner_is_the_dispatching_run_with_no_run_id_exported_as_skill_md_runs_prepare(make_project):
    """3f-bis review (U6, HIGH): prepare runs with no SHIPWRIGHT_RUN_ID (SKILL.md); another run of the master still stops."""
    s, driver, dispatch = _first_pass(make_project)
    assert "SHIPWRIGHT_RUN_ID" not in s.env
    owner = _run_id(s)
    assert release_runstate.stored(s.repo, VERSION)["run_id"] == owner  # from prepare's first pass on
    _apply(s, dispatch, _waiting(driver.state["closed"]["waiting"]))
    again = _redispatch(s)
    before = _other_run(s, "run-later")
    code, other = _cli(driver, s, "prepare", "--phase-task-id", again["phaseTaskId"])
    assert code == 1 and other["reason"] == "waiting_release_other_run" and other["owner_run_id"] == owner, other
    (s.repo / "shipwright_run_config.json").write_text(before, encoding="utf-8")
    assert _cli(driver, s, "prepare", "--phase-task-id", again["phaseTaskId"])[1]["status"] == "resume"


def test_a_redispatch_by_the_owning_run_with_its_run_id_exported_resumes_its_own_release(make_project):
    """3f-bis review (U6, MEDIUM): the run that owns a waiting release resumes it, also when its phase-runner exports
    SHIPWRIGHT_RUN_ID for the whole pass. Renamed in U7 (U6 review): the old name promised a failed close-phase this test never makes."""
    s, driver, dispatch = _first_pass(make_project)
    s.env["SHIPWRIGHT_RUN_ID"] = _run_id(s)  # a phase-runner that exports the run id for the whole pass
    code, out = _cli(driver, s, "prepare", "--phase-task-id", dispatch["phaseTaskId"])
    assert code == 0 and out["status"] == "resume", out
    del s.env["SHIPWRIGHT_RUN_ID"]


def test_after_a_squash_merge_the_second_pass_proves_retags_pushes_publishes_and_closes(make_project, monkeypatch):
    s, driver, dispatch = _first_pass(make_project)
    _apply(s, dispatch, _waiting(driver.state["closed"]["waiting"]))
    head = s.git("rev-parse", "HEAD")
    assert _gh(s, "pr", "merge", "--squash").returncode == 0  # a person merges on the code host; the checkout stays
    merge = s.gh_state()["prs"][0]["merge_commit"]
    code, out = _cli(driver, s, "close-phase", "--version", VERSION, "--session-id", "s", "--release-status", "waiting",
                     "--release-note", "waits for the PR merge")  # a waiting claim after the merge is checked against the host
    pr_state = next(c for c in out["verify"] if c["name"] == "pr_state")
    assert code == 1 and "waiting" not in out and not pr_state["ok"] and "merged already" in pr_state["detail"], pr_state
    again = _redispatch(s)
    assert _cli(driver, s, "prepare", "--phase-task-id", again["phaseTaskId"])[1]["status"] == "resume"
    code, out = _cli(driver, s, "push-tag", "--version", VERSION)
    assert code == 0 and out["line"] == PUSH and out["merged_via"] == "squash" and out["retagged"], out
    record = release_commit.read_state(s.repo)
    assert record["published_commit"] == merge and record["proof"]["pr_head"] == head
    for key, value in s.env.items():  # the hook runs in this process: give it the scratch's git environment
        monkeypatch.setenv(key, value)
    assert rg.decide(PUSH, s.repo) is None  # the guard allows the push of the tag on the merge commit
    s.git("push", "-q", "origin", f"refs/tags/{TAG}")
    assert driver.run_step("release-page", s, version=VERSION).exit_code == 0 and TAG in s.gh_state()["releases"]
    closed = driver.run_step("close-phase", s, version=VERSION)
    verify = driver.state["closed"]["verify"]
    assert closed.exit_code == 0 and len(verify) == 7 and all(c["ok"] for c in verify), verify
    assert "waiting" not in driver.state["closed"] and _on_origin(s) == merge
    assert release_runstate.stored(s.repo, VERSION)["waiting_for_merge"] is False
    applied = _apply(s, again, {"ok": True, "phase": "changelog", "summary": "released", "artifacts": ["CHANGELOG.md"]})
    assert applied["ok"] is True and applied["gate"]["result"] == "pass", applied


def test_a_pr_closed_without_a_merge_stops_the_release_and_the_next_prepare_until_cleaned_up(make_project):
    s, driver, dispatch = _first_pass(make_project)
    state_file = s.stub_state / "state.json"
    stub = json.loads(state_file.read_text(encoding="utf-8"))
    stub["prs"][0]["state"] = "closed"
    state_file.write_text(json.dumps(stub), encoding="utf-8")
    code, out = _cli(driver, s, "push-tag", "--version", VERSION)
    assert code == 1 and out["reason"] == "pr_closed_unmerged" and f"delete the local tag {TAG}" in out["detail"]
    stored = release_runstate.stored(s.repo, VERSION)
    assert stored["waiting_for_merge"] is False and stored["pr_closed_unmerged"] is True and _on_origin(s) == ""
    code, out = _cli(driver, s, "close-phase", "--version", VERSION, "--session-id", "s", "--release-status", "waiting",
                     "--release-note", "waits for the PR merge")
    assert code == 1 and "waiting" not in out and "closed without a merge" in next(c for c in out["verify"] if c["name"] == "pr_state")["detail"]
    commit = release_commit.read_state(s.repo)["commit"]
    code, out = _cli(driver, s, "prepare", "--phase-task-id", dispatch["phaseTaskId"])  # 3f-bis review: never on top of it
    assert code == 1 and out["reason"] == "abandoned_release_needs_cleanup", out
    assert TAG in out["message"] and commit in out["message"] and s.git("rev-parse", f"{TAG}^{{commit}}") == commit
    assert len(s.gh_state()["prs"]) == 1 and _on_origin(s) == ""  # nothing new was opened or pushed


def test_a_driven_release_on_the_trunk_does_not_wait(make_project):
    box: dict = {}
    s = ss.ready_release(make_project, tagged=False, branch=None,
                         setup=lambda scratch: box.update(dispatch=ss.drive_to_changelog(scratch)))
    driver = CliDriver()
    results = release_flow(driver, s, "guided", pipeline=True, close=True, phase_task_id=box["dispatch"]["phaseTaskId"])
    steps = [r.step for r in results]
    assert "push-tags" in steps and "open-pr" not in steps and all(r.exit_code == 0 for r in results), [(r.step, r.exit_code) for r in results]
    assert _on_origin(s) == s.git("rev-parse", f"{TAG}^{{commit}}") and "waiting" not in driver.state["closed"]
