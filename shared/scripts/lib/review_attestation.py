"""Can ``3f-bis`` rely on the campaign runner's own review rows?

The runner spawns the ``spec`` -> ``code`` -> ``doubt`` cascade itself and records
each row ``completed``. Those rows are self-attested, so ``3f-bis`` used to re-run
the cascade whenever its trigger fired. It may skip that re-review only when the
runner's required rows carry a PASS with the matching committed reply, and
nothing but non-code artifacts changed between the reviewed commit and the head
``3f-bis`` is about to merge. Missing proof, stale pins and unresolved campaign
rejections mean "not attested". This checks evidence consistency, not authorship.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from lib.campaign_review_candidates import prior_candidate_problem
from lib.campaign_review_rechecks import blocker, evaluate
from lib.review_proof import committed_pass_problem, effective_pass_pin, native_delivery_problem
from lib.review_record_core import ReviewRecordError, entry_for, record_path
from lib.review_record_schema import validate_record
from lib.review_rounds import is_rejection, preserve_approved_fix
from lib.review_subject import ReviewSubjectError, subject_changes
from tools.verifiers.git_blob_read import GitReadError, committed_bytes_reader

_SHA_RE = re.compile(r"[0-9a-f]{40}")
_STAGES = {"spec": "spec-reviewer", "code": "code-reviewer"}
_NO_RECORD = "the head commit carries no reviews.json for this run"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                          encoding="utf-8", errors="replace", timeout=60, check=False)


def _code_changes(repo: Path, reviewed: str, head: str, run_id: str) -> tuple[list[str] | None, str | None]:
    """``(reviewed files changed reviewed -> head, error)``; ancestry is checked separately."""
    try:
        return sorted(subject_changes(repo, reviewed, head, run_id=run_id)), None
    except ReviewSubjectError as exc:
        return None, str(exc)


def _commit_is_current(repo: Path, reviewed: str, head: str, run_id: str) -> str | None:
    """``None`` when ``head`` is ``reviewed`` plus non-code changes only."""
    if reviewed == head:
        return None
    if _git(repo, "merge-base", "--is-ancestor", reviewed, head).returncode != 0:
        return f"reviewed_commit {reviewed[:12]} is not an ancestor of {head[:12]}"
    code, error = _code_changes(repo, reviewed, head, run_id)
    if error:
        return error
    if code:
        return f"code changed after the review: {', '.join(code[:3])}" + (" ..." if len(code) > 3 else "")
    return None


#: Above this many diff lines a runner's own "Stage 3 did not apply" is not
#: enough: the doubt pass must have actually run (mirrors 3f-bis's floor).
DOUBT_REQUIRED_ABOVE_LINES = 100


def doubt_required(diff_lines: int | None) -> bool:
    """The campaign size floor for both dispatch and delivery; unknown is not small."""
    return diff_lines is None or diff_lines > DOUBT_REQUIRED_ABOVE_LINES


def _blocking(row: dict) -> bool:
    """A row that is a ``pass`` yet carries a high/critical finding was recorded
    from a template, not from the reviewer's reply: refuse to trust its verdict."""
    findings = row.get("findings")
    return any(isinstance(f, dict) and str(f.get("severity", "")).lower() in {"high", "critical", "blocking"}
               for f in (findings if isinstance(findings, list) else []))


MISSING, STALE, CURRENT = "missing", "stale", "current"


def record_rel(run_id: str) -> str:
    """The record's repo-relative path (layout module; no filesystem resolution)."""
    return record_path(Path(), run_id).as_posix()


def _load_record(root: Path, run_id: str, head: str) -> tuple[dict | None, str]:
    """Read the record from the commit being merged, not the working tree."""
    if not _SHA_RE.fullmatch(head or ""):
        return None, "head is not a full commit SHA"
    try:
        rel = record_rel(run_id)
    except ReviewRecordError as exc:
        return None, f"no review record path for this run: {exc}"
    try:
        content = committed_bytes_reader(root, head)(rel)
        if content is None:
            return None, _NO_RECORD
        record = json.loads(content)
        if not isinstance(record, dict):
            return None, "review record is not an object"
    except (GitReadError, ValueError) as exc:
        return None, f"review record unreadable: {exc}"
    return record, ""


def _load_reviews(root: Path, run_id: str, head: str) -> tuple[dict | None, str, dict[str, str]]:
    record, why = _load_record(root, run_id, head)
    if record is None:
        return None, why, {}
    try:
        rechecked, blocked = evaluate(root, record, head)
    except ValueError as exc:
        return None, f"review record unreadable: {exc}", {}
    if blocked:
        return None, blocker(blocked), {}
    return record.get("reviews") or {}, "", rechecked


def campaign_candidate_problem(root: Path, run_id: str, head: str) -> str | None:
    record, _ = _load_record(root, run_id, head)

    return prior_candidate_problem(root, run_id, head, record or {}, skip_head=True)


def campaign_requires_review(root: Path, run_id: str, head: str, attested: bool) -> bool:
    """Require review on re-entry even below the size floor if a verdict is unresolved."""
    record, why = _load_record(root, run_id, head)
    if record is None:
        return why != _NO_RECORD
    valid, _ = validate_record(record, expected_run_id=run_id)
    if not valid:
        return True
    hard_rows = [entry_for(record, kind) for kind in _STAGES]
    if any(is_rejection(row) for row in hard_rows):
        return True
    _, blocked = evaluate(root, record, head)
    return bool(blocked) or (not attested and all(row.get("status") == "completed" for row in hard_rows))


