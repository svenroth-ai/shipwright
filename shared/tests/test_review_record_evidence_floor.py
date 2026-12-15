"""AC-2 / AC-3 / AC-4 at the gate — "completed" is not the same claim as "happened".

`_code_review_floor` used to accept `status == "completed"` on `code` or
`external_code` with nothing else on the row. Recording a pass with `--from`
omitted defaults to the `none` adapter, `build_findings` returns `[]`, and the
row lands as `findings_count 0 / provider null / raw_excerpt null /
recorded_by "none"` — byte-indistinguishable from a line nobody earned.
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from lib.review_record import (  # noqa: E402
    REVIEW_TYPES,
    STATUS_COMPLETED,
    make_entry,
    new_record,
    upsert_review,
    write_record,
)
from tools.verifiers.review_record_check import check_review_record  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _review_background_row import background_row  # noqa: E402

RUN = "iterate-2026-07-28-floor"
WHY = "operator declined the subagent cascade for this session, per Step 8"


def _entry(root: Path, complexity: str = "medium") -> None:
    d = root / ".shipwright" / "agent_docs" / "iterates"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{RUN}.json").write_text(json.dumps({
        "run_id": RUN, "type": "bug", "complexity": complexity,
        "branch": "iterate/x", "tests_passed": True,
        "date": "2026-07-28T00:00:00+00:00",
    }), encoding="utf-8")


def _record(root: Path, **overrides):
    """Every type closed; `overrides` replaces individual entries."""
    record = new_record(RUN)
    for review_type in REVIEW_TYPES:
        # `spec` is set explicitly below; without this skip it would be written
        # twice — closed `not_run` here, then force-overwritten `completed`.
        if review_type not in overrides and review_type != "spec":
            record = upsert_review(record, background_row(review_type, WHY), force=True)
    # No `force`: after the loop skip above this row is still `pending`, so the
    # normal path applies. Dropping it deliberately — a `force` that is not
    # needed hides the day it becomes needed.
    spec = make_entry("spec", STATUS_COMPLETED, recorded_by="spec-reviewer")
    record = upsert_review(record, {**spec, "verdict": "pass", "payload_sha256": "a" * 64})
    for review_type, entry in overrides.items():
        record = upsert_review(record, entry, force=True)
    write_record(root, RUN, record)
    return record


# --- AC-2: the floor demands evidence ---------------------------------------

def test_an_evidence_free_completed_row_does_not_satisfy_the_floor(tmp_path):
    _entry(tmp_path)
    _record(tmp_path, external_code=make_entry(
        "external_code", STATUS_COMPLETED, recorded_by="none"))

    result = check_review_record(tmp_path, RUN)

    assert result.is_failure, "a row with no provider, no excerpt and no findings passed"
    assert "evidence" in result.detail.lower()


def test_blank_metadata_is_not_evidence(tmp_path):
    """openai #6 — whitespace must not launder a fabricated row."""
    _entry(tmp_path)
    _record(tmp_path, external_code=make_entry(
        "external_code", STATUS_COMPLETED, provider="   ", raw_excerpt="\n\t",
        recorded_by="  "))

    assert check_review_record(tmp_path, RUN).is_failure


def test_a_provider_is_evidence(tmp_path):
    _entry(tmp_path)
    _record(tmp_path, external_code=make_entry(
        "external_code", STATUS_COMPLETED, provider="openrouter",
        recorded_by="external-review"))

    assert check_review_record(tmp_path, RUN).ok is True


@pytest.mark.covers("FR-01.11/AC11")
def test_a_clean_internal_review_with_zero_findings_still_passes(tmp_path):
    """A validated reply with an empty findings array is still evidence."""
    _entry(tmp_path)
    row = make_entry("code", STATUS_COMPLETED, findings=[], recorded_by="code-reviewer")
    _record(tmp_path, code={**row, "verdict": "pass", "payload_sha256": "a" * 64})

    assert check_review_record(tmp_path, RUN).ok is True


@pytest.mark.covers("FR-01.11/AC11")
def test_findings_alone_are_not_an_internal_pass(tmp_path):
    _entry(tmp_path)
    _record(tmp_path, code=make_entry(
        "code", STATUS_COMPLETED, recorded_by="none",
        findings=[{"finding": "a real one", "severity": "low"}]))

    outcome = check_review_record(tmp_path, RUN)
    assert not outcome.ok and "without an evidenced PASS" in outcome.detail


def test_small_complexity_has_no_floor(tmp_path):
    _entry(tmp_path, complexity="small")
    _record(tmp_path, code=background_row("code", WHY))

    assert check_review_record(tmp_path, RUN).ok is True


# --- AC-4: Stage 2 cannot have run without Stage 1 --------------------------

def test_a_completed_code_row_without_a_completed_spec_row_fails(tmp_path):
    _entry(tmp_path)
    record = _record(tmp_path, code=make_entry(
        "code", STATUS_COMPLETED, recorded_by="code-reviewer"))
    record = upsert_review(record, background_row("spec", WHY), force=True)
    write_record(tmp_path, RUN, record)

    result = check_review_record(tmp_path, RUN)

    assert result.is_failure
    assert "spec" in result.detail and "Stage 1" in result.detail


def test_external_code_is_outside_the_stage_1_invariant(tmp_path):
    """openai #4 — spec-compliance is deliberately NOT cascaded to external
    providers, so requiring `spec` there would block the documented route."""
    _entry(tmp_path)
    record = _record(tmp_path, external_code=make_entry(
        "external_code", STATUS_COMPLETED, provider="openrouter"))
    record = upsert_review(record, background_row(
        "spec", "Stage 1 is not cascaded to external providers"), force=True)
    write_record(tmp_path, RUN, record)

    assert check_review_record(tmp_path, RUN).ok is True


