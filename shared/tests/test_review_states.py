"""Every row problem reads the same in ``attest`` and in ``review_states`` (one evaluator)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _review_cli_harness import RUN_ID, make_project, run_tool  # noqa: E402
from test_review_attestation import _commit, _git  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC75")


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


def _rows(reviewed: str) -> dict:
    ok = {"status": "completed", "verdict": "pass", "reviewed_commit": reviewed}
    return {"spec": {**ok, "recorded_by": "spec-reviewer"}, "code": {**ok, "recorded_by": "code-reviewer"},
            "doubt": {**ok, "recorded_by": "doubt-reviewer"}}


def _mutate_spec(**changes):
    return lambda rows: rows["spec"].update(changes)


def _mutate_doubt(**changes):
    return lambda rows: rows["doubt"].update(changes)


_HIGH = [{"severity": "high"}]
_CASES = [
    ("clean", lambda rows: None, "current", None),
    ("spec blocking", _mutate_spec(findings=_HIGH), "missing", "unresolved high-severity"),
    ("spec wrong reviewer", _mutate_spec(recorded_by="x"), "missing", "was not recorded from spec-reviewer"),
    ("spec no commit", _mutate_spec(reviewed_commit=""), "missing", "records no reviewed_commit"),
    ("spec legacy", _mutate_spec(verdict=None), "missing", "not a completed pass"),
    ("doubt blocking", _mutate_doubt(findings=_HIGH), "missing", "unresolved high-severity"),
    ("doubt wrong reviewer", _mutate_doubt(recorded_by="x"), "missing", "was not recorded from doubt-reviewer"),
    ("doubt no commit", _mutate_doubt(reviewed_commit=""), "missing", "doubt records no reviewed_commit"),
    ("doubt not a pass", _mutate_doubt(status="not_run"), "missing", "doubt is not a completed pass"),
    ("doubt stale", _mutate_doubt(reviewed_commit="c" * 40), "stale", "doubt:"),
]


@pytest.mark.parametrize("name,mutate,state,reason", _CASES, ids=[c[0] for c in _CASES])
def test_every_row_problem_gives_the_same_answer_in_attest_and_in_the_states(unit, name, mutate, state, reason):
    from lib.review_attestation import attest, review_states
    from lib.review_record_core import record_path
    project, reviewed = unit
    rows = _rows(reviewed)
    mutate(rows)
    path = record_path(project, RUN_ID)
    path.write_text(json.dumps({"reviews": rows}), encoding="utf-8")
    head = _seal(project)
    ok, why = attest(project, RUN_ID, head, 400)
    states = review_states(project, RUN_ID, head, 400)
    assert (state == "current") is ok
    if reason is None:
        assert {v[0] for v in states.values()} == {"current"}
    else:
        assert reason in why
        target = name.split()[0]  # the review the case damaged; the other two stay current
        assert states[target] == (state, why)
        assert {t: v[0] for t, v in states.items() if t != target} == {t: "current" for t in states if t != target}


def test_a_head_that_is_not_a_sha_and_an_unsafe_run_id_are_missing_not_a_crash(unit):
    from lib.review_attestation import attest, review_states
    project, _ = unit
    assert attest(project, RUN_ID, "HEAD")[0] is False
    assert {v[0] for v in review_states(project, RUN_ID, "HEAD").values()} == {"missing"}
    ok, why = attest(project, "../x", _git(project, "rev-parse", "HEAD"))
    assert ok is False and "no review record path" in why


def test_identical_tree_evidence_and_the_unreachable_commit(unit):
    from lib.review_refresh import _evidence
    project, reviewed = unit
    twin = _git(project, "commit-tree", f"{reviewed}^{{tree}}", "-m", "squash twin")
    assert "equals the tree" in _evidence(project, reviewed, twin, [])
    assert "not in this repository" in _evidence(project, "a" * 40, twin, [])
    assert _evidence(project, reviewed, reviewed, []) is None


def test_the_printed_command_is_shell_quoted_for_awkward_paths(tmp_path):
    import shlex
    from lib.review_refresh import _command
    root = tmp_path / "a dir; echo hi"
    root.mkdir()
    line, absent = _command(root, RUN_ID, "spec", "b" * 40, {})
    parts = shlex.split(line)
    assert parts[parts.index("--project-root") + 1] == str(root)
    assert "<review_tier>" in parts and absent == ["--model-tier"]


def test_the_record_path_is_read_where_it_is_written(unit):
    from lib.review_record_core import record_path
    project, reviewed = unit
    head = _seal(project)
    rel = record_path(project, RUN_ID).resolve().relative_to(project.resolve()).as_posix()
    assert _git(project, "show", f"{head}:{rel}").startswith("{")
