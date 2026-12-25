"""A unit spec the project does not track, and a pass replaced by a later round."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))  # this file can be collected first

from _review_cli_harness import RUN_ID
from lib.conversion_wave_removal import own_unit_spec
from lib.review_attestation import campaign_candidate_problem
from lib.review_record import new_record, record_dir, write_record
from test_campaign_review_reentry import _candidate
from test_review_round_history import _commit, _git, _record
from test_review_round_history import project as project  # noqa: F401
from tools import discard_review_candidate as discarding
from tools.bind_campaign_review_spec import main

pytestmark = pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13", "FR-01.29/AC144", "FR-01.29/AC145")

SPEC = ".shipwright/planning/iterate/campaigns/demo/sub-iterates/C1-unit.md"


def _bind(project, source, capsys):
    rc = main(["--project-root", str(project), "--run-id", RUN_ID, "--spec-path", str(source)])
    return rc, json.loads(capsys.readouterr().out)


def _campaign_worktree(project, tmp_path):
    """A second worktree of the same repository, holding the ignored spec."""
    other = tmp_path / "campaign-wt"
    _git(project, "worktree", "add", "-q", "--detach", str(other))
    (other / SPEC).parent.mkdir(parents=True)
    (other / SPEC).write_text("# C1\nAssigned scope\n", encoding="utf-8")
    return other


def test_a_spec_only_the_campaign_worktree_holds_is_copied_and_bound(project, tmp_path, capsys):
    (project / ".gitignore").write_text("/.shipwright/planning/iterate/campaigns/\n", encoding="utf-8")
    other = _campaign_worktree(project, tmp_path)
    rc, data = _bind(project, other / SPEC, capsys)
    assert rc == 0, data
    assert data["spec"] == SPEC
    assert (project / SPEC).read_bytes() == (other / SPEC).read_bytes()
    _git(project, "add", "-f", "--", SPEC, data["path"])
    _git(project, "commit", "-qm", "Bind the unit specification")
    reviewed = _git(project, "rev-parse", "HEAD")
    assert main(["--project-root", str(project), "--run-id", RUN_ID, "--spec-path", str(other / SPEC),
                 "--reviewed-commit", reviewed]) == 0


def test_a_different_spec_already_in_the_unit_worktree_is_refused(project, tmp_path, capsys):
    other = _campaign_worktree(project, tmp_path)
    (project / SPEC).parent.mkdir(parents=True)
    (project / SPEC).write_text("# C1\nAnother scope\n", encoding="utf-8")
    rc, data = _bind(project, other / SPEC, capsys)
    assert rc == 1
    assert "differs" in data["error"]


def test_a_spec_from_outside_this_repository_is_refused(project, tmp_path_factory, capsys):
    stray = tmp_path_factory.mktemp("stray")
    (stray / SPEC).parent.mkdir(parents=True)
    (stray / SPEC).write_text("# C1\n", encoding="utf-8")
    rc, data = _bind(project, stray / SPEC, capsys)
    assert rc == 1
    assert not (project / SPEC).exists()


@pytest.mark.parametrize("commit_first_round", [False, True])
def test_a_pass_replaced_after_a_fix_stays_recorded(project, commit_first_round):
    record = record_dir(project, RUN_ID)

    def _pass(pin, force=()):
        candidate = _candidate(project, "code", pin)  # the runner saves the handback here first
        candidate.parent.mkdir(parents=True, exist_ok=True)
        candidate.write_text(json.dumps({"review": [], "reviewed_commit": pin}), encoding="utf-8")
        rc, out = _record(project, "code", pin, verdict="pass",
                          extra=("--from", "code-reviewer", "--payload-file", str(candidate), *force))
        assert rc == 0, out

    _pass(_git(project, "rev-parse", "HEAD"))
    if commit_first_round:
        _git(project, "add", str(record))
        _git(project, "commit", "-qm", "Commit the first round")
    second = _commit(project, "Fix what the reviewer asked for")
    _pass(second, ("--force",))
    _git(project, "add", str(record))
    _git(project, "commit", "-qm", "Commit the second round")
    assert campaign_candidate_problem(project, RUN_ID, _git(project, "rev-parse", "HEAD")) is None


def _discard(project, pin, monkeypatch, *, terminal=True, answer="DISCARD"):
    monkeypatch.delenv("SHIPWRIGHT_LOOP_UNIT_ID", raising=False)
    monkeypatch.setattr(discarding.sys.stdin, "isatty", lambda: terminal, raising=False)
    monkeypatch.setattr("builtins.input", lambda _prompt: answer)
    return discarding.main(["--project-root", str(project), "--run-id", RUN_ID, "--review-type", "code",
                            "--reviewed-commit", pin, "--reason", "The reviewer answered in prose, not JSON"])


def _save(project, pin, text):
    candidate = _candidate(project, "code", pin)
    candidate.parent.mkdir(parents=True, exist_ok=True)
    candidate.write_text(text, encoding="utf-8")


def test_an_overwritten_canonical_reply_is_recovered_from_the_saved_candidate(project):
    record = record_dir(project, RUN_ID)

    def _pass(pin, force=(), clobber=False):
        candidate = _candidate(project, "code", pin)
        candidate.parent.mkdir(parents=True, exist_ok=True)
        candidate.write_text(json.dumps({"review": [], "reviewed_commit": pin}), encoding="utf-8")
        if clobber:  # a runner that wrote the new reply over the tracked one before recording it
            (record / "code_review_reply.json").write_bytes(candidate.read_bytes())
        rc, out = _record(project, "code", pin, verdict="pass",
                          extra=("--from", "code-reviewer", "--payload-file", str(candidate), *force))
        assert rc == 0, out

    _pass(_git(project, "rev-parse", "HEAD"))
    _pass(_commit(project, "Fix what the reviewer asked for"), ("--force",), clobber=True)
    _git(project, "add", str(record))
    _git(project, "commit", "-qm", "Commit the second round")
    assert campaign_candidate_problem(project, RUN_ID, _git(project, "rev-parse", "HEAD")) is None


def test_a_removal_unit_may_add_only_its_own_specification():
    prefix = ".shipwright/planning/iterate/campaigns/demo/sub-iterates/T-1"
    assert own_unit_spec(f"{prefix}-remove-test.md", "A", prefix) and own_unit_spec(f"{prefix}.md", "A", prefix)
    assert not own_unit_spec(f"{prefix}1-other.md", "A", prefix)
    assert not own_unit_spec(f"{prefix}-remove-test.md", "M", prefix)
    assert not own_unit_spec(f"{prefix}-remove-test.md", "A", "")


@pytest.mark.parametrize("terminal,answer", [(False, "DISCARD"), (True, "yes")])
def test_discarding_needs_a_person_who_confirms(project, monkeypatch, terminal, answer):
    pin = _git(project, "rev-parse", "HEAD")
    _save(project, pin, "I could not finish the review.")
    assert _discard(project, pin, monkeypatch, terminal=terminal, answer=answer) == 1
    assert "Unrecorded" in campaign_candidate_problem(project, RUN_ID, _commit(project, "Move on"))


def test_an_unusable_reply_can_be_set_aside_and_stops_blocking(project, monkeypatch):
    pin = _git(project, "rev-parse", "HEAD")
    _save(project, pin, "I could not finish the review.")
    assert _discard(project, pin, monkeypatch) == 0
    _git(project, "add", str(record_dir(project, RUN_ID) / "reviews.json"))  # the check reads the committed record
    assert campaign_candidate_problem(project, RUN_ID, _commit(project, "Move on")) is None


def test_a_readable_rejection_can_never_be_discarded(project, monkeypatch):
    pin = _git(project, "rev-parse", "HEAD")
    _save(project, pin, json.dumps({"reviewed_commit": pin, "review": [{"severity": "high", "finding": "Broken"}]}))
    assert _discard(project, pin, monkeypatch) == 1
    assert "Unrecorded" in campaign_candidate_problem(project, RUN_ID, _commit(project, "Move on"))


@pytest.mark.parametrize("reply", [
    '{"review": [{"severity": "high", "finding": "Broken"}]}',
    '{"verdict": "REJECT", "spec_citations": []}',
    '{"spec_citations": [{"spec_ref": "AC1", "divergence": "Missing"}]}',
    'I REJECT this change: the result is missing.',
    'I reject this change: the result is missing.',
    'Rejected: the second criterion is not met.',
    '**Verdict:** Reject',
    '{"review": [{"severity": "[HIGH]", "finding": "Broken"}]}',
    '{"verdict": "FAIL", "spec_citations": ["AC1 is missing"]}',
    '**Severity:** high - the result is missing',
    '**Verdict:** FAIL - the second criterion is not met',
    'Verdict: BLOCK',
    '**[HIGH]** src/a.py:88 - expired tokens are accepted',
    '### High\\nThe result is missing.',
    'High severity: the result is missing',
    '1. **High** - the result is missing',
    '2) Critical: the result is missing',
    '{"verdict": "**REJECT**", "spec_citations": []}',
    '{"review": "I reject this change: the result is missing"}',
    '{"review": {"severity": "high", "finding": "Broken"}}',
    '{"review": [], "summary": "REJECT: the first criterion is not met"}',
])
def test_a_rejection_without_a_commit_can_never_be_discarded(project, monkeypatch, reply):
    pin = _git(project, "rev-parse", "HEAD")
    _save(project, pin, reply)
    assert _discard(project, pin, monkeypatch) == 1


def test_an_approval_that_names_no_commit_can_be_set_aside(project, monkeypatch):
    pin = _git(project, "rev-parse", "HEAD")
    _save(project, pin, json.dumps({"review": []}))
    assert _discard(project, pin, monkeypatch) == 0


def test_an_approval_whose_minor_finding_mentions_rejecting_can_be_set_aside(project, monkeypatch):
    pin = _git(project, "rev-parse", "HEAD")
    _save(project, pin, json.dumps({"review": [{"severity": "low", "finding": "The parser rejects empty input"}]}))
    assert _discard(project, pin, monkeypatch) == 0


def test_a_discard_row_written_for_a_rejection_is_ignored(project):
    pin = _git(project, "rev-parse", "HEAD")
    _save(project, pin, "I reject this change.")
    record = record_dir(project, RUN_ID) / "reviews.json"
    write_record(project, RUN_ID, {**new_record(RUN_ID), "discarded_candidates": [
        {"review_type": "code", "reviewed_commit": pin, "reply": "I reject this change."}]})
    _git(project, "add", str(record))
    assert "Unrecorded" in campaign_candidate_problem(project, RUN_ID, _commit(project, "Move on"))


def test_a_committed_copy_checked_out_with_crlf_is_the_same_spec(project, tmp_path, capsys):
    other = _campaign_worktree(project, tmp_path)
    (project / SPEC).parent.mkdir(parents=True)
    (project / SPEC).write_bytes((other / SPEC).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    rc, data = _bind(project, other / SPEC, capsys)
    assert rc == 0, data


def test_a_discard_row_written_for_a_recordable_approval_is_ignored(project):
    pin = _git(project, "rev-parse", "HEAD")
    reply = json.dumps({"review": [], "reviewed_commit": pin})
    _save(project, pin, reply)
    write_record(project, RUN_ID, {**new_record(RUN_ID), "discarded_candidates": [
        {"review_type": "code", "reviewed_commit": pin, "reply": reply}]})
    _git(project, "add", str(record_dir(project, RUN_ID) / "reviews.json"))
    assert "Unrecorded" in campaign_candidate_problem(project, RUN_ID, _commit(project, "Move on"))
