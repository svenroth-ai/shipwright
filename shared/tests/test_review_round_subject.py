"""The recorder and delivery gate compare reviewed content, not new commit IDs."""

import json
from pathlib import Path

import pytest

from _review_cli_harness import RUN_ID, SELF_REVIEW_REPLY, run_tool
from lib.review_record import record_dir
from lib.review_subject import subject_changes
from lib.shipwright_paths import known_rels, rel
from test_review_round_history import _commit, _git, _record, _reject, _reply
from test_review_round_history import project as project  # noqa: F401
from tools import record_review_pass
from tools.verifiers.review_record_check import check_review_record

pytestmark = pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")


def _change(root, path, content):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    _git(root, "add", path)
    _git(root, "commit", "-qm", "Change " + path)
    return _git(root, "rev-parse", "HEAD")


def _deliver(root, *, log_completion=False):
    index = root / ".shipwright" / "agent_docs" / "iterates" / f"{RUN_ID}.json"
    data = json.loads(index.read_text(encoding="utf-8"))
    index.write_text(json.dumps({**data, "complexity": "trivial"}), encoding="utf-8")
    dr = record_dir(root, RUN_ID)
    reply = dr / "self-review-payload.json"
    reply.write_text(SELF_REVIEW_REPLY, encoding="utf-8")
    rc, out = run_tool(root, "record", "--review-type", "self", "--status", "completed",
                       "--from", "self-review", "--payload-file", str(reply))
    assert rc == 0, out
    rc, out = run_tool(root, "close-missing", "--status", "not_applicable", "--reason-code", "trivial-auto")
    assert rc == 0, out
    if log_completion:
        _change(root, rel("events"), '{"event":"work_completed"}\n')
    _git(root, "add", str(dr / "reviews.json"), str(dr / "spec_review_reply.json"))
    _git(root, "commit", "-qm", "Deliver review evidence")
    return check_review_record(root, RUN_ID, _git(root, "rev-parse", "HEAD"))


@pytest.mark.parametrize("change", ["empty", "bookkeeping", "event-log", "earlier-rejected", "requirement"])
def test_pass_after_rejection_requires_a_new_subject(project, change):
    first = _git(project, "rev-parse", "HEAD")
    _reject(project, "spec", first)
    if change == "empty":
        _git(project, "commit", "--allow-empty", "-qm", "No change")
        review = _git(project, "rev-parse", "HEAD")
    elif change == "bookkeeping":
        _git(project, "add", str(record_dir(project, RUN_ID) / "reviews.json"))
        _git(project, "commit", "-qm", "Record the rejection")
        review = _git(project, "rev-parse", "HEAD")
    elif change == "event-log":
        review = _change(project, rel("events"), '{"event":"work_completed"}\n')
    elif change == "earlier-rejected":
        _reject(project, "spec", _commit(project, "Other attempt"))
        review = _commit(project, "initial")
    else:
        review = _change(project, ".shipwright/planning/example/spec.md", "A corrected requirement.\n")
    record = record_dir(project, RUN_ID) / "reviews.json"
    before = record.read_bytes()
    args = _reply(project, "spec", "pass")
    rc, out = _record(project, "spec", review, verdict="pass", extra=args)
    if change == "requirement":
        assert rc == 0, out
        delivered = _deliver(project, log_completion=True)
        assert delivered.ok, delivered.detail
    else:
        assert rc == 3 and record.read_bytes() == before, out
        rc, out = _record(project, "spec", review, verdict="pass", extra=("--force", *args))
        assert rc == 0, out
        delivered = _deliver(project)
        assert not delivered.ok and "PASS has unchanged reviewed content" in delivered.detail


@pytest.mark.parametrize("delivery", ["unrelated", "unreviewed", "bookkeeping"])
def test_first_pass_must_lie_on_the_shipped_history(project, delivery):
    start = _git(project, "rev-parse", "HEAD")
    reviewed = _commit(project, "Reviewed change")
    rc, out = _record(project, "spec", reviewed, verdict="pass", extra=_reply(project, "spec", "pass"))
    assert rc == 0, out
    if delivery == "unrelated":
        _git(project, "checkout", "--detach", start)
        _commit(project, "Different branch")
    elif delivery == "unreviewed":
        _commit(project, "Unreviewed descendant")
    outcome = _deliver(project, log_completion=delivery == "bookkeeping")
    if delivery == "unrelated":
        assert not outcome.ok and "not an ancestor" in outcome.detail
    else:
        # Files written after the review (E2E specs, docs, drops) ship in the same commit unreviewed.
        assert outcome.ok, outcome.detail


