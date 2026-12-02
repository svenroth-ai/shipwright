"""U9 (Q3): a hand ``prepare`` refuses while a pipeline or an autonomous release is in progress, and an explicit override takes over.

L1, in process with an injected runner. The refusal must change nothing (no tool beyond the mode check runs, the run state is byte for
byte as it was); the override is recorded in the run state; a finished, cancelled or old automatic release, and a hand release, never block.
"""

from __future__ import annotations

import json
import subprocess
from datetime import timedelta

import pytest

from lib import release_cancel, release_close, release_commit, release_paths, release_prepare, release_runstate
from lib.release_runner import Recorder, subprocess_runner
from release import _parser

from .test_release_cli import NOW, Fake, ok_runner
from .test_release_p4_cli import GOOD, HEAD, VERSION

pytestmark = pytest.mark.covers("FR-01.09")
PR = "https://github.com/o/r/pull/7"
LATER = NOW + timedelta(hours=2)
STATE = {"schema": release_runstate.SCHEMA, "version": "1.3.0", "release_date": "2026-11-23", "run_id": "run-auto", "mode": "pipeline",
         "autonomy": "guided", "branch": "release/next", "created_at": NOW.isoformat(timespec="seconds"), "reused": False}


def _seed(tmp_path, **over) -> bytes:
    release_runstate.save(tmp_path, {**STATE, **over})
    return release_runstate.state_path(tmp_path).read_bytes()


def _prepare(tmp_path, plugin_root, fake, now=LATER, **kw):
    return release_prepare.prepare(Recorder(fake, tmp_path), plugin_root, clock=lambda: now, **kw)


def _hand(tmp_path, plugin_root, **kw):
    fake = ok_runner()
    code, out = _prepare(tmp_path, plugin_root, fake, **kw)
    return code, out, fake


@pytest.mark.parametrize("over", [{}, {"mode": "standalone", "autonomy": "autonomous"}, {"mode": "standalone", "autonomy": "unattended"}])
def test_a_hand_prepare_during_an_automatic_release_is_refused_names_it_and_changes_nothing(tmp_path, plugin_root, over):
    before = _seed(tmp_path, **over)
    code, out, fake = _hand(tmp_path, plugin_root)
    assert code == 1 and out["status"] == "stop" and out["reason"] == "automatic_release_in_progress"
    assert (out["version"], out["running_run_id"], out["branch"], out["started_at"]) == ("1.3.0", "run-auto", "release/next", STATE["created_at"])
    assert all(t in out["message"] for t in ("v1.3.0", "run-auto", "release/next", STATE["created_at"], "--take-over-release", "Nothing was started"))
    assert fake.keys() == ["context"]  # no setup, no upgrade note, no drop snapshot
    assert release_runstate.state_path(tmp_path).read_bytes() == before


@pytest.mark.parametrize(("marker", "named"), [("waiting_for_merge", "waits for the merge"), ("pr_closed_unmerged", "closed without a merge")])
def test_a_hand_prepare_refuses_a_driven_release_that_waits_for_its_merge_or_whose_pr_was_closed(tmp_path, plugin_root, marker, named):
    """Carried in from the U6 doubt review: both marks count as in progress, at any age, and name version, PR, branch and run."""
    old = (NOW - timedelta(days=9)).isoformat(timespec="seconds")
    before = _seed(tmp_path, **{marker: True}, pr_url=PR, on_trunk=False, created_at=old)
    code, out, fake = _hand(tmp_path, plugin_root)
    assert code == 1 and out["reason"] == "automatic_release_in_progress" and out["running"] == marker
    assert all(t in out["message"] for t in ("v1.3.0", PR, "release/next", "run-auto", named))
    assert fake.keys() == ["context"] and release_runstate.state_path(tmp_path).read_bytes() == before


