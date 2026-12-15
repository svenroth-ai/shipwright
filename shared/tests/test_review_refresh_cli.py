"""``review_refresh.py`` argument handling."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _review_cli_harness import RUN_ID  # noqa: E402
from test_review_refresh import REFRESH, _args, _call, _cascade, _commit_proofs, _git  # noqa: E402
from test_review_states import _identity, _seal, unit  # noqa: E402,F401

pytestmark = pytest.mark.covers("FR-01.28/AC75")


def test_an_unsafe_run_id_is_a_usage_error_not_a_traceback(unit):  # noqa: F811
    project, _ = unit
    rc, out = _call(REFRESH, "refresh", "--project-root", str(project), "--run-id", "../x")
    assert rc == 2 and "unsafe" in out


def test_head_is_resolved_and_an_unresolvable_head_is_an_error(unit):  # noqa: F811
    project, reviewed = unit
    _cascade(project, reviewed)
    _seal(project)
    short = _refresh_at(project, "HEAD")
    assert short["head"] == _git(project, "rev-parse", "HEAD")
    rc, out = _call(REFRESH, "refresh", *_args(project, "--head", "nonexistent-ref"))
    assert rc == 1 and json.loads(out)["success"] is False


def _refresh_at(project: Path, head: str) -> dict:
    rc, out = _call(REFRESH, "refresh", *_args(project, "--head", head))
    assert rc == 0, out
    return json.loads(out)


def test_a_newer_uncommitted_result_is_never_overwritten_by_a_rebind_line(unit):  # noqa: F811
    project, reviewed = unit
    _cascade(project, reviewed)
    _git(project, "add", "-A")
    _git(project, "checkout", "-q", "--orphan", "squashed")
    _git(project, "commit", "-qm", "squash")
    head = _git(project, "rev-parse", "HEAD")
    assert "record_command" not in _call_refresh(project, head)["spec"]
    record = next(project.rglob("reviews.json"))
    data = json.loads(record.read_text(encoding="utf-8"))
    data["reviews"]["spec"]["verdict"] = "reject"  # a newer result, not committed
    record.write_text(json.dumps(data), encoding="utf-8")
    spec = _call_refresh(project, head)["spec"]
    assert "record_command" not in spec and "differs from the committed" in spec["next_step"]


def _call_refresh(project, head):
    rc, out = _call(REFRESH, "refresh", *_args(project, "--head", head))
    assert rc == 0, out
    return json.loads(out)["reviews"]


def test_commit_works_from_a_relative_project_root(unit, monkeypatch):  # noqa: F811
    project, reviewed = unit
    _cascade(project, reviewed)
    _commit_proofs(project)
    monkeypatch.chdir(project.parent)
    rc, out = _call(REFRESH, "commit", "--project-root", project.name, "--run-id", RUN_ID, "--diff-lines", "40")
    assert rc == 0 and json.loads(out)["attested"] is True


def test_review_states_for_an_unsafe_run_id_are_all_missing(unit):  # noqa: F811
    from lib.review_attestation import review_states
    project, _ = unit
    states = review_states(project, "../x", _git(project, "rev-parse", "HEAD"))
    assert {v[0] for v in states.values()} == {"missing"}


def test_a_newer_unrecorded_reply_stops_the_rebind_line(unit):  # noqa: F811
    from lib.review_record_core import record_dir
    project, reviewed = unit
    _cascade(project, reviewed)
    _git(project, "add", "-A")
    _git(project, "checkout", "-q", "--orphan", "squashed")
    _git(project, "commit", "-qm", "squash")
    head = _git(project, "rev-parse", "HEAD")
    assert "record_command" not in _call_refresh(project, head)["spec"]
    reply = record_dir(project, RUN_ID) / "spec_review_reply.json"
    reply.write_text(json.dumps({"stage": "spec", "verdict": "REJECT"}), encoding="utf-8")
    spec = _call_refresh(project, head)["spec"]
    assert "record_command" not in spec and "reply" in spec["next_step"]


def test_a_malformed_record_is_an_error_line_not_a_traceback(unit):  # noqa: F811
    project, _ = unit
    record = next(project.rglob("reviews.json"))
    record.write_text(json.dumps({"reviews": ["x"]}), encoding="utf-8")
    _git(project, "add", "-A")
    _git(project, "commit", "-qm", "malformed")
    rc, out = _call(REFRESH, "refresh", *_args(project))
    assert rc == 1 and json.loads(out)["success"] is False


def test_a_reply_committed_after_the_record_stops_the_rebind_line(unit):  # noqa: F811
    from lib.review_record_core import record_dir
    project, reviewed = unit
    _cascade(project, reviewed)
    _git(project, "add", "-A")
    _git(project, "checkout", "-q", "--orphan", "squashed")
    _git(project, "commit", "-qm", "squash")
    (record_dir(project, RUN_ID) / "spec_review_reply.json").write_text('{"verdict": "REJECT"}', encoding="utf-8")
    _git(project, "commit", "-aqm", "a later reply, never recorded")
    spec = _call_refresh(project, _git(project, "rev-parse", "HEAD"))["spec"]
    assert "record_command" not in spec and "reply" in spec["next_step"]


def test_a_row_without_a_model_tier_gets_no_command(unit):  # noqa: F811
    from test_review_attestation import _record_passing_cascade
    project, reviewed = unit
    _record_passing_cascade(project, reviewed)
    _git(project, "add", "-A")
    _git(project, "checkout", "-q", "--orphan", "squashed")
    _git(project, "commit", "-qm", "squash")
    spec = _call_refresh(project, _git(project, "rev-parse", "HEAD"))["spec"]
    assert "record_command" not in spec and "model tier" in spec["next_step"]


def _squashed(project: Path) -> str:
    _git(project, "add", "-A")
    _git(project, "checkout", "-q", "--orphan", "squashed")
    _git(project, "commit", "-qm", "squash")
    return _git(project, "rev-parse", "HEAD")


def test_a_rejecting_reply_at_a_squash_gets_no_line(unit):  # noqa: F811
    from lib.review_record_core import record_dir
    project, reviewed = unit
    _cascade(project, reviewed)
    (record_dir(project, RUN_ID) / "spec_review_reply.json").write_text('{"verdict": "REJECT"}', encoding="utf-8")
    spec = _refresh_at(project, _squashed(project))["reviews"]["spec"]
    assert "record_command" not in spec and "does not say pass" in spec["next_step"]


def test_a_head_that_looks_like_an_option_is_refused(unit):  # noqa: F811
    project, _ = unit
    rc, out = _call(REFRESH, "refresh", *_args(project, "--head=--all"))
    assert rc == 1 and json.loads(out)["success"] is False


def test_a_stale_doubt_with_unchanged_code_is_rebound_through_the_report(unit):  # noqa: F811
    from lib.review_record_core import record_dir
    from test_review_attestation import _record
    project, reviewed = unit
    _cascade(project, reviewed)
    flags = ("--verdict", "pass", "--reviewed-commit", reviewed, "--model-tier", "opus")
    _record(project, "doubt", '{"doubts": [], "summary": "none"}', *flags, "--force")
    (record_dir(project, RUN_ID) / "doubt_review_reply.json").write_text(
        '{"doubts": [], "summary": "none"}', encoding="utf-8")
    doubt = _refresh_at(project, _squashed(project))["reviews"]["doubt"]
    assert doubt["state"] == "stale" and "record_command" not in doubt
    assert "keep the original PASS" in doubt["next_step"]

