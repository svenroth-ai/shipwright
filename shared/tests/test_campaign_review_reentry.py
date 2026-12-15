"""Exercise the documented campaign promotion with an immutable Stage-1 PASS."""

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from _campaign_prose_harness import CAMPAIGN_DOC
from _review_cli_harness import RUN_ID, SELF_REVIEW_REPLY, run_tool
from lib.campaign_review_rechecks import KEY
from lib.review_attestation import attest, campaign_delivery_problem, campaign_requires_review, review_states
from lib.review_refresh import refresh_report
from lib.review_record import read_record, record_dir
from test_review_round_history import _commit, _git, _record, _reject, _reply
from _campaign_review_project import project as project  # noqa: F401
from tools.verifiers.review_record_check import check_review_record

pytestmark = pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")


def _run_campaign_record(root, kind, verdict, payload, reviewed):
    """Run the Agent-path command in 3f-bis, substituting its documented inputs."""
    path = _candidate(root, kind, reviewed)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({**payload, "reviewed_commit": reviewed}), encoding="utf-8")
    return _record_candidate(root, kind, verdict, reviewed, path)


def _candidate(root, kind, reviewed):
    return root / ".shipwright" / "runs" / RUN_ID / "review-candidates" / reviewed / f"{kind}_review_reply.json"


def _record_candidate(root, kind, verdict, reviewed, path):
    lines = CAMPAIGN_DOC.read_text(encoding="utf-8").splitlines()
    command = next(line.strip() for line in lines if line.lstrip().startswith("… record --campaign-recheck ")
                   and f"--review-type {kind} " in line and f"--verdict {verdict} " in line)
    flags = shlex.split(command.split(" || ", 1)[0])[1:]
    substitutions = {"$unit_wt": str(root), "$reviewed": reviewed,
                     f"$replies/{path.name}": str(path), "{resolved_review_tier}": "opus"}
    return run_tool(root, *(substitutions.get(arg, arg) for arg in flags))


def _prepare(project):
    rejected = _git(project, "rev-parse", "HEAD")
    rc, out = _record(project, "spec", rejected, verdict="pass", extra=_reply(project, "spec", "pass"))
    assert rc == 0, out
    _reject(project, "code", rejected)
    return _commit(project, "Fix Stage 2 finding")


def test_campaign_reentry_preserves_spec_and_advances_code(project):
    reviewed = _prepare(project)
    dr = record_dir(project, RUN_ID)
    before = read_record(project, RUN_ID)["reviews"]["spec"]
    proof = (dr / "spec_review_reply.json").read_bytes()
    record = (dr / "reviews.json").read_bytes()
    rc, out = _run_campaign_record(project, "spec", "pass", {"verdict": "PASS", "spec_citations": []}, reviewed)
    assert rc == 0, out
    rechecked = read_record(project, RUN_ID)
    assert rechecked["reviews"] == json.loads(record)["reviews"]
    assert (dr / "spec_review_reply.json").read_bytes() == proof
    assert rechecked[KEY][0]["reviewed_commit"] == reviewed
    rc, out = _run_campaign_record(project, "code", "pass", {"review": []}, reviewed)
    assert rc == 0, out
    rows = read_record(project, RUN_ID)["reviews"]
    assert rows["spec"] == before and rows["code"]["reviewed_commit"] == reviewed
    assert rows["code"]["superseded"][0]["verdict"] == "reject"
    assert json.loads((dr / "code_review_reply.json").read_bytes())["reviewed_commit"] == reviewed
    result = _deliver(project)
    assert result.ok, result.detail
    from io import StringIO
    from contextlib import redirect_stdout
    from tools.review_attested import main as attest_main

    def check_delivery(head):
        with redirect_stdout(StringIO()) as output:
            rc = attest_main(["--check-delivery", "--head", head, "--diff-lines", "40",
                              "--run-id", RUN_ID, "--project-root", str(project)])
        return rc, json.loads(output.getvalue())

    rc, decision = check_delivery(_git(project, "rev-parse", "HEAD"))
    assert rc == 0 and decision["attested"], decision
    rolled_back = _commit(project, "initial")
    before_rollback = read_record(project, RUN_ID)
    rc, out = _run_campaign_record(project, "code", "pass", {"review": []}, rolled_back)
    assert rc != 0 and "restores a rejected version" in out
    assert read_record(project, RUN_ID) == before_rollback
    rc, decision = check_delivery(rolled_back)
    assert rc == 1 and "restores a rejected version" in decision["reason"]
    result = check_review_record(project, RUN_ID, rolled_back)
    assert not result.ok and result.detail == decision["reason"]


