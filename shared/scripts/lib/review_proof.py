"""The same pinned reviewer proof is required by delivery and campaign reuse."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from .campaign_review_candidates import prior_candidate_problem
from .campaign_review_rechecks import KEY, blocker, evaluate
from .review_payloads import CANONICAL_PAYLOAD_BASENAMES, ReviewFindingsError, round_evidence_from_text
from .review_record_core import entry_for
from .review_rounds import NATIVE_REVIEWERS, commit_descends, is_evidenced_pass, is_rejection, preserve_approved_fix
from .review_subject import ReviewSubjectError, campaign_scope_at, subject_changes


def committed_pass_problem(
    root: Path, record_rel: str, head: str, kind: str, row: dict, read: Callable[[str], bytes | None],
) -> str | None:
    reviewed = row.get("reviewed_commit")
    if not is_evidenced_pass(row) or row.get("payload_reviewed_commit") != reviewed or not commit_descends(root, reviewed, reviewed):
        return f"`{kind}` has no matching reviewer reply commit pin and digest."
    if not commit_descends(root, reviewed, head):
        return f"`{kind}` reviewed_commit is not an ancestor of the delivered commit {head[:8]}."
    rel = f"{record_rel.rsplit('/', 1)[0]}/{CANONICAL_PAYLOAD_BASENAMES[kind]}"
    run_id = Path(record_rel).parent.name
    try:
        if campaign_scope_at(root, reviewed, run_id) != campaign_scope_at(root, head, run_id):
            return f"`{kind}` did not review the delivered campaign specification binding."
    except ReviewSubjectError as exc:
        return f"`{kind}`: {exc}."
    try:
        raw = read(rel)
        if raw is None:
            return f"{rel} is NOT in commit {head[:8]}."
        text = raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        _, evidence, _ = round_evidence_from_text(NATIVE_REVIEWERS[kind], text, "pass", reviewed)
    except (ReviewFindingsError, UnicodeError, RuntimeError, OSError):
        return f"`{kind}` has no readable, valid PASS reply in commit {head[:8]}."
    if evidence["payload_sha256"] != row.get("payload_sha256"):
        return f"The committed `{kind}` reply differs from the reply recorded as PASS."
    return None


def effective_pass_pin(root: Path, reviewed: str, supplemental: str | None) -> str:
    """Use a validated same-stage receipt only when it follows the canonical PASS."""
    return supplemental if supplemental and commit_descends(root, reviewed, supplemental) else reviewed


def native_delivery_problem(
    root: Path, rel: str, head: str, record: dict, read: Callable[[str], bytes | None], *,
    campaign: bool = False, require_doubt: bool = False,
) -> str | None:
    """Apply the same native evidence, history and tree checks in F11 and 3f-bis."""
    try:
        rechecked, blocked = evaluate(root, record, head)
    except ValueError as exc:
        return f"Cannot verify the committed review record: {exc}"
    if blocked:
        return blocker(blocked)
    campaign = campaign or bool(record.get(KEY))
    run_id = str(record.get("run_id") or "")
    pins = {}
    for kind in NATIVE_REVIEWERS:
        row = entry_for(record, kind)
        if is_rejection(row):
            return f"`{kind}` rejected the change; record a new evidenced round on the fix."
        if row.get("status") != "completed":
            continue
        if problem := committed_pass_problem(root, rel, head, kind, row, read):
            return problem
        try:
            preserve_approved_fix(root, row, head, run_id=run_id)
        except ReviewSubjectError as exc:
            return f"`{kind}`: {exc}."
        if kind in {"spec", "code"} or (require_doubt and kind == "doubt"):
            pins[kind] = effective_pass_pin(root, row["reviewed_commit"], rechecked.get(kind))
    if campaign:
        for kind, pin in pins.items():
            try:
                if subject_changes(root, pin, head, run_id=run_id):
                    return f"`{kind}` PASS does not cover the delivered campaign subject ({pin[:12]})."
            except ReviewSubjectError as exc:
                return f"`{kind}`: {exc} ({pin[:12]})."
        return prior_candidate_problem(root, run_id, head, record, include_passes=False)
    hard_passes = list(pins.values())
    if hard_passes:
        latest = next((sha for sha in reversed(hard_passes) if all(commit_descends(root, prior, sha)
                                                                  for prior in hard_passes)), None)
        if latest is None:
            return "PASS replies do not share a review history."
        try:
            if subject_changes(root, latest, head, run_id=run_id):
                return f"the delivered code differs from the latest evidenced PASS ({latest[:12]})."
        except ReviewSubjectError as exc:
            return f"{exc} ({latest[:12]})."
    return prior_candidate_problem(root, run_id, head, record, include_passes=False)
