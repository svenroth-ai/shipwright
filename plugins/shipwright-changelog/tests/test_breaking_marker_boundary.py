"""L1, Q9: a drop marked breaking raises the version and lands under Breaking Changes; the same text without the marker does not.

Boundary: the iterate drop writer (``write_changelog_drop.py``, also what finalize-bundle calls) writes the marker, and the
release reads it (``setup-changelog.py``'s version suggestion, ``aggregate_changelog.py``'s heading). Each is run as its own
script in a scratch git project, with no import of one side's internals into the other, so a renamed field breaks here.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.covers("FR-01.09")

PLUGIN = Path(__file__).resolve().parent.parent
SHARED = PLUGIN.parents[1] / "shared" / "scripts"
WRITER, AGGREGATOR = SHARED / "tools/write_changelog_drop.py", SHARED / "tools/aggregate_changelog.py"
SETUP = PLUGIN / "scripts/checks/setup-changelog.py"
MARKER = SHARED / "lib/changelog_drop_marker.py"


def _run(root: Path, *argv: str) -> subprocess.CompletedProcess:
    return subprocess.run(list(argv), cwd=root, capture_output=True, text=True, encoding="utf-8", check=True)


@pytest.fixture
def scratch(tmp_path: Path) -> Path:
    root = tmp_path / "scratch"
    root.mkdir()
    for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@example.com"), ("config", "user.name", "T"),
                 ("config", "commit.gpgsign", "false")):
        _run(root, "git", *args)
    (root / "a.txt").write_text("1\n", encoding="utf-8")
    _run(root, "git", "add", "-A")
    _run(root, "git", "commit", "-q", "-m", "chore: start")
    _run(root, "git", "tag", "v1.2.3")
    (root / "b.txt").write_text("2\n", encoding="utf-8")
    _run(root, "git", "add", "-A")
    _run(root, "git", "commit", "-q", "-m", "fix: a defect")
    return root


def _drop(root: Path, bullet: str, *flags: str) -> None:
    _run(root, sys.executable, str(WRITER), "--project-root", str(root), "--run-id", "iterate-2026-12-02-q9",
         "--category", "Changed", "--bullet", bullet, *flags)


def _suggestion(root: Path) -> dict:
    return json.loads(_run(root, sys.executable, str(SETUP), "--plugin-root", str(PLUGIN)).stdout)


def _preview(root: Path, version: str) -> str:
    return json.loads(_run(root, sys.executable, str(AGGREGATOR), "--project-root", str(root), "--version", version,
                           "--release-date", "2026-12-02", "--dry-run").stdout)["section_written"]


def test_a_marked_drop_raises_1_2_3_to_2_0_0_and_lands_under_breaking_changes(scratch):
    _drop(scratch, "the old option is removed", "--breaking")
    out = _suggestion(scratch)
    assert (out["suggested_version"], out["version_reason"]) == ("2.0.0", "breaking change (marked drop)")
    assert "### Breaking Changes\n\n- the old option is removed" in _preview(scratch, out["suggested_version"])


def test_the_same_text_without_the_marker_does_not(scratch):
    _drop(scratch, "the old option is removed")
    out = _suggestion(scratch)
    assert (out["suggested_version"], out["version_reason"]) == ("1.2.4", "bug fixes / maintenance")
    assert "Breaking Changes" not in _preview(scratch, out["suggested_version"])


def test_text_that_says_breaking_is_not_guessed_from(scratch):
    _drop(scratch, "**BREAKING** the old option is removed")
    assert _suggestion(scratch)["suggested_version"] == "1.2.4"


def test_a_breaking_commit_keeps_its_own_reason_when_a_drop_is_marked_too(scratch):
    _run(scratch, "git", "commit", "-q", "--allow-empty", "-m", "feat!: drop the v1 api")
    _drop(scratch, "the v1 api is gone", "--breaking")
    out = _suggestion(scratch)
    assert (out["suggested_version"], out["version_reason"]) == ("2.0.0", "breaking change")


def test_old_drops_without_the_field_read_as_before(scratch):
    drops = scratch / "CHANGELOG-unreleased.d" / "Changed"
    drops.mkdir(parents=True)
    (drops / "iterate-2026-01-01-old_001.md").write_text("an old entry\n", encoding="utf-8")
    assert _suggestion(scratch)["suggested_version"] == "1.2.4"
    assert _preview(scratch, "1.2.4") == "## [1.2.4] - 2026-12-02\n\n### Changed\n\n- an old entry\n"


def test_the_writer_and_the_release_name_the_same_marker(scratch):
    _drop(scratch, "x", "--breaking")
    names = [p.name for p in (scratch / "CHANGELOG-unreleased.d").rglob("*.md")]
    assert names == ["iterate-2026-12-02-q9_001.breaking.md"]
    spec = importlib.util.spec_from_file_location("changelog_drop_marker_probe", MARKER)  # by path: no shared `lib` import
    probe = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = probe
    spec.loader.exec_module(probe)
    assert probe.is_breaking(names[0]) and probe.count_breaking(scratch) == 1


def test_a_marked_drop_gives_the_bump_a_breaking_commit_gives_including_before_1_0():
    from lib.git_utils import parse_conventional_commit, suggest_version_bump
    fix = [parse_conventional_commit("a", "fix: a defect")]
    bang = [parse_conventional_commit("b", "feat!: drop the api")]
    assert suggest_version_bump(fix, "v0.4.2", 1) == ("0.5.0", "breaking change (pre-1.0) (marked drop)")
    assert suggest_version_bump(fix, "v1.2.3", 1) == ("2.0.0", "breaking change (marked drop)")
    assert suggest_version_bump(bang, "v0.4.2", 1) == ("0.5.0", "breaking change (pre-1.0)")  # the commit names itself
    assert suggest_version_bump(fix, "v1.2.3", 0) == ("1.2.4", "bug fixes / maintenance")


def _interrupted(tmp_path, plugin_root, *, consumed, tag_exists=False, section=True, version=None):
    """``prepare`` again after the real ``aggregate`` wrote 2.0.0 from a marked drop and was then interrupted (the drop is gone)."""
    from lib import release_prepare, release_runstate
    from lib.release_runner import Recorder

    from .test_release_cli import NOW, ok_runner
    release_runstate.save(tmp_path, {"schema": release_runstate.SCHEMA, "version": "2.0.0", "release_date": "2026-12-02", "run_id": "run-x",
                                     "mode": "standalone", "autonomy": "guided", "branch": "work/next", "created_at": NOW.isoformat(timespec="seconds"),
                                     "reused": False, "consumed_drops": consumed})
    if section:
        (tmp_path / "CHANGELOG.md").write_text("# Changelog\n\n## [2.0.0] - 2026-12-02\n\n### Breaking Changes\n\n- x\n", encoding="utf-8")
    fake = ok_runner(**{"tag-check": {"exit": 0 if tag_exists else 1}})  # the setup answer is the patch bump the commits alone give
    fake.answers["setup"] = {"stdout": json.dumps({"success": True, "last_tag": "v1.2.3", "commits_since_tag": 1, "branch": "work/next",
                                                   "has_unreleased": True, "previous_tag_has_release": True, "suggested_version": "1.2.4",
                                                   "version_reason": "bug fixes / maintenance"})}
    fake.answers["tags-merged"] = {"stdout": "v1.2.3\n"}
    return release_prepare.prepare(Recorder(fake, tmp_path), plugin_root, clock=lambda: NOW, version=version)


def test_a_rerun_keeps_the_version_of_an_interrupted_release_written_from_a_marked_drop(tmp_path, plugin_root):
    code, out = _interrupted(tmp_path, plugin_root, consumed=["CHANGELOG-unreleased.d/Changed/x_001.breaking.md"])
    assert code == 0 and out["version"] == "2.0.0" and out["suggested"] == "1.2.4"  # not a second 1.2.4 release on top of the written section


@pytest.mark.parametrize("kw", [{"consumed": ["CHANGELOG-unreleased.d/Changed/x_001.md"]},  # no marked drop was consumed
                                {"consumed": ["CHANGELOG-unreleased.d/Changed/x_001.breaking.md"], "tag_exists": True},  # the release is finished
                                {"consumed": ["CHANGELOG-unreleased.d/Changed/x_001.breaking.md"], "section": False},  # nothing was written
                                {"consumed": ["CHANGELOG-unreleased.d/Changed/x_001.breaking.md"], "version": "1.2.5"}])  # a typed version wins
def test_the_rerun_rule_does_not_reach_any_other_release(tmp_path, plugin_root, kw):
    code, out = _interrupted(tmp_path, plugin_root, **kw)
    assert out.get("version") != "2.0.0", out
    assert out["version"] == kw.get("version", "1.2.4")  # the suggestion (or the typed version) stands
