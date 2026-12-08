"""U11: who sets the autonomous switch, and the trunk checks that go with it (split from ``test_release_u11.py``)."""

from __future__ import annotations

import json

import pytest

from lib import release_commit, release_merge, release_paths, release_prepare, release_runstate
from lib.release_runner import Recorder
from release import main as release_main
from .test_release_cli import SETUP, Fake, ok_runner

from .test_release_u11 import (  # noqa: E402
    NOW,
    git,
    _commit,
    _prepare,
)
from .test_release_u11 import _git_env, clones as _clones  # noqa: F401 - _git_env is autouse

clones = _clones  # the fixture, re-exported so pytest finds it in this module

pytestmark = pytest.mark.covers("FR-01.09/AC01")


# ---- item 3: autonomy belongs to the call --------------------------------------------------------------------------

def _project_says(tmp_path, monkeypatch, value):
    cfg = tmp_path / "cfg.json"
    cfg.write_text(json.dumps({"autonomy": value}), encoding="utf-8")
    monkeypatch.setattr(release_paths, "run_config_path", lambda shared, root: cfg)


@pytest.mark.parametrize("project", ["autonomous", "unattended", "supervised", "guided"])
def test_a_hand_release_asks_before_it_merges_whatever_the_project_setting_says(tmp_path, plugin_root, monkeypatch, project):
    _project_says(tmp_path, monkeypatch, project)
    code, out = release_prepare.prepare(Recorder(ok_runner(), tmp_path), plugin_root, clock=lambda: NOW)
    assert code == 0 and out["gates"] == {"version": "ask", "preview": "ask", "out_of_sequence": "ask"}
    assert release_runstate.stored(tmp_path, "1.3.0")["autonomy"] == "guided"


def test_the_autonomous_switch_of_the_call_is_what_a_hand_release_runs_under(tmp_path, plugin_root, monkeypatch):
    _project_says(tmp_path, monkeypatch, "guided")  # a guided project, an autonomous call
    code, out = release_prepare.prepare(Recorder(ok_runner(), tmp_path), plugin_root, clock=lambda: NOW, autonomous=True)
    assert code == 0 and (out["gates"]["version"], out["gates"]["preview"]) == ("auto", "auto")
    assert release_runstate.stored(tmp_path, "1.3.0")["autonomy"] == "autonomous"


def test_a_driven_release_takes_the_switch_of_the_pipeline_run_that_dispatched_it(tmp_path, plugin_root, monkeypatch):
    _project_says(tmp_path, monkeypatch, "unattended")
    driven = ok_runner(context={"stdout": json.dumps({"mode": "pipeline", "runId": "run-7"})})
    code, _ = release_prepare.prepare(Recorder(driven, tmp_path), plugin_root, clock=lambda: NOW)
    assert code == 0 and release_runstate.stored(tmp_path, "1.3.0")["autonomy"] == "unattended"


def test_a_driven_release_ignores_the_flag_of_the_call(tmp_path, plugin_root, monkeypatch):
    _project_says(tmp_path, monkeypatch, "guided")
    driven = ok_runner(context={"stdout": json.dumps({"mode": "pipeline", "runId": "run-7"})})
    release_prepare.prepare(Recorder(driven, tmp_path), plugin_root, clock=lambda: NOW, autonomous=True)
    assert release_runstate.stored(tmp_path, "1.3.0")["autonomy"] == "guided"


def test_the_merge_line_follows_the_call_not_the_project(tmp_path, plugin_root, monkeypatch):
    """The finding as Sven met it: merge-ready refused a release because the project's last run said ``supervised``."""
    _project_says(tmp_path, monkeypatch, "supervised")
    release_commit.write_state(tmp_path, {"version": "1.3.0", "commit": "a" * 40})  # a committed release: merge-ready reaches the autonomy check
    release_prepare.prepare(Recorder(ok_runner(), tmp_path), plugin_root, clock=lambda: NOW)
    code, out = release_merge.merge_ready(Recorder(Fake(), tmp_path), plugin_root, version="1.3.0")
    assert (code, out["reason"]) == (1, "merge_left_to_a_person")  # a guided call: a person merges
    release_prepare.prepare(Recorder(ok_runner(), tmp_path), plugin_root, clock=lambda: NOW, autonomous=True)
    _, again = release_merge.merge_ready(Recorder(Fake(), tmp_path), plugin_root, version="1.3.0")
    assert again["reason"] == "event_not_recorded"  # the same project, an autonomous call: past the autonomy check, on to the next one


