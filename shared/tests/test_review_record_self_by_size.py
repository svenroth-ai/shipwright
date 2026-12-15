"""The Self-Review is mandatory at trivial and small only (harness audit 2026-12-08, F10).

From medium upwards ``self`` may close ``not_applicable`` with
``independent-review-follows`` — and only beside an independent code review that
really is on the record. Composition: the record written to disk is read by the
F11 gate, the Stop-guard hint and the timing backstop.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from hooks.mark_implementation_span import _matches_self_review_completion  # noqa: E402
from lib.iterate_stop_guard import next_phase_hint  # noqa: E402
from lib.review_record import REVIEW_TYPES, make_entry, new_record, upsert_review, write_record  # noqa: E402
from tools.verifiers.review_record_check import check_review_record  # noqa: E402
from tools.verifiers.review_record_closure import self_review_recorded  # noqa: E402

RUN = "iterate-2026-12-08-self-by-size"
CODE = "independent-review-follows"
WHY = "the phase matrix does not run this pass here"


def _iterate_entry(root: Path, complexity: str) -> None:
    d = root / ".shipwright" / "agent_docs" / "iterates"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{RUN}.json").write_text(json.dumps({
        "run_id": RUN, "type": "change", "complexity": complexity, "branch": "iterate/x",
        "tests_passed": True, "date": "2026-12-08T00:00:00+00:00",
    }), encoding="utf-8")


def _skipped(review_type: str, code: str, status: str = "not_applicable") -> dict:
    entry = make_entry(review_type, status, disposition=WHY)
    entry["reason_code"] = code
    return entry


def _write(root: Path, *, reviewed: tuple[str, ...] = ("spec", "code"),
           overrides: tuple[dict, ...] = ()) -> None:
    record = new_record(RUN)
    for review_type in REVIEW_TYPES:
        if review_type == "self":
            entry = _skipped("self", CODE)
        elif review_type in reviewed:
            entry = make_entry(review_type, "completed", recorded_by="code-reviewer")
            if review_type in {"spec", "code", "doubt"}:
                entry.update(verdict="pass", payload_sha256="a" * 64)
        else:
            entry = _skipped(review_type, "diff-below-threshold")
        record = upsert_review(record, entry, force=True)
    for entry in overrides:
        record = upsert_review(record, entry, force=True)
    write_record(root, RUN, record)


@pytest.mark.covers("FR-01.11/AC142")
@pytest.mark.parametrize("complexity", ["medium", "large"])
def test_medium_and_up_need_no_self_review(tmp_path, complexity):
    _iterate_entry(tmp_path, complexity)
    _write(tmp_path)
    result = check_review_record(tmp_path, RUN)
    assert result.ok, result.detail


@pytest.mark.covers("FR-01.11/AC142")
@pytest.mark.parametrize("complexity", ["trivial", "small"])
def test_trivial_and_small_still_require_it(tmp_path, complexity):
    _iterate_entry(tmp_path, complexity)
    _write(tmp_path)
    result = check_review_record(tmp_path, RUN)
    assert not result.ok
    assert "`self`" in result.detail


@pytest.mark.covers("FR-01.11/AC142")
def test_the_exemption_needs_an_independent_code_review(tmp_path):
    _iterate_entry(tmp_path, "medium")
    _write(tmp_path, reviewed=())
    result = check_review_record(tmp_path, RUN)
    assert not result.ok
    assert "did not happen" in result.detail


@pytest.mark.covers("FR-01.11/AC142")
def test_an_external_code_review_carries_the_exemption(tmp_path):
    _iterate_entry(tmp_path, "medium")
    _write(tmp_path, reviewed=("external_code",))
    result = check_review_record(tmp_path, RUN)
    assert result.ok, result.detail


@pytest.mark.covers("FR-01.11/AC142")
@pytest.mark.parametrize("branch,accepted", [("iterate/campaign-demo--U1", True), ("iterate/x", False)])
def test_a_delegated_code_review_carries_it_in_a_campaign_only(branch, accepted):
    record = new_record(RUN)
    for entry in (
        _skipped("self", CODE),
        _skipped("code", "delegated-to-orchestrator", "not_run"),
        _skipped("external_code", "unavailable", "not_run"),
    ):
        record = upsert_review(record, entry, force=True)
    result = self_review_recorded(record, RUN, "medium", {"branch": branch})
    assert (result is None) is accepted


@pytest.mark.covers("FR-01.11/AC142")
def test_the_code_closes_no_other_review(tmp_path):
    _iterate_entry(tmp_path, "medium")
    _write(tmp_path, overrides=(_skipped("doubt", CODE),))
    result = check_review_record(tmp_path, RUN)
    assert not result.ok
    assert "`self` only" in result.detail


@pytest.mark.covers("FR-01.11/AC142")
def test_another_skip_reason_does_not_pass_for_self(tmp_path):
    _iterate_entry(tmp_path, "medium")
    _write(tmp_path, overrides=(_skipped("self", "user-opt-out", "not_run"),))
    assert not check_review_record(tmp_path, RUN).ok


@pytest.mark.covers("FR-01.11/AC142")
def test_stop_guard_reads_the_closed_self_row_as_build_done(tmp_path):
    _write(tmp_path)
    assert "Step 7" not in next_phase_hint(tmp_path, RUN, "iterate/x")


@pytest.mark.covers("FR-01.11/AC142")
@pytest.mark.parametrize("tail,expected", [
    (f"--status not_applicable --reason-code {CODE}", True),
    (f"--status=not_applicable --reason-code={CODE}", True),
    ("--status not_applicable --reason-code trivial-auto", False),
    ("--status completed --from self-review", True),
])
def test_timing_backstop_sees_both_ways_of_writing_the_row(tail, expected):
    command = f"uv run record_review_pass.py record --run-id {RUN} --review-type self {tail}"
    assert _matches_self_review_completion(command) is expected
