"""The recorder CLI preserves rejected rounds without unlocking a PASS."""

import json
import subprocess
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import pytest

from _review_cli_harness import RUN_ID, SELF_REVIEW_REPLY, make_project, run_tool
from lib.review_record import read_record, record_dir, write_record
from lib.review_refresh import refresh_report
from tools.record_review_pass import main as record_main
from tools.verifiers.review_record_check import check_review_record


pytestmark = pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")


def _git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def _commit(root, text):
    (root / "change.txt").write_text(text, encoding="utf-8")
    _git(root, "add", "change.txt")
    _git(root, "commit", "-qm", text)
    return _git(root, "rev-parse", "HEAD")


@pytest.fixture
def project(tmp_path):
    root = make_project(tmp_path)
    _git(root, "init", "-q")
    _git(root, "config", "user.email", "test@example.test")
    _git(root, "config", "user.name", "Test")
    _commit(root, "initial")
    return root


def _reply(root, kind, verdict, finding="Needs a fix", *, commit=None):
    rejected = verdict == "reject"
    if kind == "spec":
        payload = {"verdict": verdict.upper(), "spec_citations": [
            {"spec_ref": "AC11", "divergence": finding}] if rejected else []}
    elif kind == "code":
        payload = {"review": [{"severity": "high", "finding": finding}] if rejected else []}
    else:
        payload = {"doubts": []}
    payload["reviewed_commit"] = commit if commit is not None else _git(root, "rev-parse", "HEAD")
    path = record_dir(root, RUN_ID) / f"{kind}_review_reply.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return ("--from", f"{kind}-reviewer", "--payload-file", str(path))


def _record(root, kind, commit, *, verdict=None, status="completed", extra=(), external=False):
    flags = ("--verdict", verdict) if verdict else ()
    args = ("record", "--review-type", kind, "--status", status,
            "--reviewed-commit", commit, *flags, *extra)
    if external:
        return run_tool(root, *args)
    stdout = StringIO()
    with redirect_stdout(stdout):
        rc = record_main([*args, "--project-root", str(root), "--run-id", RUN_ID])
    return rc, stdout.getvalue()


def _reject(root, kind, commit, finding="Needs a fix", *, external=False):
    reason = {"spec": "stage-1-rejected", "code": "stage-2-rejected"}[kind]
    rc, out = _record(root, kind, commit, verdict="reject", status="not_run", external=external,
                      extra=("--reason-code", reason, *_reply(root, kind, "reject", finding)))
    assert rc == 0, out


def _show(root, kind):
    rc, out = run_tool(root, "show")
    assert rc == 0, out
    return json.loads(out)["reviews"][kind]


@pytest.mark.parametrize("kind", ["spec", "code"])
@pytest.mark.parametrize("n_rejects", [1, 2])
def test_a_later_evidenced_round_retains_every_rejection(project, kind, n_rejects):
    rejected = []
    commits = []
    for i in range(n_rejects):
        commit = _commit(project, f"Attempt {i}")
        _reject(project, kind, commit, f"Missing outcome {i}", external=n_rejects == 1)
        row = _show(project, kind)
        assert row.get("superseded", []) == rejected
        assert f"Missing outcome {i}" in row["findings"][0]["finding"]
        rejected.append({k: v for k, v in row.items() if k != "superseded"})
        commits.append(commit)
    fixed = _commit(project, "Fix the issues")
    rc, out = _record(project, kind, fixed, verdict="pass", extra=_reply(project, kind, "pass"))
    assert rc == 0, out
    row = _show(project, kind)
    assert row["verdict"] == "pass" and row["reviewed_commit"] == fixed
    assert row["superseded"] == rejected
    assert [r["reviewed_commit"] for r in row["superseded"]] == commits


@pytest.mark.parametrize("kind", ["spec", "code", "doubt"])
def test_completed_requires_verdict_and_reply(project, kind):
    commit = _git(project, "rev-parse", "HEAD")
    reply = _reply(project, kind, "pass")
    for kwargs in ({"extra": reply}, {"verdict": "pass", "extra": ("--recorded-by", f"{kind}-reviewer")}):
        rc, out = _record(project, kind, commit, **kwargs)
        assert rc != 0, out
    path = Path(reply[-1])
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["reviewed_commit"]
    path.write_text(json.dumps(data), encoding="utf-8")
    rc, out = _record(project, kind, commit, verdict="pass", extra=reply)
    assert rc != 0 and "payload reviewed_commit" in out
    assert not (record_dir(project, RUN_ID) / "reviews.json").exists()


def test_declared_spec_pass_cannot_carry_a_divergence(project):
    commit = _git(project, "rev-parse", "HEAD")
    extra = _reply(project, "spec", "reject")
    path = Path(extra[-1])
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**data, "verdict": "PASS"}), encoding="utf-8")
    rc, out = _record(project, "spec", commit, verdict="pass", extra=extra)
    assert rc != 0, out
    assert not (record_dir(project, RUN_ID) / "reviews.json").exists()


