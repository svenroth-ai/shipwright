"""Locked read-modify-write operations on the review record.

Split from :mod:`lib.review_record` (shape + plain IO) to stay under the
300-line file limit and because these three are the only operations that take
the run's lock. ``review_record`` re-exports them, so every existing import
path keeps resolving.
"""

from __future__ import annotations

from collections.abc import Callable
from hashlib import sha256
from pathlib import Path
from typing import Any

from .campaign_review_candidates import keep_replaced_pass, prior_candidate_problem
from .campaign_review_rechecks import KEY, evaluate, receipt_for
from .file_lock import file_lock
from .review_payloads import ReviewFindingsError, round_evidence_from_text
from .review_record_core import (
    TERMINAL_STATUSES,
    entry_for,
    ReviewRecordError,
    lock_path,
    new_record,
    read_record,
    record_dir,
    upsert_review,
    write_record,
)
from .review_rounds import NATIVE_REVIEWERS, commit_descends, is_evidenced_pass, is_rejection, preserve_approved_fix

__all__ = ["close_pending", "init_record", "repair_companion", "upsert_and_write"]


def init_record(
    project_root: Path | str, run_id: str, *, lock_timeout_seconds: float = 10.0
) -> tuple[dict[str, Any], bool]:
    """Create-if-absent. Returns ``(record, created)``.

    Never replaces an existing record — a populated one is returned untouched
    and a corrupt one raises. An ``init`` that could clobber would make every
    re-run of a resumed iterate a chance to erase its own review history.
    """
    record_dir(project_root, run_id).mkdir(parents=True, exist_ok=True)
    with file_lock(lock_path(project_root, run_id), timeout_seconds=lock_timeout_seconds):
        existing = read_record(project_root, run_id)
        if existing is not None:
            return existing, False
        record = new_record(run_id)
        write_record(project_root, run_id, record)
        return record, True


def _same_native_reply(current: dict, candidate: dict, reply: str) -> bool:
    kind = candidate.get("review_type")
    if kind not in NATIVE_REVIEWERS or any(
        current.get(key) != candidate.get(key) for key in ("review_type", "status", "verdict", "reason_code")
    ):
        return False
    if current.get("transport") != candidate.get("transport") or not (
        is_evidenced_pass(current) or (is_rejection(current) and current.get("verdict") == "reject")
    ):
        return False
    digest = sha256(reply.encode("utf-8")).hexdigest()
    commit = candidate.get("reviewed_commit")
    return bool(commit and all(row.get("reviewed_commit") == commit
                               and row.get("payload_reviewed_commit") == commit
                               and row.get("payload_sha256") == digest for row in (current, candidate)))


def _needs_reply_repair(directory: Path, kind: str, reply: str) -> bool:
    path = directory / f"{kind}_review_reply.json"
    if path.is_symlink():
        return False
    try:
        return path.read_text(encoding="utf-8") != reply
    except (FileNotFoundError, UnicodeDecodeError):
        return True


def _preserve_campaign_pass(root: Path | str, directory: Path, record: dict, current: dict, entry: dict, reply: str) -> dict:
    """Keep the accepted proof, and retain the fresh campaign verdict separately."""
    kind, reviewed = entry["review_type"], entry["reviewed_commit"]
    prior = current.get("reviewed_commit")
    if not commit_descends(root, prior, reviewed) or current.get("payload_reviewed_commit") != prior:
        raise ReviewRecordError("campaign recheck does not follow the accepted PASS pin")
    basename = f"{kind}_review_reply.json"
    canonical = directory / basename
    try:
        if canonical.is_symlink():
            raise ReviewRecordError("accepted PASS reply is a symlink")
        _, proof, _ = round_evidence_from_text(NATIVE_REVIEWERS[kind], canonical.read_text(encoding="utf-8"), "pass", prior)
    except (OSError, UnicodeError, ReviewFindingsError) as exc:
        raise ReviewRecordError("cannot verify the prior PASS reply for campaign recheck") from exc
    if proof["payload_sha256"] != current.get("payload_sha256"):
        raise ReviewRecordError("prior PASS reply no longer matches its record")
    receipt = receipt_for(entry, reply)
    previous = record.get(KEY, [])
    try:
        if not isinstance(previous, list):
            raise ValueError(f"{KEY} is not a list")
        if entry["verdict"] == "pass":
            preserve_approved_fix(root, current, reviewed, run_id=record.get("run_id", ""))
        updated = record if receipt in previous else {**record, KEY: [*previous, receipt]}
        _, blocked = evaluate(root, updated, reviewed)
        if entry["verdict"] == "pass" and kind in blocked:
            raise ValueError("campaign stage is still rejected on the reviewed content")
    except ValueError as exc:
        raise ReviewRecordError(str(exc)) from exc
    return updated