def test_the_override_goes_on_and_the_run_state_records_it(tmp_path, plugin_root):
    _seed(tmp_path, waiting_for_merge=True, pr_url=PR, on_trunk=False)
    code, out, fake = _hand(tmp_path, plugin_root, take_over=True)
    assert code == 0 and out["status"] == "ok" and "setup" in fake.keys()
    state = release_runstate.stored(tmp_path, out["version"])
    assert state["took_over"] == {"version": "1.3.0", "run_id": "run-auto", "running": "waiting_for_merge", "mode": "pipeline",
                                  "started_at": STATE["created_at"], "at": LATER.isoformat(timespec="seconds"), "branch": "release/next", "pr_url": PR}
    assert state["mode"] == "standalone" and not state.get("waiting_for_merge")  # the other release's resume mark is gone
    assert state["run_id"] != "run-auto" and state["took_over"]["run_id"] == "run-auto"  # review M1: a take-over is a new release, not the old identity
    assert any("--take-over-release" in n and "run-auto" in n for n in out["notices"])


def test_a_take_over_of_the_same_version_keeps_what_the_dead_release_did_to_the_working_tree(tmp_path, plugin_root):
    """Doubt review: a new run id, but the consumed drops, the dirt baseline and the pathspecs stay (else the release commit drops the deletions)."""
    _seed(tmp_path, consumed_drops=["CHANGELOG-unreleased.d/Added/x_001.md"], tree_before=[" M a"], evidence_pathspec=["e"], manifest_pathspec=["m"],
          pr_closed_unmerged=True, pr_url=PR)
    code, out, _ = _hand(tmp_path, plugin_root, take_over=True)
    state = release_runstate.stored(tmp_path, out["version"])
    assert code == 0 and state["run_id"] != "run-auto" and state["consumed_drops"] == ["CHANGELOG-unreleased.d/Added/x_001.md"]
    assert state["tree_before"] == [" M a"] and state["evidence_pathspec"] == ["e"] and state["manifest_pathspec"] == ["m"]
    assert state["took_over"]["pr_url"] == PR and state["took_over"]["branch"] == "release/next"


def test_a_take_over_of_another_version_carries_nothing(tmp_path, plugin_root):
    _seed(tmp_path, version="1.2.9", consumed_drops=["CHANGELOG-unreleased.d/Added/x_001.md"], tree_before=[" M a"])
    code, out, _ = _hand(tmp_path, plugin_root, take_over=True)
    state = release_runstate.stored(tmp_path, out["version"])
    assert code == 0 and "consumed_drops" not in state and state["tree_before"] != [" M a"]


def test_a_later_step_that_reuses_the_state_does_not_revive_an_ended_release(tmp_path):
    _seed(tmp_path, release_ended="cancelled")
    kept = release_runstate.resolve(tmp_path, "1.3.0", tag_exists=False, require_fresh=False, clock=lambda: LATER)
    assert kept["release_ended"] == "cancelled"  # aggregate reads the state like this
    assert "release_ended" not in release_runstate.resolve(tmp_path, "1.3.0", tag_exists=False, clock=lambda: LATER)  # prepare starts it again


def test_the_override_without_a_running_release_records_nothing(tmp_path, plugin_root):
    code, out, _ = _hand(tmp_path, plugin_root, take_over=True)
    assert code == 0 and "took_over" not in release_runstate.stored(tmp_path, out["version"])
    assert not any("--take-over-release" in n for n in out["notices"])


@pytest.mark.parametrize("over", [
    {"release_ended": "closed"}, {"release_ended": "closed", "pr_closed_unmerged": True},  # a finished automatic release
    {"release_ended": "cancelled"}, {"release_ended": "cancelled", "waiting_for_merge": True},  # a cancelled one
    {"created_at": (NOW - timedelta(hours=60)).isoformat(timespec="seconds")},  # abandoned: older than 48 hours
    {"mode": "standalone"}, {"mode": "standalone", "waiting_for_merge": True}])  # a hand release's own state: a hand re-run
def test_a_finished_cancelled_old_or_hand_release_does_not_block(tmp_path, plugin_root, over):
    _seed(tmp_path, **over)
    code, out, _ = _hand(tmp_path, plugin_root)
    assert code == 0 and out["status"] == "ok"


def _autonomous_project(tmp_path, monkeypatch):
    cfg = tmp_path / "cfg.json"
    cfg.write_text(json.dumps({"autonomy": "autonomous"}), encoding="utf-8")
    monkeypatch.setattr(release_paths, "run_config_path", lambda shared, root: cfg)