@pytest.mark.parametrize("path", known_rels("run_config"))
@pytest.mark.parametrize("variant", ["migration", "setting", "mode", "duplicate", "not-finished", "added"])
def test_run_config_excludes_only_the_history_migration(project, variant, path):
    if variant == "added":
        _git(project, "rm", "--ignore-unmatch", path)
        _git(project, "commit", "--allow-empty", "-qm", "No run config")
        before = _git(project, "rev-parse", "HEAD")
    else:
        before = _change(project, path, '{"status":"complete","iterate_history":[]}')
    content = ('{"status":"complete","iterate_history":[],"_iterate_migration_state":"complete",'
               '"_iterate_migration_quarantined_count":0}')
    if variant == "setting":
        content = content.replace('"status":"complete"', '"status":"in_progress"')
    elif variant == "duplicate":
        content = content.replace('"status":"complete"', '"status":"in_progress","status":"complete"')
    elif variant == "not-finished":
        content = content.replace('"_iterate_migration_state":"complete"', '"_iterate_migration_state":"in_progress"')
    after = _change(project, path, content)
    if variant == "mode":
        _git(project, "update-index", "--chmod=+x", path)
        _git(project, "commit", "-qm", "Change the file mode")
        after = _git(project, "rev-parse", "HEAD")
    assert subject_changes(project, before, after) == (set() if variant == "migration" else {path})


def test_a_setting_fix_in_the_current_run_config_opens_a_new_review_round(project):
    path, _ = known_rels("run_config")
    before = _change(project, path, '{"mode":"before"}')
    _reject(project, "spec", before)
    fixed = _change(project, path, '{"mode":"fixed"}')
    rc, out = _record(project, "spec", fixed, verdict="pass", extra=_reply(project, "spec", "pass"))
    assert rc == 0, out
    delivered = _deliver(project)
    assert delivered.ok, delivered.detail


@pytest.mark.parametrize("verdict", ["pass", "reject"])
@pytest.mark.parametrize("force", [(), ("--force",)])
def test_codex_retry_repairs_exact_accepted_reply_after_write_failure(project, monkeypatch, verdict, force):
    sha = _git(project, "rev-parse", "HEAD")
    flags = _reply(project, "code", verdict)
    canonical = Path(flags[-1])
    candidate = project / canonical.name
    original = canonical.read_text(encoding="utf-8")
    candidate.write_text(original, encoding="utf-8")
    canonical.write_text("Stale review", encoding="utf-8")
    reject = verdict == "reject"
    row = {"verdict": verdict, "status": "not_run" if reject else "completed",
           "extra": (*flags[:-1], str(candidate), "--transport", "codex", "--transport-note", "Test",
                     *(("--reason-code", "stage-2-rejected") if reject else ()))}

    def fail_publish(*args, **kwargs):
        raise OSError("simulated companion write failure")

    with monkeypatch.context() as m:
        m.setattr(record_review_pass, "durable_atomic_write", fail_publish)
        rc, out = _record(project, "code", sha, **{**row, "extra": (*row["extra"], *force)})
    assert rc != 0 and "simulated companion write failure" in out
    record = canonical.with_name("reviews.json")
    before = record.read_bytes()
    assert json.loads(before)["reviews"]["code"]["verdict"] == verdict
    assert canonical.read_text(encoding="utf-8") == "Stale review"
    candidate.write_text(original + "\n", encoding="utf-8")
    rc, out = _record(project, "code", sha, **row)
    assert rc == 3 and canonical.read_text(encoding="utf-8") == "Stale review", out
    candidate.write_text(original, encoding="utf-8")
    rc, out = _record(project, "code", sha, **{**row, "extra": (*row["extra"], *force)})
    assert rc == 0 and canonical.read_text(encoding="utf-8") == original, out
    assert record.read_bytes() == before
    rc, out = _record(project, "code", sha, **{**row, "extra": (*row["extra"], *force)})
    assert rc == (0 if force else 3), out
    assert record.read_bytes() == before


def test_a_fix_in_the_runs_own_plan_before_registration_is_a_new_subject(project):
    run = "iterate-2026-01-01-unregistered"
    before = _git(project, "rev-parse", "HEAD")
    after = _change(project, f".shipwright/planning/iterate/{run}/plan.md", "A corrected plan.\n")
    assert subject_changes(project, before, after, run_id=run) == {f".shipwright/planning/iterate/{run}/plan.md"}


def test_a_legacy_rejection_without_a_commit_pin_takes_no_part_in_ancestry_checks():
    from lib.review_rounds import rejected_commits
    legacy = {"review_type": "spec", "status": "not_run", "reason_code": "stage-1-rejected"}
    pinned = {**legacy, "verdict": "reject", "reviewed_commit": "a" * 40}
    assert rejected_commits([legacy, pinned]) == ["a" * 40]


def test_a_git_ignored_review_record_is_not_required_in_the_commit(project):
    reviewed = _commit(project, "Reviewed change")
    rc, out = _record(project, "spec", reviewed, verdict="pass", extra=_reply(project, "spec", "pass"))
    assert rc == 0, out
    assert _deliver(project).ok
    _git(project, "rm", "-q", "--cached", "--", ".shipwright/planning/iterate/" + RUN_ID + "/reviews.json")
    (project / ".gitignore").write_text(".shipwright/planning/iterate/*/reviews.json\n", encoding="utf-8")
    _git(project, "add", ".gitignore")
    _git(project, "commit", "-qm", "Keep review records out of git")
    outcome = check_review_record(project, RUN_ID, _git(project, "rev-parse", "HEAD"))
    assert "NOT in commit" not in outcome.detail
