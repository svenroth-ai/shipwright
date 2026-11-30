"""U6 (D113(7)): ``prepare`` on a driven release that waits for its PR merge answers ``resume``, or stops when the release is not whole."""

from __future__ import annotations

import json

import pytest

from lib import release_commit, release_resume, release_runstate
from pathlib import Path

from lib.release_runner import Recorder

from .test_release_cli import Fake

pytestmark = pytest.mark.covers("FR-01.09/AC11")
PLUGIN = Path(__file__).resolve().parents[1]
STATE = {"schema": release_runstate.SCHEMA, "version": "1.3.0", "release_date": "2026-11-28", "run_id": "run-1", "mode": "pipeline",
         "on_trunk": False, "branch": "release/next", "trunk": "main", "pr_url": "https://github.com/o/r/pull/7", "waiting_for_merge": True}


def _setup(tmp_path, *, record: bool = True, **over) -> None:
    release_runstate.save(tmp_path, {**STATE, **over})
    if record:
        path = tmp_path / release_commit.RELEASE_STATE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"version": "1.3.0", "tag": "v1.3.0", "commit": "a" * 40}), encoding="utf-8")


def _check(tmp_path, mode="pipeline", tag="a" * 40):
    fake = Fake(**{"resume-tag": {"stdout": tag, "exit": 0 if tag else 1}})
    return release_resume.check(Recorder(fake, tmp_path), mode, PLUGIN), fake