def test_the_cli_takes_autonomous_on_prepare_only():
    from release import _parser
    assert _parser().parse_args(["prepare", "--autonomous"]).autonomous is True
    assert _parser().parse_args(["prepare"]).autonomous is False
    with pytest.raises(SystemExit):
        _parser().parse_args(["sync", "--version", "1.0.0", "--autonomous"])


def test_the_cli_passes_the_flag_to_prepare(tmp_path, monkeypatch):
    seen = {}

    def fake_prepare(rec, plugin_root, **kw):
        seen.update(kw)
        return 0, {"status": "ok", "commands": []}

    monkeypatch.setattr(release_prepare, "prepare", fake_prepare)
    assert release_main(["prepare", "--project-root", str(tmp_path), "--autonomous"], runner=Fake()) == 0
    assert seen["autonomous"] is True and seen["take_over"] is False


# ---- review rounds: the branch judged, and who set the merge switch ------------------------------------------------

def test_develop_is_judged_against_its_own_origin_branch_not_the_default_branch(clones, plugin_root):
    local, other = clones
    git(local, "checkout", "-q", "-b", "develop")
    git(local, "push", "-q", "origin", "develop")
    _commit(other, "main-only.txt")  # origin/main moves on; develop is not behind its own origin
    git(other, "push", "-q", "origin", "HEAD:main")
    code, out, _ = _prepare(local, plugin_root, branch="develop")
    assert code == 0 and not any("origin/main" in n for n in out["notices"])
    _commit(other, "develop-only.txt")
    git(other, "push", "-q", "origin", "HEAD:develop")
    code, out, _ = _prepare(local, plugin_root, branch="develop")
    assert code == 1 and out["reason"] == "trunk_behind_origin" and out["trunk"] == "develop" and "origin/develop" in out["message"]


def test_the_stored_switch_says_who_set_it(tmp_path, plugin_root, monkeypatch):
    _project_says(tmp_path, monkeypatch, "autonomous")  # the project's setting is no source for a hand call
    release_prepare.prepare(Recorder(ok_runner(), tmp_path), plugin_root, clock=lambda: NOW)
    assert (release_runstate.stored(tmp_path, "1.3.0")["autonomy"], release_runstate.stored(tmp_path, "1.3.0")["autonomy_source"]) == ("guided", "default")  # D181 (2)
    release_prepare.prepare(Recorder(ok_runner(), tmp_path), plugin_root, clock=lambda: NOW, autonomous=True)
    assert release_runstate.stored(tmp_path, "1.3.0")["autonomy_source"] == "flag"
    driven = ok_runner(context={"stdout": json.dumps({"mode": "pipeline", "runId": "run-1"})})
    release_prepare.prepare(Recorder(driven, tmp_path), plugin_root, clock=lambda: NOW)
    assert release_runstate.stored(tmp_path, "1.3.0")["autonomy_source"] == "pipeline"


def test_merge_ready_names_who_set_the_switch(tmp_path, plugin_root):
    release_commit.write_state(tmp_path, {"version": "1.3.0", "commit": "a" * 40})
    release_prepare.prepare(Recorder(ok_runner(), tmp_path), plugin_root, clock=lambda: NOW, autonomous=True)
    _, out = release_merge.merge_ready(Recorder(Fake(), tmp_path), plugin_root, version="1.3.0")
    assert (out["autonomy"], out["autonomy_source"]) == ("autonomous", "flag")


def test_a_failing_setup_is_reported_before_an_unreachable_origin(plugin_root, tmp_path):
    """Review (3f-bis, low): the trunk is only judged when setup itself ran."""
    fake = ok_runner(setup={"exit": 1, "stdout": json.dumps({**SETUP, "branch": "main", "has_unreleased": False})}, **{"trunk-fetch": {"exit": 128}})
    code, out = release_prepare.prepare(Recorder(fake, tmp_path), plugin_root, clock=lambda: NOW)
    assert out["reason"] == "no_unreleased_changes" and "trunk-fetch" not in fake.keys()
