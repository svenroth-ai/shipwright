"""Unit U7 (FINDINGS D89 and the stop-3 doubt review): the release guard reads the trunks from the run state, judges four more
push forms, and denies when its own judgement fails. Real git, the hook run as Claude Code runs it; each case fails on the hook
before U7.
"""

from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from lib import release_runstate

from .test_release_guard import VERSION, blocked, git, record, repo as _repo, run_hook, start_release
from .test_release_guard_fix_round import _released_branch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "hooks"))
import release_guard as rg  # noqa: E402
from release_guard_commands import find_actions  # noqa: E402

repo = _repo  # the fixture, re-exported so pytest finds it in this module
pytestmark = pytest.mark.covers("FR-01.09/AC11")


def _trunk(work: Path, name: str, source: str = "remote") -> None:
    """What ``prepare`` stores: the remote's default branch and where it came from."""
    state = json.loads(release_runstate.state_path(work).read_text(encoding="utf-8"))
    state.update(trunk=name, trunk_source=source)
    release_runstate.state_path(work).write_text(json.dumps(state), encoding="utf-8")


def _branch_with_a_stranger(work: Path, name: str) -> None:
    """``name`` checked out at a commit no record names (so a trunk push of it is denied)."""
    git(work, "checkout", "-q", "-b", name)
    (work / "b.txt").write_text("b\n", encoding="utf-8")
    git(work, "add", "b.txt")
    git(work, "commit", "-q", "-m", "work")


# --- D89: the trunks come from the run state ----------------------------------------------------------------------------------


def test_a_default_branch_named_production_is_protected(repo):
    start_release(repo)
    _trunk(repo, "production")
    _branch_with_a_stranger(repo, "production")
    assert blocked(run_hook("git push origin production", repo))  # the old fixed list did not know production: allowed
    assert blocked(run_hook("git push", repo))  # the current branch is the trunk


def test_with_the_default_main_a_push_to_master_is_not_a_trunk_push(repo):
    start_release(repo)
    _trunk(repo, "main", "remote")
    _branch_with_a_stranger(repo, "master")
    assert run_hook("git push origin master", repo) is None  # release.py does not count master a trunk: neither does the hook
    assert run_hook("git push", repo) is None
    assert blocked(run_hook("git push origin main", repo))


def test_while_the_default_branch_is_unknown_master_stays_a_trunk(repo):
    start_release(repo)
    _trunk(repo, "main", "fallback")
    _branch_with_a_stranger(repo, "master")
    assert blocked(run_hook("git push origin master", repo))


def test_a_state_without_trunk_facts_keeps_the_old_list(repo):
    start_release(repo)  # no trunk, no trunk_source: written before prepare stored them
    _branch_with_a_stranger(repo, "develop")
    assert blocked(run_hook("git push origin develop", repo)) and blocked(run_hook("git push origin master", repo))


# --- the four forms ------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("command", ["git push origin @", "git push origin @:main"])
def test_at_means_head(repo, command):
    start_release(repo)
    _branch_with_a_stranger(repo, "main2")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", "main2")  # main itself carries the unrecorded commit
    assert blocked(run_hook(command, repo))


@pytest.mark.parametrize("command", ["git push origin 'refs/heads/*'", "git push origin 'refs/heads/*:refs/heads/*'",
                                     "git push origin '+refs/heads/*:refs/heads/*'", "git push origin 'refs/heads/ma*'"])
def test_a_branch_glob_that_reaches_a_trunk_is_a_trunk_push(repo, command):
    start_release(repo)
    record(repo)  # main's commit is the release
    git(repo, "checkout", "-q", "-b", "feature")
    git(repo, "commit", "-q", "--allow-empty", "-m", "unrecorded")
    out = run_hook(command, repo)
    assert blocked(out) and "but HEAD is" in out["permissionDecisionReason"], command


def test_a_branch_glob_that_reaches_no_trunk_is_not_judged(repo):
    start_release(repo)
    git(repo, "checkout", "-q", "-b", "feat/x")
    assert run_hook("git push origin 'refs/heads/feat/*'", repo) is None


def _stray(work: Path) -> None:
    """A tag besides the release's, on a commit no remote branch holds and the release does not contain."""
    git(work, "checkout", "-q", "-b", "side", "main")
    (work / "s.txt").write_text("s\n", encoding="utf-8")
    git(work, "add", "s.txt")
    git(work, "commit", "-q", "-m", "unverified")
    git(work, "tag", "experiment")
    git(work, "checkout", "-q", "release/v1.2.3")


@pytest.mark.parametrize("command", ["git push --tags", "git push origin --tags", "git push origin 'refs/tags/*'"])
def test_every_tag_push_judges_a_stray_tag_besides_the_release_tag(repo, command):
    _released_branch(repo)
    assert run_hook(command, repo) is None  # only the release tag goes: allowed, as before
    _stray(repo)
    out = run_hook(command, repo)
    assert blocked(out) and "experiment" in out["permissionDecisionReason"], command  # before U7: the stray tag went unjudged


