"""Campaign approval refresh must not redefine a previously accepted two-path fix."""

import pytest

from _review_cli_harness import RUN_ID
from lib.review_attestation import campaign_delivery_problem
from lib.review_record import read_record
from test_campaign_review_reentry import _deliver, _run_campaign_record
from test_review_round_history import _commit, _git, _record, _reply
from _campaign_review_project import project as project  # noqa: F401


@pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")
@pytest.mark.parametrize("another_round", [False, True])
def test_receipt_cannot_reapprove_a_partial_rollback(project, another_round):
    original = _git(project, "rev-parse", "HEAD")
    for kind in ("spec", "code"):
        rc, out = _record(project, kind, original, verdict="pass", extra=_reply(project, kind, "pass"))
        assert rc == 0, out
    second = project / "second.txt"
    second.write_text("before fix", encoding="utf-8")
    _git(project, "add", second.name)
    rejected = _commit(project, "rejected behavior")
    rc, out = _run_campaign_record(project, "code", "reject", {"review": [
        {"severity": "high", "finding": "Both files need a fix"},
    ]}, rejected)
    assert rc == 0, out
    second.write_text("fixed", encoding="utf-8")
    _git(project, "add", second.name)
    fixed = _commit(project, "both files fixed")
    for kind, reply in (("code", {"review": []}), ("spec", {"verdict": "PASS", "spec_citations": []})):
        rc, out = _run_campaign_record(project, kind, "pass", reply, fixed)
        assert rc == 0, out
    assert _deliver(project).ok
    if another_round:
        third = project / "third.txt"
        third.write_text("another rejection", encoding="utf-8")
        _git(project, "add", third.name)
        _git(project, "commit", "-qm", "Introduce a separate defect")
        another_reject = _git(project, "rev-parse", "HEAD")
        rc, out = _run_campaign_record(project, "code", "reject", {"review": [
            {"severity": "high", "finding": "Fix the third file"},
        ]}, another_reject)
        assert rc == 0, out
        assert not _deliver(project).ok
        third.write_text("another fix", encoding="utf-8")
        _git(project, "add", third.name)
    saved = read_record(project, RUN_ID)
    (project / "change.txt").write_text("rejected behavior", encoding="utf-8")
    _git(project, "add", "change.txt")
    _git(project, "commit", "-qm", "Restore just the rejected behavior")
    rollback = _git(project, "rev-parse", "HEAD")
    rc, out = _run_campaign_record(project, "code", "pass", {"review": []}, rollback)
    assert rc != 0 and "still rejected" in out
    assert read_record(project, RUN_ID) == saved
    assert "campaign `code` rejected" in campaign_delivery_problem(project, RUN_ID, rollback, 40)
