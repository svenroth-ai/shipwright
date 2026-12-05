"""A release on a project that has already moved its root files (release 0.38.0, root-files campaign follow-up).

Every other golden scenario starts from a project in the old layout. This one moves a project with the real migration
tool, switches the flip on for the release script (``SHIPWRIGHT_TEST_FLIPPED=1``, the test-run switch of
``shipwright_paths``), and checks that ``release.py prepare`` gives the same answer as on the unmoved twin.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from lib import release_prepare

from . import scenario_support as ss
from .driver_cli import CliDriver

_TOOL = Path(__file__).resolve().parents[4] / "shared" / "scripts" / "tools" / "migrate_root_files.py"


def _migrate(scratch) -> None:
    done = subprocess.run(
        [sys.executable, str(_TOOL), "--project-root", str(scratch.repo), "--apply", "--flip-version", "0.38.0",
         "--gate-confirmed"],
        capture_output=True, text=True, encoding="utf-8", errors="replace", env=scratch.env, timeout=300, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
    scratch.git("add", "-A")
    scratch.git("commit", "-q", "-m", "chore: move the Shipwright root files into .shipwright/config/")


@pytest.mark.covers("FR-01.09/AC01")
def test_release_prepare_answers_the_same_on_a_migrated_project(make_project):
    old = ss.ready_release(make_project)
    new = ss.ready_release(make_project)
    _migrate(new)
    assert (new.repo / ".shipwright" / "config" / "shipwright_run_config.json").is_file()
    assert (new.repo / "shipwright_run_config.json").read_text(encoding="utf-8").startswith("SHIPWRIGHT-POINTER/1")
    new.env["SHIPWRIGHT_TEST_FLIPPED"] = "1"
    driver = CliDriver()
    expected = driver.step_prepare(old)
    actual = driver.step_prepare(new)
    assert expected.exit_code == 0 and expected.output.get("status") != "failed", expected
    # the move itself is one more commit since the last tag; everything else must read the same
    assert actual.exit_code == expected.exit_code
    moved, unmoved = dict(actual.output), dict(expected.output)
    moved_commits = moved.pop("commits_since_tag")
    unmoved_commits = unmoved.pop("commits_since_tag")
    assert moved_commits == unmoved_commits + 1
    assert moved == unmoved, f"migrated: {moved} / unmoved: {unmoved}"
    # the dry-run aggregate reads the pending notes (it reads no config): same answer on both
    dry_old = driver.step_aggregate(old, "1.3.0", dry_run=True)
    dry_new = driver.step_aggregate(new, "1.3.0", dry_run=True)
    assert dry_old.exit_code == 0, dry_old
    assert dry_new == dry_old


_SHARED = Path(__file__).resolve().parents[4] / "shared"


@pytest.mark.covers("FR-01.09/AC01")
def test_a_dispatched_release_reads_the_autonomy_from_the_moved_run_config(make_project, monkeypatch):
    old = ss.ready_release(make_project, autonomy="autonomous")
    new = ss.ready_release(make_project, autonomy="autonomous")
    _migrate(new)
    monkeypatch.delenv("SHIPWRIGHT_TEST_FLIPPED", raising=False)
    assert release_prepare._autonomy(_SHARED, old.repo, "pipeline", False) == "autonomous"  # the unmoved project, old layout
    monkeypatch.setenv("SHIPWRIGHT_TEST_FLIPPED", "1")
    assert release_prepare._autonomy(_SHARED, new.repo, "pipeline", False) == "autonomous"  # a stub fallback would say guided
