"""campaign_merge CLI exit codes and the thin `close` (G1)."""

from __future__ import annotations

import json
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import campaign_merge as cm  # noqa: E402
import merge_readiness as mr  # noqa: E402
from _merge_stub import BLOCKED, HEAD, REVIEW_RED, fake_gh, verdict  # noqa: E402


def _args(**kw):
    base = dict(pr_url="https://github.com/o/r/pull/7", head=HEAD, state="s", unit_id="G1", project_root="p",
                campaign_worktree="c", loop_id="l")
    return Namespace(**{**base, **kw})


@pytest.mark.covers("FR-01.11/AC72")
def test_cli_exit_codes_and_pin_mismatch():
    gh = fake_gh()
    good = lambda *a, **k: {"ok": True, "detail": "x", "pin": {"shipped_head": HEAD}}  # noqa: E731
    assert cm.cmd_merge_readiness(_args(), gh=gh, verify_fn=good)[0] == 0
    other = lambda *a, **k: {"ok": True, "detail": "x", "pin": {"shipped_head": "c" * 40}}  # noqa: E731
    code, out = cm.cmd_merge_readiness(_args(), gh=gh, verify_fn=other)
    assert code == 20 and "pinned shipped_head" in out["reason"]
    red = fake_gh(required=REVIEW_RED, desc=BLOCKED)
    assert cm.cmd_merge_readiness(_args(), gh=red, verify_fn=good)[0] == 10

    def boom(*a, **k):
        raise cm.ReviewAttributionError("no pin")
    assert cm.cmd_merge_readiness(_args(), gh=gh, verify_fn=boom)[0] == 2


def _close_args(state="s"):
    return Namespace(pr_url="https://github.com/o/r/pull/7", state=state, unit_id="G1", attempt_id="tok", campaign_dir="cd", branch="b")


SHA = "d" * 40
MERGED_GH = lambda a: json.dumps({"state": "MERGED", "mergeCommit": {"oid": SHA}, "headRefName": "b"})  # noqa: E731


@pytest.mark.covers("FR-01.11/AC72")
def test_close_refuses_an_unmerged_pr_and_writes_nothing():
    calls = []
    gh = lambda a: json.dumps({"state": "OPEN", "mergeCommit": None, "headRefName": "b"})  # noqa: E731
    code, out = cm.cmd_close(_close_args(), gh=gh, run=lambda c: calls.append(c))
    assert code == 20 and out["closed"] is False and calls == [] and "is OPEN" in out["error"]


@pytest.mark.covers("FR-01.11/AC72")
def test_close_calls_mark_merged_then_update_status():
    calls = []

    def run(cmd):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")
    code, out = cm.cmd_close(_close_args("missing.json"), gh=MERGED_GH, run=run)
    assert code == 0 and out["merged_commit"] == SHA
    assert "mark-merged" in calls[0] and SHA in calls[0] and "tok" in calls[0]
    assert "update-status" in calls[1] and "complete" in calls[1]


@pytest.mark.covers("FR-01.11/AC72")
def test_close_stops_when_mark_merged_fails_without_updating_status():
    calls = []

    def run(cmd):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 5, "", "stale")
    code, out = cm.cmd_close(_close_args("missing.json"), gh=MERGED_GH, run=run)
    assert code == 2 and out["step"] == "mark-merged" and len(calls) == 1


@pytest.mark.covers("FR-01.11/AC72")
def test_close_partial_failure_prints_retry_and_the_retry_finishes(tmp_path):
    state = tmp_path / "loop_state.json"
    state.write_text(json.dumps({"units": [{"id": "G1", "status": "merging"}]}), encoding="utf-8")
    calls = []

    def run(cmd, fail_status=True):
        calls.append(cmd)
        if "update-status" in cmd and fail_status:
            return subprocess.CompletedProcess(cmd, 1, "", "disk")
        if "mark-merged" in cmd:  # the real writer would set this
            state.write_text(json.dumps({"units": [{"id": "G1", "status": "merged",
                                                    "merged_commit": SHA}]}), encoding="utf-8")
        return subprocess.CompletedProcess(cmd, 0, "", "")
    code, out = cm.cmd_close(_close_args(str(state)), gh=MERGED_GH, run=run)
    assert code == 2 and out["step"] == "update-status" and "--pr-url https://github.com/o/r/pull/7" in out["retry_command"]
    calls.clear()
    code, out = cm.cmd_close(_close_args(str(state)), gh=MERGED_GH,
                             run=lambda c: run(c, fail_status=False))
    assert code == 0 and out["closed"] is True
    assert len(calls) == 1 and "update-status" in calls[0]  # mark-merged is not repeated


