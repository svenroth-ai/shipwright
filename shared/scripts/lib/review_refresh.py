"""Which reviews went stale at ``head``, why, and what to type to re-record them.

``review_attestation`` answers one yes/no; after a squash or a merge of ``main`` the
orchestrator needs more: the state of EACH of spec, code and doubt
(``current | stale | missing``), the files that made a review stale, an evidence line
when the head tree equals the reviewed tree (a squash rewrote the commits, not the
content), and the exact ``record_review_pass.py`` line per review that needs one.

The report decides nothing (P4): a re-record is the orchestrator's call, and the
attestation RULE stays ``review_attestation.attest`` -- this module only reads the
per-review states it exposes. ``temp_commit`` previews the record commit without
moving any ref.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import tempfile
from pathlib import Path

from lib.review_attestation import (
    CURRENT, STALE, _SHA_RE, _code_changes, _git, _load_reviews, attest, record_rel, review_states,
)
from lib.model_tier_config import TIERS
from lib.review_payloads import CANONICAL_PAYLOAD_BASENAMES
from lib.review_record_core import ReviewRecordError, record_dir, record_path

REVIEWERS = {"spec": "spec-reviewer", "code": "code-reviewer", "doubt": "doubt-reviewer"}
_RECORD_TOOL = Path(__file__).resolve().parent.parent / "tools" / "record_review_pass.py"


def _tree(root: Path, commit: str) -> str | None:
    out = _git(root, "rev-parse", "--verify", "--quiet", f"{commit}^{{tree}}")
    return out.stdout.strip() if out.returncode == 0 else None


def _evidence(root: Path, reviewed: str, head: str, files: list[str]) -> str | None:
    """A line for the orchestrator's decision, or ``None`` when head descends from the reviewed
    commit (a later change or a merge: ``files`` already say what moved). It states what the
    comparison establishes and nothing more: it never calls a head current."""
    if _git(root, "merge-base", "--is-ancestor", reviewed, head).returncode == 0:
        return None
    before, after = _tree(root, reviewed), _tree(root, head)
    if before is None:
        return f"reviewed commit {reviewed[:12]} is not in this repository: its tree cannot be compared"
    if before == after:
        return (f"head tree {after[:12]} equals the tree of reviewed commit {reviewed[:12]}: the "
                "reviewed content is identical (a squash or rebase rewrote the commits, not the files)")
    if files:
        return None
    done = _git(root, "diff", "--name-only", "--no-renames", f"{reviewed}..{head}")
    if done.returncode != 0:
        return f"the comparison of reviewed commit {reviewed[:12]} with head {head[:12]} failed"
    named = [n for n in done.stdout.splitlines() if n]
    return (f"no code file differs between reviewed commit {reviewed[:12]} and head {head[:12]}; "
            f"{len(named)} non-code path(s) differ (e.g. {', '.join(named[:3])}): the reviewed code is "
            "present at head, the commits are not related")


def _command(root: Path, run_id: str, review_type: str, head: str, tier: str) -> str:
    """The exact line (a valid ``tier`` is the caller's check: a tier is never invented)."""
    payload = record_dir(root, run_id) / CANONICAL_PAYLOAD_BASENAMES[review_type]
    parts = ["uv", "run", str(_RECORD_TOOL), "record", "--project-root", str(root), "--run-id", run_id,
             "--review-type", review_type, "--status", "completed", "--from", REVIEWERS[review_type],
             "--payload-file", str(payload), "--recorded-by", REVIEWERS[review_type],
             "--verdict", "pass", "--reviewed-commit", head, "--model-tier", tier, "--force"]
    return " ".join(shlex.quote(p) for p in parts)


def _working_row(root: Path, run_id: str, review_type: str) -> dict | None:
    """The review's row in the working-tree record (``None`` when unreadable)."""
    try:
        data = json.loads(record_path(root, run_id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return ((data or {}).get("reviews") or {}).get(review_type) or {}


def _reply_passes(root: Path, run_id: str, review_type: str) -> bool:
    """Does the reply file itself say pass? A reply's own ``verdict`` (anything but pass is a no)
    and any high/critical finding in its lists are read from the file: a squash puts reply and
    record in one commit, so ordering alone cannot tell a rejected reply from the one recorded."""
    path = record_dir(root, run_id) / CANONICAL_PAYLOAD_BASENAMES[review_type]
    try:
        text = path.read_text(encoding="utf-8")
        start = text.find("{")
        data = json.loads(text) if text.lstrip().startswith("{") else json.loads(text[start:text.rindex("}") + 1])
    except (OSError, ValueError):
        return False
    if not isinstance(data, dict) or str(data.get("verdict", "pass")).lower() != "pass":
        return False
    items = [i for k in ("findings", "review", "doubts") for i in (data.get(k) if isinstance(data.get(k), list) else [])]
    return not any(isinstance(i, dict) and str(i.get("severity", "")).lower() in {"high", "critical", "blocking"} for i in items)


def _reply_differs(root: Path, run_id: str, review_type: str, head: str) -> bool:
    """Is the reviewer's reply file not the one the committed row came from?

    The printed line rebuilds the row from this file, so a newer reply must stop it: one on disk
    that differs from ``head``'s copy, or a copy committed AFTER the record last changed."""
    path = record_dir(root, run_id) / CANONICAL_PAYLOAD_BASENAMES[review_type]
    if not path.is_file():
        return True
    if _git(root, "ls-files", "--error-unmatch", "--", str(path)).returncode != 0 or _git(
            root, "diff", "--quiet", head, "--", str(path)).returncode != 0:
        return True
    last = [_git(root, "log", "-1", "--format=%H", head, "--", p).stdout.strip() for p in (path, record_path(root, run_id))]
    return not all(last) or (last[0] != last[1] and _git(root, "merge-base", "--is-ancestor", *last).returncode != 0)


def refresh_report(project_root: Path | str, run_id: str, head: str,
                   diff_lines: int | None = None) -> dict:
    """Per-review state at ``head`` plus, for each non-current one, what to do next.

    ``record_command`` is printed ONLY for a stale review whose reviewed code is unchanged at
    head (``files`` empty) and whose working-tree row and reply file equal the committed
    ones (a newer, unrecorded result is never overwritten). Where only ``docs/*.md`` changed, the line is
    under ``conditional_record_command``: docs count as code to the rule, so it is the
    orchestrator's call. Where code changed or no pass exists, the review has to run again
    and no line is printed that could record a pass nobody gave."""
    root = Path(project_root).resolve()
    states = review_states(root, run_id, head, diff_lines)
    reviews = (_load_reviews(root, run_id, head)[0]) or {}
    report: dict = {"head": head, "reviews": {},
                    "attested": attest(root, run_id, head, diff_lines)[0],
                    "note": "the orchestrator decides; a record line re-binds a pass whose reviewed code is "
                            "unchanged at head. Lines are POSIX-shell (Bash), not PowerShell"}
    for review_type, (state, reason) in states.items():
        row = reviews.get(review_type) or {}
        entry: dict = {"state": state, "reason": reason}
        reviewed = row.get("reviewed_commit") or ""
        rebind = docs_only = False
        if state == STALE and _SHA_RE.fullmatch(reviewed):
            files, error = _code_changes(root, reviewed, head)
            entry["reviewed_commit"] = reviewed
            entry["files"] = files or []
            if error:
                entry["files_error"] = error
            elif (note := _evidence(root, reviewed, head, entry["files"])):
                entry["evidence"] = note
            rebind = not error and not files
            docs_only = not error and bool(files) and all(f.startswith("docs/") and f.endswith(".md") for f in files)
        if (rebind or docs_only) and row.get("model_tier") not in TIERS:
            entry["next_step"] = "the row carries no valid model tier: recover it, or re-run the reviewer"
        elif (rebind or docs_only) and _working_row(root, run_id, review_type) != row:
            entry["next_step"] = "the working-tree record differs from the committed one: commit or discard it first"
        elif (rebind or docs_only) and _reply_differs(root, run_id, review_type, head):
            entry["next_step"] = ("the reviewer's reply on disk is missing, untracked or differs from the committed one: "
                                  "record or discard it first")
        elif (rebind or docs_only) and not _reply_passes(root, run_id, review_type):
            entry["next_step"] = f"the reviewer's reply does not say pass: re-run the {REVIEWERS[review_type]} at head"
        elif rebind or docs_only:
            entry["record_command" if rebind else "conditional_record_command"] = _command(
                root, run_id, review_type, head, row["model_tier"])
            entry["action"] = ("re-bind: the reviewed code is unchanged at head" if rebind else
                               "re-bind only if this docs change needs no new review: " + ", ".join(files[:3]))
        elif state != CURRENT:
            entry["next_step"] = f"re-run the {REVIEWERS[review_type]} at head, then record its new reply"
        report["reviews"][review_type] = entry
    return report


def _tmp_git(root: Path, index: str, *args: str, stdin: str | None = None):
    env = {**os.environ, "GIT_INDEX_FILE": index}
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, encoding="utf-8",
                          errors="replace", timeout=60, check=False, env=env, input=stdin)


def temp_commit(project_root: Path | str, run_id: str, message: str) -> tuple[str | None, str]:
    """A dangling commit = ``HEAD`` + the working-tree ``reviews.json``, built in a temporary
    index. No ref, no real index and no working-tree file is touched; nothing is pushed.
    ``(sha, error)``."""
    root = Path(project_root).resolve()
    try:
        path, rel = record_path(root, run_id), record_rel(run_id)
    except ReviewRecordError as exc:
        return None, f"no review record path for this run: {exc}"
    if not path.is_file():
        return None, f"no reviews.json at {path}"
    base = _git(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}").stdout.strip()  # one base for tree and parent
    if not base:
        return None, "HEAD does not resolve to a commit"
    blob = _git(root, "hash-object", "-w", "--path", rel, "--", str(path))
    if blob.returncode != 0:
        return None, f"git hash-object failed: {blob.stderr.strip()}"
    with tempfile.TemporaryDirectory() as tmp:
        index = str(Path(tmp) / "index")
        steps = (("read-tree", base),
                 ("update-index", "--add", "--cacheinfo", f"100644,{blob.stdout.strip()},{rel}"))
        for step in steps:
            done = _tmp_git(root, index, *step)
            if done.returncode != 0:
                return None, f"git {step[0]} failed: {done.stderr.strip()}"
        tree = _tmp_git(root, index, "write-tree")
        if tree.returncode != 0:
            return None, f"git write-tree failed: {tree.stderr.strip()}"
    made = _git(root, "-c", "commit.gpgsign=false", "commit-tree", tree.stdout.strip(), "-p", base, "-m", message)
    if made.returncode != 0:
        return None, f"git commit-tree failed: {made.stderr.strip()}"
    return made.stdout.strip(), ""
