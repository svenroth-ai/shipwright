"""Saved candidates need the actual committed reviewer reply, not a digest alone."""

import json

import pytest

from _review_cli_harness import RUN_ID
from lib.review_attestation import campaign_candidate_problem
from lib.review_record import read_record, record_dir, write_record
from test_campaign_review_reentry import _candidate, _run_campaign_record
from test_review_round_history import _commit, _git, _record, _reply
from _campaign_review_project import project as project  # noqa: F401

pytestmark = pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")


def test_row_only_commit_does_not_consume_an_agent_rejection(project):
    reviewed = _git(project, "rev-parse", "HEAD")
    reply = {"review": [{"severity": "high", "finding": "Missing a result"}], "notes": "long notes\n" * 700}
    rc, out = _run_campaign_record(project, "code", "reject", reply, reviewed)
    assert rc == 0, out
    record = record_dir(project, RUN_ID)
    canonical = record / "code_review_reply.json"
    candidate = _candidate(project, "code", reviewed)
    assert canonical.read_bytes() == candidate.read_bytes()
    assert len(read_record(project, RUN_ID)["reviews"]["code"]["raw_excerpt"]) < len(candidate.read_bytes())

    old_record = read_record(project, RUN_ID)
    old_record["reviews"]["code"].pop("rejection_reply")
    write_record(project, RUN_ID, old_record)
    _git(project, "add", str(record / "reviews.json"))
    _git(project, "commit", "-qm", "Commit a legacy review record without full proof")
    head = _git(project, "rev-parse", "HEAD")
    assert "Unrecorded `code` reply" in campaign_candidate_problem(project, RUN_ID, head)

    _git(project, "add", str(canonical))
    _git(project, "commit", "-qm", "Commit the exact rejected reply")
    assert campaign_candidate_problem(project, RUN_ID, _git(project, "rev-parse", "HEAD")) is None

    fixed = _commit(project, "Fix the missing result")
    rc, out = _run_campaign_record(project, "code", "pass", {"review": []}, fixed)
    assert rc == 0, out
    _git(project, "add", str(canonical), str(record / "reviews.json"))
    _git(project, "commit", "-qm", "Commit the fixed result and proof")
    assert canonical.read_bytes() != candidate.read_bytes()
    assert campaign_candidate_problem(project, RUN_ID, _git(project, "rev-parse", "HEAD")) is None


@pytest.mark.parametrize("force", [(), ("--force",)])
def test_runner_can_commit_both_review_rounds_at_finalization(project, force):
    rejected = _git(project, "rev-parse", "HEAD")
    if force:
        rc, out = _record(project, "code", rejected, verdict="pass", extra=_reply(project, "code", "pass"))
        assert rc == 0, out
        rejected = _commit(project, "Change reviewed content before the correction")
    candidate = _candidate(project, "code", rejected)
    record = record_dir(project, RUN_ID)
    candidate.parent.mkdir(parents=True)
    candidate.write_text(json.dumps({"reviewed_commit": rejected, "review": [
        {"severity": "high", "finding": "Missing a result"}], "notes": "long notes\n" * 700}), encoding="utf-8")
    args = ("--from", "code-reviewer", "--transport", "agent", "--payload-file", str(candidate))
    rc, out = _record(project, "code", rejected, verdict="reject", status="not_run",
                      extra=("--reason-code", "stage-2-rejected", *args, *force))
    assert rc == 0, out
    fixed = _commit(project, "Fix the missing result")
    rc, out = _record(project, "code", fixed, verdict="pass", extra=_reply(project, "code", "pass"))
    assert rc == 0, out
    *replaced, archived = read_record(project, RUN_ID)["reviews"]["code"]["superseded"]
    assert [row["verdict"] for row in replaced] == (["pass"] if force else [])  # a forced-over PASS stays
    assert archived["rejection_reply"] == candidate.read_text(encoding="utf-8")
    assert len(archived["raw_excerpt"]) < len(archived["rejection_reply"])
    _git(project, "add", str(record / "reviews.json"), str(record / candidate.name))
    _git(project, "commit", "-qm", "Ship runner review history and accepted reply")
    head = _git(project, "rev-parse", "HEAD")
    assert campaign_candidate_problem(project, RUN_ID, head) is None
