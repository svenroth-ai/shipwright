"""A run's own iterate spec is reviewed content, not review bookkeeping."""

import json

import pytest

from _review_cli_harness import RUN_ID
from lib.review_attestation import attest, campaign_delivery_problem
from lib.review_subject import ReviewSubjectError, subject_changes
from test_campaign_review_reentry import _deliver
from test_review_round_history import _git, _record, _reject, _reply, _show
from test_review_round_history import project as project  # noqa: F401
from tools.verifiers.review_record_check import check_review_record


@pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")
@pytest.mark.parametrize("spec_path", [
    f"{RUN_ID}.md",
    f"{RUN_ID.removeprefix('iterate-')}.md",
    "campaigns/demo/sub-iterates/Review-record-actual-contract.md",
])
def test_spec_only_fix_advances_and_later_spec_edit_stales_proof(project, spec_path):
    folder = project / ".shipwright/planning/iterate"
    spec = folder / spec_path
    spec.parent.mkdir(parents=True, exist_ok=True)
    entry = project / ".shipwright/agent_docs/iterates" / f"{RUN_ID}.json"
    info = json.loads(entry.read_bytes())
    entry.write_text(json.dumps({**info, "spec": spec.relative_to(project).as_posix()}), encoding="utf-8")
    _git(project, "add", str(entry))

    def set_spec(text):
        spec.write_text(text, encoding="utf-8")
        _git(project, "add", str(spec))
        _git(project, "commit", "-qm", text)
        return _git(project, "rev-parse", "HEAD")

    rejected = set_spec("Original contract")
    _reject(project, "spec", rejected)
    fixed = set_spec("Authorised correction to the contract")
    for kind in ("spec", "code"):
        rc, out = _record(project, kind, fixed, verdict="pass", extra=_reply(project, kind, "pass"))
        assert rc == 0, out
    assert _show(project, "spec")["superseded"][0]["reviewed_commit"] == rejected
    assert _deliver(project).ok
    head = _git(project, "rev-parse", "HEAD")
    assert campaign_delivery_problem(project, RUN_ID, head, 40) is None
    changed = set_spec("Unreviewed edit to the contract")
    assert not check_review_record(project, RUN_ID, changed).ok
    assert "PASS does not cover" in campaign_delivery_problem(project, RUN_ID, changed, 40)
    assert not attest(project, RUN_ID, changed, 40)[0]


def _contracts(project):
    folder = project / ".shipwright/planning/iterate/campaigns/demo/sub-iterates"
    folder.mkdir(parents=True)
    a, b = folder / "Actual-contract.md", folder / "Other-contract.md"
    a.write_text("Rejected contract", encoding="utf-8")
    b.write_text("An unchanged contract", encoding="utf-8")
    entry = project / ".shipwright/agent_docs/iterates" / f"{RUN_ID}.json"
    return a.relative_to(project).as_posix(), b.relative_to(project).as_posix(), entry.relative_to(project).as_posix()


def _bind(project, entry, spec):
    path = project / entry
    info = json.loads(path.read_bytes())
    path.write_text(json.dumps({**info, "spec": spec}), encoding="utf-8")
    _git(project, "add", entry)


@pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")
def test_first_registration_does_not_hide_the_contract_changed_after_review(project):
    a, b, entry = _contracts(project)
    _git(project, "add", a, b)
    _git(project, "commit", "-qm", "Commit both contracts before registration")
    pinned = _git(project, "rev-parse", "HEAD")
    for kind in ("spec", "code"):
        rc, out = _record(project, kind, pinned, verdict="pass", extra=_reply(project, kind, "pass"))
        assert rc == 0, out
    assert _deliver(project).ok
    (project / a).write_text("Unreviewed contract edit", encoding="utf-8")
    _git(project, "add", a)
    _bind(project, entry, b)
    _git(project, "commit", "-qm", "Edit the reviewed contract and register the other one")
    delivered = _git(project, "rev-parse", "HEAD")
    assert subject_changes(project, pinned, delivered, run_id=RUN_ID) == {a}
    assert not check_review_record(project, RUN_ID, delivered).ok
    assert campaign_delivery_problem(project, RUN_ID, delivered, 40)


@pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")
def test_rebinding_is_not_a_content_change_to_a_previously_fixed_path(project):
    a, b, entry = _contracts(project)
    _bind(project, entry, a)
    _git(project, "add", a, b)
    _git(project, "commit", "-qm", "Register the rejected contract")
    rejected = _git(project, "rev-parse", "HEAD")
    _bind(project, entry, b)
    _git(project, "commit", "-qm", "Rebind without changing either contract")
    delivered = _git(project, "rev-parse", "HEAD")
    with pytest.raises(ReviewSubjectError, match="binding changed or disappeared"):
        subject_changes(project, rejected, delivered, run_id=RUN_ID)
    assert not subject_changes(project, rejected, delivered, run_id=RUN_ID, protected_paths={a})