def _deliver(project):
    dr = record_dir(project, RUN_ID)
    if read_record(project, RUN_ID)["reviews"]["self"]["status"] == "completed":
        return _commit_evidence(project, dr)
    iterate = project / ".shipwright/agent_docs/iterates" / f"{RUN_ID}.json"
    info = json.loads(iterate.read_bytes())
    iterate.write_text(json.dumps({**info, "complexity": "trivial"}), encoding="utf-8")
    self_reply = dr / "self-review-payload.json"
    self_reply.write_text(SELF_REVIEW_REPLY, encoding="utf-8")
    rc, out = run_tool(project, "record", "--review-type", "self", "--status", "completed",
                       "--from", "self-review", "--payload-file", str(self_reply))
    assert rc == 0, out
    rc, out = run_tool(project, "close-missing", "--status", "not_applicable", "--reason-code", "trivial-auto")
    assert rc == 0, out
    return _commit_evidence(project, dr)


def _commit_evidence(project, dr):
    proofs = [str(dr / f"{kind}_review_reply.json") for kind in ("spec", "code", "doubt")
              if (dr / f"{kind}_review_reply.json").exists()]
    _git(project, "add", str(dr / "reviews.json"), *proofs)
    _git(project, "commit", "-qm", "Ship review evidence")
    return check_review_record(project, RUN_ID, _git(project, "rev-parse", "HEAD"))


def test_campaign_rejection_after_a_saved_pass_blocks_delivery(project):
    original = _git(project, "rev-parse", "HEAD")
    for kind in ("spec", "code", "doubt"):
        rc, out = _record(project, kind, original, verdict="pass", extra=_reply(project, kind, "pass"))
        assert rc == 0, out
    reviewed = _commit(project, "New reviewed content")
    dr = record_dir(project, RUN_ID)
    proof = (dr / "spec_review_reply.json").read_bytes()
    passed = {"verdict": "PASS", "spec_citations": []}
    rejected = {"verdict": "REJECT", "spec_citations": [{"spec_ref": "AC11", "divergence": "New divergence"}]}
    for verdict, payload in (("pass", passed), ("reject", rejected), ("reject", rejected)):
        rc, out = _run_campaign_record(project, "spec", verdict, payload, reviewed)
        assert rc == 0, out
    assert [row["verdict"] for row in read_record(project, RUN_ID)[KEY]] == ["pass", "reject"]
    delivered = _deliver(project)
    assert not delivered.ok and "campaign `spec` rejected" in delivered.detail
    bookkeeping = _git(project, "rev-parse", "HEAD")
    attested, why = attest(project, RUN_ID, bookkeeping)
    assert not attested and "campaign `spec` rejected" in why
    rc, out = _run_campaign_record(project, "spec", "pass", passed, bookkeeping)
    assert rc != 0 and "unchanged reviewed content" in out
    fixed = _commit(project, "Fix the new divergence")
    rc, out = _run_campaign_record(project, "spec", "pass", passed, fixed)
    assert rc == 0, out
    delivered = _deliver(project)
    assert not delivered.ok and "`code` PASS does not cover" in delivered.detail
    assert campaign_delivery_problem(project, RUN_ID, _git(project, "rev-parse", "HEAD"), 40) == delivered.detail
    rc, out = _run_campaign_record(project, "code", "pass", {"review": []}, fixed)
    assert rc == 0, out
    delivered = _deliver(project)
    assert delivered.ok, delivered.detail
    assert (dr / "spec_review_reply.json").read_bytes() == proof
    assert read_record(project, RUN_ID)["reviews"]["spec"]["reviewed_commit"] == original
    rc, out = _run_campaign_record(project, "doubt", "pass", {"doubts": []}, fixed)
    assert rc == 0, out
    assert _deliver(project).ok
    head = _git(project, "rev-parse", "HEAD")
    assert attest(project, RUN_ID, head, 101)[0]
    assert {state for state, _ in review_states(project, RUN_ID, head, 101).values()} == {"current"}
    later = project / "later.txt"
    later.write_text("Another change", encoding="utf-8")
    _git(project, "add", later.name)
    _git(project, "commit", "-qm", "Change a different reviewed file")
    head = _git(project, "rev-parse", "HEAD")
    assert not attest(project, RUN_ID, head, 101)[0]
    for entry in refresh_report(project, RUN_ID, head, 101)["reviews"].values():
        assert (entry["state"], entry["reviewed_commit"], entry["files"]) == ("stale", fixed, [later.name])