def campaign_delivery_problem(root: Path, run_id: str, head: str, diff_lines: int | None) -> str | None:
    """Verify the cascade and its size floor against the exact commit 3f-bis will ship."""
    record, why = _load_record(root, run_id, head)
    if record is None:
        return why
    valid, why = validate_record(record, expected_run_id=run_id)
    if not valid:
        return why or "invalid review record"
    for kind in _STAGES:
        if entry_for(record, kind).get("status") != "completed":
            return f"`{kind}` is not a completed pass"
    require_doubt = doubt_required(diff_lines)
    if require_doubt and entry_for(record, "doubt").get("status") != "completed":
        return "`doubt` is required at this diff size and is not a completed pass"
    return native_delivery_problem(root, record_rel(run_id), head, record, committed_bytes_reader(root, head),
                                   campaign=True, require_doubt=require_doubt)


def _pass_problem(root: Path, review_type: str, row: dict, reviewer: str,
                  head: str, supplemental: str | None, run_id: str) -> tuple[str, str] | None:
    """``(state, reason)`` for a spec/code row that is not a current pass, else ``None``."""
    if row.get("status") != "completed" or row.get("verdict") != "pass":
        return MISSING, f"{review_type} is not a completed pass"
    if _blocking(row):
        return MISSING, f"{review_type} records an unresolved high-severity finding"
    if row.get("recorded_by") != reviewer:
        return MISSING, f"{review_type} was not recorded from {reviewer}"
    if not _SHA_RE.fullmatch(row.get("reviewed_commit") or ""):
        return MISSING, f"{review_type} records no reviewed_commit"
    if (why := _commit_is_current(root, effective_pass_pin(root, row["reviewed_commit"], supplemental), head, run_id)):
        return STALE, f"{review_type}: {why}"
    return None


def _doubt_state(root: Path, doubt: dict, head: str, diff_lines: int | None,
                 supplemental: str | None, run_id: str) -> tuple[str, str]:
    """``(state, reason)`` for ``doubt``; ``current`` carries the success text."""
    if _blocking(doubt):
        return MISSING, "doubt records an unresolved high-severity finding"
    if (not doubt_required(diff_lines) and doubt.get("status") == "not_applicable"
            and doubt.get("reason_code") == "diff-below-threshold"):
        return CURRENT, "spec and code passed at a reviewed commit that is current; doubt did not apply"
    if doubt.get("recorded_by") != "doubt-reviewer" and doubt.get("status") == "completed":
        return MISSING, "doubt was not recorded from doubt-reviewer"
    if doubt.get("status") != "completed" or doubt.get("verdict") != "pass":
        return MISSING, "doubt is not a completed pass (and the diff is not known to be below the doubt threshold)"
    if not _SHA_RE.fullmatch(doubt.get("reviewed_commit") or ""):
        return MISSING, "doubt records no reviewed_commit"
    if (why := _commit_is_current(root, effective_pass_pin(root, doubt["reviewed_commit"], supplemental), head, run_id)):
        return STALE, f"doubt: {why}"
    return CURRENT, "spec, code and doubt passed at a reviewed commit that is current"


def attest(project_root: Path | str, run_id: str, head: str,
           diff_lines: int | None = None) -> tuple[bool, str]:
    """``(attested, reason)`` for the unit worktree ``project_root`` at ``head``.

    ``diff_lines`` is 3f-bis's own measure of the unit's diff; over the floor (or
    unknown) the runner may not have declared ``doubt`` not applicable."""
    states = review_states(project_root, run_id, head, diff_lines)
    for state, reason in states.values():
        if state != CURRENT:
            return False, reason
    if problem := campaign_delivery_problem(Path(project_root), run_id, head, diff_lines):
        return False, problem
    return True, "the required reviews have current committed proof"


def review_states(project_root: Path | str, run_id: str, head: str,
                  diff_lines: int | None = None) -> dict[str, tuple[str, str]]:
    """``{spec|code|doubt: (current|stale|missing, reason)}`` -- every review, not the first
    failure. The RULE is ``attest``'s: all three ``current`` exactly when it answers True."""
    root = Path(project_root)
    reviews, why, rechecked = _load_reviews(root, run_id, head)
    if reviews is None:
        return {t: (MISSING, why) for t in ("spec", "code", "doubt")}
    rel, read = record_rel(run_id), committed_bytes_reader(root, head)

    def proof(kind: str, row: dict) -> tuple[str, str] | None:
        if why := committed_pass_problem(root, rel, head, kind, row, read):
            return MISSING, why
        try:
            preserve_approved_fix(root, row, head, run_id=run_id)
        except ReviewSubjectError as exc:
            return MISSING, f"`{kind}`: {exc}."
        return None

    states: dict[str, tuple[str, str]] = {}
    for review_type, reviewer in _STAGES.items():
        row = reviews.get(review_type) or {}
        problem = (_pass_problem(root, review_type, row, reviewer, head, rechecked.get(review_type), run_id)
                   or proof(review_type, row))
        states[review_type] = problem or (CURRENT, f"{review_type} passed at a reviewed commit that is current")
    doubt = reviews.get("doubt") or {}
    state, reason = _doubt_state(root, doubt, head, diff_lines, rechecked.get("doubt"), run_id)
    if state == CURRENT and doubt.get("status") == "completed":
        state, reason = proof("doubt", doubt) or (state, reason)
    if state == CURRENT:  # attest's success text speaks of spec and code too; this row stands alone
        reason = "doubt did not apply below the threshold, or passed at a reviewed commit that is current"
    states["doubt"] = (state, reason)
    return states
