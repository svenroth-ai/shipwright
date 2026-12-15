"""Recover the actual final response, including unrecordable campaign replies."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from _review_cli_harness import RUN_ID, run_tool
from lib.review_attestation import campaign_candidate_problem
from lib.review_record import record_dir
from test_campaign_review_reentry import _candidate, _deliver
from test_review_round_history import _commit, _git, _record
from test_review_round_history import project as project  # noqa: F401


@pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")
@pytest.mark.parametrize("fenced", [False, True])
def test_stop_preserves_the_final_answer_instead_of_a_draft(project, fenced):
    rc, out = run_tool(project, "init")
    assert rc == 0, out
    pin = _git(project, "rev-parse", "HEAD")
    transcript = project.parent / "delayed-transcript.jsonl"
    transcript.write_text("\n".join(map(json.dumps, [
        {"role": "user", "content": f"{RUN_ID}\nCampaign recheck pin: {pin}"},
        {"role": "assistant", "content": json.dumps({"reviewed_commit": pin, "review": []})},
    ])) + "\n", encoding="utf-8")
    rejection = {"reviewed_commit": pin, "review": [{"severity": "high", "finding": "Needs a fix"}]}
    final = f"REJECT.\n```JSON\n{json.dumps(rejection)}\n```" if fenced else "REJECT, but no recordable JSON followed."
    hook = Path(__file__).resolve().parents[2] / "plugins/shipwright-build/scripts/hooks/write-review-payload-on-stop.py"
    subprocess.run([sys.executable, str(hook), "--review-type", "code"], cwd=project,
                   env={**os.environ, "SHIPWRIGHT_PROJECT_ROOT": str(project)}, capture_output=True,
                   input=json.dumps({"agent_transcript_path": str(transcript), "last_assistant_message": final}),
                   encoding="utf-8", check=True, timeout=30)
    candidate = _candidate(project, "code", pin)
    assert candidate.read_text(encoding="utf-8") == final
    _git(project, "commit", "--allow-empty", "-qm", "Resume on a later commit")
    problem = campaign_candidate_problem(project, RUN_ID, _git(project, "rev-parse", "HEAD"))
    assert problem and f"original review pin {pin}" in problem


@pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")
@pytest.mark.parametrize("label", ["Review pin", "Campaign recheck pin"])
def test_pinned_hook_cannot_salvage_a_draft_without_the_final_response(project, label):
    rc, out = run_tool(project, "init")
    assert rc == 0, out
    pin = _git(project, "rev-parse", "HEAD")
    transcript = project.parent / "draft-only.jsonl"
    transcript.write_text("\n".join(map(json.dumps, [
        {"role": "user", "content": f"{RUN_ID}\n{label}: {pin}"},
        {"role": "assistant", "content": json.dumps({"reviewed_commit": pin, "review": []})},
    ])) + "\n", encoding="utf-8")
    hook = Path(__file__).resolve().parents[2] / "plugins/shipwright-build/scripts/hooks/write-review-payload-on-stop.py"
    subprocess.run([sys.executable, str(hook), "--review-type", "code"], cwd=project,
                   env={**os.environ, "SHIPWRIGHT_PROJECT_ROOT": str(project)}, capture_output=True,
                   input=json.dumps({"agent_transcript_path": str(transcript)}),
                   encoding="utf-8", check=True, timeout=30)
    assert not _candidate(project, "code", pin).exists()
    assert not (record_dir(project, RUN_ID) / "code_review_reply.json").exists()


@pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")
def test_standalone_candidate_cannot_replace_accepted_proof(project):
    original = _git(project, "rev-parse", "HEAD")
    first = _candidate(project, "code", original)
    first.parent.mkdir(parents=True)
    first.write_text(json.dumps({"reviewed_commit": original, "review": []}), encoding="utf-8")
    rc, out = _record(project, "code", original, verdict="pass",
                      extra=("--from", "code-reviewer", "--payload-file", str(first)))
    assert rc == 0, out
    directory = record_dir(project, RUN_ID)
    proof = directory / first.name
    record = directory / "reviews.json"
    before = proof.read_bytes(), record.read_bytes()
    assert before[0] == first.read_bytes()

    new = _commit(project, "Different source")
    transcript = project.parent / "standalone-review.jsonl"
    reply = json.dumps({"reviewed_commit": new, "review": []})
    transcript.write_text(json.dumps({"role": "user", "content": f"{RUN_ID}\nReview pin: {new}"}) + "\n", encoding="utf-8")
    hook = Path(__file__).resolve().parents[2] / "plugins/shipwright-build/scripts/hooks/write-review-payload-on-stop.py"
    subprocess.run([sys.executable, str(hook), "--review-type", "code"], cwd=project,
                   env={**os.environ, "SHIPWRIGHT_PROJECT_ROOT": str(project)}, capture_output=True,
                   input=json.dumps({"agent_transcript_path": str(transcript), "last_assistant_message": reply}),
                   encoding="utf-8", check=True, timeout=30)
    second = _candidate(project, "code", new)
    assert second.read_text(encoding="utf-8") == reply
    rc, out = _record(project, "code", new, verdict="pass",
                      extra=("--from", "code-reviewer", "--payload-file", str(second)))
    assert rc != 0, out
    assert (proof.read_bytes(), record.read_bytes()) == before


@pytest.mark.covers("FR-01.29/AC11", "FR-01.29/AC13")
@pytest.mark.parametrize("interrupted_before", ["record", "delivery"])
def test_a_saved_rejection_cannot_be_skipped(project, interrupted_before):
    rejected = _git(project, "rev-parse", "HEAD")
    candidate = _candidate(project, "code", rejected)
    candidate.parent.mkdir(parents=True)
    reply = json.dumps({"reviewed_commit": rejected, "review": [{"severity": "high", "finding": "Not fixed"}]})
    if interrupted_before == "record":
        candidate.write_text(reply, encoding="utf-8")
    fixed = _commit(project, "Fix the rejected content")
    for kind in ("spec", "code"):
        pending = _candidate(project, kind, fixed)
        pending.parent.mkdir(parents=True, exist_ok=True)
        fields = {"verdict": "PASS", "spec_citations": []} if kind == "spec" else {"review": []}
        pending.write_text(json.dumps({"reviewed_commit": fixed, **fields}), encoding="utf-8")
        rc, out = _record(project, kind, fixed, verdict="pass",
                          extra=("--from", f"{kind}-reviewer", "--payload-file", str(pending)))
        if kind == "code" and interrupted_before == "record":
            assert rc != 0 and f"original review pin {rejected}" in out
        else:
            assert rc == 0, out
    if interrupted_before == "delivery":
        candidate.write_text(reply, encoding="utf-8")
        verdict = _deliver(project)
        assert not verdict.ok and f"original review pin {rejected}" in verdict.detail
        return
    args = ("--from", "code-reviewer", "--payload-file", str(candidate))
    rc, out = _record(project, "code", rejected, status="not_run", verdict="reject",
                      extra=("--reason-code", "stage-2-rejected", *args))
    assert rc == 0, out
    rc, out = _record(project, "code", fixed, verdict="pass",
                      extra=("--from", "code-reviewer", "--payload-file", str(pending)))
    assert rc == 0, out
    assert _deliver(project).ok
