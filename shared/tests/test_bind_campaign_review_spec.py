"""Bind the actual campaign spec before review, not at final registration."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))  # this file can be collected first

from _review_cli_harness import RUN_ID  # noqa: E402
from lib.review_attestation import campaign_delivery_problem  # noqa: E402
from lib.review_subject import subject_changes  # noqa: E402
from test_campaign_review_reentry import _deliver, _run_campaign_record  # noqa: E402
from test_review_iterate_spec import _bind, _contracts  # noqa: E402
from test_review_round_history import _git, _record, _reject, _reply  # noqa: E402
from test_review_round_history import project as project  # noqa: F401
from tools.bind_campaign_review_spec import main
from tools.verifiers.review_record_check import check_review_record

pytestmark = pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")


def _commit_contracts(project):
    a, b, entry = _contracts(project)
    _git(project, "add", a, b)
    _git(project, "commit", "-qm", "Commit candidate contracts")
    return a, b, entry


def _args(project, spec):
    return ["--project-root", str(project), "--run-id", RUN_ID, "--spec-path", spec]


@pytest.mark.parametrize("wrong_registration", [False, True])
def test_bound_review_cannot_certify_a_different_unchanged_contract(project, capsys, wrong_registration):
    a, b, entry = _commit_contracts(project)
    assert main(_args(project, a)) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["spec"] == a
    _git(project, "add", data["path"])
    _git(project, "commit", "-qm", "Bind the actual campaign contract")
    reviewed = _git(project, "rev-parse", "HEAD")
    assert main(_args(project, str(project / a))) == 0
    assert json.loads(capsys.readouterr().out) == data
    assert main(_args(project, b)) == 1
    assert "different specification" in json.loads(capsys.readouterr().out)["error"]
    for kind in ("spec", "code"):
        rc, out = _record(project, kind, reviewed, verdict="pass", extra=_reply(project, kind, "pass"))
        assert rc == 0, out
    assert _deliver(project).ok
    _bind(project, entry, b if wrong_registration else a)
    _git(project, "commit", "-qm", "Register the campaign contract")
    head = _git(project, "rev-parse", "HEAD")
    problem = campaign_delivery_problem(project, RUN_ID, head, 40)
    if wrong_registration:
        assert problem and "registered specification differs" in problem
        assert not check_review_record(project, RUN_ID, head).ok
        rc, out = _record(project, "code", head, verdict="pass", extra=_reply(project, "code", "pass"))
        assert rc != 0 and "registered specification differs" in out
    else:
        assert problem is None
        assert check_review_record(project, RUN_ID, head).ok


def test_delegated_verifier_checks_the_committed_assignment_and_worktree(project, capsys):
    a, b, entry = _commit_contracts(project)
    _bind(project, entry, a)
    _git(project, "commit", "-qm", "Register assigned contract at F5c")
    reviewed = _git(project, "rev-parse", "HEAD")
    pin = ["--reviewed-commit", reviewed]
    assert main(_args(project, str(project / a)) + pin) == 0
    assert json.loads(capsys.readouterr().out) == {
        "success": True, "spec": a, "reviewed_commit": reviewed,
    }
    assert not _git(project, "status", "--short")
    assert main(_args(project, b) + pin) == 1
    assert "does not match the assigned specification" in json.loads(capsys.readouterr().out)["error"]
    (project / a).write_text("Uncommitted edits are not reviewer input", encoding="utf-8")
    assert main(_args(project, a) + pin) == 1
    assert "does not match the reviewed commit" in json.loads(capsys.readouterr().out)["error"]
    stale = project / "review-spec.md"
    stale.write_text("Replacement text must not be sent", encoding="utf-8")
    assert main(_args(project, a) + pin + ["--assignment"]) == 0
    assignment = json.loads(capsys.readouterr().out)
    assert assignment["spec_text"].strip() == _git(project, "show", f"{reviewed}:{a}")
    assert "snapshot" not in assignment


@pytest.mark.parametrize("register_missing_path", [False, True])
def test_new_campaign_results_need_a_committed_unit_spec(project, capsys, register_missing_path):
    a, _, entry = _contracts(project)
    if register_missing_path:
        _bind(project, entry, a)
        _git(project, "commit", "-qm", "Register contract absent from the reviewed commit")
    reviewed = _git(project, "rev-parse", "HEAD")
    assert main(_args(project, a) + ["--reviewed-commit", reviewed]) == 1
    assert "no committed unit specification binding" in json.loads(capsys.readouterr().out)["error"]
    rc, out = _run_campaign_record(project, "spec", "pass", {"verdict": "PASS", "spec_citations": []}, reviewed)
    assert rc != 0 and "no committed unit specification binding" in out


def test_binding_is_not_a_fix_and_excludes_the_other_unit_contract(project, capsys):
    a, b, _ = _commit_contracts(project)
    rejected = _git(project, "rev-parse", "HEAD")
    _reject(project, "spec", rejected)
    assert main(_args(project, a)) == 0
    path = json.loads(capsys.readouterr().out)["path"]
    _git(project, "add", path)
    _git(project, "commit", "-qm", "Only bind the specification")
    pinned = _git(project, "rev-parse", "HEAD")
    rc, out = _record(project, "spec", pinned, verdict="pass", extra=_reply(project, "spec", "pass"))
    assert rc != 0, out
    (project / b).write_text("Other unit edit", encoding="utf-8")
    _git(project, "add", b)
    _git(project, "commit", "-qm", "Change a different unit contract")
    head = _git(project, "rev-parse", "HEAD")
    assert not subject_changes(project, pinned, head, run_id=RUN_ID)
    (project / a).write_text("Real fix to assigned contract", encoding="utf-8")
    _git(project, "add", a)
    _git(project, "commit", "-qm", "Fix the assigned contract")
    head = _git(project, "rev-parse", "HEAD")
    rc, out = _record(project, "spec", head, verdict="pass", extra=_reply(project, "spec", "pass"))
    assert rc == 0, out
