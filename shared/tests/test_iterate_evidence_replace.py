"""``append_iterate_entry --replace``: a fix round renews this run's own F5c entry."""

from __future__ import annotations

import json
import subprocess

import pytest

import lib.iterate_evidence_replace as replace_module
from lib.iterate_test_results import EvidenceError, evidence_file_for, install_immutable_evidence
from tools.append_iterate_entry import IterateAppendError, append_iterate_entry

RUN_ID = "iterate-2026-12-16-replace-test"


def _raw(passed: int) -> bytes:
    doc = {"iterate_latest": {"run_id": RUN_ID, "unit": {"passed": passed, "total": passed}}}
    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


def _entry(tests: int) -> dict:
    return {
        "run_id": RUN_ID,
        "date": "2026-12-16T10:00:00Z",
        "type": "change",
        "complexity": "medium",
        "branch": "iterate/replace-test",
        "tests_passed": True,
        "note_tests": tests,
    }


def _seed(tmp_path, passed: int) -> None:
    (tmp_path / "shipwright_run_config.json").write_text(
        json.dumps({"iterate_history": [], "_iterate_migration_state": "complete"}),
        encoding="utf-8",
    )
    (tmp_path / "shipwright_test_results.json").write_bytes(_raw(passed))


@pytest.mark.covers("FR-01.28/AC167")
def test_second_round_without_replace_still_fails_closed(tmp_path):
    _seed(tmp_path, 7)
    append_iterate_entry(tmp_path, _entry(7))
    _seed(tmp_path, 9)
    with pytest.raises(IterateAppendError, match="existing bytes differ"):
        append_iterate_entry(tmp_path, _entry(9))


@pytest.mark.covers("FR-01.28/AC167")
def test_replace_swaps_entry_and_evidence_of_own_run(tmp_path):
    _seed(tmp_path, 7)
    append_iterate_entry(tmp_path, _entry(7))
    _seed(tmp_path, 9)
    result = append_iterate_entry(tmp_path, _entry(9), replace=True)
    assert result["test_results_created"] is True
    assert evidence_file_for(tmp_path, RUN_ID).read_bytes() == _raw(9)
    entry_file = tmp_path / result["entry_path"]
    assert json.loads(entry_file.read_text(encoding="utf-8"))["note_tests"] == 9


@pytest.mark.covers("FR-01.28/AC167")
def test_replace_with_identical_bytes_is_a_noop(tmp_path):
    _seed(tmp_path, 7)
    append_iterate_entry(tmp_path, _entry(7))
    result = append_iterate_entry(tmp_path, _entry(7), replace=True)
    assert result["test_results_created"] is False


@pytest.mark.covers("FR-01.28/AC167")
def test_replace_refuses_evidence_already_on_the_default_branch(tmp_path, monkeypatch):
    _seed(tmp_path, 7)
    append_iterate_entry(tmp_path, _entry(7))
    monkeypatch.setattr(replace_module, "published_on_default_branch", lambda *a, **k: True)
    _seed(tmp_path, 9)
    with pytest.raises(IterateAppendError, match="default branch"):
        append_iterate_entry(tmp_path, _entry(9), replace=True)
    assert evidence_file_for(tmp_path, RUN_ID).read_bytes() == _raw(7)


@pytest.mark.covers("FR-01.28/AC167")
def test_replace_under_another_run_id_leaves_this_runs_evidence_alone(tmp_path):
    _seed(tmp_path, 7)
    append_iterate_entry(tmp_path, _entry(7))
    with pytest.raises(EvidenceError, match="belongs to"):
        install_immutable_evidence(
            tmp_path, "iterate-2026-12-16-other-run", _raw(9), replace=True
        )
    assert evidence_file_for(tmp_path, RUN_ID).read_bytes() == _raw(7)


@pytest.mark.covers("FR-01.28/AC167")
def test_bad_pins_fail_before_the_evidence_swap(tmp_path):
    _seed(tmp_path, 7)
    append_iterate_entry(tmp_path, _entry(7))
    (tmp_path / "shipwright_run_config.json").write_text(
        json.dumps({"iterate_history": [], "_iterate_migration_state": "complete",
                    "iterate_retention_pins": [""]}), encoding="utf-8")
    _seed_results = (tmp_path / "shipwright_test_results.json")
    _seed_results.write_bytes(_raw(9))
    with pytest.raises(IterateAppendError, match="iterate_retention_pins"):
        append_iterate_entry(tmp_path, _entry(9), replace=True)
    assert evidence_file_for(tmp_path, RUN_ID).read_bytes() == _raw(7)


