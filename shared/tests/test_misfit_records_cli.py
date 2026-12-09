"""The recording CLI for tag-misfit verdicts and operator records (unit S1a): round trip into the gate reader."""

from __future__ import annotations

import json

import pytest

from lib.misfit_records import parse_records
from tools import record_misfit_pass

SHA = "a" * 40
T1 = "tests/test_mod.py::test_one"


def _init_run(root, run_id, row):
    from lib.review_record_core import new_record, write_record
    record = new_record(run_id)
    record["reviews"]["code"] = {**record["reviews"]["code"], **row}
    write_record(root, run_id, record)


@pytest.mark.covers("FR-01.11/AC148")
def test_recording_cli_round_trips_into_the_gate_reader(tmp_path, capsys):
    root, run = str(tmp_path), "iterate-2026-12-09-x"
    _init_run(tmp_path, run, {"status": "completed", "verdict": "pass", "recorded_by": "code-reviewer",
                              "reviewed_commit": SHA, "findings": [], "findings_count": 0})
    line = f"{T1}::FR-01.02"
    assert record_misfit_pass.main(["verdict", "--project-root", root, "--run-id", run, "--entry", f"{line}=accept"]) == 0
    assert record_misfit_pass.main(["verdict", "--project-root", root, "--run-id", run, "--entry", f"{line}=refuse"]) == 1
    assert record_misfit_pass.main(["operator", "--project-root", root, "--run-id", run, "--reviewed-commit", SHA,
                                    "--decision", "lost-link-share=change"]) == 0
    assert record_misfit_pass.main(["verdict", "--project-root", root, "--run-id", run, "--entry", "bad"]) == 2
    out = capsys.readouterr().out
    assert '"success": true' in out
    path = next(tmp_path.rglob("reviews.json"))
    recs = parse_records(json.loads(path.read_text(encoding="utf-8")), lambda s: None)
    assert recs.verdicts == {line: "accept"} and recs.operator == {("lost-link-share", "change")} and not recs.problems


@pytest.mark.covers("FR-01.11/AC148")
def test_verdict_cli_needs_a_recorded_code_pass(tmp_path):
    from lib.review_record_core import new_record, write_record
    write_record(tmp_path, "r-1", new_record("r-1"))
    assert record_misfit_pass.main(["verdict", "--project-root", str(tmp_path), "--run-id", "r-1",
                                    "--entry", f"{T1}::FR-01.02=accept"]) == 1


@pytest.mark.covers("FR-01.11/AC148")
def test_operator_cli_reports_decisions_it_supersedes(tmp_path, capsys):
    from lib.review_record_core import new_record, write_record
    write_record(tmp_path, "r-2", new_record("r-2"))
    base = ["operator", "--project-root", str(tmp_path), "--run-id", "r-2", "--decision"]
    assert record_misfit_pass.main([*base, "lost-link-share=change", "--reviewed-commit", SHA]) == 0
    capsys.readouterr()
    assert record_misfit_pass.main([*base, "lost-link-share=change", "--reviewed-commit", "b" * 40]) == 0
    out = json.loads(capsys.readouterr().out)
    assert [i["scope"] for i in out["superseded"]] == ["change"]


@pytest.mark.covers("FR-01.11/AC148")
def test_verdict_cli_refuses_two_different_verdicts_for_one_line_in_one_call(tmp_path, capsys):
    from lib.review_record_core import new_record, write_record
    write_record(tmp_path, "r-3", new_record("r-3"))
    line = f"{T1}::FR-01.02"
    args = ["verdict", "--project-root", str(tmp_path), "--run-id", "r-3"]
    assert record_misfit_pass.main([*args, "--entry", f"{line}=accept", "--entry", f"{line}=refuse"]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "conflict"  # not code_row_missing
