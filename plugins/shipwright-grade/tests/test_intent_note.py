"""Intent in the grade (intent pyramid U6c): "not applicable" for a repository without intent.md, never a 0.

The grade never scores intent, so the note is a render-time line, not a field: the JSON wire shape stays as it is.
"""

from __future__ import annotations

import dataclasses
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from grade import run
from html_report import render_html
from intent_note import DECLARED, INTENT_RELPATH, NOT_APPLICABLE, intent_note
from render_markdown import render_markdown
from render_terminal import render_terminal
from support import canonical_model

pytestmark = pytest.mark.covers("FR-01.18/AC09")


def _declare_intent(repo: Path) -> None:
    path = repo / INTENT_RELPATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\nintent_version: 1\nproduct: demo\n---\n", encoding="utf-8")
    if (repo / ".git").is_dir():  # the grade reads what the commit holds
        for args in (["add", INTENT_RELPATH], ["commit", "-q", "--no-gpg-sign", "--amend", "--no-edit"]):
            subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                            *args], check=True, capture_output=True)


def _own_copy(repo: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(repo, tmp_path / "own"))


def test_a_repository_without_intent_md_is_not_applicable(tmp_path: Path):
    assert intent_note(tmp_path) == NOT_APPLICABLE
    assert NOT_APPLICABLE.startswith("not applicable")


def test_a_repository_with_intent_md_says_it_is_not_scored(tmp_path: Path):
    _declare_intent(tmp_path)
    assert intent_note(tmp_path) == DECLARED
    assert "not scored" in DECLARED


def test_a_directory_named_like_the_file_is_not_a_declared_intent(tmp_path: Path):
    (tmp_path / INTENT_RELPATH).mkdir(parents=True)
    assert intent_note(tmp_path) == NOT_APPLICABLE


def test_a_self_referencing_intent_symlink_is_not_an_intent_and_never_crashes(tmp_path: Path):
    link = tmp_path / INTENT_RELPATH
    link.parent.mkdir(parents=True)
    try:
        link.symlink_to(link)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available here")  # test-hygiene: allow-silent-skip - creating a symlink needs a privilege on Windows (an upstream-state gate), the same rule runs on POSIX CI
    assert intent_note(tmp_path) == NOT_APPLICABLE


def test_a_symlink_out_of_the_repository_is_not_followed(tmp_path: Path):
    outside = tmp_path / "outside.md"
    outside.write_text("x", encoding="utf-8")
    repo = tmp_path / "repo"
    (repo / ".shipwright" / "planning").mkdir(parents=True)
    try:
        (repo / INTENT_RELPATH).symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available here")  # test-hygiene: allow-silent-skip - creating a symlink needs a privilege on Windows (an upstream-state gate), the same rule runs on POSIX CI
    assert intent_note(repo) == NOT_APPLICABLE


@pytest.mark.parametrize("render", [render_terminal, render_markdown, render_html])
def test_each_renderer_shows_the_note_and_stays_byte_identical_without_one(render):
    model = canonical_model()
    plain = render(model)
    with_note = render(model, intent_note=NOT_APPLICABLE)
    assert NOT_APPLICABLE in with_note and NOT_APPLICABLE not in plain
    assert render(model, intent_note=None) == plain
    assert len(with_note) > len(plain)


def test_the_cli_shows_not_applicable_in_every_text_format_and_leaves_json_alone(well_run_repo: Path, capsys):
    for fmt in ("terminal", "markdown", "html"):
        assert run([str(well_run_repo), "--format", fmt]) == 0
        assert NOT_APPLICABLE in capsys.readouterr().out
    assert run([str(well_run_repo), "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert "intent" not in json.dumps(payload).lower()


def test_declaring_an_intent_changes_no_dimension_and_no_score(well_run_repo: Path, tmp_path: Path, capsys):
    well_run_repo = _own_copy(well_run_repo, tmp_path)  # declaring commits, and the fixture is shared
    assert run([str(well_run_repo), "--format", "json"]) == 0
    before = json.loads(capsys.readouterr().out)
    _declare_intent(well_run_repo)
    assert run([str(well_run_repo), "--format", "json"]) == 0
    after = json.loads(capsys.readouterr().out)
    assert (after["grade"], after["score"], [d["key"] for d in after["dimensions"]]) == (
        before["grade"], before["score"], [d["key"] for d in before["dimensions"]])
    assert not [f for f in dataclasses.fields(type(canonical_model())) if "intent" in f.name]


def test_declaring_an_intent_in_a_repository_without_a_shipwright_directory_keeps_the_grade(
        well_run_repo: Path, tmp_path: Path, capsys):
    """Adding only intent.md creates the .shipwright/ directory, so the routing state moves from absent to partial (both route to
    the heuristic engine): the grade, the score and the dimensions are the same, the routing reason is not part of "the grade"."""
    well_run_repo = _own_copy(well_run_repo, tmp_path)
    assert not (well_run_repo / ".shipwright").exists()
    assert run([str(well_run_repo), "--format", "json"]) == 0
    before = json.loads(capsys.readouterr().out)
    _declare_intent(well_run_repo)
    assert run([str(well_run_repo), "--format", "json"]) == 0
    after = json.loads(capsys.readouterr().out)
    for report in (before, after):  # declaring commits, so the commit the figures name differs
        for dimension in report["dimensions"]:
            dimension["provenance"].pop("freshness", None)
    assert (after["grade"], after["score"], after["dimensions"]) == (before["grade"], before["score"], before["dimensions"])