def upsert_and_write(
    project_root: Path | str,
    run_id: str,
    entry: dict[str, Any],
    *,
    force: bool = False,
    lock_timeout_seconds: float = 10.0,
    after_write: Callable[[dict[str, Any]], None] | None = None,
    native_reply: str | None = None,
    campaign_reply: str | None = None,
) -> dict[str, Any]:
    """Read-modify-write one entry under the run's lock.

    Read, immutability check and write all happen inside ONE lock so two passes
    recording concurrently cannot lose each other's entry, and so a rejected
    upsert never leaves a partially-applied record behind.

    ``after_write`` runs while the lock is STILL HELD, for a companion artifact
    that must not observe a record another writer has since moved on from — the
    legacy ``external_*review_state.json`` marker is written through it. The
    record is written first and remains authoritative: if ``after_write``
    raises, the record stands and the companion is repairable. A native retry
    can publish only the already-accepted reply, without a record write.
    """
    record_dir(project_root, run_id).mkdir(parents=True, exist_ok=True)
    with file_lock(lock_path(project_root, run_id), timeout_seconds=lock_timeout_seconds):
        record = read_record(project_root, run_id) or new_record(run_id)
        current = entry_for(record, entry["review_type"])
        # The exact-reply check below already verifies the archived bytes by digest.
        ignored = {"completed_at", "superseded", "rejection_reply", "pass_reply"}
        same_entry = {k: v for k, v in current.items() if k not in ignored} == {
            k: v for k, v in entry.items() if k not in ignored}
        replay = campaign_reply if campaign_reply is not None else native_reply
        if replay is not None and not force:
            request = (entry["review_type"], entry["reviewed_commit"], replay)
            if problem := prior_candidate_problem(Path(project_root), run_id, "HEAD", record, recording=request,
                                                  include_passes=False):
                raise ReviewRecordError(problem)
        # Forced Agent corrections still replace the row; only Codex and campaign calls can replay with force.
        repair_exact = not force or entry.get("transport") == "codex" or campaign_reply is not None
        if repair_exact and replay is not None and after_write is not None and _same_native_reply(current, entry, replay):
            if not force or same_entry:
                if _needs_reply_repair(record_dir(project_root, run_id), entry["review_type"], replay):
                    after_write(record)
                    return record
                if force or campaign_reply is not None:
                    return record  # a complete replay is not a correction or a new round
        if campaign_reply is not None and is_evidenced_pass(current):
            updated = _preserve_campaign_pass(project_root, record_dir(project_root, run_id), record, current, entry, campaign_reply)
            if updated is not record:
                write_record(project_root, run_id, updated)
            return updated
        if replay is not None and is_rejection(entry):
            entry = {**entry, "rejection_reply": replay}
        if replay is not None:
            keep_replaced_pass(record_dir(project_root, run_id), current, entry)
        record = upsert_review(record, entry, force=force, project_root=project_root,
                               campaign_recheck=campaign_reply is not None)
        write_record(project_root, run_id, record)
        if after_write is not None:
            after_write(record)
        return record


def close_pending(
    project_root: Path | str,
    run_id: str,
    entries: list[dict[str, Any]],
    *,
    lock_timeout_seconds: float = 10.0,
) -> dict[str, Any]:
    """Close several types in ONE write under ONE lock — all or nothing.

    Closing them one acquisition at a time meant a mid-loop failure (lock
    timeout, ENOSPC, a concurrent recorder) left some types permanently closed
    and the rest open. Every close is terminal and therefore irreversible
    without ``--force``, so a half-applied batch is an irreversible half-state
    produced by the very command whose job is to unblock a stuck run.
    """
    record_dir(project_root, run_id).mkdir(parents=True, exist_ok=True)
    with file_lock(lock_path(project_root, run_id), timeout_seconds=lock_timeout_seconds):
        record = read_record(project_root, run_id) or new_record(run_id)
        for entry in entries:
            record = upsert_review(record, entry)
        write_record(project_root, run_id, record)
        return record


def repair_companion(
    project_root: Path | str,
    run_id: str,
    review_type: str,
    action: Callable[[dict[str, Any]], None],
    *,
    lock_timeout_seconds: float = 10.0,
) -> dict[str, Any]:
    """Re-run ``action`` against the ALREADY-RECORDED entry, without rewriting it.

    The repair path for a companion artifact whose write failed after the record
    landed. Re-running the original command cannot serve this purpose — it hits
    the immutability guard and exits before reaching the companion — and
    ``--force`` would rewrite the authoritative record just to fix a marker.
    """
    with file_lock(lock_path(project_root, run_id), timeout_seconds=lock_timeout_seconds):
        record = read_record(project_root, run_id)
        if record is None:
            raise ReviewRecordError(f"no review record for {run_id} to repair from")
        entry = entry_for(record, review_type)
        if entry.get("status") not in TERMINAL_STATUSES:
            raise ReviewRecordError(
                f"{review_type} is not recorded yet — nothing to repair from"
            )
        action(record)
        return record
