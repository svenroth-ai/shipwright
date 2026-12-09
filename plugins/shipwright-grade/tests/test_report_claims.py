"""What every form of the report claims about itself (FR-01.18/AC01, finding F-05).

Both grading paths are run through the command: a plain repository (estimated from the
outside), one that keeps its own records, and one whose records cannot be read.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

import pytest

from grade import run
from test_authoritative import _canonical_repo

pytestmark = pytest.mark.covers("FR-01.18/AC01")

_TEXT_FORMS = ("terminal", "markdown", "html")


def _output(capsys, repo: Path, form: str) -> str:
    assert run([str(repo), "--format", form]) == 0
    return capsys.readouterr().out


def _note(capsys, repo: Path, mode: str) -> str:
    """The report's note on its limits, after checking that every form carries it."""
    report = json.loads(_output(capsys, repo, "json"))
    assert report["mode"] == mode
    note = report["honest_ceiling_note"]
    for form in _TEXT_FORMS:
        shown = _output(capsys, repo, form)
        assert note in (html.unescape(shown) if form == "html" else shown), form
    return note


def test_a_grade_from_the_outside_is_called_an_estimate_that_does_not_verify_behaviour(
        capsys, well_run_repo: Path):
    note = _note(capsys, well_run_repo, "heuristic")
    assert "estimate from the outside" in note
    assert "does not verify behaviour" in note


def test_a_grade_from_own_records_says_it_is_not_behaviour_correctness(capsys, tmp_path: Path):
    note = _note(capsys, _canonical_repo(tmp_path / "managed"), "authoritative")
    assert "not behaviour-correctness" in note
    assert "estimate from the outside" not in note


def test_a_grade_that_could_not_use_the_records_is_called_an_estimate(capsys, tmp_path: Path):
    note = _note(capsys, _canonical_repo(tmp_path / "corrupt", events="not json\n"), "heuristic")
    assert "estimate from the outside" in note
