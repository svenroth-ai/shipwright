"""U11 (the findings of a real release session, FINDINGS D170 to D172): a stale trunk stops the release, sync leaves the audit
report alone, and the merge switch belongs to the call.

Item 1 runs git for real (a bare origin, a clone that is behind it); items 2 and 3 answer the tools around git.
"""

from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

from lib import release_commit, release_merge, release_paths, release_prepare, release_runstate, release_sync
from lib.release_runner import CmdResult, Recorder, subprocess_runner
from release import main as release_main

from .test_release_cli import SETUP, Fake, ok_runner

pytestmark = pytest.mark.covers("FR-01.09/AC01")
PLUGIN = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 2, 9, 0, 0, tzinfo=timezone.utc)
VERSION = "1.3.0"
REPORT = ".shipwright/compliance/audit-report.md"
EVIDENCE = ".shipwright/compliance/dashboard.md"
GIT_KEYS = ("trunk", "trunk-local", "trunk-remote", "trunk-fetch", "trunk-on-origin", "trunk-ahead-behind")  # what the trunk check asks of git, answered by the real one


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True, encoding="utf-8").stdout.strip()


@pytest.fixture(autouse=True)
def _git_env(tmp_path, monkeypatch):
    config = tmp_path / "gitconfig"
    config.write_text("[user]\n\tname = t\n\temail = t@example.com\n[commit]\n\tgpgsign = false\n[init]\n\tdefaultBranch = main\n", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


def _commit(root: Path, name: str) -> None:
    (root / name).write_text(name, encoding="utf-8")
    git(root, "add", "--", name)
    git(root, "commit", "-q", "-m", f"feat: {name}")


@pytest.fixture
def clones(tmp_path):
    """A bare origin, the local clone under test, and a second clone that pushes."""
    bare, local, other = tmp_path / "origin.git", tmp_path / "local", tmp_path / "other"
    git(tmp_path, "init", "-q", "--bare", str(bare))
    git(tmp_path, "clone", "-q", str(bare), str(local))
    _commit(local, "first.txt")
    git(local, "push", "-q", "origin", "HEAD:main")
    git(tmp_path, "clone", "-q", str(bare), str(other))
    return local, other


def _real_git(fake: Fake):
    def runner(key, argv, cwd, **opts):
        return subprocess_runner(key, argv, cwd, **opts) if key in GIT_KEYS else fake(key, argv, cwd, **opts)
    return runner


def _prepare(root: Path, plugin_root, branch: str = "main", **kw):
    fake = ok_runner(setup={"stdout": json.dumps({**SETUP, "branch": branch})})
    code, out = release_prepare.prepare(Recorder(_real_git(fake), root), plugin_root, clock=lambda: NOW, **kw)
    return code, out, fake


# ---- item 1: a local trunk behind origin is neither released silently nor fetched around ------------------------

def test_a_release_on_a_trunk_that_is_behind_origin_stops_and_names_the_commits(clones, plugin_root):
    local, other = clones
    for name in ("a.txt", "b.txt", "c.txt"):
        _commit(other, name)
    git(other, "push", "-q", "origin", "HEAD:main")
    code, out, fake = _prepare(local, plugin_root)
    assert code == 1 and out["status"] == "stop" and out["reason"] == "trunk_behind_origin"
    assert (out["behind"], out["ahead"], out["trunk"]) == (3, 0, "main")
    assert "3 commit(s)" in out["message"] and "git pull --ff-only origin main" in out["message"] and "Nothing in the work tree" in out["message"]
    assert "gates" not in fake.keys() and not release_runstate.state_path(local).exists()  # nothing was judged or written
    assert git(local, "log", "--format=%s", "-1") == "feat: first.txt"  # the work tree and the branch are as they were


def test_a_trunk_that_has_diverged_from_origin_stops_too(clones, plugin_root):
    local, other = clones
    _commit(other, "theirs.txt")
    git(other, "push", "-q", "origin", "HEAD:main")
    _commit(local, "mine.txt")
    code, out, _ = _prepare(local, plugin_root)
    assert code == 1 and out["reason"] == "trunk_behind_origin" and (out["ahead"], out["behind"]) == (1, 1)
    assert "has diverged from origin/main" in out["message"] and "--ff-only" not in out["message"]


def test_a_trunk_that_is_current_releases_as_before(clones, plugin_root):
    local, _ = clones
    code, out, _ = _prepare(local, plugin_root)
    assert code == 0 and out["status"] == "ok" and not any("origin/main" in n for n in out["notices"])
    _commit(local, "ahead.txt")  # ahead of origin is no problem: the release holds everything origin has
    assert _prepare(local, plugin_root)[0] == 0


def test_a_release_branch_is_not_judged_against_the_trunk(clones, plugin_root):
    local, other = clones
    _commit(other, "later.txt")
    git(other, "push", "-q", "origin", "HEAD:main")
    git(local, "checkout", "-q", "-b", "release/next")  # a real release branch, as the setup reports it
    code, out, fake = _prepare(local, plugin_root, branch="release/next")
    assert code == 0 and "trunk-fetch" not in fake.keys()  # what landed on the base after the branch was cut is the merge-time question (U3, U4)


def test_a_project_without_an_origin_gets_a_notice_never_a_stop(tmp_path, plugin_root):
    local = tmp_path / "noorigin"
    git(tmp_path, "init", "-q", str(local))
    _commit(local, "first.txt")
    code, out, _ = _prepare(local, plugin_root)
    assert code == 0 and any("no origin remote" in n and "not checked against one" in n for n in out["notices"])


def test_an_origin_that_cannot_be_reached_stops_the_release(clones, plugin_root):
    """Review round (all three plan reviewers): proceeding on a fetch that failed would bring the partial range back."""
    local, _ = clones
    git(local, "remote", "set-url", "origin", str(local.parent / "gone.git"))
    code, out, fake = _prepare(local, plugin_root)
    assert code == 1 and out["reason"] == "trunk_fetch_failed" and "Nothing in the work tree" in out["message"]
    assert "gates" not in fake.keys() and not release_runstate.state_path(local).exists()


def test_an_origin_without_the_branch_is_a_notice_not_a_stop(tmp_path, plugin_root):
    """Review round: a reachable but empty origin (or a local-only develop) holds nothing the local branch could lack."""
    bare, local = tmp_path / "empty.git", tmp_path / "fresh"
    git(tmp_path, "init", "-q", "--bare", str(bare))
    git(tmp_path, "clone", "-q", str(bare), str(local))
    _commit(local, "first.txt")
    code, out, _ = _prepare(local, plugin_root)
    assert code == 0 and any("origin has no main branch" in n for n in out["notices"])


def test_a_fetch_that_fails_while_origin_answers_does_not_tell_the_operator_to_fix_origin(clones, plugin_root):
    """Review round: a stale lock on the tracking ref fails the fetch locally; origin itself is fine."""
    local, other = clones
    git(local, "fetch", "-q", "origin")
    _commit(other, "later.txt")
    git(other, "push", "-q", "origin", "HEAD:main")  # the fetch has a ref to update, so the lock bites
    lock = local / ".git" / "refs" / "remotes" / "origin" / "main.lock"
    lock.write_text("", encoding="utf-8")
    code, out, _ = _prepare(local, plugin_root)
    assert code == 1 and out["reason"] == "trunk_fetch_failed"
    assert "fix the local repository" in out["message"] and "Make origin reachable" not in out["message"]


def test_the_fetch_asks_no_question_and_hides_the_remote_address(plugin_root, tmp_path):
    fake = ok_runner(setup={"stdout": json.dumps({**SETUP, "branch": "main"})},
                     **{"trunk-fetch": {"exit": 128, "stderr": "fatal: unable to access 'https://user:tok@host/o/r.git/'"},
                        "trunk-on-origin": {"exit": 128, "stderr": "fatal: unable to access 'https://user:tok@host/o/r.git/'"}})
    code, out = release_prepare.prepare(Recorder(fake, tmp_path), plugin_root, clock=lambda: NOW)
    assert code == 1 and out["reason"] == "trunk_fetch_failed"
    assert fake.opts["trunk-fetch"]["env"]["GIT_TERMINAL_PROMPT"] == "0" and fake.opts["trunk-on-origin"]["env"]["GIT_TERMINAL_PROMPT"] == "0"
    assert "tok" not in json.dumps(out) and "Make origin reachable" in out["message"]
    fetch = next(c for c in out["commands"] if c["key"] == "trunk-fetch")
    assert "tok" not in fetch["stderr"] and "user:tok" not in json.dumps(out)


def test_the_origin_address_never_reaches_the_answer_even_with_credentials_in_it(plugin_root, tmp_path):
    """Review round: the lookup that asks whether an origin exists prints the URL; only its exit code is kept."""
    address = "https://" + "user:tok" + "@host/o/r.git"
    for extra in ({}, {"trunk-fetch": {"exit": 128}}):  # the ok path and a stop path
        fake = ok_runner(setup={"stdout": json.dumps({**SETUP, "branch": "main"})}, **{"trunk-remote": {"stdout": address + "\n"}}, **extra)
        _, out = release_prepare.prepare(Recorder(fake, tmp_path), plugin_root, clock=lambda: NOW)
        assert "tok" not in json.dumps(out) and address not in json.dumps(out)


def test_a_comparison_that_fails_after_a_good_fetch_stops_the_release(plugin_root, tmp_path):
    fake = ok_runner(setup={"stdout": json.dumps({**SETUP, "branch": "main"})}, **{"trunk-ahead-behind": {"exit": 128}})
    code, out = release_prepare.prepare(Recorder(fake, tmp_path), plugin_root, clock=lambda: NOW)
    assert code == 1 and out["reason"] == "trunk_compare_failed" and "gates" not in fake.keys()


# ---- item 2: sync leaves the audit's own report alone -----------------------------------------------------------

STAMP = "\n<!-- stale -->\n> Possibly stale: re-run /shipwright-compliance.\n"


@pytest.fixture
def work(tmp_path):
    """A project that tracks the detective audit's report (an adopted repository does), after Step 5.5 wrote the changelog."""
    root = tmp_path / "work"
    root.mkdir()
    git(root, "init", "-q")
    for rel, text in (("CHANGELOG.md", "before\n"), (EVIDENCE, "before\n"), (REPORT, "# Audit\nGenerated: 2026-11-01\n"), ("app.txt", "x\n")):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8", newline="\n")
    (root / ".gitignore").write_text(".shipwright/runtime/\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "chore: project")
    (root / "CHANGELOG.md").write_text(f"# Changelog\n\n## [{VERSION}] - 2026-12-02\n\n### Added\n\n- x\n", encoding="utf-8")
    return root


def _tools(stamp: bool):
    def tools(key, argv, cwd, **opts):
        if key == "fold-events":
            return CmdResult(key, tuple(argv), 0, json.dumps({"status": "not_applicable"}))
        if key == "sync":
            return CmdResult(key, tuple(argv), 0, json.dumps({"status": "ok", "manifest_pathspec": []}))
        if key == "evidence":  # what update_compliance does after a routine regen: the dashboard, and the banner into the audit report
            (Path(cwd) / EVIDENCE).write_text("regenerated\n", encoding="utf-8")
            git(Path(cwd), "add", "--", EVIDENCE)
            if stamp:
                path = Path(cwd) / REPORT
                path.write_text(path.read_text(encoding="utf-8") + STAMP, encoding="utf-8")
            return CmdResult(key, tuple(argv), 0, json.dumps({"status": "ok", "evidence_pathspec": [EVIDENCE]}))
        if key in ("verify-evidence", "verify-manifests"):
            return CmdResult(key, tuple(argv), 0, "{}")
        if key == "verify-tag":
            return CmdResult(key, tuple(argv), 0, json.dumps({"checks": {"tag_exists": {"ok": True}}}))
        return subprocess_runner(key, argv, cwd, **opts)
    return tools


def test_sync_then_commit_runs_through_when_the_evidence_run_stamps_the_audit_report(work):
    before = (work / REPORT).read_bytes()
    code, out = release_sync.sync(Recorder(_tools(True), work), PLUGIN, version=VERSION)
    assert code == 0, out
    assert (work / REPORT).read_bytes() == before and REPORT not in git(work, "status", "--porcelain")  # the audit's file is as the release found it
    code, out = release_commit.commit_and_tag(Recorder(_tools(True), work), PLUGIN, version=VERSION)
    assert code == 0 and out["status"] == "ok", out  # no manual reset in between
    assert REPORT not in git(work, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert git(work, "status", "--porcelain") == ""


def test_without_the_put_back_the_commit_step_refuses_the_stamped_report(work, monkeypatch):
    """The control of the test above: the finding as Sven met it ("does not belong to the release")."""
    monkeypatch.setattr(release_sync, "_put_back", lambda path, found: None)
    assert release_sync.sync(Recorder(_tools(True), work), PLUGIN, version=VERSION)[0] == 0
    code, out = release_commit.commit_and_tag(Recorder(_tools(True), work), PLUGIN, version=VERSION)
    assert code == 1 and out["reason"] == "unrelated_changes" and REPORT in out["unrelated"]


def test_a_failed_evidence_run_leaves_the_audit_report_alone_too(work):
    before = (work / REPORT).read_bytes()
    broken = _tools(True)

    def tools(key, argv, cwd, **opts):
        done = broken(key, argv, cwd, **opts)
        return CmdResult(key, done.argv, 1, json.dumps({"status": "failed"})) if key == "evidence" else done

    code, out = release_sync.sync(Recorder(tools, work), PLUGIN, version=VERSION)
    assert code == 1 and out["reason"] == "evidence_refresh_failed" and (work / REPORT).read_bytes() == before


def test_a_project_without_an_audit_report_is_unaffected(work):
    git(work, "rm", "-q", "-f", "--", REPORT)
    git(work, "commit", "-q", "-m", "chore: no report")
    assert release_sync.sync(Recorder(_tools(False), work), PLUGIN, version=VERSION)[0] == 0
    assert not (work / REPORT).exists()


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
