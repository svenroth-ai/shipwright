"""A1b end to end: the release audit runs BEFORE the release commit, the committed documents name it, and the post-commit audit compares.

Real git, the harness's scratch project and the real audit (no stub for the lifecycle tool). The fixture release is cut with the CLI
driver; what is read back is the release commit itself and the local post-commit record.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from lib import release_commit

from .golden import conftest as golden  # first: it puts the testkit on the path
from .golden import scenario_support as ss  # noqa: I001
from .golden.driver_cli import CliDriver
from .golden.scenario_core import release_flow

_SHARED = Path(__file__).resolve().parents[3] / "shared" / "scripts" / "lib"


def _load(name: str):
    """A shared stdlib-only module by file path: the plugin's own ``lib`` package shadows the shared one in this test root."""
    spec = importlib.util.spec_from_file_location(f"_a1b_{name}", _SHARED / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


rar = _load("release_audit_record")

make_project, make_scratch, warm_uv = golden.make_project, golden.make_scratch, golden.warm_uv  # the harness fixtures, re-exported
pytestmark = pytest.mark.covers("FR-01.10")
VERSION, TAG = "1.3.0", "v1.3.0"
RELEASE_FILE = rar.REL


def _committed(s, commit: str, rel: str) -> str:
    return s.git("show", f"{commit}:{rel}")


def _release(make_project, before=None):
    s = ss.ready_release(make_project, autonomy="autonomous")
    results = release_flow(CliDriver(), s, "autonomous", before=before or {}, skip=("push-tags",), release_page=False)
    return s, results


def _local(s) -> dict:
    status, record = rar.load(s.repo, rar.RUNTIME_REL)
    assert status == rar.VALID, status
    return record


def test_the_release_commit_carries_the_record_and_its_documents_name_the_release(make_project):
    s, results = _release(make_project)
    assert next(r for r in results if r.step == "commit-and-tag").exit_code == 0
    commit = release_commit.read_state(s.repo)["commit"]
    parent = s.git("rev-parse", f"{commit}^")
    status_slot = json.loads(_committed(s, commit, RELEASE_FILE))[rar.SLOT]
    assert status_slot["release"] == TAG and status_slot["base_commit"] == parent   # a commit cannot name itself: it names its base
    assert status_slot["verified"] is True and status_slot["scope"] == "release"
    banner = rar.line(rar.parse(status_slot))
    for doc in ("dashboard.md", "traceability-matrix.md"):
        assert banner in _committed(s, commit, f".shipwright/compliance/{doc}"), doc   # the documents name THIS release, not the one before it


def test_before_and_after_the_commit_the_audit_finds_the_same_open_findings_on_a_clean_fixture(make_project):
    s, _ = _release(make_project)
    commit = release_commit.read_state(s.repo)["commit"]
    before = json.loads(_committed(s, commit, RELEASE_FILE))[rar.SLOT]
    after = _local(s)
    assert after["verified"] is True and after["verdict"] != "incomplete"   # the comparison ran and agreed
    assert after["open_findings"] == before["open_findings"]   # the id sets agree (the counts of passed and skipped checks may move by one)
    assert after["base_commit"].startswith(commit[:7]) and after["base_commit"] != before["base_commit"]   # post-commit: the release commit


def test_a_forced_difference_still_tags_and_marks_the_local_record_unverified_with_a_card(make_project):
    def tamper() -> None:   # the audit before the commit "found" an id the post-commit audit will not
        path = s.repo / rar.REL
        data = json.loads(path.read_text(encoding="utf-8"))
        data[rar.SLOT]["open_ids"] = ["Z9"]
        path.write_text(json.dumps(data), encoding="utf-8")

    s = ss.ready_release(make_project, autonomy="autonomous")
    results = release_flow(CliDriver(), s, "autonomous", before={"commit-and-tag": tamper}, skip=("push-tags",), release_page=False)
    assert next(r for r in results if r.step == "commit-and-tag").exit_code == 0   # the tag follows
    assert s.git("rev-parse", "-q", "--verify", f"refs/tags/{TAG}^{{commit}}")
    local = _local(s)
    assert local["verified"] is False and local["release"] == TAG   # the mismatch, and nothing else, says so
    cards = "".join(p.read_text(encoding="utf-8") for p in s.repo.rglob("triage*.jsonl") if ".git" not in p.parts)
    assert f"release-audit:{TAG}:mismatch" in cards   # one card, keyed by release and outcome


def test_a_dirty_unrelated_file_makes_the_audit_before_the_commit_refuse_and_the_record_says_unverified(make_project):
    def stray() -> None:
        (s.repo / "my-notes.txt").write_text("work in progress\n", encoding="utf-8")

    s = ss.ready_release(make_project, autonomy="autonomous")
    driver = CliDriver()
    results = release_flow(driver, s, "autonomous", before={"fold-events": stray}, skip=("push-tags",), release_page=False)
    assert next(r for r in results if r.step == "evidence").exit_code == 0   # the audit never stops the evidence step
    said = "".join(f"{e.get('stdout', '')}{e.get('stderr', '')}" for e in driver.log if e["key"] == "evidence")   # the evidence step's own output, not commit-and-tag's
    assert "changes outside the release" in said and "my-notes.txt" in said   # the reason reached the operator
    status, record = rar.load(s.repo)   # the committed slot as the release would carry it
    assert status == rar.VALID and record["verified"] is False and record["verdict"] == "incomplete"
    assert next(r for r in results if r.step == "commit-and-tag").exit_code != 0   # the release itself still stops on the unrelated file (D25)


def test_stash_then_sync_again_then_commit_ships_a_verified_record(make_project):
    def stray() -> None:
        (s.repo / "my-notes.txt").write_text("work in progress\n", encoding="utf-8")

    s = ss.ready_release(make_project, autonomy="autonomous")
    driver = CliDriver()
    results = release_flow(driver, s, "autonomous", before={"fold-events": stray}, skip=("push-tags",), release_page=False)
    assert next(r for r in results if r.step == "commit-and-tag").exit_code != 0   # D25 stops the commit
    _, stopped = driver._release(s, "commit-and-tag", "--version", VERSION)   # nothing was staged: the same stop, with its payload
    said = json.dumps(stopped)
    assert "run sync again" in said   # the message names the way back: sync first, so the audit runs again
    assert rar.load(s.repo)[1]["verified"] is False   # what the operator would have shipped by only running commit-and-tag again
    (s.repo / "my-notes.txt").unlink()   # the stash
    driver.state["sync_for"] = None   # a second `release.py sync`, as the person following the message runs it
    assert driver.run_step("sync", s, version=VERSION).exit_code == 0 and driver.run_step("evidence", s, version=VERSION).exit_code == 0
    assert rar.load(s.repo)[1]["verified"] is True   # the audit before the commit ran on the clean tree
    assert driver.run_step("commit-and-tag", s, version=VERSION).exit_code == 0
    commit = release_commit.read_state(s.repo)["commit"]
    assert json.loads(_committed(s, commit, RELEASE_FILE))[rar.SLOT]["verified"] is True and _local(s)["verified"] is True