@pytest.mark.covers("FR-01.11/AC72")
def test_close_refuses_a_unit_merged_at_another_commit(tmp_path):
    state = tmp_path / "s.json"
    state.write_text(json.dumps({"units": [{"id": "G1", "status": "merged",
                                            "merged_commit": "e" * 40}]}), encoding="utf-8")
    def no_write(cmd):
        raise AssertionError("must not write")
    code, out = cm.cmd_close(_close_args(str(state)), gh=MERGED_GH, run=no_write)
    assert code == 2 and "already merged" in out["error"]


@pytest.mark.covers("FR-01.11/AC72")
def test_close_refuses_a_pr_of_another_branch():
    gh = lambda a: json.dumps({"state": "MERGED", "mergeCommit": {"oid": SHA}, "headRefName": "other"})  # noqa: E731
    code, out = cm.cmd_close(_close_args("missing.json"), gh=gh, run=lambda c: None)
    assert code == 20 and "another PR" in out["error"]


@pytest.mark.covers("FR-01.11/AC72")
@pytest.mark.parametrize("exc", [subprocess.TimeoutExpired("gh", 60), FileNotFoundError("gh")])
def test_gh_that_times_out_or_is_missing_becomes_a_stop(monkeypatch, exc):
    def boom(*a, **k):
        raise exc
    monkeypatch.setattr(cm.subprocess, "run", boom)
    with pytest.raises(RuntimeError):
        cm._gh(["pr", "view"])
    out = mr.decide(7, HEAD, cm._gh, attribution_ok=True, attribution_detail="d")
    assert out["verdict"] == "stop" and "could not read" in out["reason"]


@pytest.mark.covers("FR-01.11/AC72")
def test_the_workflows_other_descriptions_are_unknown_and_stop():
    for d in ("head moved during review - re-run required", "a second producer is claiming this context",
              "gate decision script produced no output"):
        assert mr.classify_review_description(d) == "unknown"
        assert verdict(fake_gh(required=REVIEW_RED, desc=d))["verdict"] == "stop"


@pytest.mark.covers("FR-01.11/AC72")
def test_close_against_the_real_writers(tmp_path):
    """Integration: `close` drives the real loop_claim.py and campaign_progress.py."""
    from campaign_init import init_campaign
    (tmp_path / "shipwright_run_config.json").write_text(json.dumps({"status": "complete"}), encoding="utf-8")
    res = init_campaign(tmp_path, "g", "intent", [{"id": "G1", "slug": "x", "title": "t", "scope": "s"}], "serial")
    state = tmp_path / "loop_state.json"
    state.write_text(json.dumps({"kind": "sub_iterate", "units": [
        {"id": "G1", "status": "merging", "attempt_id": "tok"}]}), encoding="utf-8")
    args = Namespace(pr_url="https://github.com/o/r/pull/7", state=str(state), unit_id="G1", attempt_id="tok",
                     campaign_dir=res["campaign_dir"], branch="b")
    code, out = cm.cmd_close(args, gh=MERGED_GH)
    assert code == 0, out
    row = json.loads(state.read_text(encoding="utf-8"))["units"][0]
    assert row["status"] == "merged" and row["merged_commit"] == SHA
    sub = next(s for s in json.loads((Path(res["campaign_dir"]) / "status.json").read_text(
        encoding="utf-8"))["sub_iterates"] if s["id"] == "G1")
    assert sub["status"] == "complete" and sub["commit"] == SHA
    assert cm.cmd_close(args, gh=MERGED_GH)[0] == 0   # a re-run is safe


def _proc(rc, out="", err=""):
    return subprocess.CompletedProcess([], rc, out, err)


