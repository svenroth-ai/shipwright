"""The `record_review_pass.py` CLI against its acceptance criteria.

AC8 is the important one: a real run across all five types, driven from the
payload shapes the reviewers actually emit, produces a record the F11 gate
then PASSES. Unit-testing the pieces separately would not have caught a CLI
that writes a record the gate rejects — the two must be exercised together.
Also covers immutability (AC3), the marker dual-write (AC7) and dispositions
(AC2). Regression groups live in the two sibling files; the shared fixture
and reviewer payloads in `_review_cli_harness.py`."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _review_cli_harness import (  # noqa: E402
    NONBLOCKING_CODE_REPLY,
    SPEC_PASS_REPLY,
    DOUBT_REVIEWER_REPLY,
    EXTERNAL_REVIEW_OUTPUT,
    REASON,
    RUN_ID,
    SELF_REVIEW_REPLY,
    payload,
    pin_reply,
    make_project,
    run_tool,
)

_SHARED = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_SHARED / "scripts"))

from lib.review_payloads import CANONICAL_PAYLOAD_BASENAMES  # noqa: E402
from lib.review_record import record_path  # noqa: E402,F401
from lib.review_record_schema import REVIEW_TYPES  # noqa: E402
from tools.verifiers.review_record_check import check_review_record  # noqa: E402,F401


@pytest.mark.covers("FR-01.29/AC11")
def test_skill_payload_table_matches_the_recorder_contract():
    refs = _SHARED.parent / "plugins/shipwright-iterate/skills/iterate/references"
    doc = (refs / "iteration-reviews.md").read_text(encoding="utf-8")
    table = doc.split("| Pass | `--review-type` | `--from` | `--payload-file`", 1)[1].split("\n\n", 1)[0]
    rows = []
    for line in table.splitlines()[2:]:
        cells = [cell.strip() for cell in line.split("|", 5)]
        rows.append((cells[2].strip("`"), cells[4]))
    assert sorted(rows) == sorted(
        (review_type, f"`{CANONICAL_PAYLOAD_BASENAMES[review_type]}`"
         if review_type in CANONICAL_PAYLOAD_BASENAMES else "— (no payload file)")
        for review_type in REVIEW_TYPES
    )
    f11 = (refs / "F11.md").read_text(encoding="utf-8")
    assert ("--from spec-reviewer --payload-file .shipwright/planning/iterate/{run_id}/"
            + CANONICAL_PAYLOAD_BASENAMES["spec"]) in f11


@pytest.fixture
def project(tmp_path):
    return make_project(tmp_path)

# --- AC8: the whole path, CLI → gate ----------------------------------------


@pytest.mark.covers("FR-01.11/AC11")
def test_recording_every_type_makes_the_gate_pass(project, tmp_path):
    assert check_review_record(project, RUN_ID).ok is False  # nothing recorded yet

    code, _ = run_tool(project, "init")
    assert code == 0

    for args in (
        ["record", "--review-type", "self", "--status", "completed",
         "--from", "self-review",
         "--payload-file", payload(
             tmp_path, CANONICAL_PAYLOAD_BASENAMES["self"], SELF_REVIEW_REPLY)],
        ["record", "--review-type", "code", "--status", "completed", "--verdict", "pass",
         "--from", "code-reviewer",
         *pin_reply(project, payload(tmp_path, CANONICAL_PAYLOAD_BASENAMES["code"], NONBLOCKING_CODE_REPLY))],
        ["record", "--review-type", "doubt", "--status", "completed", "--verdict", "pass",
         "--from", "doubt-reviewer",
         *pin_reply(project, payload(tmp_path, CANONICAL_PAYLOAD_BASENAMES["doubt"], DOUBT_REVIEWER_REPLY))],
        ["record", "--review-type", "plan", "--status", "completed",
         "--from", "external-review-json", "--provider", "openrouter",
         "--marker-status", "completed",
         "--payload-file", payload(
             tmp_path, CANONICAL_PAYLOAD_BASENAMES["plan"], EXTERNAL_REVIEW_OUTPUT)],
        ["record", "--review-type", "external_code", "--status", "not_applicable",
         "--disposition", REASON, "--reason-code", "config-disabled"],
        # Stage 1 of the cascade. `code` is recorded completed above, and the
        # gate now requires the HARD-GATE that must precede it to have passed —
        # a completed Stage 2 with no completed Stage 1 describes a cascade that
        # skipped its own first gate.
        ["record", "--review-type", "spec", "--status", "completed", "--verdict", "pass",
         "--from", "spec-reviewer",
         *pin_reply(project, payload(tmp_path, CANONICAL_PAYLOAD_BASENAMES["spec"], SPEC_PASS_REPLY))],
        ["record", "--review-type", "plan_internal", "--status", "not_applicable",
         "--disposition", REASON, "--reason-code", "complexity-below-threshold"],
        ["record", "--review-type", "architecture_internal", "--status", "not_applicable",
         "--disposition", REASON, "--reason-code", "complexity-below-threshold"],
    ):
        code, output = run_tool(project, *args)
        assert code == 0, output

    result = check_review_record(project, RUN_ID)
    assert result.ok, result.detail

    record = json.loads(record_path(project, RUN_ID).read_text(encoding="utf-8"))
    reviews = record["reviews"]
    # `spec` is an ordinary review key since the promotion; the retired `gates`
    # seam is not written at all any more.
    assert reviews["spec"]["status"] == "completed"
    assert "gates" not in record
    assert reviews["code"]["findings"][0]["severity"] == "low"
    assert reviews["code"]["findings"][0]["source"] == "code-reviewer"
    assert reviews["doubt"]["findings"][0]["category"] == "reversibility"
    assert reviews["self"]["findings_count"] == 1, "only the failed item is a finding"
    assert reviews["plan"]["findings_count"] == 2, "both provider legs are merged"
    assert reviews["external_code"]["status"] == "not_applicable"


# --- AC7: marker dual-write -------------------------------------------------


def test_a_plan_record_dual_writes_the_legacy_marker(project, tmp_path):
    run_tool(project, "init")
    code, output = run_tool(
        project, "record", "--review-type", "plan", "--status", "completed",
        "--from", "external-review-json", "--marker-status", "completed",
        "--payload-file", payload(
            tmp_path, CANONICAL_PAYLOAD_BASENAMES["plan"], EXTERNAL_REVIEW_OUTPUT),
    )
    assert code == 0, output

    planning = project / ".shipwright" / "planning" / "iterate"
    shared_marker = planning / "external_review_state.json"
    run_scoped_marker = planning / RUN_ID / "external_review_state.json"

    assert shared_marker.exists(), "the historic shared path must keep working"
    assert run_scoped_marker.exists(), "the run-scoped copy is what the Mission view reads"
    assert json.loads(shared_marker.read_text(encoding="utf-8"))["status"] == "completed"
    assert json.loads(run_scoped_marker.read_text(encoding="utf-8"))["findings_count"] == 2
    marker = json.loads(run_scoped_marker.read_text(encoding="utf-8"))
    assert marker["marker_schema"] == 4
    assert marker["verdicts"] == {"glm": "approve", "openai": "revise"}
    assert marker["contradiction"]["requires_resolution"] is False

    record = json.loads(record_path(project, RUN_ID).read_text(encoding="utf-8"))
    assert record["reviews"]["plan"]["verdicts"] == marker["verdicts"]


@pytest.mark.covers("FR-01.11/AC11")
def test_a_marker_is_not_written_for_an_internal_type(project, tmp_path):
    run_tool(project, "init")
    code, _ = run_tool(
        project, "record", "--review-type", "code", "--status", "completed", "--verdict", "pass",
        "--from", "code-reviewer", "--marker-status", "completed",
        "--payload-file", payload(tmp_path, CANONICAL_PAYLOAD_BASENAMES["code"], NONBLOCKING_CODE_REPLY),
    )
    assert code == 2, "internal passes have no legacy marker — this is a usage error"


# --- AC3: immutability ------------------------------------------------------


@pytest.mark.covers("FR-01.11/AC13")
def test_re_recording_a_terminal_type_exits_3(project, tmp_path):
    run_tool(project, "init")
    run_tool(project, "record", "--review-type", "code", "--status", "completed", "--verdict", "pass",
             "--from", "code-reviewer",
             *pin_reply(project, payload(tmp_path, CANONICAL_PAYLOAD_BASENAMES["code"], NONBLOCKING_CODE_REPLY)))
    before = record_path(project, RUN_ID).read_bytes()

    code, output = run_tool(project, "record", "--review-type", "code",
                            "--status", "not_run", "--disposition", REASON)

    assert code == 3, output
    assert json.loads(output)["error"] == "immutable"
    assert record_path(project, RUN_ID).read_bytes() == before


@pytest.mark.covers("FR-01.11/AC13")
def test_force_overrides_immutability(project, tmp_path):
    run_tool(project, "init")
    run_tool(project, "record", "--review-type", "code", "--status", "completed", "--verdict", "pass",
             "--from", "code-reviewer",
             *pin_reply(project, payload(tmp_path, CANONICAL_PAYLOAD_BASENAMES["code"], NONBLOCKING_CODE_REPLY)))

    code, output = run_tool(project, "record", "--review-type", "code",
                            "--status", "not_run", "--disposition", REASON, "--force")

    assert code == 0, output


# --- AC2 / AC10: dispositions and the escape hatch --------------------------


def test_a_generic_disposition_is_rejected(project):
    run_tool(project, "init")
    code, output = run_tool(project, "record", "--review-type", "doubt",
                            "--status", "not_run", "--disposition", "skipped")
    assert code == 2
    assert "disposition" in output


def test_close_missing_closes_every_outstanding_type(project):
    """AC10 — a run past its review phases is one command from a COMPLETE record.
    NARROWED at medium+ by the code-review floor: writing the record no longer
    greens the gate — see `test_record_review_pass_cli_floor.py`."""
    assert check_review_record(project, RUN_ID).ok is False
    code, output = run_tool(project, "close-missing", "--status", "not_run",
                            "--disposition", "predates the per-run review record")
    assert code == 0, output
    assert set(json.loads(output)["closed"]) == {
        "self", "plan", "code", "doubt", "external_code", "spec", "plan_internal",
        "architecture_internal"}
    assert check_review_record(project, RUN_ID).detail.count("unanswered") == 0


@pytest.mark.covers("FR-01.11/AC13")
def test_close_missing_leaves_already_recorded_types_alone(project, tmp_path):
    run_tool(project, "init")
    run_tool(project, "record", "--review-type", "code", "--status", "completed", "--verdict", "pass",
             "--from", "code-reviewer",
             *pin_reply(project, payload(tmp_path, CANONICAL_PAYLOAD_BASENAMES["code"], NONBLOCKING_CODE_REPLY)))

    code, output = run_tool(project, "close-missing", "--status", "not_run",
                            "--disposition", "predates the per-run review record")

    assert code == 0
    assert "code" not in json.loads(output)["closed"]
    record = json.loads(record_path(project, RUN_ID).read_text(encoding="utf-8"))
    assert record["reviews"]["code"]["status"] == "completed"
    assert record["reviews"]["code"]["findings_count"] == 1


def test_close_missing_refuses_to_assert_completed_in_bulk(project):
    code, output = run_tool(project, "close-missing", "--status", "completed",
                            "--disposition", "everything was definitely reviewed")
    assert code == 2
    assert "cannot be asserted in bulk" in output