def test_campaign_reject_ships_both_proofs_and_resumes_from_a_fresh_checkout(project):
    reviewed = _git(project, "rev-parse", "HEAD")
    spec = {"verdict": "PASS", "spec_citations": []}
    payload = {"review": [{"severity": "high", "finding": "Needs a fix"}]}
    for kind, verdict, reply in (("spec", "pass", spec), ("code", "reject", payload)):
        rc, out = _run_campaign_record(project, kind, verdict, reply, reviewed)
        assert rc == 0, out
    dr = record_dir(project, RUN_ID)
    record = (dr / "reviews.json").read_bytes()
    assert json.loads(record)["reviews"]["code"]["verdict"] == "reject"
    canonical = dr / "code_review_reply.json"
    canonical.unlink()  # interruption after committing the row to disk
    for _ in range(2):
        rc, out = _run_campaign_record(project, "code", "reject", payload, reviewed)
        assert rc == 0, out
        assert canonical.exists() and (dr / "reviews.json").read_bytes() == record
    doc = CAMPAIGN_DOC.read_text(encoding="utf-8")
    assert 'if [ "$saved" = 1 ] || [ "$must_review" = true ]; then echo 1 > "$run_dir/fires"' in doc
    assert "If it exists, recover and record its actual verdict instead of spawning" in doc
    reject = doc.split("SHIP the REJECT before stopping:", 1)[1]
    assert '.value.status == "completed" or .value.verdict == "reject"' in reject
    assert 'proof="$review_dir/${kind}_review_reply.json"' in reject
    commit = next(line for line in reject.splitlines() if 'commit -m "chore(review): record the REJECT for {id}"' in line)
    assert '"${reject_paths[@]}"' in commit
    paths = [(dr / name).relative_to(project).as_posix() for name in ("reviews.json", "spec_review_reply.json", canonical.name)]
    _git(project, "add", *paths)
    _git(project, "commit", "-qm", "Ship review rejection")
    for rel in paths[1:]:
        assert json.loads(_git(project, "show", f"HEAD:{rel}"))["reviewed_commit"] == reviewed
    checkout = project.parent / "fresh-checkout"
    _git(project, "clone", "-q", str(project), str(checkout))
    _git(checkout, "config", "user.name", "Test")
    _git(checkout, "config", "user.email", "test@example.test")
    fixed = _commit(checkout, "Fix the rejected behavior")
    attested, _ = attest(checkout, RUN_ID, fixed, diff_lines=2)
    assert not attested and campaign_requires_review(checkout, RUN_ID, fixed, attested)
    rc, out = _run_campaign_record(checkout, "spec", "pass", spec, fixed)
    assert rc == 0, out
    rc, out = _run_campaign_record(checkout, "code", "pass", {"review": []}, fixed)
    assert rc == 0, out
    rows = read_record(checkout, RUN_ID)["reviews"]
    assert rows["spec"]["reviewed_commit"] == reviewed and rows["code"]["reviewed_commit"] == fixed


def test_campaign_can_record_a_newly_required_doubt_pass_without_force(project):
    reviewed = _git(project, "rev-parse", "HEAD")
    for kind in ("spec", "code"):
        rc, out = _record(project, kind, reviewed, verdict="pass", extra=_reply(project, kind, "pass"))
        assert rc == 0, out
    rc, out = run_tool(project, "record", "--review-type", "doubt", "--status", "not_applicable",
                       "--reason-code", "diff-below-threshold")
    assert rc == 0, out
    assert _deliver(project).ok
    head = _git(project, "rev-parse", "HEAD")
    assert campaign_delivery_problem(project, RUN_ID, head, 100) is None
    assert "`doubt` is required" in campaign_delivery_problem(project, RUN_ID, head, 101)
    rc, out = _record(project, "doubt", reviewed, verdict="pass", extra=_reply(project, "doubt", "pass", commit=reviewed))
    assert rc == 3, out  # only the evidenced campaign promotion is allowed
    rc, out = _run_campaign_record(project, "doubt", "pass", {"doubts": []}, reviewed)
    assert rc == 0, out
    row = read_record(project, RUN_ID)["reviews"]["doubt"]
    assert row["verdict"] == "pass" and row["reviewed_commit"] == reviewed
    assert _deliver(project).ok
    assert campaign_delivery_problem(project, RUN_ID, _git(project, "rev-parse", "HEAD"), 101) is None


