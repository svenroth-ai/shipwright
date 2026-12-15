"""Round decisions shared by the recorder and its consumers."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

if __package__:
    from .review_subject import ReviewSubjectError, campaign_scope_at, require_campaign_review_spec, subject_changes
else:  # shared/scripts/lib on sys.path in plugin compatibility readers
    from review_subject import ReviewSubjectError, campaign_scope_at, require_campaign_review_spec, subject_changes

NATIVE_REVIEWERS = {kind: f"{kind}-reviewer" for kind in ("spec", "code", "doubt")}
REJECTION_CODES = {"spec": "stage-1-rejected", "code": "stage-2-rejected"}
COMMIT_SHA = re.compile(r"[0-9a-f]{40}")
PAYLOAD_SHA = re.compile(r"[0-9a-f]{64}")


def is_rejection(row: dict) -> bool:
    code = REJECTION_CODES.get(row.get("review_type"))
    return bool(code and row.get("status") == "not_run" and row.get("reason_code") == code)


def has_payload(row: dict) -> bool:
    digest = row.get("payload_sha256")
    return isinstance(digest, str) and PAYLOAD_SHA.fullmatch(digest) is not None


def is_evidenced_pass(row: dict) -> bool:
    return row.get("status") == "completed" and row.get("verdict") == "pass" and has_payload(row)


def round_args_error(args) -> str | None:
    """Legacy rows remain readable, but the writer accepts only evidenced results."""
    code = REJECTION_CODES.get(args.review_type)
    rejection = args.reason_code in REJECTION_CODES.values()
    if rejection or args.verdict == "reject":
        if not (code and args.reason_code == code and args.status == "not_run" and args.verdict == "reject"):
            return "a rejection requires not_run, --verdict reject and the rejection code for its review type"
        if not COMMIT_SHA.fullmatch(args.reviewed_commit or ""):
            return "a rejection requires --reviewed-commit with the full SHA that was reviewed"
    elif args.review_type in NATIVE_REVIEWERS and (args.status == "completed" or args.verdict == "pass"):
        if args.status != "completed" or args.verdict != "pass":
            return "a completed spec, code or doubt row requires --verdict pass"
    else:
        return None
    adapter = NATIVE_REVIEWERS[args.review_type]
    if args.review_from != adapter or not args.payload_file:
        return f"{args.review_type} requires its reviewer reply: --from {adapter} --payload-file <reply>"
    return None


def commit_descends(root: Path | str | None, previous: str | None, current: str | None) -> bool:
    if root is None or not all(isinstance(sha, str) and COMMIT_SHA.fullmatch(sha) for sha in (previous, current)):
        return False
    def git(*args: str):
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, timeout=10, check=False)

    try:
        for sha in {previous, current}:
            result = git("cat-file", "-t", sha)
            if result.returncode or result.stdout.strip() != b"commit":
                return False
        return git("merge-base", "--is-ancestor", previous, current).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def native_review_pin_error(root: Path | str, commit: str, run_id: str, *, campaign: bool = False) -> str | None:
    if not commit_descends(root, commit, commit):
        return "--reviewed-commit is not a commit in this repository"
    try:
        (require_campaign_review_spec if campaign else campaign_scope_at)(root, commit, run_id)
    except ReviewSubjectError as exc:
        return str(exc)
    return None


def rejected_commits(rows: list[dict]) -> list[str]:
    # A legacy rejection without a commit pin stays readable but takes no part in ancestry checks.
    return [row["reviewed_commit"] for row in rows if is_rejection(row) and row.get("reviewed_commit")]


def approved_fix(root: Path | str, rejected: list[str], reviewed: str, *, run_id: str) -> set[str]:
    """Verify the PASS is new; only the last rejected-to-approved delta defines its fix."""
    paths: set[str] = set()
    for before, after in zip(rejected, [*rejected[1:], reviewed]):
        if not commit_descends(root, before, after):
            raise ReviewSubjectError("a successor does not follow its rejected commit")
        paths = subject_changes(root, before, reviewed, run_id=run_id)
        if not paths:
            raise ReviewSubjectError(f"the PASS has unchanged reviewed content from rejected commit {before[:12]}")
    return paths


def preserve_approved_fix(root: Path | str, row: dict, head: str, *, run_id: str) -> None:
    """Do not let a later approval or delivery restore previously rejected content."""
    rejected = rejected_commits(row.get("superseded", []))
    if not rejected:
        return
    fixed = approved_fix(root, rejected, row["reviewed_commit"], run_id=run_id)
    if fixed - subject_changes(root, rejected[-1], head, run_id=run_id, protected_paths=fixed):
        raise ReviewSubjectError("the delivered code restores a rejected version of a same-stage fix path")
    for previous in rejected[:-1]:
        if not subject_changes(root, previous, head, run_id=run_id):
            raise ReviewSubjectError(f"the delivered content matches rejected commit {previous[:12]}")


def round_can_advance(root: Path | str | None, old: dict, new: dict, *, run_id: str) -> bool:
    before, after = old.get("reviewed_commit"), new.get("reviewed_commit")
    if root is None or not is_rejection(old) or before == after or new.get("payload_reviewed_commit") != after:
        return False
    if is_evidenced_pass(new):
        try:
            approved_fix(root, rejected_commits([*old.get("superseded", []), old]), after, run_id=run_id)
            return True
        except ReviewSubjectError:
            return False
    return (is_rejection(new) and new.get("verdict") == "reject" and has_payload(new)
            and commit_descends(root, before, after))


def with_history(old: dict, new: dict) -> dict:
    """Append a snapshot without nesting the history that preceded it."""
    snapshot = {key: value for key, value in old.items() if key != "superseded"}
    return {**new, "superseded": [*old.get("superseded", []), snapshot]}