def test_a_driven_dispatch_is_not_asked(tmp_path, plugin_root):
    _seed(tmp_path)
    driven = ok_runner(context={"stdout": json.dumps({"mode": "pipeline", "runId": "run-auto"})})
    assert _prepare(tmp_path, plugin_root, driven)[0] == 0  # the owner's own re-dispatch


def _on_branch(branch: str, **over):
    return ok_runner(**{"branch-now": {"stdout": branch + "\n"}}, **over)


def test_an_autonomous_run_re_running_its_own_standalone_release_is_not_refused(tmp_path, plugin_root):
    _seed(tmp_path, mode="standalone", autonomy="autonomous")
    assert _prepare(tmp_path, plugin_root, _on_branch("release/next"), autonomous=True)[0] == 0  # U11: its own --autonomous, same branch
    assert _prepare(tmp_path, plugin_root, _on_branch("release/next"), autonomous=True, version="1.3.0")[0] == 0  # and the same version


@pytest.mark.parametrize(("branch", "kw"), [("release/other", {}), ("release/next", {"version": "2.0.0"}), ("", {})])
def test_an_autonomous_flag_is_no_way_past_another_release(tmp_path, plugin_root, branch, kw):
    """Review (3f-bis doubt, medium): the flag is typed by any caller, so it passes only for the caller's own re-run; the refusal does not offer it."""
    before = _seed(tmp_path, mode="standalone", autonomy="autonomous")
    code, out = _prepare(tmp_path, plugin_root, _on_branch(branch), autonomous=True, **kw)
    assert code == 1 and out["reason"] == "automatic_release_in_progress" and "took_over" not in str(release_runstate.state_path(tmp_path).read_text(encoding="utf-8"))
    assert "--autonomous" not in out["message"] and "--take-over-release" in out["message"]
    assert release_runstate.state_path(tmp_path).read_bytes() == before


@pytest.mark.parametrize(("stored", "branch_now"), [
    ("HEAD", {"stdout": "HEAD\n"}),  # detached: commit-and-tag stored the literal HEAD, and branch-now says HEAD again
    ("release/next", {"stdout": "release/next\n", "exit": 128})])  # a branch-now call that failed proves nothing, whatever it printed
def test_a_detached_or_unreadable_checkout_never_owns_the_release_state(tmp_path, plugin_root, stored, branch_now):
    """D181 (3)/(4): ``HEAD`` is no branch, so a second ``--autonomous`` caller on a detached checkout is refused like any other caller."""
    before = _seed(tmp_path, mode="standalone", autonomy="autonomous", branch=stored)
    code, out = _prepare(tmp_path, plugin_root, ok_runner(**{"branch-now": branch_now}), autonomous=True)
    assert code == 1 and out["reason"] == "automatic_release_in_progress"
    assert release_runstate.state_path(tmp_path).read_bytes() == before


def test_a_real_detached_checkout_with_the_autonomous_flag_is_refused(tmp_path, plugin_root):
    """D181 (3), against real git: the checkout is detached and the stored state is the one commit-and-tag wrote there (``branch='HEAD'``)."""
    def run(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args],
                       cwd=tmp_path, check=True, capture_output=True)
    run("init", "-q")
    run("commit", "-q", "--allow-empty", "-m", "first")
    run("checkout", "-q", "--detach")
    before = _seed(tmp_path, mode="standalone", autonomy="autonomous", branch="HEAD")
    real = ok_runner()
    fake = lambda key, argv, cwd, **opts: subprocess_runner(key, argv, cwd, **opts) if key == "branch-now" else real(key, argv, cwd, **opts)  # noqa: E731
    code, out = _prepare(tmp_path, plugin_root, fake, autonomous=True)
    assert code == 1 and out["reason"] == "automatic_release_in_progress"
    assert release_runstate.state_path(tmp_path).read_bytes() == before
    assert _prepare(tmp_path, plugin_root, fake, autonomous=True, take_over=True)[0] == 0  # the operator's take-over is still the way past it


