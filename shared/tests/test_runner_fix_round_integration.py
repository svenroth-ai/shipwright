"""A runner's fix round end to end: F5 block -> F5c entry renewed -> merged evidence stays final."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "scripts/tools/append_iterate_entry.py"
RUN_ID = "iterate-2026-12-16-fix-round-integration"
ENTRY = {"type": "change", "complexity": "trivial", "branch": "iterate/x", "tests_passed": True}


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


def _results(repo: Path, passed: int) -> None:
    doc = {"iterate_latest": {"run_id": RUN_ID, "unit": {"passed": passed, "total": passed},
                              "test_completeness": {"status": "n/a", "reason_code": "trivial-auto", "round": passed}}}
    (repo / "shipwright_test_results.json").write_text(json.dumps(doc), encoding="utf-8")


def _f5c(repo: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), "--project-root", str(repo), "--run-id", RUN_ID,
         "--entry-json", json.dumps(ENTRY), *extra],
        capture_output=True, text=True, check=False,
    )


@pytest.mark.covers("FR-01.28/AC167")
def test_fix_round_renews_entry_and_merged_evidence_is_final(tmp_path):
    repo = tmp_path
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    (repo / "base.txt").write_text("base")
    _git(repo, "add", "base.txt")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "remote", "add", "origin", "https://example.invalid/x.git")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")  # default branch resolves, blob absent
    (repo / "shipwright_run_config.json").write_text(
        json.dumps({"iterate_history": [], "_iterate_migration_state": "complete"}), encoding="utf-8")

    _results(repo, 7)
    assert _f5c(repo, "--blocks-from-results").returncode == 0
    _results(repo, 9)  # fix round: code changed, tests re-run
    stale = _f5c(repo, "--blocks-from-results")
    assert stale.returncode == 1 and "existing bytes differ" in stale.stderr
    assert "requires --blocks-from-results" in _f5c(repo, "--replace").stderr
    renewed = _f5c(repo, "--replace", "--blocks-from-results")
    assert renewed.returncode == 0, renewed.stderr
    evidence = next(repo.rglob(f"{RUN_ID}.test-results.json"))
    assert json.loads(evidence.read_text(encoding="utf-8"))["iterate_latest"]["unit"]["passed"] == 9
    entry = json.loads(next(repo.rglob(f"{RUN_ID}.json")).read_text(encoding="utf-8"))
    assert entry["test_completeness"]["round"] == 9  # the summary block follows the new round

    _git(repo, "add", str(evidence.relative_to(repo)))
    _git(repo, "commit", "-q", "-m", "evidence")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")  # merged
    _results(repo, 11)
    final = _f5c(repo, "--replace", "--blocks-from-results")
    assert final.returncode == 1 and "default branch" in final.stderr
