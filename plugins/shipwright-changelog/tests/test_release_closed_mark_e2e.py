"""U7 (U6 code review) end to end: the ``pr_closed_unmerged`` mark of a driven release is cleared once the release is no longer
abandoned. Real git with a bare remote, the ``gh`` stub, the real orchestrator and ``release.py`` (the U6 harness).

Before U7 the mark stayed after a person reopened the PR (or merged it and finished the release by hand), and every later driven
``prepare`` stopped with ``abandoned_release_needs_cleanup``.
"""

from __future__ import annotations

import json

import pytest

from lib import release_commit, release_runstate

from .golden import conftest as golden  # first: it puts the testkit on the path
from .test_release_pipeline_waits_e2e import TAG, VERSION, _cli, _first_pass, _on_origin  # noqa: I001

make_project, make_scratch, warm_uv = golden.make_project, golden.make_scratch, golden.warm_uv  # the harness fixtures, re-exported
pytestmark = pytest.mark.covers("FR-01.09/AC11")


def _set_pr(s, state: str) -> None:
    path = s.stub_state / "state.json"
    stub = json.loads(path.read_text(encoding="utf-8"))
    stub["prs"][0]["state"] = state
    path.write_text(json.dumps(stub), encoding="utf-8")


def _closed(make_project):
    s, driver, dispatch = _first_pass(make_project)
    _set_pr(s, "closed")
    code, out = _cli(driver, s, "push-tag", "--version", VERSION)
    assert code == 1 and out["reason"] == "pr_closed_unmerged", out
    assert release_runstate.stored(s.repo, VERSION)["pr_closed_unmerged"] is True
    return s, driver, dispatch


def test_a_reopened_pr_clears_the_mark_at_push_tag_and_the_release_resumes(make_project):
    s, driver, dispatch = _closed(make_project)
    _set_pr(s, "open")  # a person reopened the PR on the code host
    code, out = _cli(driver, s, "push-tag", "--version", VERSION)
    assert code == 1 and out["status"] == "waiting_for_merge", out
    stored = release_runstate.stored(s.repo, VERSION)
    assert stored["pr_closed_unmerged"] is False and stored["waiting_for_merge"] is True
    code, out = _cli(driver, s, "prepare", "--phase-task-id", dispatch["phaseTaskId"])
    assert code == 0 and out["status"] == "resume", out  # before U7: abandoned_release_needs_cleanup


def test_a_release_finished_by_hand_stands_the_mark_down_at_the_next_prepare(make_project):
    s, driver, dispatch = _closed(make_project)
    commit = release_commit.read_state(s.repo)["commit"]
    s.git("push", "-q", "origin", f"{commit}:refs/heads/main")  # a person reopened and merged the PR (a fast-forward of main) ...
    s.git("push", "-q", "origin", f"refs/tags/{TAG}")  # ... and pushed the release tag by hand
    assert _on_origin(s) == commit
    code, out = _cli(driver, s, "prepare", "--phase-task-id", dispatch["phaseTaskId"])
    assert out.get("reason") != "abandoned_release_needs_cleanup", out  # before U7: stopped for good
    assert release_runstate.load(s.repo) is None or release_runstate.load(s.repo).get("pr_closed_unmerged") is not True


def test_a_same_named_tag_on_another_commit_keeps_the_stop(make_project):
    s, driver, dispatch = _closed(make_project)
    commit = release_commit.read_state(s.repo)["commit"]
    s.git("push", "-q", "origin", f"{commit}~1:refs/tags/{TAG}")  # origin's tag names the commit before the release
    code, out = _cli(driver, s, "prepare", "--phase-task-id", dispatch["phaseTaskId"])
    assert code == 1 and out["reason"] == "abandoned_release_needs_cleanup", out


def test_a_release_tag_pushed_without_the_merge_keeps_the_stop(make_project):
    """Doubt review (U7): a tag on origin is not a merge; the unmerged release is still in the checkout."""
    s, driver, dispatch = _closed(make_project)
    s.git("push", "-q", "origin", f"refs/tags/{TAG}")
    code, out = _cli(driver, s, "prepare", "--phase-task-id", dispatch["phaseTaskId"])
    assert code == 1 and out["reason"] == "abandoned_release_needs_cleanup", out