@pytest.mark.covers("FR-01.11/AC72")
def test_gh_api_http_errors_raise_even_though_gh_prints_the_error_body_on_stdout(monkeypatch):
    body = json.dumps({"message": "Not Found", "status": "404"})
    monkeypatch.setattr(cm.subprocess, "run", lambda *a, **k: _proc(1, body, "gh: Not Found (HTTP 404)"))
    with pytest.raises(RuntimeError, match="404"):
        cm._gh(["api", "repos/o/r/branches/main/protection"])
    # `gh pr checks` is the one call that exits 1 or 8 and still prints usable JSON
    monkeypatch.setattr(cm.subprocess, "run", lambda *a, **k: _proc(8, "[]"))
    assert cm._gh(["pr", "checks", "7", "--required"]) == "[]"
    monkeypatch.setattr(cm.subprocess, "run", lambda *a, **k: _proc(1, "[]"))
    with pytest.raises(RuntimeError):
        cm._gh(["pr", "view", "7"])


@pytest.mark.covers("FR-01.11/AC72")
def test_a_500_from_branch_protection_stops_with_real_gh_behaviour(monkeypatch):
    def run(cmd, **k):
        gh = fake_gh(required=REVIEW_RED, desc=BLOCKED)
        args = cmd[1:]
        if args[1].endswith("/protection"):
            return _proc(1, json.dumps({"message": "Server Error", "status": "500"}), "gh: HTTP 500")
        return _proc(0, gh(args))
    monkeypatch.setattr(cm.subprocess, "run", run)
    out = mr.decide(7, HEAD, cm._gh, attribution_ok=True, attribution_detail="d")
    assert out["verdict"] == "stop" and "could not read" in out["reason"]


@pytest.mark.covers("FR-01.11/AC72")
def test_every_gh_call_names_the_prs_own_repo():
    seen = []

    def gh(args):
        seen.append(args)
        return fake_gh()(args)
    code, out = cm.cmd_merge_readiness(_args(), gh=gh, verify_fn=lambda *a, **k: {
        "ok": True, "detail": "x", "pin": {"shipped_head": HEAD}})
    assert code == 0 and seen
    for a in seen:
        assert "{owner}" not in " ".join(a)
        assert a[-2:] == ["--repo", "o/r"] if a[0] == "pr" else "repos/o/r/" in a[1]
    ok = lambda *a, **k: {"ok": True, "detail": "x", "pin": {"shipped_head": HEAD}}  # noqa: E731
    bad = cm.cmd_merge_readiness(_args(pr_url="https://example.com/x"), gh=gh, verify_fn=ok)
    assert bad[0] == 2 and "--pr-url" in bad[1]["error"]


@pytest.mark.covers("FR-01.11/AC72")
@pytest.mark.parametrize("argv, code", [
    (["merge-readiness", "--pr-url", "https://github.com/o/r/pull/7", "--head", HEAD, "--state", "s",
      "--unit-id", "G1", "--project-root", "p", "--campaign-worktree", "c", "--loop-id", "l"], 0),
    (["merge-readiness", "--pr-url", "not a url", "--head", HEAD, "--state", "s",
      "--unit-id", "G1", "--project-root", "p", "--campaign-worktree", "c", "--loop-id", "l"], 2),
])
def test_main_prints_json_and_returns_the_contract_exit_code(monkeypatch, capsys, argv, code):
    monkeypatch.setattr(cm, "_gh", fake_gh())
    monkeypatch.setattr(cm, "verify", lambda *a, **k: {"ok": True, "detail": "x", "pin": {"shipped_head": HEAD}})
    assert cm.main(argv) == code
    assert json.loads(capsys.readouterr().out)["verdict"] in ("merge", "error")


@pytest.mark.covers("FR-01.11/AC72")
def test_main_rejects_a_missing_flag_with_argparse_exit_2():
    with pytest.raises(SystemExit) as exc:
        cm.main(["close"])
    assert exc.value.code == 2


@pytest.mark.covers("FR-01.11/AC72")
def test_close_names_the_prs_own_repo_and_rejects_a_bad_url():
    seen = []

    def gh(args):
        seen.append(args)
        return json.dumps({"state": "OPEN", "mergeCommit": None, "headRefName": "b"})
    cm.cmd_close(_close_args(), gh=gh, run=lambda c: None)
    assert seen[0][-2:] == ["--repo", "o/r"] and seen[0][2] == "7"
    args = _close_args()
    args.pr_url = "nope"
    assert cm.cmd_close(args, gh=gh, run=lambda c: None)[0] == 2
