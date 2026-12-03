"""``review_refresh.py``: per-review state after a squash or merge, and the record commit.

Fixture repos: a squash, a merge of ``main`` touching docs only, a code change after the
review, a missing row. In every case the per-review result must agree with
``review_attested.py`` (``lib.review_attestation.attest``) on the same input.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _review_cli_harness import RUN_ID, make_project, run_tool  # noqa: E402
from test_review_attestation import (  # noqa: E402,F401
    CODE_REPLY, SPEC_REPLY, _commit, _git, _record, _record_passing_cascade,
)

_TOOLS = Path(__file__).resolve().parents[1] / "scripts" / "tools"
sys.path.insert(0, str(_TOOLS.parent))


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, _TOOLS / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # register before exec
    spec.loader.exec_module(module)
    return module


REFRESH = _load("review_refresh_tool", "review_refresh.py")
ATTESTED = _load("review_attested_tool", "review_attested.py")


def _call(tool, *argv: str) -> tuple[int, str]:
    """Run a tool's ``main`` in-process (coverage sees it) and return ``(rc, stdout)``."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tool.main(list(argv))
    return rc, buf.getvalue()


def _args(project: Path, *rest: str) -> list[str]:
    return ["--project-root", str(project), "--run-id", RUN_ID, *rest]
pytestmark = pytest.mark.covers("FR-01.11/AC75")
LINES = "40"


@pytest.fixture(autouse=True)
def _identity(monkeypatch):
    for key, value in (("NAME", "t"), ("EMAIL", "t@t")):
        monkeypatch.setenv(f"GIT_AUTHOR_{key}", value)
        monkeypatch.setenv(f"GIT_COMMITTER_{key}", value)


@pytest.fixture
def unit(tmp_path: Path):
    project = make_project(tmp_path / "repo")
    _git(project, "init", "-q")
    reviewed = _commit(project, "src/app.py", "x = 1\n")
    rc, out = run_tool(project, "init")
    assert rc == 0, out
    return project, reviewed


def _seal(project: Path) -> str:
    _git(project, "add", "-A")
    if _git(project, "status", "--porcelain"):
        _git(project, "commit", "-qm", "seal review record")
    return _git(project, "rev-parse", "HEAD")


def _refresh(project: Path, head: str, lines: str | None = LINES) -> dict:
    extra = ["--diff-lines", lines] if lines is not None else []
    rc, out = _call(REFRESH, "refresh", *_args(project, "--head", head, *extra))
    assert rc == 0, out
    return json.loads(out)


def _attested(project: Path, head: str, lines: str | None = LINES) -> dict:
    extra = ["--diff-lines", lines] if lines is not None else []
    rc, out = _call(ATTESTED, *_args(project, "--head", head, *extra))
    assert rc == 0, out
    return json.loads(out)


def _agrees(project: Path, head: str) -> dict:
    """The report's verdict equals ``review_attested.py``'s; all-current exactly when attested."""
    report, attested = _refresh(project, head), _attested(project, head)
    assert report["attested"] is attested["attested"]
    states = [r["state"] for r in report["reviews"].values()]
    assert (set(states) == {"current"}) is attested["attested"]
    return report


def _write_replies(project: Path) -> None:
    """The reviewers' reply files the printed line rebuilds each row from (committed by the tests)."""
    from lib.review_record_core import record_dir
    folder = record_dir(project, RUN_ID)
    (folder / "spec_review_reply.json").write_text(SPEC_REPLY, encoding="utf-8")
    (folder / "code_review_reply.json").write_text(CODE_REPLY, encoding="utf-8")


def _cascade(project: Path, reviewed: str) -> None:
    _record_passing_cascade(project, reviewed)
    _write_replies(project)


def test_all_current_when_only_artifacts_changed(unit):
    project, reviewed = unit
    _cascade(project, reviewed)
    _commit(project, "CHANGELOG-unreleased.d/fixed/x.md", "- x\n")
    report = _agrees(project, _seal(project))
    assert report["attested"] is True
    assert all(r["state"] == "current" and "record_command" not in r for r in report["reviews"].values())


def test_code_change_after_review_names_the_file_and_the_record_line(unit):
    project, reviewed = unit
    _cascade(project, reviewed)
    _commit(project, "src/app.py", "x = 2\n")
    head = _seal(project)
    report = _agrees(project, head)
    spec = report["reviews"]["spec"]
    assert spec["state"] == "stale" and spec["files"] == ["src/app.py"]
    assert "evidence" not in spec
    assert "record_command" not in spec, "changed code needs a fresh review, not a re-bind line"
    assert "re-run the spec-reviewer" in spec["next_step"]
    # doubt was not_applicable below the floor, so it stays current
    assert report["reviews"]["doubt"]["state"] == "current"


