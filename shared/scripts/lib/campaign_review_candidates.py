"""Do not skip a campaign review while a reply from an earlier pin is unrecorded."""

from __future__ import annotations

import os
import subprocess
import tempfile
from collections.abc import Callable, Iterable
from hashlib import sha256
from pathlib import Path

from .campaign_review_rechecks import KEY
from .review_discard import is_discarded
from .review_payloads import CANONICAL_PAYLOAD_BASENAMES, ReviewFindingsError, round_evidence_from_text
from .review_record_core import entry_for, record_path
from .review_record_schema import is_safe_run_id
from .review_rounds import COMMIT_SHA, NATIVE_REVIEWERS, commit_descends
from tools.verifiers.git_blob_read import committed_bytes_reader


def _candidate_directory(root: Path, run_id: str) -> Path:
    if not is_safe_run_id(run_id):
        raise ValueError("invalid run id for review candidates")
    return root / ".shipwright" / "runs" / run_id / "review-candidates"


def candidate_path(root: Path, run_id: str, kind: str, pin: str) -> Path:
    if kind not in NATIVE_REVIEWERS or not COMMIT_SHA.fullmatch(pin):
        raise ValueError("campaign candidates require a native role and a full review pin")
    return _candidate_directory(root, run_id) / pin / CANONICAL_PAYLOAD_BASENAMES[kind]


def publish_candidate(root: Path, run_id: str, kind: str, pin: str, text: str) -> Path:
    """Publish a complete reply at the recovery path, without replacing any earlier reply."""
    target = candidate_path(root.resolve(), run_id, kind, pin)
    directory = target.parent
    if directory.resolve() != directory:
        raise ValueError("review candidate directory is redirected")
    directory.mkdir(parents=True, exist_ok=True)
    # A same-directory hard link publishes the complete file exclusively. A mount
    # without hard links fails closed rather than exposing a partial candidate.
    with tempfile.TemporaryDirectory(prefix=".review-", dir=directory, ignore_cleanup_errors=True) as scratch:
        staged = Path(scratch) / target.name
        staged.write_text(text, encoding="utf-8", newline="\n")
        os.link(staged, target)
    return target


def keep_replaced_pass(directory: Path, current: dict, entry: dict) -> None:
    """A later round replaces a PASS: keep its exact reply in the row that becomes history."""
    kind, old = entry["review_type"], current.get("reviewed_commit")
    if kind not in NATIVE_REVIEWERS or current.get("verdict") != "pass" or old == entry.get("reviewed_commit"):
        return
    # The canonical file may already hold the new reply; the saved candidate at the old pin still holds this one.
    saved = directory.parents[3] / ".shipwright" / "runs" / directory.name / "review-candidates" / str(old)
    for folder in (directory, saved):
        try:
            text = (folder / CANONICAL_PAYLOAD_BASENAMES[kind]).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            continue
        if sha256(text.encode("utf-8")).hexdigest() == current.get("payload_sha256"):
            current["pass_reply"] = text
            return


def _recorded(record: dict, kind: str, pin: str, text: str,
              canonical_texts: Callable[[str, bool], Iterable[str]]) -> bool:
    digest = sha256(text.encode("utf-8")).hexdigest()

    def matches(item: dict) -> bool:
        verdict = item.get("verdict")
        if (item.get("review_type") != kind or item.get("reviewed_commit") != pin
                or item.get("payload_sha256") != digest or verdict not in {"pass", "reject"}):
            return False
        try:
            round_evidence_from_text(NATIVE_REVIEWERS[kind], text, verdict, pin)
        except ReviewFindingsError:
            return False
        return True

    if is_discarded(record, kind, pin, text):
        return True  # a person set this unusable reply aside (tools/discard_review_candidate.py)
    if any(item.get("reply") == text and matches(item) for item in record.get(KEY, [])):
        return True
    row = entry_for(record, kind)
    history = row.get("superseded", [])
    if any(item.get("rejection_reply") == text and item.get("verdict") == "reject" and matches(item)
           for item in (row, *history)):
        return True
    if any(item.get("pass_reply") == text and item.get("verdict") == "pass" and matches(item) for item in history):
        return True
    if matches(row) and any(blob == text for blob in canonical_texts(kind, False)):
        return True
    return (any(matches(item) for item in history)
            and any(blob == text for blob in canonical_texts(kind, True)))


def _committed_replies(root: Path, run_id: str, head: str, kind: str, history: bool) -> Iterable[str]:
    path = record_path(Path(), run_id).with_name(CANONICAL_PAYLOAD_BASENAMES[kind]).as_posix()
    commits = [head]
    if history:
        log = subprocess.run(["git", "-C", str(root), "--literal-pathspecs", "log", "--full-history",
                              "--format=%H", head, "--", path], capture_output=True, check=True,
                             encoding="ascii", timeout=60)
        commits.extend(sha for sha in log.stdout.splitlines() if COMMIT_SHA.fullmatch(sha) and sha != head)
    for sha in commits:
        raw = committed_bytes_reader(root, sha)(path)
        if raw is not None:
            yield raw.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def prior_candidate_problem(root: Path, run_id: str, head: str, record: dict, *,
                            skip_head: bool = False, recording: tuple[str, str, str] | None = None,
                            include_passes: bool = True) -> str | None:
    """Require the exact reply, not a bare row or digest. During recording, recover oldest first."""
    if not is_safe_run_id(run_id):
        return "invalid run id for review candidate recovery"
    directory = _candidate_directory(root, run_id)
    try:
        if not directory.resolve().is_relative_to(root.resolve()):
            return "review candidates directory escapes the unit worktree"
        try:
            pins = sorted(directory.iterdir())
        except FileNotFoundError:
            return None
        for folder in pins:
            pin = folder.name
            if (skip_head and pin == head) or not COMMIT_SHA.fullmatch(pin):
                continue
            if recording and pin != recording[1] and commit_descends(root, recording[1], pin):
                continue  # recover an older review before any queued descendant
            if folder.is_symlink() or not folder.is_dir():
                return f"cannot read review candidates for {pin[:12]}"
            for kind in ((recording[0],) if recording else NATIVE_REVIEWERS):
                path = folder / CANONICAL_PAYLOAD_BASENAMES[kind]
                if path.is_symlink():
                    return f"`{kind}` review candidate for {pin[:12]} is a symlink"
                try:
                    text = path.read_text(encoding="utf-8")
                except FileNotFoundError:
                    continue
                if recording == (kind, pin, text):
                    continue
                if not include_passes and (not recording or pin != recording[1]):
                    try:
                        round_evidence_from_text(NATIVE_REVIEWERS[kind], text, "pass", pin)
                    except ReviewFindingsError:
                        pass  # A rejection or unusable answer still needs recovery.
                    else:
                        continue
                if not _recorded(record, kind, pin, text, lambda k, history: _committed_replies(root, run_id, head, k, history)):
                    return (f"Unrecorded `{kind}` reply at {path.relative_to(root).as_posix()}; "
                            f"recover and commit it with its original review pin {pin} before continuing.")
    except (OSError, ValueError, TypeError, AttributeError, RuntimeError, subprocess.SubprocessError) as exc:
        return f"cannot verify prior review candidates ({type(exc).__name__})"
    return None
