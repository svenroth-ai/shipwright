"""The release audit BEFORE the release commit (agent-docs A1b), called by ``refresh_compliance_docs.py --stage --release``.

Order, in one call: the documents are regenerated and staged (the caller's first pass); the ``candidate`` scope audits the
working tree; the result is written as the committed release record (``release_audit_record.REL``); the documents are
regenerated a second time, so the banner in every one of them names THIS release's audit; the record and the documents are
staged. The post-commit audit (``release_audit_flow``) then runs again and compares its open-finding ids with the ones the
release commit's own record carries (``open_ids``, read by ``release_precommit_record``); a difference only marks the local record unverified (A1a), and the next release's
banner says "previous release audit unverified".

The second pass is the producer's own convergence loop, so the banner is a fixpoint by construction: the audit line is a
function of the record alone (``tests/test_release_audit_candidate.py`` renders it twice). No audit outcome stops the release,
and no card is written here: a card in a tracked ``triage.jsonl`` would dirty the tree the release commit is checked against;
the post-commit audit writes it, from the record the commit carries.
"""

from __future__ import annotations

import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parent.parent  # shared/scripts
sys.path.insert(0, str(_SCRIPTS_DIR))

from lib import release_audit_record as record_lib  # noqa: E402
from lib.compliance_audit_spawn import lifecycle_argv  # noqa: E402
from lib.compliance_refresh import REFRESH_SET  # noqa: E402
from lib.release_audit_summary import line as summary_line, read as read_summary  # noqa: E402
from tools import release_audit_flow as flow, release_dashboard  # noqa: E402
from tools.compliance_refresh_produce import produce  # noqa: E402

#: Always allowed in the dirty-tree check: the evidence producer's own files and the record. The event files the producer writes
#: while it runs (a grade_snapshot event) are named by the caller (``release_sync``), which owns the event homes.
_ALWAYS = (*sorted(REFRESH_SET), record_lib.REL, release_dashboard.REL)


def _audit(root: Path, lifecycle: Path, spawn, paths: list[str]) -> tuple[dict, dict | None]:
    argv = [*lifecycle_argv(lifecycle), "--scope", "candidate", "--project-root", str(root)]
    for rel in dict.fromkeys([*paths, *_ALWAYS] if paths else []):   # no caller pathspec: the scope refuses, the audit did not run
        argv += ["--release-path", rel]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        out = Path(tmp) / "audit-summary.json"
        audit = spawn([*argv, "--summary-out", str(out)])
        return audit, read_summary(out)


def _previous_unverified(root: Path, release: str) -> str | None:
    """The release before this one, when the committed slot says its audit was unverified (this release's own earlier record
    on a re-run passes its own ``previous_unverified`` on)."""
    status, prev = record_lib.load(root)
    if status != record_lib.VALID or prev is None:
        return None
    if prev["release"] == release:
        return prev.get("previous_unverified")
    return None if prev.get("verified", True) else prev["release"]


def run(root: Path, delivered: dict, *, release: str, run_id: str, base_sha: str, paths: list[str], allow_shrink: bool | frozenset[str],
        deliver, lifecycle: Path, spawn, clock=lambda: datetime.now(timezone.utc)) -> dict:
    """Audit, record, regenerate, stage. Returns the result to print: ``delivered`` unchanged when the record could not be
    written (the documents then do not name this audit; the post-commit record still follows), else the second delivery's."""
    try:
        audit, findings = _audit(root, lifecycle, spawn, paths)
    except Exception as exc:  # noqa: BLE001 - an audit that cannot start is an audit that did not run, never a stop
        audit, findings = {"ran": False, "detail": type(exc).__name__}, None
    if audit["ran"] and findings is None:   # ran, but left no readable summary: it did not complete
        audit = {"ran": False, "detail": "no readable audit summary"}
    record, outcome = record_lib.build(release=release, base_commit=base_sha, ran=bool(audit["ran"]), summary=findings,
                                       expected_ids=None, ran_at=clock().isoformat(timespec="seconds"))
    before = _previous_unverified(root, release)
    if before:
        record["previous_unverified"] = before
    sys.stderr.write(summary_line(findings).replace("release audit", "release audit (before the commit)") + "\n" if audit["ran"]
                     else f"[compliance] release audit before the commit did not complete: {' '.join(str(audit['detail']).split())[:200]}. "
                          "The release goes ahead; the record says unverified.\n")
    try:
        record_lib.write(root, record)
    except OSError as exc:
        sys.stderr.write(f"[compliance] release audit record not written: {type(exc).__name__}\n")
        return delivered
    produced, payload = produce(root, run_id, base_sha, release, allow_shrink=allow_shrink)
    produced["run_id"] = run_id
    if produced["status"] != "ok":
        return produced
    again = deliver(root, produced, payload, release)
    flow.stage_record(root, again)
    again["release_audit_candidate"] = {"outcome": outcome, "verified": record["verified"], "open_findings": record["open_findings"]}
    return again