def test_a_merge_of_main_touching_docs_only_is_stale_for_docs(unit):
    """``docs/`` counts as code: the rule is unchanged, the report says which file did it."""
    project, reviewed = unit
    _cascade(project, reviewed)
    base = _git(project, "rev-parse", "--abbrev-ref", "HEAD")
    _git(project, "checkout", "-q", "-b", "main2")
    _commit(project, "docs/guide.md", "g\n")
    _git(project, "checkout", "-q", base)
    _git(project, "merge", "--no-ff", "-q", "-m", "merge main", "main2")
    report = _agrees(project, _seal(project))
    assert report["reviews"]["spec"]["state"] == "stale"
    assert report["reviews"]["spec"]["files"] == ["docs/guide.md"]
    assert "re-bind only if this docs change" in report["reviews"]["spec"]["action"]
    assert "record_review_pass.py" in report["reviews"]["spec"]["conditional_record_command"]
    assert "evidence" not in report["reviews"]["spec"], "a merge descends from the reviewed commit: no squash line"
    assert report["reviews"]["code"]["state"] == "stale"


def test_a_squash_is_stale_with_an_evidence_line_for_the_orchestrator(unit):
    project, reviewed = unit
    _cascade(project, reviewed)
    _git(project, "add", "-A")
    _git(project, "checkout", "-q", "--orphan", "squashed")
    _git(project, "commit", "-qm", "squash")
    head = _git(project, "rev-parse", "HEAD")
    report = _agrees(project, head)
    spec = report["reviews"]["spec"]
    assert report["attested"] is False and spec["state"] == "stale"
    assert "not an ancestor" in spec["reason"] and spec["files"] == []
    assert "no code file differs" in spec["evidence"] and "non-code path" in spec["evidence"] and spec["reviewed_commit"] == reviewed
    assert "record_command" in spec and spec["missing_args"] == ["--model-tier"]


def test_a_missing_row_is_missing_with_a_next_step(unit):
    project, reviewed = unit
    flags = ("--verdict", "pass", "--reviewed-commit", reviewed)
    _record(project, "spec", SPEC_REPLY, *flags)
    report = _agrees(project, _seal(project))
    assert report["reviews"]["spec"]["state"] == "current"
    assert report["reviews"]["code"]["state"] == "missing"
    assert "record_command" not in report["reviews"]["code"], "a missing review has no pass to re-record"
    assert "run the code-reviewer" in report["reviews"]["code"]["next_step"]
    assert report["reviews"]["doubt"]["state"] == "missing"


def test_no_record_at_all_is_missing_for_all_three(unit):
    project, _ = unit
    report = _agrees(project, _git(project, "rev-parse", "HEAD"))
    assert {r["state"] for r in report["reviews"].values()} == {"missing"}


def test_commit_previews_a_temporary_object_without_moving_anything(unit):
    project, reviewed = unit
    _cascade(project, reviewed)
    head_before = _git(project, "rev-parse", "HEAD")
    (project / "src" / "stray.py").write_text("y = 1\n", encoding="utf-8")
    _git(project, "add", "src/stray.py")
    status_before = _git(project, "status", "--porcelain")
    rc, out = _call(REFRESH, "commit", *_args(project, "--diff-lines", LINES))
    assert rc == 0, out
    result = json.loads(out)
    assert result["attested"] is True and result["written"] is False
    assert _git(project, "rev-parse", "HEAD") == head_before
    assert _git(project, "status", "--porcelain") == status_before
    changed = _git(project, "diff", "--name-only", head_before, result["temporary_commit"]).splitlines()
    assert len(changed) == 1 and changed[0].endswith("reviews.json")
    assert _git(project, "rev-parse", f"{result['temporary_commit']}^") == head_before


