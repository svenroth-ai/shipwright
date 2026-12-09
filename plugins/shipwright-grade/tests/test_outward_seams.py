"""The two test seams over the nine outward calls: ``grade.run(argv, gh=..., clone_git=...)``.

For every call: without a seam the real command line is started unchanged; with
the seam the same arguments reach the injected runner, no real command of that
kind starts, and the report is the same.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import clone
import grade
import pytest
from gh_bridge import GhResult
from git_exec import _HARDENING
from provenance_signal import _PR_ASSOCIATION_QUERY
from test_health_signal import _MERGED_PR_QUERY

pytestmark = pytest.mark.covers("FR-01.18")

_REAL_RUN = subprocess.run
_URL = "https://github.com/example/repo"
_SLUG = "example/repo"
_API = "/repos/example/repo/code-scanning/analyses"

# id -> (the arguments after ``gh``, timeout). ``<dir>`` is the download tempdir.
_GH_CALLS = {
    "gh-visibility-probe": (["repo", "view", _SLUG, "--json", "visibility"], 30),
    "gh-default-branch": (["repo", "view", _SLUG, "--json", "defaultBranchRef"], 30),
    "gh-code-scanning-list": (["api", _API + "?per_page=1&ref=refs/heads/main"], 30),
    "gh-code-scanning-sarif": (
        ["api", _API + "/7", "-H", "Accept: application/sarif+json"], 60),
    "gh-run-list": (["run", "list", "-R", _SLUG, "-b", "main", "-s", "completed",
                     "-L", "1", "--json", "databaseId"], 30),
    "gh-run-download": (["run", "download", "5", "-R", _SLUG, "-D", "<dir>"], 90),
    "gh-merged-pr-checks": (["api", "graphql", "-f", f"query={_MERGED_PR_QUERY}",
                             "-f", "owner=example", "-f", "repo=repo"], 30),
    "gh-pr-association": (["api", "graphql", "-f", f"query={_PR_ASSOCIATION_QUERY}",
                           "-f", "owner=example", "-f", "repo=repo",
                           "-f", "branch=main"], 30),
}


# The two GraphQL texts as they were before the seams: the constants above alone
# would let a changed query change the expectation with it.
_QUERY_SHA256 = {
    "gh-merged-pr-checks": "041398f6411a405b12b5a98524f28066e372cf6d337c91bd9d33a357723050b1",
    "gh-pr-association": "826043c1ce8665f2547eec38607e41c5eaeee2b4ac99c04f3b490a434a080917",
}


def _answer(args: list[str]) -> str:
    """A canned GitHub: public repo, one analysis, one run without artifacts."""
    if args[:2] == ["repo", "view"]:
        if args[-1] == "visibility":
            return json.dumps({"visibility": "PUBLIC"})
        return json.dumps({"defaultBranchRef": {"name": "main"}})
    if args[:2] == ["run", "list"]:
        return json.dumps([{"databaseId": 5}])
    if args[:2] == ["run", "download"]:
        return ""
    if args[1] == "graphql":
        if "branch=main" in args:
            commits = [{"associatedPullRequests": {"nodes": [{"merged": True}]}}]
            repo = {"ref": {"target": {"history": {"nodes": commits}}}}
        else:
            repo = {"pullRequests": {"nodes": [{"mergeCommit": {}}]}}
        return json.dumps({"data": {"repository": repo}})
    if args[1].endswith("/7"):
        return json.dumps({"version": "2.1.0", "runs": []})
    return json.dumps([{"id": 7}])


def _masked(args: list[str]) -> list[str]:
    if args[:2] == ["run", "download"]:
        return [*args[:-1], "<dir>"]
    return list(args)


def _clone_from(source: Path, url: str, dest: str) -> None:
    """Stand-in for the network clone: a local clone whose origin is ``url``."""
    for argv in (["git", "-c", "protocol.file.allow=always", "clone", "-q",
                  str(source), dest],
                 ["git", "-C", dest, "remote", "set-url", "origin", url]):
        _REAL_RUN(argv, check=True, capture_output=True)


class _Boundary:
    """Records every ``gh`` and ``git clone`` process; none reaches the real one."""

    def __init__(self, source: Path):
        self.source = source
        self.gh: list[tuple[list[str], int]] = []
        self.clones: list[tuple[list[str], str, int]] = []

    def __call__(self, cmd, *args, **kwargs):
        if cmd[0] == "gh":
            self.gh.append((_masked(cmd[1:]), kwargs["timeout"]))
            return subprocess.CompletedProcess(cmd, 0, _answer(cmd[1:]), "")
        if cmd[0] == "git" and "clone" in cmd:
            self.clones.append((list(cmd), kwargs["cwd"], kwargs["timeout"]))
            _clone_from(self.source, cmd[-2], cmd[-1])
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return _REAL_RUN(cmd, *args, **kwargs)


@pytest.fixture
def boundary(well_run_repo: Path, monkeypatch) -> _Boundary:
    spy = _Boundary(well_run_repo)
    monkeypatch.setattr(subprocess, "run", spy)
    return spy


@pytest.fixture
def github_repo(well_run_repo: Path, tmp_path: Path) -> Path:
    """A local repository whose origin is a (fake) github.com address."""
    dest = tmp_path / "repo"
    _clone_from(well_run_repo, _URL, str(dest))
    return dest


def _report(capsys, argv: list[str], **seams) -> dict:
    assert grade.run([*argv, "--format", "json"], **seams) == 0
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("call", sorted(_GH_CALLS))
def test_gh_call_is_unchanged_by_default_and_redirected_by_the_seam(
    call, boundary: _Boundary, github_repo: Path, capsys,
):
    argv = [str(github_repo), "--allow-network"]
    default_report = _report(capsys, argv)
    default_calls = list(boundary.gh)
    assert _GH_CALLS[call] in default_calls
    if call in _QUERY_SHA256:
        query = _GH_CALLS[call][0][3].removeprefix("query=")
        assert hashlib.sha256(query.encode()).hexdigest() == _QUERY_SHA256[call]

    seen: list[tuple[list[str], int]] = []

    def fake_gh(args, *, timeout=30):
        seen.append((_masked(args), timeout))
        return GhResult(ok=True, stdout=_answer(args))

    boundary.gh.clear()
    seamed_report = _report(capsys, argv, gh=fake_gh)
    assert boundary.gh == []                 # no real gh process
    assert seen == default_calls             # same calls, same order
    assert seamed_report == default_report


def test_git_clone_is_unchanged_by_default_and_redirected_by_the_seam(
    boundary: _Boundary, capsys,
):
    default_report = _report(capsys, [_URL])
    [(cmd, cwd, timeout)] = boundary.clones
    clone_args = [
        "-c", "protocol.ext.allow=never", "-c", "protocol.file.allow=never",
        "clone", "--filter=tree:0", "--no-tags", "--single-branch",
        "--no-recurse-submodules", "--", _URL,
    ]
    assert cmd[:-1] == ["git", *_HARDENING, *clone_args]
    assert (cwd, timeout) == (str(Path(cmd[-1]).parent), 60)

    seen: list[tuple[list[str], Path, int]] = []

    def fake_git(args, cwd, *, timeout=30):
        seen.append((list(args), cwd, timeout))
        _clone_from(boundary.source, args[-2], args[-1])
        return 0, ""

    boundary.clones.clear()
    seamed_report = _report(capsys, [_URL], clone_git=fake_git)
    assert boundary.clones == []             # no real clone process
    [(args, seen_cwd, seen_timeout)] = seen
    assert args[:-1] == clone_args
    assert (seen_cwd, seen_timeout) == (Path(args[-1]).parent, 60)
    # The head commit is the source's in both runs; only the tempdir differs.
    assert seamed_report == default_report


def test_the_clone_seam_replaces_the_process_only(boundary: _Boundary, capsys, monkeypatch):
    # The URL allowlist runs before the seam, a failed clone is reported as it
    # is without one, and the size cap still measures what the seam checked out.
    seen: list[str] = []

    def failing_git(args, cwd, *, timeout=30):
        seen.append(args[-2])
        return 128, ""

    assert grade.run(["http://github.com/example/repo"], clone_git=failing_git) == 2
    assert seen == []                        # rejected URL: the seam never runs
    assert grade.run([_URL], clone_git=failing_git) == 2
    assert seen == [_URL]
    assert "clone failed" in capsys.readouterr().err

    monkeypatch.setattr(clone, "_dir_size_over", lambda path, cap: True)

    def cloning_git(args, cwd, *, timeout=30):
        _clone_from(boundary.source, args[-2], args[-1])
        return 0, ""

    assert grade.run([_URL], clone_git=cloning_git) == 2
    assert "size cap" in capsys.readouterr().err


def test_the_command_line_entry_point_passes_no_seam(monkeypatch):
    # Neither an argument nor the environment can set a seam: only a Python
    # caller of run() can, and main() passes the argument list alone.
    calls: list[tuple] = []
    monkeypatch.setattr(grade, "run", lambda *a, **k: calls.append((a, k)) or 0)
    monkeypatch.setattr(sys, "argv", ["grade.py", "somewhere"])
    with pytest.raises(SystemExit):
        grade.main()
    assert calls == [((["somewhere"],), {})]