@pytest.mark.parametrize("kind", ["spec", "code"])
def test_rejected_payload_cannot_be_labelled_pass(project, kind):
    commit = _git(project, "rev-parse", "HEAD")
    rc, out = _record(project, kind, commit, verdict="pass", extra=_reply(project, kind, "reject"))
    assert rc != 0, out


def test_rejection_requires_its_own_commit_pin(project):
    commit = _git(project, "rev-parse", "HEAD")
    extra = _reply(project, "spec", "reject")
    reply = Path(extra[-1])
    data = json.loads(reply.read_text(encoding="utf-8"))
    del data["reviewed_commit"]
    reply.write_text(json.dumps(data), encoding="utf-8")
    rc, out = _record(project, "spec", commit, verdict="reject", status="not_run",
                      extra=("--reason-code", "stage-1-rejected", *extra))
    assert rc != 0 and "payload reviewed_commit" in out
    assert not (record_dir(project, RUN_ID) / "reviews.json").exists()


@pytest.mark.parametrize("candidate", ["same", "tag", "ancestor", "unrelated", "missing", "no-reply", "stale-reply"])
def test_invalid_supersession_leaves_rejection_untouched(project, candidate):
    ancestor = _git(project, "rev-parse", "HEAD")
    rejected = _commit(project, "Rejected changes")
    _reject(project, "spec", rejected)
    before = _show(project, "spec")
    _git(project, "checkout", "-q", "--detach", ancestor)
    unrelated = _commit(project, "An unrelated fix")
    _git(project, "checkout", "-q", "--detach", rejected)
    successor = _commit(project, "Revised changes")
    _git(project, "tag", "-a", "recorded", "-m", "reviewed", rejected)
    commits = {"same": rejected, "tag": _git(project, "rev-parse", "recorded"), "ancestor": ancestor,
               "unrelated": unrelated, "missing": "f" * 40, "no-reply": successor, "stale-reply": successor}
    proposed = commits[candidate]
    extra = () if candidate == "no-reply" else _reply(project, "spec", "pass",
               commit=rejected if candidate == "stale-reply" else proposed)
    rc, out = _record(project, "spec", proposed, verdict="pass", extra=extra)
    assert rc != 0, out
    assert _show(project, "spec") == before


def test_f11_requires_an_evidenced_verdict(project):
    entry_path = project / ".shipwright" / "agent_docs" / "iterates" / f"{RUN_ID}.json"
    entry = json.loads(entry_path.read_text(encoding="utf-8"))
    entry_path.write_text(json.dumps({**entry, "complexity": "trivial"}), encoding="utf-8")
    reply = record_dir(project, RUN_ID) / "self-review-payload.json"
    reply.parent.mkdir(parents=True, exist_ok=True)
    reply.write_text(SELF_REVIEW_REPLY, encoding="utf-8")
    rc, out = run_tool(project, "record", "--review-type", "self", "--status", "completed",
                       "--from", "self-review", "--payload-file", str(reply))
    assert rc == 0, out
    _reject(project, "spec", _git(project, "rev-parse", "HEAD"))
    rc, out = run_tool(project, "close-missing", "--status", "not_applicable", "--reason-code", "trivial-auto")
    assert rc == 0, out
    rejected = check_review_record(project, RUN_ID)
    assert not rejected.ok and "rejected" in rejected.detail
    _git(project, "add", str(record_dir(project, RUN_ID) / "reviews.json"))
    rejected_record_commit = _commit(project, "Store rejection")

    fixed = _commit(project, "Fixed")
    rc, out = _record(project, "spec", fixed, verdict="pass", extra=_reply(project, "spec", "pass"))
    assert rc == 0, out
    assert check_review_record(project, RUN_ID).ok
    for indexed in (True, False):
        if not indexed:
            _git(project, "rm", "--cached", str(record_dir(project, RUN_ID) / "reviews.json"))
        shipped = check_review_record(project, RUN_ID, rejected_record_commit)
        assert not shipped.ok and "differs from the verified record" in shipped.detail
    path = record_dir(project, RUN_ID) / "reviews.json"
    reply = path.with_name("spec_review_reply.json")
    _git(project, "add", str(path))
    _git(project, "commit", "-qm", "Record without the reply")
    missing_reply = check_review_record(project, RUN_ID, _git(project, "rev-parse", "HEAD"))
    assert not missing_reply.ok and "spec_review_reply.json is NOT in commit" in missing_reply.detail
    _git(project, "add", str(reply))
    _git(project, "commit", "-qm", "Ship matching reviewer evidence")
    delivered = _git(project, "rev-parse", "HEAD")
    assert check_review_record(project, RUN_ID, delivered).ok
    original = read_record(project, RUN_ID)
    unpinned = {k: v for k, v in original["reviews"]["spec"].items() if k != "payload_reviewed_commit"}
    write_record(project, RUN_ID, {**original, "reviews": {**original["reviews"], "spec": unpinned}})
    _git(project, "add", str(path))
    _git(project, "commit", "-qm", "Keep only a digest")
    missing_pin = check_review_record(project, RUN_ID, _git(project, "rev-parse", "HEAD"))
    assert not missing_pin.ok and "no matching reviewer reply commit pin" in missing_pin.detail
    write_record(project, RUN_ID, original)
    text = reply.read_text(encoding="utf-8")
    reply.write_text(f"{text}\n", encoding="utf-8")
    _git(project, "add", str(path), str(reply))
    _git(project, "commit", "-qm", "Ship a different reply")
    changed_reply = check_review_record(project, RUN_ID, _git(project, "rev-parse", "HEAD"))
    assert not changed_reply.ok and "reply differs from the reply recorded" in changed_reply.detail
    reply.write_text(text, encoding="utf-8")
    (project / "unrelated.py").write_text("meaning = 42\n", encoding="utf-8")
    _git(project, "add", str(reply), "unrelated.py")
    reverted = _commit(project, "initial")
    outcome = check_review_record(project, RUN_ID, reverted)
    assert not outcome.ok and "restores a rejected version of a same-stage fix path" in outcome.detail
    for missing in ({"verdict"}, {"payload_sha256", "payload_reviewed_commit"}):
        row = {k: v for k, v in original["reviews"]["spec"].items() if k not in missing}
        write_record(project, RUN_ID, {**original, "reviews": {**original["reviews"], "spec": row}})
        outcome = check_review_record(project, RUN_ID)
        assert not outcome.ok and "without an evidenced PASS" in outcome.detail


