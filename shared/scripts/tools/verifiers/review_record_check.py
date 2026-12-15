"""F11 gate: every review type must have answered for itself.

**The rule is deliberately uniform — no review type may still be ``pending``.**

It would have been possible to re-encode the phase matrix here (self always,
code at medium+, doubt only on a non-trivial surface, …) and check each type
against the complexity it applies at. That was rejected: the matrix lives in the
iterate SKILL, it changes, and a second copy inside a verifier is a copy that
silently goes stale. Instead the gate demands an *active declaration* — a pass
that did not run is recorded as ``not_run`` / ``not_applicable`` with a
disposition naming the rule. Same coverage, nothing to drift.

A run can no longer close every type ``not_run`` and pass: ``self`` must be
completed at every complexity, and every skipped pass names a closed-vocabulary
``reason_code`` (``review_record_closure``). A prompt-driven lifecycle still
cannot prove who decided to skip a pass; what IS enforced is that the skip is
written down, attributed, and coded — a reviewable claim in the diff.

Enforced at EVERY complexity — trivial too, where the passes the run did not
perform close with the one default code ``trivial-auto``. Fails closed on a
missing, unreadable, or schema-invalid record — an integrity fault must never
present as a clean review history.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parents[2]
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.iterate_entry import find_entry_by_run_id  # noqa: E402
from lib.review_record import (  # noqa: E402
    RECORDABLE_TYPES,
    ReviewRecordError,
    entry_for,
    is_safe_run_id,
    pending_types,
    read_record,
    record_path,
)

from lib.review_proof import native_delivery_problem  # noqa: E402
from lib.review_rounds import NATIVE_REVIEWERS, is_evidenced_pass, is_rejection  # noqa: E402

from .common import CheckResult, Severity  # noqa: E402
from .git_blob_read import GitReadError, committed_bytes_reader  # noqa: E402
from .git_helpers import _run_git, git_context  # noqa: E402
# The substance predicates — "does this answer mean what it says" — live next door.
from .review_record_floor import (  # noqa: E402
    CHECK_NAME,
    code_review_floor,
    stage_one_precedes_stage_two,
    substitution_note,
)
from .review_record_model_tier import model_tier_note  # noqa: E402
from .review_record_closure import reason_codes_closed, self_review_recorded  # noqa: E402
from .review_record_unavailable import unavailable_evidence, unavailable_note  # noqa: E402


def _safe_model_tier_note(record: dict, project_root: Path) -> str:
    """``model_tier_note`` is advisory — it must never be able to take the
    whole F11 verifier down. This is the second line of defense (the first
    is `model_tier_note`'s own input validation); anything unanticipated
    here still degrades to "no note" rather than an uncaught exception
    reaching `run_all_checks`'s unguarded list literal."""
    try:
        return model_tier_note(record, project_root)
    except Exception as exc:  # noqa: BLE001 — advisory path, must never raise
        sys.stderr.write(f"warning: model-tier floor note failed ({exc}); omitting\n")
        return ""

#: Complexities the gate applies at — every one. A trivial run is no longer
#: waved through for lacking a record: it records ``self`` and closes the rest
#: with ``trivial-auto``.
ENFORCED_COMPLEXITIES = ("trivial", "small", "medium", "large")

_TOOL = "shared/scripts/tools/record_review_pass.py"


def _remediation(run_id: str, outstanding: list[str]) -> str:
    return (
        f"close each outstanding type — for a pass that ran: "
        f"`uv run {_TOOL} record --run-id {run_id} --review-type <type> "
        f"--status completed --from <adapter> --payload-file <reply>`; "
        f"for one that did not: `--status not_run|not_applicable --reason-code "
        f"<code>` (closed vocabulary, lib/reason_codes.py). To close all "
        f"{len(outstanding)} at once: `uv run {_TOOL} close-missing --run-id "
        f"{run_id} --status not_run|not_applicable --reason-code <code>` "
        "(`trivial-auto` at trivial only, after `self` is recorded). "
        "NOTE at medium+: closing BOTH `code` and `external_code` without "
        "having run either does not satisfy the gate — one of the two must "
        "actually have happened. "
        "A `code` row still outstanding HERE means the Step-8 cascade never "
        "ran. If the only obstacle is a session policy gating subagents, that "
        "is NOT a blocker — it is conditional and one sentence from the "
        "operator lifts it. Ask now rather than closing the row; see "
        "`iteration-reviews.md` → \"When the internal reviewer cannot run\" "
        "step 0 for the four things that ARE blockers."
    )


def check_review_record(project_root: Path, run_id: str, commit_hash: str = "") -> CheckResult:
    """Verify the run's review record exists and has no unanswered type."""
    entry = find_entry_by_run_id(project_root, run_id)
    if entry is None:
        # NOT skipped. The complexity comes from this entry, so without it the
        # gate does not know what to enforce — and "I could not tell" is a
        # different answer from "not applicable". At F11 the entry always
        # exists, because F5c is mandatory and has already run; its absence
        # means F5c did not, which is a finding rather than an exemption.
        return CheckResult(
            CHECK_NAME, False,
            f"no iterate entry for {run_id} in .shipwright/agent_docs/iterates/ "
            "— F5c did not run, so this gate cannot resolve the run's "
            "complexity and must not report itself as not-applicable. Run F5c "
            "(`append_iterate_entry.py`) first",
        )
    complexity = str(entry.get("complexity", "")).lower()
    if complexity not in ENFORCED_COMPLEXITIES:
        # Unreachable for a real entry (F5c validates the four values).
        return CheckResult(
            CHECK_NAME, True, f"skipped (complexity={complexity or 'unknown'})",
            severity=Severity.SKIPPED.value,
        )

    try:
        record = read_record(project_root, run_id)
    except ReviewRecordError as exc:
        # `record_path` itself rejects an unsafe run_id, so it cannot be used
        # unguarded to build this message — the failure branch would raise the
        # very error it is reporting.
        where = str(record_path(project_root, run_id)) if is_safe_run_id(run_id) else "the record"
        return CheckResult(
            CHECK_NAME, False,
            f"the review record is unreadable or schema-invalid ({exc}) — a "
            "corrupt record must never be read as a clean review history. "
            f"Repair or delete {where} and re-record each pass with {_TOOL}.",
        )

    if record is None:
        return CheckResult(
            CHECK_NAME, False,
            f"no review record for {run_id} — the reviews of this run left no "
            "machine-readable trace, so the Mission view cannot tell 'not run' "
            f"from 'not recorded'. Run `uv run {_TOOL} init --run-id {run_id}`, "
            f"then {_remediation(run_id, list(RECORDABLE_TYPES))}",
        )

    outstanding = pending_types(record)
    if outstanding:
        return CheckResult(
            CHECK_NAME, False,
            f"{len(outstanding)} review type(s) still unanswered: "
            f"{', '.join(outstanding)} — {_remediation(run_id, outstanding)}",
        )

    closure = (self_review_recorded(record, run_id, complexity, entry) or reason_codes_closed(record, complexity, run_id)
               or unavailable_evidence(project_root, record, run_id, commit_hash))
    if closure is not None:
        return closure

    floor = code_review_floor(record, complexity, run_id, entry)
    if floor is not None:
        return floor

    stage1 = stage_one_precedes_stage_two(record, run_id)
    if stage1 is not None:
        return stage1

    for review_type in NATIVE_REVIEWERS:
        row = entry_for(record, review_type)
        if is_rejection(row):
            return CheckResult(CHECK_NAME, False, f"`{review_type}` rejected the change; record a new evidenced round on the fix.")
        if row.get("status") == "completed" and not is_evidenced_pass(row):
            return CheckResult(CHECK_NAME, False, f"`{review_type}` is completed without an evidenced PASS; record the reviewer's reply and verdict.")

    committed = _committed_check(project_root, run_id, commit_hash, record)
    if committed is not None:
        return committed

    return CheckResult(
        CHECK_NAME, True,
        "every review pass is recorded" + unavailable_note(record) + substitution_note(record, complexity)
        + _safe_model_tier_note(record, project_root),
    )


def _committed_check(project_root: Path, run_id: str, commit_hash: str, record: dict) -> CheckResult | None:
    """Verify the review record and the active PASS replies that actually ship."""
    if not commit_hash or git_context(project_root) == "not_git":
        return None  # no Git delivery to attest
    rel = f".shipwright/planning/iterate/{run_id}/reviews.json"
    read = committed_bytes_reader(project_root, commit_hash)
    try:
        content = read(rel)
        if content is None and _run_git(project_root, "ls-files", "--error-unmatch", rel)[0] != 0:
            return None  # untracked by policy and never committed: the working copy is all there is
        if content is None:
            return CheckResult(CHECK_NAME, False, f"{rel} is NOT in commit {commit_hash[:8]}. Stage and commit it.")
        if json.loads(content) != record:
            return CheckResult(CHECK_NAME, False, f"{rel} in commit {commit_hash[:8]} differs from the verified record.")
    except (GitReadError, ValueError) as exc:
        return CheckResult(CHECK_NAME, False, f"Cannot verify the committed review record: {exc}")
    problem = native_delivery_problem(project_root, rel, commit_hash, record, read)
    return CheckResult(CHECK_NAME, False, problem) if problem else None
