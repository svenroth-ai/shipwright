"""The release audit step of ``refresh_compliance_docs.py --verify-commit --release-audit``.

Operator decision 2 (campaign ``agent-docs``, 2026-12-02): a failed, incomplete or mismatching release audit
never stops the tag. Each leaves a triage card and ``verified: false`` in the local record
(:data:`lib.release_audit_record.RUNTIME_REL`); the next release producer carries it into the committed slot
(:func:`stage_record`), so other clones and CI see "release audit unverified". A bad *stamp* still stops the
release; that check is the caller's and runs first.

Every effect here is best effort: bookkeeping must never change the exit code of the audit it reports on.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parent.parent  # shared/scripts
sys.path.insert(0, str(_SCRIPTS_DIR))

from lib import release_audit_record as record_lib  # noqa: E402
from lib.compliance_audit_spawn import lifecycle_argv  # noqa: E402
from lib import release_precommit_record as precommit  # noqa: E402
from lib.branch_base import resolve_default_branch  # noqa: E402
from lib.release_audit_summary import line as summary_line, read as read_summary  # noqa: E402
from lib.repo_root import resolve_main_repo_root  # noqa: E402
from tools.compliance_refresh_produce import git  # noqa: E402

_SUBJECT = re.compile(r"chore\(release\): (v?[0-9][0-9A-Za-z.+-]{0,39})")
_TITLES = {
    record_lib.OUTCOME_FAILED: "did not run",
    record_lib.OUTCOME_INCOMPLETE: "did not complete",
    record_lib.OUTCOME_MISMATCH: "found different findings than expected",
}


def release_of(root: Path, sha: str, hint: str | None) -> str:
    """The release the audited commit ships: its own ``chore(release): vX`` subject, else the caller's ``--release``."""
    found = _SUBJECT.fullmatch((git(root, "log", "-1", "--format=%s", sha).stdout or "").strip())
    return found.group(1) if found else (hint if hint and _SUBJECT.fullmatch(f"chore(release): {hint}") else "")


def _card(root: Path, record: dict, outcome: str, sha: str) -> str | None:
    """One card per release and outcome (idempotent on a re-run); ``None`` when the backlog cannot take it."""
    try:
        from triage import append_triage_item_idempotent, should_route_to_outbox  # noqa: PLC0415
        return append_triage_item_idempotent(
            root, source="release-audit", severity="medium", kind="compliance",  # artifact-path-canon: legacy (a triage kind, not a path)
            title=f"Release audit for {record['release']} {_TITLES[outcome]}",
            detail=("The release was tagged anyway (operator decision). The compliance documents show this audit as "
                    "unverified until a later release audit verifies it. Re-run /shipwright-compliance to re-check."),
            dedup_key=f"release-audit:{record['release']}:{outcome}", commit=sha, window_seconds=None,
            to_outbox=should_route_to_outbox(root))
    except Exception as exc:  # noqa: BLE001 - a card that cannot be written must not turn into a blocked release
        sys.stderr.write(f"[compliance] release audit card not written: {type(exc).__name__}\n")
        return None


def run(root: Path, sha: str, report: dict, *, lifecycle: Path, spawn, release_hint: str | None = None,
        expected_ids: list[str] | None = None, clock=lambda: datetime.now(timezone.utc)) -> dict:
    """Run the release-authority audit on the verified ``sha`` and record what it says. Never raises, never blocks.

    Fills ``report["release_compliance_audit"]`` (the audit's own outcome, as before) and ``report["release_audit"]``
    (``{outcome, verified, record, card}``); an audit that did not complete also moves ``report["status"]`` to
    ``verified_release_audit_incomplete``, which is a note about the audit and not a failed stamp.
    """
    try:  # after a verified stamp nothing here may stop the release: any failure is an audit that did not complete
        return _run(root, sha, report, lifecycle, spawn, release_hint, expected_ids, clock)
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"[compliance] release audit did not complete: {type(exc).__name__}. The release goes ahead.\n")
        report["status"] = "verified_release_audit_incomplete"
        try:  # still leave the record and the card an audit that did not run leaves
            return _record(root, sha, report, {"ran": False, "detail": type(exc).__name__}, None, release_hint, expected_ids, clock)
        except Exception:  # noqa: BLE001
            return report


def _run(root: Path, sha: str, report: dict, lifecycle: Path, spawn, release_hint: str | None,
         expected_ids: list[str] | None, clock) -> dict:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        out = Path(tmp) / "audit-summary.json"
        audit = spawn([*lifecycle_argv(lifecycle), "--scope", "release", "--project-root", str(root),
                       "--commit", sha, "--summary-out", str(out)])
        findings = read_summary(out)
    report["release_compliance_audit"] = audit
    if audit["ran"]:
        if findings:
            audit["findings_summary"] = {k: findings[k] for k in ("failing", "mirrored", "triage")}
        sys.stderr.write(summary_line(findings) + "\n")
    else:
        sys.stderr.write(f"[compliance] release audit did not complete: {' '.join(str(audit['detail']).split())[:200]}. The release goes ahead; "
                         "it is recorded as unverified and a triage card names it.\n")
        report["status"] = "verified_release_audit_incomplete"
    return _record(root, sha, report, audit, findings, release_hint, expected_ids, clock)


