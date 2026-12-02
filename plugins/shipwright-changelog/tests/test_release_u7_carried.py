"""Unit U7: the items carried in from the U2 to U6 reviews, in process with an injected runner. Each case fails on the code before U7.

Must: the closed-PR mark is cleared (push-tag sees the PR open or merged; a successful close-phase); merge-ready refuses a PR in another
repository than origin, reads the settings through the PR's repository and names the PR in the merge line; an unusable ``gh`` seam is
one refusal (``gh_unavailable``), never "waiting" and never a traceback. Should: push-tag redacts its details; publish's git errors
after the fetch are retryable; the base is fetched as ``refs/heads/<base>`` without a prompt; merge-ready refuses without a recorded
base; the closing verify reads origin's tag once it is pushed. The guard's own cases: ``test_release_guard_u7.py``; the closed mark
end to end: ``test_release_closed_mark_e2e.py``.
"""

from __future__ import annotations

import json

import pytest

import release
from lib import release_paths, release_publish, release_runstate
from .test_release_cli import Fake
from .test_release_merge_ready import ORIGIN, PR as MR_PR, SQUASH_ONLY, ask as merge_ask, autonomous, fake as merge_fake
from .test_release_p4_cli import GOOD, HEAD, VERSION, close, verify_with
from .test_release_p5 import MERGED, ask, feature

pytestmark = pytest.mark.covers("FR-01.09/AC11")
DRIVEN = {"mode": "pipeline", "pr_url": "https://github.com/o/r/pull/7", "run_id": "run-1"}


# --- Must: the closed-PR mark ------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("pr_state", ["OPEN", "MERGED"])
def test_push_tag_clears_the_closed_mark_once_the_host_says_open_or_merged(tmp_path, plugin_root, pr_state):
    feature(tmp_path, **DRIVEN, pr_closed_unmerged=True)
    view = {"state": pr_state, "mergeCommit": None if pr_state == "OPEN" else {"oid": "c" * 40}, "headRefOid": HEAD, "baseRefName": "main"}
    ask(tmp_path, plugin_root, Fake(**MERGED, **{"verify-merged": {"exit": 1}, "push-pr-view": {"stdout": json.dumps(view)}}))
    assert release_runstate.stored(tmp_path, VERSION)["pr_closed_unmerged"] is False


def test_push_tag_keeps_the_closed_mark_while_the_pr_stays_closed(tmp_path, plugin_root):
    feature(tmp_path, **DRIVEN)
    fake = Fake(**MERGED, **{"verify-merged": {"exit": 1}, "push-pr-view": {"stdout": json.dumps({"state": "CLOSED"})}})
    code, out = ask(tmp_path, plugin_root, fake)
    assert out["reason"] == "pr_closed_unmerged" and release_runstate.stored(tmp_path, VERSION)["pr_closed_unmerged"] is True
    assert release_runstate.cleanup_steps(tmp_path, VERSION, HEAD, "release/x") in out["detail"]  # one shared cleanup text


def test_a_successful_close_phase_clears_the_closed_mark(tmp_path, plugin_root, monkeypatch):
    monkeypatch.delenv("SHIPWRIGHT_RUN_ID", raising=False)
    feature(tmp_path, **DRIVEN, pr_closed_unmerged=True)
    fake = Fake(**GOOD, **{"verify-merged": {"exit": 0}, "tree-status": {"stdout": ""}})
    code, out = close(tmp_path, plugin_root, fake)
    assert code == 0, out
    assert release_runstate.stored(tmp_path, VERSION)["pr_closed_unmerged"] is False


# --- Must: merge-ready repository identity ------------------------------------------------------------------------------------


@pytest.mark.parametrize("origin", ["https://github.com/fork-owner/r.git", "git@github.com:someone/r.git", "https://gitlab.com/o/r.git",
                                    "C:/repos/bare.git", ""])
def test_merge_ready_refuses_a_pr_in_another_repository_than_origin(tmp_path, plugin_root, origin):
    autonomous(tmp_path)
    runner = merge_fake(**{"merge-ready-origin": {"stdout": origin}})
    code, out = merge_ask(tmp_path, plugin_root, runner)
    assert code == 1 and out["reason"] == "pr_repo_not_origin", out
    assert "merge-pr-view" not in runner.keys() and "merge-settings" not in runner.keys()


@pytest.mark.parametrize(("fetch_url", "accepted"), [(ORIGIN, True), ("https://github.com/fork-owner/r.git", False), ("", False)])
def test_a_path_push_url_behind_a_stub_host_is_identified_by_the_fetch_url(tmp_path, plugin_root, monkeypatch, fetch_url, accepted):
    """F0.5 (U7): with gh driven through the test seam the harness pushes to a bare remote on disk; its fetch URL names the repo.
    Without the seam a path push URL stays refused (the parametrized refusal above)."""
    monkeypatch.setenv("SHIPWRIGHT_TEST_GH_ARGV_PREFIX", json.dumps(["python", "gh_stub.py"]))
    autonomous(tmp_path)
    runner = merge_fake(SQUASH_ONLY, **{"merge-ready-origin": {"stdout": "C:/scratch/origin.git\n"},
                                        "merge-ready-origin-fetch": {"stdout": fetch_url + "\n"}})
    code, out = merge_ask(tmp_path, plugin_root, runner)
    if accepted:
        assert code == 0 and out["argv"][3] == MR_PR, out
    else:
        assert code == 1 and out["reason"] == "pr_repo_not_origin", out


