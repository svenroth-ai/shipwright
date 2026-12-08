"""Closing verify and summary on a proven merge commit, and the moved-base and claim cases (split from ``test_release_merge_proof.py``)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from lib import release_close, release_commit, release_runstate, release_verify
from lib.release_runner import CmdResult, Recorder, subprocess_runner
from .test_release_guard import VERSION, git, start_release
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "hooks"))
import release_guard as rg  # noqa: E402
import release_merge_proof as proof  # noqa: E402

from .test_release_merge_proof import (  # noqa: E402
    TAG,
    PUSH,
    _commit,
    _squash,
    _record,
    _git_fn,
    _foreign,
)
from .test_release_merge_proof import merged as _merged, repo as _repo

merged = _merged  # the fixture, re-exported so pytest finds it in this module
repo = _repo  # the fixture, re-exported so pytest finds it in this module

pytestmark = pytest.mark.covers("FR-01.09/AC01")


# ---- the closing verify ----------------------------------------------------------------------------------------------

def _runner(key, argv, cwd, **opts):
    """Real git for every git question; the CHANGELOG/tag tool (a uv script) is not what U2 changes."""
    if argv[0] == "git":
        return subprocess_runner(key, argv, cwd, **opts)
    return CmdResult(key, tuple(argv), 0, json.dumps({"ok": True, "checks": {}}), "")


def _verify(m: dict) -> tuple[dict, list[str]]:
    state = {"mode": "standalone", "autonomy": "autonomous", "on_trunk": False, "pr_url": "https://h/o/r/pull/1", "base_branch": "main"}
    rec = Recorder(_runner, m["repo"])
    checks = release_verify.verify(rec, Path(__file__).resolve().parents[1], version=VERSION, state=state, release_status="skipped", release_note="no page here")
    return {c["name"]: c for c in checks}, [r.key for r in rec.results]


def test_the_verify_accepts_the_tag_on_a_proven_merge_commit_and_that_commit_on_the_base(merged):
    _record(merged)
    git(merged["repo"], "push", "-q", "origin", f"refs/tags/{TAG}")
    checks, keys = _verify(merged)
    assert all(checks[n]["ok"] for n in ("tag_local", "tag_remote", "pr_state")), checks
    assert "merge commit" in checks["pr_state"]["detail"] and "verify-proof" in keys


def test_the_verify_denies_a_merge_commit_whose_tree_does_not_match(merged):
    other = _foreign(merged)
    git(merged["repo"], "push", "-q", "-f", "origin", f"{other}:refs/heads/main")
    git(merged["repo"], "tag", "-f", "-a", "-m", "moved", TAG, other)
    git(merged["repo"], "push", "-q", "origin", f"refs/tags/{TAG}")
    _record(merged, published_commit=other)
    checks, _ = _verify(merged)
    assert [n for n in ("tag_local", "tag_remote", "pr_state") if checks[n]["ok"]] == []


def test_the_pr_check_follows_the_tag_a_merge_commit_off_the_base_fails_even_when_the_release_commit_is_on_it(merged):
    git(merged["repo"], "push", "-q", "-f", "origin", f"{merged['H']}:refs/heads/main")  # R reached the base; S (the tag) did not
    _record(merged)
    checks, _ = _verify(merged)
    assert checks["tag_local"]["ok"] and not checks["pr_state"]["ok"] and merged["S"][:10] in checks["pr_state"]["detail"]


def test_the_verify_of_a_record_without_the_new_fields_asks_nothing_new(merged):
    release_commit.write_state(merged["repo"], {"schema": 1, "version": VERSION, "tag": TAG, "commit": merged["R"], "checks_passed": []})
    checks, keys = _verify(merged)
    assert "verify-proof" not in keys and not checks["tag_local"]["ok"] and not checks["pr_state"]["ok"]  # S is not R: today's answer


# ---- D113(1): the closing summary reads what origin holds ------------------------------------------------------------

def _summary(state: dict, remote: dict) -> str:
    return release_close.summary(VERSION, state, [{"name": "tag_remote", "detail": "", **remote}], "skipped", None, "n")


@pytest.mark.covers("FR-01.09/AC11")
@pytest.mark.parametrize(("remote", "line"), [
    ({"ok": True, "on_origin": True}, "Tag pushed to origin"),
    ({"ok": True, "on_origin": False}, "Tag is pushed after the PR is merged"),
    ({"ok": False, "on_origin": True}, f"Tag {TAG} on origin names another commit than the release"),
    ({"ok": False, "on_origin": None}, f"Tag {TAG}: origin could not be asked whether it holds the tag")])
def test_the_summary_of_a_guided_release_says_pushed_only_when_origin_holds_the_tag(remote, line):
    text = _summary({"mode": "standalone", "autonomy": "guided", "on_trunk": False, "pr_url": "u"}, remote)
    assert f"\n\n{line}\n" in text


@pytest.mark.covers("FR-01.09/AC11")
def test_a_release_that_does_not_wait_and_whose_tag_is_missing_says_so():
    text = _summary({"mode": "pipeline", "on_trunk": False, "pr_url": "u"}, {"ok": False, "on_origin": False})
    assert f"Tag {TAG} is not on origin" in text and "Tag pushed to origin" not in text


@pytest.mark.covers("FR-01.09/AC11")
def test_the_second_close_phase_of_a_guided_release_says_pushed_once_the_tag_is_on_origin_via_verify(merged, plugin_root):
    repo = merged["repo"]
    release_runstate.patch(repo, VERSION, mode="standalone", autonomy="guided", on_trunk=False, pr_url="u", branch="release/next")
    _record(merged)
    git(repo, "tag", "-f", "-a", "-m", "on R", TAG, merged["R"])
    state = release_runstate.stored(repo, VERSION)

    def checks() -> list:
        return release_verify.verify(Recorder(_runner, repo), plugin_root, version=VERSION, state=state, release_status="waiting", release_note="n")

    assert "Tag is pushed after the PR is merged" in release_close.summary(VERSION, state, checks(), "waiting", None, "n")
    git(repo, "push", "-q", "origin", f"refs/tags/{TAG}")  # after the merge the tag goes out
    assert "\nTag pushed to origin\n" in release_close.summary(VERSION, state, checks(), "waiting", None, "n")


# ---- U3 review of U2: S is tied to its parent(s), not only to an ancestor named base_before ---------------------------

@pytest.mark.parametrize("recorded", ["old", "moved"])
def test_the_release_tree_committed_onto_a_moved_base_is_denied_by_the_guard_and_failed_by_the_close(merged, recorded):
    """D112 by hand: S = commit-tree of R's tree onto a base that moved silently reverts what landed in between. Whichever base
    the record names (the old one, an ancestor of S; or the moved one, S's parent), the proof does not hold."""
    repo = merged["repo"]
    start_release(repo)
    git(repo, "checkout", "-q", "-b", "other", merged["base"])
    moved = _commit(repo, "other.txt", "o\n", "feat: another PR merged first")
    git(repo, "checkout", "-q", "release/next")
    reverting = _squash(repo, merged["R"], moved, "Release made by hand on the moved base")
    git(repo, "push", "-q", "-f", "origin", f"{reverting}:refs/heads/main")
    git(repo, "tag", "-f", "-a", "-m", "moved by hand", TAG, reverting)
    base_before = merged["base"] if recorded == "old" else moved
    tree = git(repo, "rev-parse", f"{merged['R']}^{{tree}}")
    record = _record(merged, published_commit=reverting, merged_via="squash",
                     proof={"pr_head": merged["R"], "tree": tree, "base_before": base_before})
    assert proof.claimed(record) == reverting and proof.proven(_git_fn(repo), record) is None
    reason = rg.decide(PUSH, repo)
    assert reason and "nor its merge commit" in reason
    git(repo, "push", "-q", "origin", f"refs/tags/{TAG}")  # pushed past the guard by hand: the close must still refuse it
    checks, _ = _verify(merged)
    assert [n for n in ("tag_local", "tag_remote", "pr_state") if checks[n]["ok"]] == []


def test_a_rebase_claim_whose_chain_is_longer_than_the_pr_is_not_proven(merged):
    repo = merged["repo"]
    extra = _squash(repo, merged["base"], merged["base"], "an empty commit that landed first")
    first = _squash(repo, merged["R"], extra, "chore(release): v1.2.3 (rebased)")
    tip = _squash(repo, merged["H"], first, "chore(changelog): record the release event (rebased)")
    assert proof.proven(_git_fn(repo), _record(merged, published_commit=tip, merged_via="rebase")) is None


def test_a_merge_claim_needs_the_pr_head_as_second_parent(merged):
    repo = merged["repo"]
    fake = git(repo, "commit-tree", f"{merged['H']}^{{tree}}", "-p", merged["base"], "-p", merged["R"], "-m", "not the PR head")
    assert proof.proven(_git_fn(repo), _record(merged, published_commit=fake, merged_via="merge")) is None
    assert proof.proven(_git_fn(repo), _record(merged, merged_via="merge")) is None  # a squash (one parent) claimed as a merge


@pytest.mark.covers("FR-01.09/AC11")
def test_the_summary_on_the_trunk_says_the_tag_is_not_on_origin():
    text = _summary({"mode": "standalone", "autonomy": "guided", "on_trunk": True, "branch": "main"}, {"ok": False, "on_origin": False})
    assert f"\n\nTag {TAG} is not on origin\n" in text and "Tag pushed to origin" not in text and "Tag + main pushed" not in text


def test_a_rebase_claim_that_reaches_the_base_only_through_a_second_parent_is_not_proven(merged):
    """External code review of U3: B and X siblings, S with parents X and B and the PR head's tree; B..S counts two first-parent
    commits, as many as the PR, yet S sits on X. The walk must stay on single-parent commits and land on B."""
    repo = merged["repo"]
    sibling = _squash(repo, merged["base"], merged["base"], "X: a sibling of the base")
    first = git(repo, "commit-tree", f"{merged['R']}^{{tree}}", "-p", sibling, "-p", merged["base"], "-m", "two parents")
    tip = _squash(repo, merged["H"], first, "the PR head's tree")
    assert proof.proven(_git_fn(repo), _record(merged, published_commit=tip, merged_via="rebase")) is None


def test_a_rebase_claim_whose_chain_runs_through_a_foreign_commit_is_not_proven(merged):
    """Doubt review of U3: base0 -> R -> H on the branch; F lands on main on base0; S = commit-tree tree(H) -p F has the right chain
    shape (two single-parent commits down to base0) and H's tree, and silently undoes F. git cherry finds F is no PR commit."""
    repo = merged["repo"]
    git(repo, "checkout", "-q", "-b", "landed", merged["base"])
    foreign = _commit(repo, "landed.txt", "landed on main\n", "feat: landed on main first")
    forged = _squash(repo, merged["H"], foreign, "not a replay")
    record = _record(merged, published_commit=forged, merged_via="rebase")
    assert proof.proven(_git_fn(repo), record) is None and not proof.accepts(_git_fn(repo), record, forged)