@pytest.mark.parametrize("stale_draft", [False, True])
def test_agent_stop_salvages_a_recheck_rejection_before_the_driver_can_write_it(project, capsys, stale_draft):
    from tools.review_attested import main as attest_main

    accepted = _git(project, "rev-parse", "HEAD")
    for kind in ("spec", "code"):
        rc, out = _record(project, kind, accepted, verdict="pass", extra=_reply(project, kind, "pass"))
        assert rc == 0, out
    dr = record_dir(project, RUN_ID)
    canonical = dr / "code_review_reply.json"
    accepted_reply = canonical.read_bytes()
    rc, out = run_tool(project, "record", "--review-type", "doubt", "--status", "not_applicable",
                       "--reason-code", "diff-below-threshold")
    assert rc == 0, out
    assert _deliver(project).ok
    reviewed = _git(project, "rev-parse", "HEAD")
    candidate = _candidate(project, "code", reviewed)
    reply = json.dumps({"reviewed_commit": reviewed, "review": [{"severity": "high", "finding": "Requires a fix"}]})
    transcript = project.parent / "reviewer.jsonl"
    entries = [{"role": "user", "content": f"{RUN_ID}\nCampaign recheck pin: {reviewed}"}]
    if stale_draft:
        entries.append({"role": "assistant", "content": json.dumps({"reviewed_commit": reviewed, "review": []})})
    transcript.write_text("\n".join(map(json.dumps, entries)) + "\n", encoding="utf-8")
    hook = Path(__file__).resolve().parents[2] / "plugins/shipwright-build/scripts/hooks/write-review-payload-on-stop.py"
    done = subprocess.run([sys.executable, str(hook), "--review-type", "code"], cwd=project,
                          env={**os.environ, "SHIPWRIGHT_PROJECT_ROOT": str(project)}, capture_output=True,
                          input=json.dumps({"agent_transcript_path": str(transcript), "last_assistant_message": reply}),
                          encoding="utf-8", check=True)
    assert candidate.read_text(encoding="utf-8") == reply, done.stderr
    _git(project, "commit", "--allow-empty", "-qm", "Bookkeeping after the reviewer stopped")
    head = _git(project, "rev-parse", "HEAD")
    assert not attest(project, RUN_ID, head, diff_lines=2)[0]  # The saved rejection also blocks attestation.
    tool = hook.parents[4] / "shared/scripts/tools/review_attested.py"

    def recovery_at(pin):
        args = ["--project-root", str(project), "--run-id", RUN_ID,
                "--head", pin, "--diff-lines", "2", "--check-candidates"]
        result = subprocess.run([sys.executable, str(tool), *args],
                                capture_output=True, encoding="utf-8", check=False)
        # Exercise the instrumented path too, and require it to agree with the shipped CLI.
        rc = attest_main(args)
        decision = json.loads(capsys.readouterr().out)
        assert (rc, decision) == (result.returncode, json.loads(result.stdout))
        return rc, decision

    rc, decision = recovery_at(head)
    assert rc == 1 and not decision["attested"] and f"original review pin {reviewed}" in decision["reason"]
    rc, out = _record_candidate(project, "code", "reject", reviewed, candidate)
    assert rc == 0, out
    record = read_record(project, RUN_ID)
    assert record["reviews"]["code"]["reviewed_commit"] == accepted
    assert record[KEY][0]["verdict"] == "reject" and record[KEY][0]["reviewed_commit"] == reviewed
    assert canonical.read_bytes() == accepted_reply
    outcome = _deliver(project)
    assert not outcome.ok and "campaign `code` rejected" in outcome.detail
    head = _git(project, "rev-parse", "HEAD")
    rc, decision = recovery_at(head)
    assert rc == 0 and decision["must_review"] and not decision["attested"]
    candidate.write_text(reply + "\n", encoding="utf-8")
    rc, decision = recovery_at(head)
    assert rc == 1 and f"original review pin {reviewed}" in decision["reason"]