def test_a_tag_already_published_or_on_a_published_commit_is_no_stray(repo):
    git(repo, "tag", "-a", "v0.9.0", "-m", "old release")  # on main, which origin holds
    git(repo, "push", "-q", "origin", "v0.9.0")
    git(repo, "tag", "marker")  # a new tag on a commit origin's main already holds: no unverified code goes
    _released_branch(repo)
    assert run_hook("git push --tags", repo) is None


def test_a_stray_tag_the_remote_already_holds_is_not_denied(repo):
    _released_branch(repo)
    _stray(repo)
    git(repo, "push", "-q", "origin", "refs/tags/experiment")  # published earlier: --tags does not send it again
    assert run_hook("git push --tags", repo) is None


@pytest.mark.parametrize("command", [f"git push origin HEAD~2:refs/tags/v{VERSION}", f"git push origin main:refs/tags/v{VERSION}"])
def test_a_remote_tag_made_from_another_commit_is_judged_by_that_commit_off_the_trunk(repo, command):
    _released_branch(repo)  # on release/v1.2.3: the local tag names the release commit, HEAD is its event commit
    out = run_hook(command, repo)
    assert blocked(out) and command.split()[-1].split(":")[0] in out["permissionDecisionReason"], command  # before U7: the local tag was judged


def test_a_remote_tag_made_from_the_release_commit_is_allowed(repo):
    _released_branch(repo)
    assert run_hook(f"git push origin HEAD:refs/tags/v{VERSION}", repo) is None  # the event commit is the release's
    assert run_hook(f"git push origin v{VERSION}~0:refs/tags/v{VERSION}", repo) is None


def test_another_source_pushed_to_the_trunk_is_judged_too(repo):
    start_release(repo)
    git(repo, "commit", "-q", "--allow-empty", "-m", "unrecorded")
    record(repo)  # HEAD is the recorded release
    out = run_hook("git push origin HEAD~1:main", repo)
    assert blocked(out) and "HEAD~1" in out["permissionDecisionReason"]  # before U7: HEAD was judged, the push allowed
    assert run_hook("git push origin HEAD:main", repo) is None



@pytest.mark.parametrize("command", ["gh pr merge", "gh pr merge https://github.com/o/r/pull/1 --squash --match-head-commit abc --delete-branch"])
def test_the_release_merge_is_judged_by_head_not_the_tag(repo, command):
    """U7 e2e regression: the refactored judge sent ``gh pr merge`` to the tag (still on the release), so a merge after a late commit
    on the release branch was allowed. gh pr merge publishes what the branch holds: HEAD."""
    _released_branch(repo)
    release_runstate.patch(repo, VERSION, pr_url="https://github.com/o/r/pull/1")
    assert run_hook(command, repo) is None  # HEAD is the event commit of the release
    git(repo, "commit", "-q", "--allow-empty", "-m", "late")
    assert blocked(run_hook(command, repo)), command
    assert run_hook(f"git push origin refs/tags/v{VERSION}", repo) is None  # the tag still names the release


def _unverified_main(work: Path) -> None:
    """The release branch is verified (HEAD is its event commit); local ``main`` carries a commit no record names."""
    _released_branch(work)
    git(work, "checkout", "-q", "main")
    git(work, "commit", "-q", "--allow-empty", "-m", "unverified on main")
    git(work, "checkout", "-q", "release/v1.2.3")


@pytest.mark.parametrize("command", ["git push origin 'refs/heads/*:refs/heads/*'", "git push origin 'refs/heads/*'", "git push --all origin",
                                     "git push origin --mirror"])
def test_a_glob_or_all_judges_the_local_trunk_branch_it_sends(repo, command):
    """External code review (U7): with a verified HEAD on the release branch only HEAD was judged, so the glob sent an unverified
    local main to the trunk."""
    _unverified_main(repo)
    out = run_hook(command, repo)
    assert blocked(out) and "refs/heads/main" in out["permissionDecisionReason"], command
    git(repo, "checkout", "-q", "main")
    git(repo, "reset", "-q", "--hard", "origin/main")  # main is what origin holds: nothing new goes to the trunk
    git(repo, "checkout", "-q", "release/v1.2.3")
    assert run_hook(command, repo) is None, command


def _backup(work: Path) -> None:
    """A second remote that has never seen the stray tag's commit; origin's branch ``side`` holds it."""
    bare = work.parent / "backup.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True, capture_output=True)
    git(work, "remote", "add", "backup", str(bare))
    _released_branch(work)
    _stray(work)
    git(work, "push", "-q", "origin", "side")  # origin (and its tracking ref) holds the stray tag's commit