def test_the_take_over_flag_is_still_the_way_past_it_and_is_recorded(tmp_path, plugin_root):
    _seed(tmp_path, mode="standalone", autonomy="autonomous")
    code, out = _prepare(tmp_path, plugin_root, _on_branch("release/other"), autonomous=True, take_over=True)
    assert code == 0 and release_runstate.stored(tmp_path, out["version"])["took_over"]["run_id"] == "run-auto"


def test_a_project_that_runs_autonomous_is_no_exemption_for_a_hand_prepare(tmp_path, plugin_root, monkeypatch):
    """U11 (item 3): the project's autonomy is the last pipeline run's setting, so a hand prepare without --autonomous is still refused."""
    _autonomous_project(tmp_path, monkeypatch)
    _seed(tmp_path, mode="standalone", autonomy="autonomous")
    code, out, _ = _hand(tmp_path, plugin_root)
    assert code == 1 and out["reason"] == "automatic_release_in_progress"


def test_a_project_that_runs_autonomous_does_not_open_a_pipeline_release_to_a_standalone_prepare(tmp_path, plugin_root, monkeypatch):
    """Review H1: the asker's autonomy is no exemption over a pipeline release, the project's setting or the call's own --autonomous."""
    _autonomous_project(tmp_path, monkeypatch)
    before = _seed(tmp_path, autonomy="autonomous")
    for kw in ({}, {"autonomous": True}):
        code, out, fake = _hand(tmp_path, plugin_root, **kw)
        assert code == 1 and out["reason"] == "automatic_release_in_progress" and fake.keys() == ["context"]
        assert release_runstate.state_path(tmp_path).read_bytes() == before


def test_a_pipeline_prepare_then_a_hand_prepare_end_to_end_in_process(tmp_path, plugin_root):
    """The state the real driven ``prepare`` writes is what the hand ``prepare`` reads (a producer/consumer round trip)."""
    driven = ok_runner(context={"stdout": json.dumps({"mode": "pipeline", "runId": "run-auto"})})
    assert _prepare(tmp_path, plugin_root, driven, now=NOW)[0] == 0
    code, out, _ = _hand(tmp_path, plugin_root)
    assert code == 1 and out["running_run_id"] == "run-auto" and out["branch"] == "release/next" and out["running"] == "running"
    written = release_runstate.stored(tmp_path, "1.3.0")  # code review: `branch` stays record-event's key (the release guard reads it); prepare writes its own
    assert written["prepare_branch"] == "release/next" and "branch" not in written
    done = _prepare(tmp_path, plugin_root, ok_runner(), take_over=True)
    assert done[0] == 0 and release_runstate.stored(tmp_path, "1.3.0")["took_over"]["run_id"] == "run-auto"


def test_close_phase_and_cancel_end_the_automatic_release(tmp_path, plugin_root, monkeypatch):
    monkeypatch.delenv("SHIPWRIGHT_RUN_ID", raising=False)
    release_runstate.patch(tmp_path, VERSION, clock=lambda: NOW, mode="pipeline", on_trunk=False, pr_url="u", branch="release/x", autonomy="guided")
    release_commit.write_state(tmp_path, {"version": VERSION, "commit": HEAD, "tag": f"v{VERSION}", "checks_passed": []})
    fake = Fake(**GOOD, **{"tree-status": {"stdout": ""}})
    code, _ = release_close.close_phase(Recorder(fake, tmp_path), plugin_root, version=VERSION, session_id="s", clock=lambda: NOW,
                                        release_status="ok", release_url="https://example.test/r")
    assert code == 0 and release_runstate.stored(tmp_path, VERSION)["release_ended"] == "closed"
    release_runstate.patch(tmp_path, VERSION, clock=lambda: NOW, release_ended=None, drops_before={})
    code, _ = release_cancel.cancel(Recorder(Fake(**{"tag-check": {"exit": 1}}), tmp_path), plugin_root, version=VERSION)
    assert code == 0 and release_runstate.stored(tmp_path, VERSION)["release_ended"] == "cancelled"


def test_the_flag_is_on_prepare_only():
    assert _parser().parse_args(["prepare", "--take-over-release"]).take_over_release is True
    assert _parser().parse_args(["prepare"]).take_over_release is False
    with pytest.raises(SystemExit):
        _parser().parse_args(["aggregate", "--version", "1.3.0", "--take-over-release"])