@pytest.mark.covers("FR-01.28/AC75")
def test_refresh_explains_new_round_after_rejection(project):
    head = _git(project, "rev-parse", "HEAD")
    _reject(project, "spec", head)
    spec = refresh_report(project, RUN_ID, head)["reviews"]["spec"]
    assert "commit the fix" in spec["next_step"] and "without --force" in spec["next_step"]
    assert not {"record_command", "conditional_record_command"} & spec.keys()


@pytest.mark.parametrize("later_text, repeated_rejection, should_ship", [
    ("initial", False, False), ("Fixed and refined", False, True), ("initial", True, True),
])
def test_delivery_preserves_accepted_fixes_not_rejected_attempts(project, later_text, repeated_rejection, should_ship):
    entry_path = project / ".shipwright" / "agent_docs" / "iterates" / f"{RUN_ID}.json"
    entry = json.loads(entry_path.read_text(encoding="utf-8"))
    entry_path.write_text(json.dumps({**entry, "complexity": "trivial"}), encoding="utf-8")
    _reject(project, "spec", _git(project, "rev-parse", "HEAD"))
    if repeated_rejection:
        second = project / "second.py"
        second.write_text("fixed = False\n", encoding="utf-8")
        _git(project, "add", second.name)
        _reject(project, "spec", _commit(project, "First fix"))
        second.write_text("fixed = True\n", encoding="utf-8")
        _git(project, "add", second.name)
    fixed = _commit(project, "initial" if repeated_rejection else "Fixed")
    rc, out = _record(project, "spec", fixed, verdict="pass", extra=_reply(project, "spec", "pass"))
    assert rc == 0, out
    (project / "unrelated.py").write_text("approved = 1\n", encoding="utf-8")
    _git(project, "add", "unrelated.py")
    later = _commit(project, later_text)
    rc, out = _record(project, "code", later, verdict="pass", extra=_reply(project, "code", "pass"))
    assert rc == 0, out
    dr = record_dir(project, RUN_ID)
    self_reply = dr / "self-review-payload.json"
    self_reply.write_text(SELF_REVIEW_REPLY, encoding="utf-8")
    rc, out = run_tool(project, "record", "--review-type", "self", "--status", "completed",
                       "--from", "self-review", "--payload-file", str(self_reply))
    assert rc == 0, out
    rc, out = run_tool(project, "close-missing", "--status", "not_applicable", "--reason-code", "trivial-auto")
    assert rc == 0, out
    _git(project, "add", *(str(dr / name) for name in ("reviews.json", "code_review_reply.json", "spec_review_reply.json")))
    _git(project, "commit", "-qm", "Ship both reviewer replies")
    outcome = check_review_record(project, RUN_ID, _git(project, "rev-parse", "HEAD"))
    if should_ship:
        assert outcome.ok, outcome.detail
    else:
        assert not outcome.ok and "`spec`: the delivered code restores a rejected version of a same-stage fix path" in outcome.detail


def test_pass_is_immutable_without_force(project):
    first = _git(project, "rev-parse", "HEAD")
    rc, out = _record(project, "spec", first, verdict="pass", extra=_reply(project, "spec", "pass"))
    assert rc == 0, out
    before = _show(project, "spec")
    later = _commit(project, "A later commit")
    rc, out = _record(project, "spec", later, verdict="pass", extra=_reply(project, "spec", "pass"))
    assert rc == 3, out
    assert _show(project, "spec") == before
