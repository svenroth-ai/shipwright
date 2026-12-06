"""Group E for the candidate scope (agent-docs A1b): the baseline is the staged index, not the previous release's snapshot."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT))

from scripts.audit import audit_candidate, audit_staleness, group_e  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.10")
DOC = ".shipwright/compliance/dashboard.md"


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path) -> Path:
    for cmd in (["init", "-q"], ["config", "user.email", "t@example.org"], ["config", "user.name", "t"]):
        _git(tmp_path, *cmd)
    (tmp_path / DOC).parent.mkdir(parents=True)
    (tmp_path / DOC).write_text("# Dashboard\nthe previous release\n", encoding="utf-8")
    _git(tmp_path, "add", DOC)
    _git(tmp_path, "commit", "-q", "-m", "chore(release): v1.3.0")
    return tmp_path


def _dashboard(findings):
    return next(f for f in findings if f.check_id == "E5")


def test_regenerated_and_staged_documents_are_not_stale_against_the_previous_snapshot_commit(repo):
    (repo / DOC).write_text("# Dashboard\nthis release\n", encoding="utf-8")
    _git(repo, "add", DOC)
    assert _dashboard(group_e.run(repo, {}, None)).status == "fail"   # the post-commit rule against the old snapshot would call it stale
    assert _dashboard(group_e.run(repo, {"candidate": True}, None)).status == "pass"   # the candidate rule compares with the index


def test_a_document_changed_after_it_was_staged_is_stale_and_named(repo):
    (repo / DOC).write_text("# Dashboard\nthis release\n", encoding="utf-8")
    _git(repo, "add", DOC)
    (repo / DOC).write_text("# Dashboard\nedited after the producer checked it\n", encoding="utf-8")
    found = _dashboard(group_e.run(repo, {"candidate": True}, None))
    assert found.status == "fail" and "first diff at line 2" in found.detail   # the reason, not just a red


def test_a_document_the_index_lacks_is_benign_like_a_missing_snapshot(repo):
    report = audit_candidate.check_staleness_against_index(repo)
    sbom = next(d for d in report.docs if d.doc == "sbom")
    assert sbom.stale is False and sbom.error == "not-in-snapshot"


def test_git_is_asked_for_the_index_entry_of_the_project_and_never_for_a_commit_called_index(repo, monkeypatch):
    calls: list[list[str]] = []
    real = audit_staleness._git
    monkeypatch.setattr(audit_staleness, "_git", lambda args, cwd: calls.append(list(args)) or real(args, cwd))
    audit_candidate.check_staleness_against_index(repo)
    shows = [c for c in calls if c[0] == "show"]
    assert shows and all(len(c) == 2 and c[1].startswith(":./") for c in shows)   # `git show :./path`: the index, relative to the project
    assert not any("(index)" in part for c in calls for part in c)


def test_a_project_below_the_repository_root_compares_with_its_own_index(tmp_path):
    for cmd in (["init", "-q"], ["config", "user.email", "t@example.org"], ["config", "user.name", "t"]):
        _git(tmp_path, *cmd)
    project = tmp_path / "proj"
    (project / DOC).parent.mkdir(parents=True)
    (project / DOC).write_text("# Dashboard\nthis release\n", encoding="utf-8")
    _git(project, "add", DOC)
    (project / DOC).write_text("# Dashboard\nedited after the producer checked it\n", encoding="utf-8")
    found = _dashboard(group_e.run(project, {"candidate": True}, None))
    assert found.status == "fail" and "first diff at line 2" in found.detail   # not a benign "not in the snapshot"