def test_a_hosted_push_url_is_never_replaced_by_the_fetch_url_behind_a_stub_host(tmp_path, plugin_root, monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_TEST_GH_ARGV_PREFIX", json.dumps(["python", "gh_stub.py"]))
    autonomous(tmp_path)
    runner = merge_fake(**{"merge-ready-origin": {"stdout": "https://github.com/fork-owner/r.git\n"},
                           "merge-ready-origin-fetch": {"stdout": ORIGIN + "\n"}})
    code, out = merge_ask(tmp_path, plugin_root, runner)
    assert code == 1 and out["reason"] == "pr_repo_not_origin" and "merge-ready-origin-fetch" not in runner.keys(), out


@pytest.mark.parametrize("origin", [ORIGIN, "https://GitHub.com/O/R", "git@github.com:o/r.git", "ssh://git@github.com/o/r.git",
                                    "https://x-access-token:t0k@github.com/o/r.git"])
def test_merge_ready_accepts_origin_in_any_form_and_names_the_pr_in_the_line(tmp_path, plugin_root, origin):
    autonomous(tmp_path)
    runner = merge_fake(SQUASH_ONLY, **{"merge-ready-origin": {"stdout": origin + "\n"}})
    code, out = merge_ask(tmp_path, plugin_root, runner)
    assert code == 0 and out["argv"][3] == MR_PR and out["pr_url"] == MR_PR, out  # before U7: the current branch's PR, via gh's default repo
    assert runner.argv("merge-settings")[3] == "https://github.com/o/r"  # the settings of the PR's repository, not gh's default one
    assert "t0k" not in json.dumps(out)


@pytest.mark.parametrize("url", ["https://github.com/o/r/pull/1;rm -rf x", "https://github.com/o/r/pull/$(id)", "http://github.com/o/r/pull/1",
                                 "https://github.com/o/r/pulls/1"])
def test_merge_ready_refuses_a_pr_link_that_is_not_plain(tmp_path, plugin_root, url):
    autonomous(tmp_path, pr_url=url)
    code, out = merge_ask(tmp_path, plugin_root, merge_fake())
    assert code == 1 and out["reason"] == "pr_url_not_a_link" and "line" not in out, out


def test_merge_ready_refuses_without_a_recorded_base(tmp_path, plugin_root):
    autonomous(tmp_path, base_branch=None, trunk=None)
    code, out = merge_ask(tmp_path, plugin_root, merge_fake())
    assert code == 1 and out["reason"] == "base_not_recorded", out


def test_the_merge_ready_base_fetch_is_keyed_as_merge_ready_and_never_prompts(tmp_path, plugin_root):
    autonomous(tmp_path)
    runner = merge_fake(SQUASH_ONLY)
    assert merge_ask(tmp_path, plugin_root, runner)[0] == 0
    assert "merge-ready-fetch" in runner.keys() and "merge-fetch" not in runner.keys()
    argv, opts = runner.argv("merge-ready-fetch"), runner.opts["merge-ready-fetch"]
    assert argv[-1] == "refs/heads/main" and "credential.interactive=never" in argv
    assert opts["env"]["GIT_TERMINAL_PROMPT"] == "0" and opts["timeout"]


# --- Must: an unusable gh seam ------------------------------------------------------------------------------------------------


def test_an_unusable_gh_seam_is_its_own_refusal_in_push_tag_not_waiting(tmp_path, plugin_root, monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_TEST_GH_ARGV_PREFIX", "not json")
    feature(tmp_path)
    code, out = ask(tmp_path, plugin_root, Fake(**MERGED, **{"verify-merged": {"exit": 1}}))
    assert code == 1 and out["reason"] == "gh_unavailable" and out["status"] == "refused", out  # before U7: waiting_for_merge


def test_an_unusable_gh_seam_is_its_own_refusal_in_merge_ready(tmp_path, plugin_root, monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_TEST_GH_ARGV_PREFIX", "[1, 2]")
    autonomous(tmp_path)
    code, out = merge_ask(tmp_path, plugin_root, merge_fake())
    assert code == 1 and out["reason"] == "gh_unavailable", out  # before U7: pr_state_unknown


def test_a_seam_module_that_cannot_load_is_a_refusal_not_a_traceback(tmp_path, plugin_root, monkeypatch, capsys):
    def broken(*_a, **_k):
        raise ImportError("half-synced cache")

    monkeypatch.setattr(release_paths, "shared_module", broken)
    feature(tmp_path)
    code = release.main(["push-tag", "--project-root", str(tmp_path), "--version", VERSION], runner=Fake(**MERGED, **{"verify-merged": {"exit": 1}}))
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["reason"] == "gh_unavailable" and "half-synced cache" in out["detail"], out


def test_the_closing_verify_names_an_unusable_seam(tmp_path, plugin_root, monkeypatch):
    monkeypatch.setenv("SHIPWRIGHT_TEST_GH_ARGV_PREFIX", "not json")
    state = {"mode": "pipeline", "on_trunk": False, "pr_url": DRIVEN["pr_url"], "branch": "release/x"}
    check = verify_with(tmp_path, plugin_root, Fake(**{**GOOD, "verify-remote-tag": {"stdout": ""}}), state, status="waiting", note="w")["pr_state"]
    assert check["ok"] is False and "gh unavailable" in check["detail"], check


# --- Should: redaction, retryable publish errors, origin's tag ------------------------------------------------------------------


def test_a_push_tag_detail_never_carries_a_user_and_token(tmp_path, plugin_root):
    feature(tmp_path, mode="pipeline", base_branch="main")
    fake = Fake(**MERGED, **{"verify-fetch": {"exit": 128, "stderr": "fatal: unable to access 'https://u:s3cr3t@github.com/o/r.git/'"}})
    code, out = ask(tmp_path, plugin_root, fake)
    assert out["reason"] == "merge_state_unknown" and "s3cr3t" not in json.dumps(out) and "***@github.com" in out["detail"], out


def test_userinfo_is_public_and_shared():
    assert release_publish.USERINFO.sub("***@", "https://a:b@h/x") == "https://***@h/x"
    assert not hasattr(release_publish, "_USERINFO")


def test_a_git_error_after_the_fetch_is_retryable_not_foreign_commits(tmp_path, plugin_root):
    record = {"version": VERSION, "commit": HEAD}
    view = {"state": "MERGED", "headRefOid": HEAD, "mergeCommit": {"oid": "c" * 40}, "baseRefName": "main"}
    fetched = "f" * 40

    def git_answer(argv):
        if argv[1:3] == ["rev-parse", "--verify"] and argv[-1] == "FETCH_HEAD^{commit}":
            return {"stdout": fetched + "\n"}
        if argv[1:3] == ["merge-base", "--is-ancestor"]:
            return {"exit": 0}
        if argv[1] == "rev-list" and "--parents" in argv:
            return {"exit": 128, "stderr": "fatal: bad object"}  # the proof cannot be read
        return {"stdout": ""}

    fake = Fake(**{"push-git": git_answer})
    reason, more = release_publish.publish(rec_for(tmp_path, fake), record, tag=f"v{VERSION}", base_branch="main", view=view)
    assert reason == "merge_state_unknown", (reason, more)  # before U7: foreign_commits_on_base, terminal
    fetch = next(a for k, a in fake.calls if k == "push-git" and "fetch" in a)
    assert fetch[-1] == "refs/heads/main"  # the branch, never a same-named tag


def rec_for(tmp_path, fake):
    from lib.release_runner import Recorder

    return Recorder(fake, tmp_path)


def test_the_closing_verify_fails_when_origins_tag_and_the_local_tag_differ(tmp_path, plugin_root):
    state = {"mode": "standalone", "on_trunk": False, "pr_url": DRIVEN["pr_url"], "autonomy": "autonomous", "base_branch": "main"}
    fake = Fake(**{**GOOD, "verify-remote-tag": {"stdout": f"{'d' * 40}\trefs/tags/v{VERSION}\n"}, "verify-merged": {"exit": 0}})
    check = verify_with(tmp_path, plugin_root, fake, state)["pr_state"]
    assert check["ok"] is False and "differ" in check["detail"], check  # before U7: judged by the local tag alone


@pytest.mark.parametrize(("missing_exit", "reason"), [(1, "merge_commit_not_on_base"), (128, "merge_state_unknown")])
def test_a_merge_commit_the_fetched_base_does_not_bring_is_not_on_the_base(tmp_path, plugin_root, missing_exit, reason):
    """Code review (U7): a merge commit the fetched base did not bring is the terminal not-on-base answer (cat-file exit 1); doubt
    review: a git failure of that same call (128) stays the retryable merge_state_unknown."""
    record = {"version": VERSION, "commit": HEAD}
    view = {"state": "MERGED", "headRefOid": HEAD, "mergeCommit": {"oid": "c" * 40}, "baseRefName": "main"}

    def git_answer(argv):
        if argv[1:3] == ["rev-parse", "--verify"] and argv[-1] == "FETCH_HEAD^{commit}":
            return {"stdout": "f" * 40 + "\n"}
        if argv[1:3] == ["cat-file", "-e"]:
            assert argv[3] == "c" * 40  # the plain object: a peel would turn "missing" into 128
            return {"exit": missing_exit}
        return {"stdout": ""}

    got, more = release_publish.publish(rec_for(tmp_path, Fake(**{"push-git": git_answer})), record, tag=f"v{VERSION}",
                                        base_branch="main", view=view)
    assert got == reason, (got, more)
