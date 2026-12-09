"""An enriched grade says it rests on GitHub's answers of that moment (FR-01.18/AC02, finding F-06).

The scoring is unchanged: the same commit can still grade differently once GitHub answers differently,
and the report of such a run has to say so.
"""

from __future__ import annotations

import html
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from gh_bridge import GhResult
from grade import run
from test_authoritative import _canonical_repo

pytestmark = pytest.mark.covers("FR-01.18/AC02")

_SENTENCE = "the grade rests on what GitHub answered at this moment; a later run can differ"
_FORMATS = ["terminal", "markdown", "json", "html"]


def _gh(visibility: str, *, scanned: bool = False):
    """A ``gh`` with a visibility and, when ``scanned``, one clean code-scanning analysis."""

    def gh(args, *, timeout=30):
        text = " ".join(args)
        if args[-1] == "visibility":
            return GhResult(ok=True, stdout=json.dumps({"visibility": visibility}))
        if args[-1] == "defaultBranchRef":
            return GhResult(ok=True, stdout='{"defaultBranchRef": {"name": "main"}}')
        if scanned and "/code-scanning/analyses?" in text:
            return GhResult(ok=True, stdout='[{"id": 1, "ref": "refs/heads/main", "tool": {"name": "t"}}]')
        if scanned and "/code-scanning/analyses/" in text:
            return GhResult(ok=True, stdout='{"runs": [{"results": []}]}')
        return GhResult(ok=False, error="http_error")

    return gh


def _with_remote(source: Path, dest: Path, owner_repo: str = "o/r") -> Path:
    shutil.copytree(source, dest, dirs_exist_ok=True)
    subprocess.run(["git", "-C", str(dest), "remote", "add", "origin", f"https://github.com/{owner_repo}"],
                   check=True, capture_output=True, text=True)
    return dest


def _out(capsys, argv: list[str], fmt: str, **seams) -> str:
    assert run([*argv, "--format", fmt], **seams) == 0
    return html.unescape(capsys.readouterr().out)


@pytest.mark.parametrize("fmt", _FORMATS)
def test_every_form_of_an_enriched_report_says_what_the_grade_rests_on(
    well_run_repo: Path, tmp_path: Path, capsys, fmt
):
    repo = _with_remote(well_run_repo, tmp_path / "gh")
    assert _SENTENCE in _out(capsys, [str(repo), "--allow-network"], fmt, gh=_gh("PUBLIC"))


@pytest.mark.parametrize("fmt", ["terminal", "markdown"])
def test_the_longest_github_name_does_not_cut_the_sentence_off(
    well_run_repo: Path, tmp_path: Path, capsys, fmt
):
    repo = _with_remote(well_run_repo, tmp_path / "gh", "o" * 39 + "/" + "r" * 100)
    assert _SENTENCE in _out(capsys, [str(repo), "--allow-network", "--allow-network-private"],
                             fmt, gh=_gh("INTERNAL"))


def test_the_same_commit_is_measured_differently_and_each_enriched_report_says_so(
    well_run_repo: Path, tmp_path: Path, capsys
):
    repo = _with_remote(well_run_repo, tmp_path / "gh")
    argv = [str(repo), "--allow-network"]
    before = json.loads(_out(capsys, argv, "json", gh=_gh("PUBLIC")))
    after = json.loads(_out(capsys, argv, "json", gh=_gh("PUBLIC", scanned=True)))
    security = [next(d for d in r["dimensions"] if d["key"] == "security")["score"]
                for r in (before, after)]
    assert security[0] is None and security[1] is not None
    assert before["measurable_count"] != after["measurable_count"]
    # ``before`` had every enrichment request fail, ``after`` had one answered: both say it, and the
    # flag a program reads goes with the sentence
    for report in (before, after):
        assert report["network_enabled"] is True and _SENTENCE in report["network_note"]


@pytest.mark.parametrize("flags", [[], ["--allow-network"]])
def test_a_grade_without_enrichment_does_not_carry_it(
    well_run_repo: Path, tmp_path: Path, capsys, flags
):
    repo = _with_remote(well_run_repo, tmp_path / "gh")
    assert _SENTENCE not in _out(capsys, [str(repo), *flags], "terminal", gh=_gh("PRIVATE"))


def test_a_grade_from_the_repositorys_own_records_does_not_carry_it(tmp_path: Path, capsys):
    source = _canonical_repo(tmp_path / "records")
    subprocess.run(["git", "-C", str(source), "remote", "add", "origin", "https://github.com/o/r"],
                   check=True, capture_output=True, text=True)
    report = json.loads(_out(capsys, [str(source), "--allow-network"], "json", gh=_gh("PUBLIC")))
    assert report["mode"] == "authoritative"
    assert report["network_enabled"] is False and _SENTENCE not in report["network_note"]
