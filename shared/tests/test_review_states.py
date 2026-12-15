"""Every row problem reads the same in ``attest`` and in ``review_states`` (one evaluator)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from _review_cli_harness import RUN_ID, make_project, run_tool
from test_review_attestation import _commit, _git

pytestmark = pytest.mark.covers("FR-01.28/AC75")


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


def _rows(root: Path, reviewed: str) -> dict:
    from hashlib import sha256
    from lib.review_record import make_entry, record_dir

    folder = record_dir(root, RUN_ID)
    pin = {"verdict": "pass", "reviewed_commit": reviewed, "payload_reviewed_commit": reviewed}
    replies = {"spec": {"verdict": "PASS", "spec_citations": []}, "code": {"review": []}, "doubt": {"doubts": []}}
    rows = {}
    for kind, payload in replies.items():
        text = json.dumps({**payload, "reviewed_commit": reviewed})
        (folder / f"{kind}_review_reply.json").write_text(text, encoding="utf-8")
        row = make_entry(kind, "completed", recorded_by=f"{kind}-reviewer")
        rows[kind] = {**row, **pin, "payload_sha256": sha256(text.encode()).hexdigest()}
    return rows


def _install_rows(root: Path, rows: dict) -> None:
    """Retain the real init envelope; individual cases corrupt only their target row."""
    from lib.review_record_core import record_path

    path = record_path(root, RUN_ID)
    record = json.loads(path.read_text(encoding="utf-8"))
    record["reviews"].update(rows)
    path.write_text(json.dumps(record), encoding="utf-8")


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
    project, reviewed = unit
    rows = _rows(project, reviewed)
    mutate(rows)
    _install_rows(project, rows)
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
    """The former shell emitter must now report without commands, even for awkward paths."""
    from lib.review_refresh import refresh_report
    root = make_project(tmp_path / "a dir; echo hi")
    _git(root, "init", "-q")
    reviewed = _commit(root, "src/app.py", "x = 1\n")
    rc, out = run_tool(root, "init")
    assert rc == 0, out
    _install_rows(root, _rows(root, reviewed))
    head = _seal(root)
    twin = _git(root, "commit-tree", f"{head}^{{tree}}", "-m", "squash twin")
    spec = refresh_report(root, RUN_ID, twin)["reviews"]["spec"]
    assert spec["state"] == "stale" and "evidence" in spec
    assert not {"record_command", "conditional_record_command"} & spec.keys()


def test_the_record_path_is_read_where_it_is_written(unit):
    from lib.review_record_core import record_path
    project, reviewed = unit
    head = _seal(project)
    rel = record_path(project, RUN_ID).resolve().relative_to(project.resolve()).as_posix()
    assert _git(project, "show", f"{head}:{rel}").startswith("{")