def test_a_waiting_driven_release_resumes_at_push_tag_without_running_anything_else(tmp_path, monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_RUN_ID", "run-1")  # U7: a dispatch names its run (here the variable; the context's runId below)
    _setup(tmp_path)
    assert release_commit.read_state(tmp_path)["version"] == "1.3.0"
    (code, out), fake = _check(tmp_path)
    assert code == 0 and out["status"] == "resume" and out["version"] == "1.3.0" and out["pr_url"] == STATE["pr_url"]
    assert fake.keys() == ["resume-tag"]  # no setup script, no version question
    assert out["paths"]["plugin_root"] == str(PLUGIN) and out["paths"]["shared_root"]  # Step 7's release page reads them
    assert out["release"]["run_id"] == "run-1" and out["release"]["date"] == "2026-11-28"


@pytest.mark.parametrize(("over", "record", "tag", "named"), [
    ({}, False, "a" * 40, "the release record"),
    ({}, True, "", "the local tag v1.3.0"),
    ({"pr_url": None}, True, "a" * 40, "the PR link"),
    ({"on_trunk": True}, True, "a" * 40, "a feature branch"),
])
def test_an_incomplete_waiting_release_stops_and_names_what_is_missing(tmp_path, over, record, tag, named):
    _setup(tmp_path, record=record, **over)
    (code, out), _ = _check(tmp_path, tag=tag)
    assert code == 1 and out["reason"] == "waiting_release_incomplete" and named in out["missing"], out


def test_a_new_prepare_that_reuses_the_state_drops_the_marker(tmp_path):
    """Doubt review (U6): a hand-invoked prepare of the same version must not hand a driven run's marker on."""
    _setup(tmp_path)
    state = release_runstate.resolve(tmp_path, "1.3.0", tag_exists=False, require_fresh=False)
    assert state["reused"] is True and "waiting_for_merge" not in state


def test_an_incomplete_waiting_release_names_the_run_state_file_to_delete(tmp_path):
    _setup(tmp_path)
    (code, out), _ = _check(tmp_path, tag="")
    assert code == 1 and release_runstate.state_path(tmp_path).as_posix() in out["message"]


@pytest.mark.parametrize(("mode", "over"), [("standalone", {}), ("pipeline", {"waiting_for_merge": False})])
def test_a_hand_invoked_prepare_or_an_unmarked_state_is_not_changed(tmp_path, mode, over):
    _setup(tmp_path, **over)
    assert _check(tmp_path, mode=mode)[0] is None


def test_a_dispatch_of_another_run_never_adopts_the_waiting_release(tmp_path, monkeypatch):
    """External code review (U6): a run ended as failed while waiting leaves its marker; a later run stops instead of resuming it."""
    _setup(tmp_path)
    monkeypatch.setenv("SHIPWRIGHT_RUN_ID", "run-2")
    (code, out), _ = _check(tmp_path)
    assert code == 1 and out["reason"] == "waiting_release_other_run" and out["owner_run_id"] == "run-1", out
    assert release_runstate.load(tmp_path)["run_id"] == "run-1" and release_runstate.load(tmp_path)["waiting_for_merge"] is True
    monkeypatch.setenv("SHIPWRIGHT_RUN_ID", "run-1")
    assert _check(tmp_path)[0][1]["status"] == "resume"


def test_the_owner_comes_from_the_dispatch_context_not_the_environment(tmp_path, monkeypatch):
    """3f-bis review (U6): the documented flow exports no run id for prepare, so the owner check reads the context's runId."""
    monkeypatch.delenv("SHIPWRIGHT_RUN_ID", raising=False)
    _setup(tmp_path)
    fake = Fake(**{"resume-tag": {"stdout": "a" * 40}})
    code, out = release_resume.check(Recorder(fake, tmp_path), "pipeline", PLUGIN, run_id="run-2")
    assert code == 1 and out["reason"] == "waiting_release_other_run" and out["owner_run_id"] == "run-1", out
    assert release_resume.check(Recorder(fake, tmp_path), "pipeline", PLUGIN, run_id="run-1")[1]["status"] == "resume"


def test_resolve_records_the_dispatch_run_as_the_owner_from_the_first_pass(tmp_path, monkeypatch):
    monkeypatch.delenv("SHIPWRIGHT_RUN_ID", raising=False)
    fresh = release_runstate.resolve(tmp_path, "1.3.0", tag_exists=False, run_id="run-7")
    assert fresh["run_id"] == "run-7"
    release_runstate.save(tmp_path, {**fresh, "mode": "pipeline"})
    assert release_runstate.resolve(tmp_path, "1.3.0", tag_exists=False, require_fresh=False, run_id="run-8")["run_id"] == "run-8"
    assert release_runstate.resolve(tmp_path, "1.3.0", tag_exists=False, run_id="bad id!")["run_id"] != "bad id!"


def test_a_driven_release_whose_pr_was_closed_stops_until_a_person_cleans_up(tmp_path, monkeypatch):
    """3f-bis review (U6): a closed-unmerged release is not stacked on; the stop names the tag, the commit and the state file."""
    monkeypatch.delenv("SHIPWRIGHT_RUN_ID", raising=False)
    _setup(tmp_path, waiting_for_merge=False, pr_closed_unmerged=True)
    (code, out), fake = _check(tmp_path)
    assert code == 1 and out["reason"] == "abandoned_release_needs_cleanup", out
    assert fake.keys() == ["resume-origin-url", "resume-origin-tag"]  # U7: origin is asked whether a person finished it by hand
    for named in ("v1.3.0", "a" * 40, STATE["pr_url"], release_runstate.state_path(tmp_path).as_posix()):
        assert named in out["message"], (named, out["message"])
    assert _check(tmp_path, mode="standalone")[0] is None  # a hand-invoked prepare is not changed


def test_a_dispatch_that_names_no_run_stops_instead_of_resuming(tmp_path, monkeypatch):
    """U7 (U6 review): with no runId in the context and no SHIPWRIGHT_RUN_ID the owner cannot be checked."""
    monkeypatch.delenv("SHIPWRIGHT_RUN_ID", raising=False)
    _setup(tmp_path)
    (code, out), _ = _check(tmp_path)
    assert code == 1 and out["reason"] == "waiting_release_owner_unknown" and out["owner_run_id"] == "run-1", out
    assert release_runstate.state_path(tmp_path).as_posix() in out["message"] and "take the release commit" in out["message"]
    assert release_runstate.load(tmp_path)["waiting_for_merge"] is True  # nothing changed


def test_the_three_stop_messages_name_the_same_cleanup(tmp_path, monkeypatch):
    """U7 (U6 review): waiting_release_other_run left out "take the release commit off the branch"."""
    monkeypatch.setenv("SHIPWRIGHT_RUN_ID", "run-2")
    _setup(tmp_path)
    steps = release_runstate.cleanup_steps(tmp_path, "1.3.0", "a" * 40, "release/next")
    assert steps in _check(tmp_path)[0][1]["message"]
    _setup(tmp_path, waiting_for_merge=False, pr_closed_unmerged=True)
    assert steps in _check(tmp_path)[0][1]["message"]


@pytest.mark.parametrize(("origin", "merged", "stands_down"), [("a" * 40, 0, True), ("a" * 40, 1, False), ("b" * 40, 0, False),
                                                              ("", 0, False)])
def test_a_closed_mark_stands_down_once_origin_holds_the_release_tag(tmp_path, monkeypatch, origin, merged, stands_down):
    """U7 (U6 review): a person reopened the PR, merged it and finished the release by hand: the tag is on origin, on the release
    commit. A tag on another commit, or none, keeps the stop."""
    monkeypatch.delenv("SHIPWRIGHT_RUN_ID", raising=False)
    _setup(tmp_path, waiting_for_merge=False, pr_closed_unmerged=True)
    tag = "refs/tags/v1.3.0"
    fake = Fake(**{"resume-origin-url": {"stdout": "https://u:s3cr3t@github.com/o/r.git\n"},
                   "resume-origin-tag": {"stdout": f"{origin}\t{tag}\n" if origin else ""},
                   "resume-merged": {"exit": merged}})  # doubt review (U7): a tag on origin is not a merge
    answer = release_resume.check(Recorder(fake, tmp_path), "pipeline", PLUGIN)
    if stands_down:
        assert answer is None and release_runstate.load(tmp_path)["pr_closed_unmerged"] is False
    else:
        assert answer[1]["reason"] == "abandoned_release_needs_cleanup" and release_runstate.load(tmp_path)["pr_closed_unmerged"] is True
    assert fake.argv("resume-origin-tag")[-4:-2] == ["--end-of-options", "https://u:s3cr3t@github.com/o/r.git"]
    assert fake.opts["resume-origin-tag"]["env"]["GIT_TERMINAL_PROMPT"] == "0"


def test_a_closed_mark_stands_down_once_origin_holds_the_tag_on_the_proven_merge_commit(tmp_path, monkeypatch):
    """Code review (U7): after a squash merge origin's tag names the proven merge commit, not the release commit."""
    monkeypatch.delenv("SHIPWRIGHT_RUN_ID", raising=False)
    _setup(tmp_path, waiting_for_merge=False, pr_closed_unmerged=True)
    merged = "c" * 40
    monkeypatch.setattr(release_resume.release_merge_proof, "claimed", lambda record: merged)
    monkeypatch.setattr(release_resume.release_merge_proof, "proven", lambda git, record: merged)
    fake = Fake(**{"resume-origin-url": {"stdout": "origin\n"}, "resume-origin-tag": {"stdout": f"{merged}\trefs/tags/v1.3.0^{{}}\n"}})
    assert release_resume.check(Recorder(fake, tmp_path), "pipeline", PLUGIN) is None
    assert release_runstate.load(tmp_path)["pr_closed_unmerged"] is False
    monkeypatch.setattr(release_resume.release_merge_proof, "proven", lambda git, record: "")  # claimed but not proven: the stop stands
    _setup(tmp_path, waiting_for_merge=False, pr_closed_unmerged=True)
    assert release_resume.check(Recorder(fake, tmp_path), "pipeline", PLUGIN)[1]["reason"] == "abandoned_release_needs_cleanup"
