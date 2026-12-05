"""The ``gh`` stub contract, part two: squash, rebase and merge-commit merges and ``pr view`` with the merge commit.

Split out of test_gh_stub.py; the helpers below repeat its few fixtures so each module builds its own scratch template.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.covers_none("tooling")  # a test of the golden-trace / promise-lock harness: proves no product requirement (infrastructure class, shared/config/infra_test_paths.json)
_REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO_ROOT / "shared" / "testkit"))

import release_scratch as rs  # noqa: E402



@pytest.fixture(scope="module")
def _template(tmp_path_factory) -> rs.Scratch:
    """Built once per module and process; every test gets its own copy (``copy_scratch``, proven equal to a fresh
    build by test_release_scratch.py): a build is ~15 git processes, a copy three (iterate-2026-11-30-shared-tests-duration)."""
    return rs.build_scratch(tmp_path_factory.mktemp("tpl") / "s")


@pytest.fixture
def scratch(_template: rs.Scratch, tmp_path: Path) -> rs.Scratch:
    return rs.copy_scratch(_template, tmp_path / "s")


def gh(s: rs.Scratch, *args: str) -> subprocess.CompletedProcess:
    return s.run([*json.loads(s.env["SHIPWRIGHT_TEST_GH_ARGV_PREFIX"]), *args])


def push_feature(s: rs.Scratch, branch: str = "feat/x", name: str = "a.txt", text: str = "a\n") -> None:
    s.git("checkout", "-q", "-b", branch)
    (s.repo / name).write_text(text, encoding="utf-8")
    s.git("add", "-A")
    s.git("commit", "-q", "-m", f"feat: add {name}")
    s.git("push", "-q", "origin", branch)


def remote_refs(s: rs.Scratch) -> dict[str, str]:
    rows = s.git("ls-remote", s.origin.as_posix()).splitlines()
    return {r.split("\t")[1]: r.split("\t")[0] for r in rows}


# ---- unit U3 (FINDINGS D114): squash and rebase merges, and ``pr view`` with the merge commit -----------------------

def _two_commit_pr(s: rs.Scratch) -> str:
    push_feature(s)
    (s.repo / "b.txt").write_text("b\n", encoding="utf-8")
    s.git("add", "b.txt")
    s.git("commit", "-q", "-m", "feat: add b.txt")
    s.git("push", "-q", "origin", "feat/x")
    gh(s, "pr", "create", "--title", "Release v1", "--body", "b", "--base", "main")
    return s.git("rev-parse", "HEAD")


def _view(s: rs.Scratch, fields: str = "state,mergeCommit,headRefOid,baseRefName") -> dict:
    done = gh(s, "pr", "view", f"https://github.com/{rs.FAKE_SLUG}/pull/1", "--json", fields)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def _bare(s: rs.Scratch, *args: str) -> str:
    return s.git("--git-dir", s.origin.as_posix(), *args)


@pytest.mark.covers_none("tooling")
def test_pr_view_of_an_open_pr_reports_the_remote_head_and_no_merge_commit(scratch):
    head = _two_commit_pr(scratch)
    assert _view(scratch) == {"state": "OPEN", "mergeCommit": None, "headRefOid": head, "baseRefName": "main"}
    assert _view(scratch, "number,headRefName") == {"number": 1, "headRefName": "feat/x"}


@pytest.mark.covers_none("tooling")
@pytest.mark.parametrize(("fields", "code"), [("state,title", 1), ("", 2)])
def test_pr_view_refuses_a_field_it_does_not_know_and_a_view_without_json(scratch, fields, code):
    _two_commit_pr(scratch)
    args = ["--json", fields] if fields else []
    assert gh(scratch, "pr", "view", "1", *args).returncode == code


@pytest.mark.covers_none("tooling")
def test_pr_merge_squash_puts_one_commit_with_the_head_tree_on_the_base(scratch):
    base = scratch.git("rev-parse", "main")
    head = _two_commit_pr(scratch)
    assert gh(scratch, "pr", "merge", "--squash", "--delete-branch").returncode == 0
    squash = remote_refs(scratch)["refs/heads/main"]
    assert _bare(scratch, "rev-list", "--parents", "-n", "1", squash).split()[1:] == [base]
    assert _bare(scratch, "rev-parse", f"{squash}^{{tree}}") == scratch.git("rev-parse", f"{head}^{{tree}}")
    assert _bare(scratch, "log", "-1", "--format=%s", squash) == "Release v1 (#1)"
    assert _view(scratch) == {"state": "MERGED", "mergeCommit": {"oid": squash}, "headRefOid": head, "baseRefName": "main"}
    assert scratch.git("rev-parse", "--abbrev-ref", "HEAD") == "main" and scratch.git("rev-parse", "HEAD") == squash


@pytest.mark.covers_none("tooling")
def test_pr_merge_rebase_replays_each_commit_as_a_new_one(scratch):
    base = scratch.git("rev-parse", "main")
    head = _two_commit_pr(scratch)
    assert gh(scratch, "pr", "merge", "--rebase").returncode == 0
    tip = remote_refs(scratch)["refs/heads/main"]
    replayed = _bare(scratch, "rev-list", "--first-parent", f"{base}..{tip}").split()
    assert len(replayed) == 2 and head not in replayed
    assert _bare(scratch, "rev-parse", f"{tip}^{{tree}}") == scratch.git("rev-parse", f"{head}^{{tree}}")
    assert _view(scratch)["mergeCommit"] == {"oid": tip} and _view(scratch)["headRefOid"] == head


@pytest.mark.covers_none("tooling")
def test_pr_merge_merge_commit_is_reported_by_pr_view(scratch):
    head = _two_commit_pr(scratch)
    assert gh(scratch, "pr", "merge", "--merge").returncode == 0
    merge = remote_refs(scratch)["refs/heads/main"]
    assert _view(scratch) == {"state": "MERGED", "mergeCommit": {"oid": merge}, "headRefOid": head, "baseRefName": "main"}