@pytest.mark.parametrize("command", ["git push --repo backup --tags", "git push --repo=backup --tags", "git push backup --tags"])
def test_the_stray_check_asks_the_remote_the_tags_go_to(repo, command):
    """External code review (U7): --repo's value was dropped and origin's tracking refs exempted a tag going to another remote."""
    _backup(repo)
    assert run_hook("git push origin --tags", repo) is None  # origin holds the commit: no stray there
    out = run_hook(command, repo)
    assert blocked(out) and "experiment" in out["permissionDecisionReason"], command


def test_a_push_naming_no_remote_asks_gits_push_remote(repo):
    _backup(repo)
    assert run_hook("git push --tags", repo) is None
    git(repo, "config", "remote.pushDefault", "backup")
    assert blocked(run_hook("git push --tags", repo))


def test_parser_keeps_the_repo_and_every_glob_character():
    (repo_opt,) = find_actions("git push --repo=backup --tags")
    assert repo_opt.remote == "backup" and repo_opt.every_tag
    (implicit,) = find_actions("git push --tags")
    assert implicit.remote == ""
    for spec in ("refs/tags/v?", "refs/tags/v[12]*"):
        (act,) = find_actions(f"git push origin '{spec}'")
        assert act.every_tag, spec
    (glob,) = find_actions("git push origin 'refs/heads/*:refs/heads/*'")
    assert glob.branch_globs == [("*", "*")] and glob.branch_sources == []

# --- no release in progress: never blocked ----------------------------------------------------------------------------------


@pytest.mark.parametrize("command", ["git push origin @", "git push origin 'refs/heads/*'", "git push --tags",
                                     "git push origin HEAD~1:refs/tags/v9.9.9", "git push origin HEAD~1:main"])
def test_no_release_in_progress_never_blocks_the_new_forms(repo, command):
    git(repo, "commit", "-q", "--allow-empty", "-m", "x")
    git(repo, "tag", "stray")
    assert run_hook(command, repo) is None


def test_parser_facts_of_the_four_forms():
    (at,) = find_actions("git push origin @")
    assert at.refs == ["HEAD"] and at.remote == "origin"
    (glob,) = find_actions("git push origin 'refs/tags/*'")
    assert glob.every_tag and glob.whole_tags
    (rebuilt,) = find_actions("git push origin HEAD~3:refs/tags/v1.2.3")
    assert rebuilt.tag_sources == ["HEAD~3"] and not rebuilt.whole_tags and rebuilt.refs == []
    (branch,) = find_actions("git push origin HEAD~3:main")
    assert branch.branch_sources == [("HEAD~3", "main")] and branch.refs == ["main"]


# --- Must items: fail closed while judging, the 48 h cut-off of a waiting release ------------------------------------------------


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired(["git"], 10), OSError("no git")])
def test_a_git_error_while_judging_the_release_denies(repo, monkeypatch, error):
    """U2 review: a timeout in the release rule reached main()'s fail-open and the tag push went out."""
    start_release(repo)
    record(repo)
    git(repo, "commit", "-q", "--allow-empty", "-m", "moved")  # HEAD is not the record's commit: the rule must ask git
    real = rg._git

    git(repo, "tag", "-a", f"v{VERSION}", "-m", "Release")  # the tag names the moved commit: the release rule asks git about it

    def flaky(cwd, *args, **kw):
        if args[0] in ("merge-base", "rev-list", "log"):  # only the release rule fails; the tag lookup answers (no tag on origin)
            raise error
        return real(cwd, *args, **kw)

    monkeypatch.setattr(rg, "_git", flaky)
    payload = {"tool_name": "Bash", "tool_input": {"command": f"git push origin refs/tags/v{VERSION}"}, "cwd": str(repo)}
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(payload).encode("utf-8")), encoding="utf-8"))
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    assert rg.main() == 0
    decision = json.loads(out.getvalue())["hookSpecificOutput"]
    assert decision["permissionDecision"] == "deny" and f"v{VERSION}" in decision["permissionDecisionReason"], decision


def test_an_error_while_classifying_an_outward_push_denies(repo, monkeypatch):
    start_release(repo)
    real = rg._git
    monkeypatch.setattr(rg, "_git", lambda cwd, *a, **k: (_ for _ in ()).throw(subprocess.TimeoutExpired(["git"], 10))
                        if a[:2] == ("rev-parse", "--abbrev-ref") else real(cwd, *a, **k))
    assert "could not be judged" in rg.decide("git push", repo)


def test_a_waiting_release_older_than_48_hours_is_still_guarded(repo):
    start_release(repo, age_hours=49)
    assert run_hook("git push origin main", repo) is None  # an abandoned release: inert, as before
    release_runstate.patch(repo, VERSION, waiting_for_merge=True)
    out = run_hook("git push origin main", repo)
    assert blocked(out) and "waiting_for_merge" in out["permissionDecisionReason"]  # before U7: inert after 48 h


def test_a_waiting_release_is_not_guarded_forever(repo):
    start_release(repo, age_hours=31 * 24)
    release_runstate.patch(repo, VERSION, waiting_for_merge=True)
    assert run_hook("git push origin main", repo) is None