def _record(root: Path, sha: str, report: dict, audit: dict, findings: dict | None, release_hint: str | None,
            expected_ids: list[str] | None, clock) -> dict:
    release = release_of(root, sha, release_hint)
    label = release or f"commit {sha[:7]}"
    before, proved = precommit.read(root, release, sha)   # the record the commit carries, read once: it feeds the comparison and the card
    if before is not None and not proved:
        expected_ids = ["(record in the commit is not provably this release's audit)"]   # never "verified": nothing was compared
    elif before is not None and expected_ids is None:
        expected_ids = before.get("open_ids")   # absent (the audit before the commit did not complete): nothing to compare
    record, outcome = record_lib.build(release=release or "0", base_commit=sha, ran=bool(audit["ran"]), summary=findings,
                                       expected_ids=expected_ids, ran_at=clock().isoformat(timespec="seconds"))
    if before is not None and not before["verified"] and outcome == record_lib.OUTCOME_VERIFIED:   # nothing was compared with the audit before the commit:
        outcome, record["verified"] = record_lib.OUTCOME_INCOMPLETE, False   # never "verified", or the next release would not call this one unverified
    record["release"] = label   # the name the card and the banner use; build() takes only a valid one
    card = None if outcome == record_lib.OUTCOME_VERIFIED else _card(root, record, outcome, sha)
    if before is not None and not before["verified"] and outcome not in (record_lib.OUTCOME_INCOMPLETE, record_lib.OUTCOME_FAILED):   # its audit did not complete: the card is written now (a failed or incomplete one is that card)
        _card(root, record, record_lib.OUTCOME_INCOMPLETE, sha)
    if before is not None and proved and before.get("previous_unverified"):
        record["previous_unverified"] = before["previous_unverified"]   # a documents-only refresh that promotes this record keeps the warning
    if release:
        try:
            record_lib.write(_local_root(root), record, record_lib.RUNTIME_REL)
        except OSError as exc:
            sys.stderr.write(f"[compliance] release audit record not written: {type(exc).__name__}\n")
    if outcome != record_lib.OUTCOME_VERIFIED:
        report["status"] = "verified_release_audit_incomplete"   # a note about the audit, never a failed stamp
        sys.stderr.write(f"[compliance] release audit for {record['release']} recorded as unverified ({outcome}); a triage card names it.\n")
    report["release_audit"] = {"outcome": outcome, "verified": record["verified"], "record": record, "card": card}
    return report


def _local_root(root: Path) -> Path:
    """Where the local record lives: the main checkout, so a release cut in another worktree still finds it."""
    top = resolve_main_repo_root(root)
    if top is None:
        return root
    inside = (git(root, "rev-parse", "--show-prefix").stdout or "").strip().strip("/")   # the project's folder within its repository
    return top / inside if inside else top


_RELEASE_STATE = ".shipwright/runtime/release_state.json"


_UNREAD = object()   # the slot exists but could not be read: unpromote must never delete what it could not restore
_SHA = re.compile(r"[0-9a-f]{7,64}")