@pytest.mark.covers("FR-01.28/AC167")
def test_published_check_fails_closed_without_an_origin_remote_name(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
    git("init", "-q", "-b", "main")
    git("remote", "add", "upstream", "https://example.invalid/x.git")
    with pytest.raises(EvidenceError, match="none is named origin"):
        replace_module.published_on_default_branch(repo, repo / "ev.json", EvidenceError)


@pytest.mark.covers("FR-01.28/AC167")
def test_published_check_is_false_when_the_default_branch_lacks_the_blob(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
    git("init", "-q", "-b", "main")
    git("config", "user.email", "t@example.invalid")
    git("config", "user.name", "t")
    (repo / "a.txt").write_text("a")
    git("add", ".")
    git("commit", "-q", "-m", "a")
    git("remote", "add", "origin", "https://example.invalid/x.git")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    assert replace_module.published_on_default_branch(repo, repo / "ev.json", EvidenceError) is False


@pytest.mark.covers("FR-01.28/AC167")
def test_published_check_sees_a_committed_default_branch_blob(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
    git("init", "-q", "-b", "main")
    git("config", "user.email", "t@example.invalid")
    git("config", "user.name", "t")
    target = repo / "x" / "ev.json"
    target.parent.mkdir()
    target.write_text("{}")
    assert replace_module.published_on_default_branch(repo, target, EvidenceError) is False
    git("add", ".")
    git("commit", "-q", "-m", "x")
    git("remote", "add", "origin", "https://example.invalid/x.git")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    assert replace_module.published_on_default_branch(repo, target, EvidenceError) is True


@pytest.mark.covers("FR-01.28/AC167")
def test_published_check_fails_closed_when_origin_has_no_default_branch(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
    git("init", "-q", "-b", "trunk")
    git("remote", "add", "origin", "https://example.invalid/x.git")
    target = repo / "ev.json"
    target.write_text("{}")
    with pytest.raises(EvidenceError, match="default branch"):
        replace_module.published_on_default_branch(repo, target, EvidenceError)
    assert replace_module.published_on_default_branch(tmp_path, tmp_path / "a.json", EvidenceError) is False


@pytest.mark.covers("FR-01.28/AC167")
def test_published_check_resolves_a_project_in_a_repo_subfolder(tmp_path):
    repo = tmp_path / "repo"
    project = repo / "app"
    project.mkdir(parents=True)
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)  # noqa: E731
    git("init", "-q", "-b", "main")
    git("config", "user.email", "t@example.invalid")
    git("config", "user.name", "t")
    git("remote", "add", "origin", "https://example.invalid/x.git")
    target = project / "ev.json"
    target.write_text("{}")
    git("add", ".")
    git("commit", "-q", "-m", "x")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    assert replace_module.published_on_default_branch(project, target, EvidenceError) is True


@pytest.mark.covers("FR-01.28/AC167")
def test_failed_swap_keeps_old_bytes_and_leaves_no_temp_file(tmp_path, monkeypatch):
    _seed(tmp_path, 7)
    append_iterate_entry(tmp_path, _entry(7))
    _seed(tmp_path, 9)

    def boom(*a, **k):
        raise PermissionError("held open")

    monkeypatch.setattr(replace_module.os, "replace", boom)
    with pytest.raises(IterateAppendError, match="cannot replace"):
        append_iterate_entry(tmp_path, _entry(9), replace=True)
    target = evidence_file_for(tmp_path, RUN_ID)
    assert target.read_bytes() == _raw(7)
    assert not list(target.parent.glob("*.tmp"))


@pytest.mark.covers("FR-01.28/AC167")
def test_replace_refuses_when_the_local_evidence_file_is_missing_but_published(tmp_path, monkeypatch):
    _seed(tmp_path, 7)
    monkeypatch.setattr(replace_module, "published_on_default_branch", lambda *a, **k: True)
    with pytest.raises(IterateAppendError, match="default branch"):
        append_iterate_entry(tmp_path, _entry(7), replace=True)
    assert not evidence_file_for(tmp_path, RUN_ID).exists()


@pytest.mark.covers("FR-01.28/AC167")
def test_failed_entry_write_puts_the_previous_evidence_back(tmp_path, monkeypatch):
    import tools.append_iterate_entry as tool
    _seed(tmp_path, 7)
    append_iterate_entry(tmp_path, _entry(7))
    _seed(tmp_path, 9)

    def boom(*a, **k):
        raise PermissionError("entry file held open")

    monkeypatch.setattr(tool, "_write_entry_file", boom)
    with pytest.raises(IterateAppendError, match="cannot write the iterate entry"):
        append_iterate_entry(tmp_path, _entry(9), replace=True)
    assert evidence_file_for(tmp_path, RUN_ID).read_bytes() == _raw(7)


@pytest.mark.covers("FR-01.28/AC167")
def test_entry_blocks_that_differ_from_the_installed_evidence_are_refused(tmp_path):
    _seed(tmp_path, 7)
    append_iterate_entry(tmp_path, _entry(7))
    _seed(tmp_path, 9)  # evidence carries no test_completeness block
    entry = _entry(9)
    entry["test_completeness"] = {"status": "n/a", "reason_code": "trivial-auto"}
    with pytest.raises(IterateAppendError, match="differ from the evidence"):
        append_iterate_entry(tmp_path, entry, replace=True)
    assert evidence_file_for(tmp_path, RUN_ID).read_bytes() == _raw(7)