def test_commit_write_commits_only_the_review_record(unit):
    project, reviewed = unit
    _cascade(project, reviewed)
    (project / "src" / "stray.py").write_text("y = 1\n", encoding="utf-8")
    _git(project, "add", "src/stray.py")
    rc, out = _call(REFRESH, "commit", *_args(project, "--diff-lines", LINES, "--write"))
    assert rc == 0, out
    result = json.loads(out)
    assert result["written"] is True and result["attested"] is True
    files = _git(project, "show", "--name-only", "--format=", "HEAD").splitlines()
    assert len(files) == 1 and files[0].endswith("reviews.json")
    assert _git(project, "status", "--porcelain", "--", "src") == "A  src/stray.py"  # the stray stays staged, uncommitted
    again_rc, again = _call(REFRESH, "commit", *_args(project, "--diff-lines", LINES, "--write"))
    assert again_rc == 0 and "nothing to write" in again
    assert _attested(project, _git(project, "rev-parse", "HEAD"))["attested"] is True


def test_simultaneous_failures_are_all_reported_and_attest_names_the_first(unit):
    project, reviewed = unit
    _record(project, "spec", SPEC_REPLY, "--verdict", "pass", "--reviewed-commit", reviewed)
    _commit(project, "src/app.py", "x = 2\n")
    head = _seal(project)
    report = _agrees(project, head)
    states = {t: r["state"] for t, r in report["reviews"].items()}
    assert states == {"spec": "stale", "code": "missing", "doubt": "missing"}
    assert report["reviews"]["spec"]["reason"] == _attested(project, head)["reason"]


def test_a_garbled_record_is_missing_for_all_three_and_agrees(unit):
    project, reviewed = unit
    _cascade(project, reviewed)
    path = next(project.rglob("reviews.json"))
    path.write_text("{not json", encoding="utf-8")
    report = _agrees(project, _seal(project))
    assert {r["state"] for r in report["reviews"].values()} == {"missing"}


def _tiered_cascade(project: Path, reviewed: str) -> None:
    flags = ("--verdict", "pass", "--reviewed-commit", reviewed, "--model-tier", "opus")
    _record(project, "spec", SPEC_REPLY, *flags)
    _record(project, "code", CODE_REPLY, *flags)
    rc, out = run_tool(project, "record", "--review-type", "doubt", "--status", "not_applicable",
                       "--reason-code", "diff-below-threshold", "--disposition", "Stage 3 did not trigger")
    assert rc == 0, out
    _write_replies(project)


def test_the_printed_line_runs_and_rebinds_the_row_at_head(unit):
    import shlex
    project, reviewed = unit
    _tiered_cascade(project, reviewed)
    _git(project, "add", "-A")
    _git(project, "checkout", "-q", "--orphan", "squashed")
    _git(project, "commit", "-qm", "squash")
    head = _git(project, "rev-parse", "HEAD")
    spec = _refresh(project, head)["reviews"]["spec"]
    assert "missing_args" not in spec
    # the reviewer's reply file must exist for the line to run
    reply = project / ".shipwright" / "planning" / "iterate" / RUN_ID / "spec_review_reply.json"
    reply.write_text(SPEC_REPLY, encoding="utf-8")
    done = subprocess.run(shlex.split(spec["record_command"]), capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    rows = json.loads(next(project.rglob("reviews.json")).read_text(encoding="utf-8"))["reviews"]
    assert rows["spec"]["reviewed_commit"] == head


@pytest.mark.parametrize("diff_lines,expect", [(40, "current"), (400, "missing"), (None, "missing")])
def test_doubt_branches_agree_with_the_attestation(unit, diff_lines, expect):
    project, reviewed = unit
    _tiered_cascade(project, reviewed)
    head = _seal(project)
    lines = None if diff_lines is None else str(diff_lines)
    report, attested = _refresh(project, head, lines), _attested(project, head, lines)
    assert report["reviews"]["doubt"]["state"] == expect
    assert report["attested"] is attested["attested"]


def test_a_refusing_hook_leaves_head_and_the_stray_file_alone(unit):
    project, reviewed = unit
    _cascade(project, reviewed)
    hook = project / ".git" / "hooks" / "pre-commit"
    hook.write_text("\n".join(["#!/bin/sh", "echo refused >&2", "exit 1", ""]), encoding="utf-8")
    hook.chmod(0o755)
    (project / "src" / "stray.py").write_text("y = 1\n", encoding="utf-8")
    _git(project, "add", "src/stray.py")
    before = _git(project, "rev-parse", "HEAD")
    rc, out = _call(REFRESH, "commit", *_args(project, "--write"))
    failed = json.loads(out)
    assert rc == 1 and failed["success"] is False and "refused" in failed["error"]
    assert _git(project, "rev-parse", "HEAD") == before
    staged = _git(project, "diff", "--cached", "--name-only").splitlines()
    assert "src/stray.py" in staged and any(n.endswith("reviews.json") for n in staged)