def test_an_unanswered_spec_row_blocks_like_any_other_type(tmp_path):
    """`spec` is the ONE type where "present but pending" and "absent" are both
    schema-valid — `validate_record` permanently tolerates its absence so
    pre-promotion records stay readable. That makes `pending_types` the sole
    enforcement that a live run cannot dodge the Stage-1 row, and this is the
    only gate-level test of it.

    Two traps this guards against, both hit once:

    * the loop must SKIP `spec`. When `spec` joined `REVIEW_TYPES` a blanket
      `for review_type in REVIEW_TYPES` started closing the very row the test
      leaves open, and the test went vacuous (Stage-2 code review).
    * asserting on `"spec"` alone is not enough. With every row `not_run` the
      run falls through to `code_review_floor`, whose message contains the
      literal `spec-reviewer` — so the substring matches a DIFFERENT failure.
      Assert the pending branch's own wording.
    """
    _entry(tmp_path)
    record = new_record(RUN)
    for review_type in REVIEW_TYPES:
        if review_type == "spec":
            continue          # the subject: left genuinely unanswered
        record = upsert_review(record, background_row(review_type, WHY), force=True)
    write_record(tmp_path, RUN, record)

    result = check_review_record(tmp_path, RUN)

    assert result.is_failure
    assert "still unanswered" in result.detail, (
        "must fail on the PENDING branch, not on the code-review floor"
    )
    assert "spec" in result.detail


# --- AC-3: a missing F5c entry fails, it does not skip ----------------------

def test_a_missing_iterate_entry_fails_instead_of_skipping(tmp_path):
    _record(tmp_path, code=make_entry("code", STATUS_COMPLETED,
                                      recorded_by="code-reviewer"))

    result = check_review_record(tmp_path, RUN)

    assert result.is_failure, "no F5c entry must not read as 'not applicable'"
    assert "F5c" in result.detail


@pytest.mark.covers("FR-01.11")
def test_trivial_complexity_no_longer_skips(tmp_path):
    """U3: a trivial run with no record is a finding, not an exemption."""
    _entry(tmp_path, complexity="trivial")

    result = check_review_record(tmp_path, RUN)

    assert result.is_failure and "no review record" in result.detail


def test_the_stage_1_remediation_command_actually_parses(tmp_path):
    """A gate that blocks with a broken way forward is a trap.

    Round 1 of this test regexed the ``--from`` token only, so it green-lit a command
    that argparse rejects for a DIFFERENT missing flag: the message advertised
    `--from spec-reviewer` (not an adapter) and then, once that was fixed, still
    omitted the REQUIRED `--run-id`. Two rounds, same trap, because the test
    checked one token instead of running the parser (Stage-2 code review).

    So the command is now extracted from the message and fed to the real
    `record_review_pass._parse_args`. Nothing about it can drift silently.
    """
    import re
    import shlex

    from tools.record_review_pass import _parse_args
    from tools.verifiers.review_record_floor import stage_one_precedes_stage_two

    record = new_record(RUN)
    record = upsert_review(record, make_entry(
        "code", STATUS_COMPLETED, recorded_by="code-reviewer"), force=True)
    detail = stage_one_precedes_stage_two(record, RUN).detail

    command = re.search(r"`([^`]*record --run-id[^`]*)`", detail)
    assert command, f"the remediation must quote a runnable command: {detail}"
    tokens = shlex.split(command.group(1))
    tokens = tokens[tokens.index("record"):]
    # Drop each `--flag <placeholder>` pair whole; dropping the placeholder
    # alone would leave the flag dangling and fail for the wrong reason.
    argv, skip = [], False
    for token in tokens:
        if skip:
            skip = False
            continue
        if token.startswith("<") and token.endswith(">"):
            argv.pop()
            continue
        if token.startswith("--") and token in ("--payload-file",):
            skip = True
            continue
        argv.append(token)

    args = _parse_args(argv)          # raises SystemExit if the CLI rejects it
    assert args.review_type == "spec"
    assert args.status == STATUS_COMPLETED
    assert args.run_id == RUN


def test_a_completed_spec_row_without_evidence_does_not_satisfy_stage_1(tmp_path):
    """The HARD-GATE is held to the bar it exists to impose.

    `--status completed` with `--from` omitted produces the same empty shape
    AC-2 rejects for `code`. Accepting it for `spec` would make the one row this
    change exists to render provable the one row that can still be merely
    asserted (Stage-2 code review).
    """
    from tools.verifiers.review_record_floor import stage_one_precedes_stage_two

    record = new_record(RUN)
    record = upsert_review(record, make_entry(
        "code", STATUS_COMPLETED, recorded_by="code-reviewer"), force=True)
    record = upsert_review(record, make_entry(
        "spec", STATUS_COMPLETED, recorded_by="none"), force=True)

    result = stage_one_precedes_stage_two(record, RUN)

    assert result is not None and result.is_failure
    assert "no evidence" in result.detail


def test_an_evidenced_spec_row_satisfies_stage_1(tmp_path):
    from tools.verifiers.review_record_floor import stage_one_precedes_stage_two

    record = new_record(RUN)
    record = upsert_review(record, make_entry(
        "code", STATUS_COMPLETED, recorded_by="code-reviewer"), force=True)
    record = upsert_review(record, make_entry(
        "spec", STATUS_COMPLETED, recorded_by="spec-reviewer"), force=True)

    assert stage_one_precedes_stage_two(record, RUN) is None