def _published_state(tag: str, base_commit: str, *roots: Path) -> dict:
    """The ``release_state.json`` that describes THIS release: ``tag`` and a SHA ``commit`` that starts with
    ``base_commit``. An absent, torn or foreign file in one root falls through to the next (``{}`` when none fits)."""
    for root in dict.fromkeys(roots):
        try:
            state = json.loads((root / _RELEASE_STATE).read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        commit = state.get("commit") if isinstance(state, dict) else None
        if isinstance(commit, str) and _SHA.fullmatch(commit) and commit.startswith(base_commit) and state.get("tag") == tag:
            return state
    return {}


def _tag_names_commit(root: Path, tag: str, base_commit: str) -> bool:
    """``True`` when ``tag`` is an annotated tag whose message is exactly what ``push-tag`` writes for the release commit
    ``base_commit``: ``Release <tag> (<merge|squash|rebase> merge of the release commit <sha>)``. The proof survives a
    deleted worktree: tags live in the shared ref store and on origin. A lightweight tag, another message, another tag
    name or another commit proves nothing."""
    if (git(root, "cat-file", "-t", f"refs/tags/{tag}").stdout or "").strip() != "tag":
        return False
    done = git(root, "cat-file", "tag", f"refs/tags/{tag}")
    body = (done.stdout or "").partition("\n\n")[2].strip() if done.returncode == 0 else ""
    found = re.fullmatch(rf"Release {re.escape(tag)} \((?:merge|squash|rebase) merge of the release commit ([0-9a-f]{{40}}(?:[0-9a-f]{{24}})?)\)", body)
    return bool(found) and found.group(1).startswith(base_commit)


def _on_default_branch(root: Path, tip: str) -> bool:
    """``True`` when ``tip`` is an ancestor of ``origin/<default>`` as this clone last saw it (never fetches). A tag made
    by ``commit-and-tag`` exists long before its PR merges, and a closed PR leaves it behind: only a commit the default
    branch holds is a release that shipped. A missing ref or any git error is ``False`` (the record is skipped)."""
    try:
        ref = f"refs/remotes/origin/{resolve_default_branch(cwd=str(root))}"
        return git(root, "rev-parse", "-q", "--verify", ref).returncode == 0 and \
            git(root, "merge-base", "--is-ancestor", tip, ref).returncode == 0
    except Exception:  # noqa: BLE001 - fail-safe: what cannot be proved is not carried
        return False


def _not_carried(release: str, base_commit: str) -> bool:
    sys.stderr.write(f"[compliance] release audit record for {release} not carried: tag {release} does not prove its base commit "
                     f"{base_commit[:7] or '(none recorded)'}: the tag is missing, moved without proof, signed or reworded, or "
                     f"origin/<default> was not found or does not hold its commit (run git fetch origin if the release was merged)\n")
    return False


def _tag_marks_record(root: Path, local_root: Path, loaded: tuple[str, dict | None]) -> bool:
    """``True`` unless the local record names a release whose tag is missing or sits on another commit.

    The record is written right after the audit, before the manifests are verified and the tag is made. A release that
    aborts there and is cut again must not leave its first attempt's record in the next release's documents. Fail-safe:
    anything this cannot prove (no tag, a tag on another commit, a record without its base commit) skips the record; it
    never carries a wrong claim.

    Every proof counts only once the tag's commit is on ``origin/<default>`` (:func:`_on_default_branch`): the local tag
    of a release whose PR is still open, or was closed unmerged, proves nothing.

    The tag marks the audited commit R, or, once ``push-tag`` has moved it onto the PR's squash/rebase merge commit S, S
    with proof that S is R's merge: the release record (``release_state.json``: R as ``commit``, S as ``published_commit``)
    or the annotated tag's own message naming R (:func:`_tag_names_commit`).
    """
    status, local = loaded
    if status != record_lib.VALID or local is None:
        return True   # nothing to judge here: the record layer decides (an absent or damaged record is not carried)
    release, base = local["release"], local.get("base_commit") or ""
    if not _SHA.fullmatch(base):
        return _not_carried(release, base)
    for tag in dict.fromkeys((release, "v" + release.lstrip("v"))):
        done = git(root, "rev-parse", "-q", "--verify", f"refs/tags/{tag}^{{commit}}")
        tip = (done.stdout or "").strip()
        if done.returncode != 0 or not tip or not _on_default_branch(root, tip):
            continue
        if tip.startswith(base):
            return True
        proved = _published_state(tag, base, root, local_root).get("published_commit")
        if proved and proved == tip:
            return True   # push-tag moved the tag onto the merge commit it proved for this release
        if _tag_names_commit(root, tag, base):
            return True   # the same proof, read from the tag's own message: it outlives a deleted worktree
    return _not_carried(release, base)


def promote(root: Path) -> tuple[bool, bytes | None | object]:
    """Release producer (``--stage``), BEFORE the documents are regenerated: carry the local post-commit record into
    the committed slot, so the banner the documents render is the record the release commit will carry."""
    path = root / record_lib.REL
    try:
        before = path.read_bytes() if path.is_file() else None
    except OSError:
        return False, _UNREAD
    try:
        local_root = _local_root(root)
        loaded = record_lib.load(local_root, record_lib.RUNTIME_REL)   # read once: what is proved is what is copied
        if not _tag_marks_record(root, local_root, loaded):
            return False, before
        return record_lib.promote(root, local_root, loaded), before
    except Exception:  # noqa: BLE001 - a record that cannot be carried is no reason to stop a release
        return False, before


def record_bytes(root: Path) -> dict[str, bytes]:
    """The committed slot as the ``--pr`` delivery carries it (``{}`` when there is none)."""
    try:
        return {record_lib.REL: (root / record_lib.REL).read_bytes()}
    except OSError:
        return {}


def unpromote(root: Path, before: bytes | None | object) -> None:
    """A refused or crashed stage puts the committed slot back as it found it (a dirty tree stops the next run's preflight)."""
    if before is _UNREAD:
        return
    path = root / record_lib.REL
    try:
        if before is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(before)
    except OSError:
        pass
    git(root, "reset", "-q", "HEAD", "--", record_lib.REL)   # a refused or failed run leaves nothing staged either


def stage_record(root: Path, result: dict) -> None:
    """Release producer, after delivery: stage the committed slot and name it in the release commit's pathspec."""
    if result.get("status") == "ok" and (root / record_lib.REL).is_file():
        if git(root, "add", "-f", "--", record_lib.REL).returncode == 0:   # a slot that is not staged must not be named in the commit
            result.setdefault("evidence_pathspec", []).append(record_lib.REL)
        else:
            result["status"] = "stage_failed"   # the documents were rendered from this record: a release without it would disagree with them
            result["detail"] = "git could not stage the release audit record - do NOT tag; the documents name a record the commit would not carry; the working tree still holds the regenerated documents, none of them staged"
