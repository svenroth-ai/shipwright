"""The release audit's own record: one shape, one slot, written only by the release.

Brief ``agent-docs`` A1a (decision 6c-1: its own file). The compliance documents name the audit **of their
release** ("Audit for release v0.38.0 (base abc1234): 3 open findings") instead of the date of whichever
on-demand run happened last. Two places hold the record:

* ``RUNTIME_REL`` (gitignored): what the post-commit release audit just measured. Written by the release
  path only, never by an on-demand ``run_audit.py`` run (those keep ``last_audit`` / ``last_full_audit``
  in the compliance config and cannot replace this slot).
* ``REL`` (committed, in the compliance directory): the slot the documents render. A commit cannot name its
  own SHA, so the record names the **base commit** the audit ran on, and it reaches the repository with the
  next producer that commits compliance evidence (:func:`promote`), so another clone or CI sees "unverified".

Record: ``{kind, release, base_commit, ran_at, scope, verdict, open_findings, checks, verified}``.
``verified`` is false when the audit failed to run, did not complete, or its open-finding ids differ from the
ids the caller expected (``mismatch``). None of these ever stops a release; each leaves a triage card.
Optional ``open_ids`` (A1b) are the open-finding check ids of the audit, so the post-commit audit can compare with the record the
release commit carries. Optional ``previous_unverified`` (A1b) names the release before this one when its audit ended unverified: the record
a release commits is written BEFORE its commit, so the post-commit result of the release before is carried this way.

Stdlib only, loadable under any package name (the compliance plugin and the shared tools both import it).
"""

from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

REL = ".shipwright/compliance/release-audit.json"
RUNTIME_REL = ".shipwright/runtime/release_audit.json"
SLOT = "last_release_audit"
KIND = "release"
SCOPE = "release"

ABSENT, VALID, INVALID = "absent", "valid", "invalid"

#: Why a record is not verified (the card names it).
OUTCOME_VERIFIED = "verified"
OUTCOME_FAILED = "audit_failed"        # the audit did not run at all
OUTCOME_INCOMPLETE = "incomplete"      # it ran, but its coverage was not complete
OUTCOME_MISMATCH = "mismatch"          # complete, but the open-finding ids differ from the expected ones

_VERDICTS = ("pass", "fail", "incomplete", "unknown")
_RELEASE = re.compile(r"v?[0-9][0-9A-Za-z.+-]{0,39}")
_SHA = re.compile(r"[0-9a-f]{7,64}")
_CHECK_KEYS = ("total", "pass", "fail", "skip")


def _count(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def _utc(value: str) -> datetime:
    """A stamp as an aware instant; a naive one (hand-edited) is read as UTC so the two can be compared."""
    when = datetime.fromisoformat(value)
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def _timestamp(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        return ""
    try:
        datetime.fromisoformat(value)
    except ValueError:
        return ""
    return value


def build(*, release: str, base_commit: str, ran: bool, summary: dict | None, expected_ids: list[str] | None,
          ran_at: str) -> tuple[dict, str]:
    """``(record, outcome)`` from what the audit run left. Pure; ``summary`` is ``release_audit_summary.read``."""
    # Fail closed: only a run with a readable summary that says its coverage was complete can be verified.
    complete = ran and summary is not None and summary.get("complete") is True
    if not ran:
        outcome = OUTCOME_INCOMPLETE if summary is not None else OUTCOME_FAILED
    elif not complete:
        outcome = OUTCOME_INCOMPLETE
    elif expected_ids is not None and (summary.get("ids") is None or sorted(set(expected_ids)) != summary["ids"]):
        outcome = OUTCOME_MISMATCH   # ids to compare against, none (or other ones) reported
    else:
        outcome = OUTCOME_VERIFIED
    failing = summary["failing"] if complete else None
    verdict = "incomplete" if not complete else "fail" if failing else "pass"
    record = {"kind": KIND, "release": release, "base_commit": base_commit, "ran_at": ran_at, "scope": SCOPE,
              "verdict": verdict, "open_findings": failing,
              **({"open_ids": list(summary["ids"])} if complete and isinstance(summary.get("ids"), list) else {}),
              "checks": dict(summary["checks"]) if complete and summary.get("checks") else {},
              "verified": outcome == OUTCOME_VERIFIED}
    return record, outcome


def parse(block: object) -> dict | None:
    """One stored record, validated; ``None`` = present but not trustworthy. Missing optional keys are fine."""
    if not isinstance(block, dict):
        return None
    release, ran_at = block.get("release"), _timestamp(block.get("ran_at"))
    if not isinstance(release, str) or not _RELEASE.fullmatch(release) or not ran_at:
        return None
    base = block.get("base_commit")
    checks = block.get("checks")
    verdict = block.get("verdict")
    prev, ids = block.get("previous_unverified"), block.get("open_ids")
    return {
        **({"open_ids": sorted({i for i in ids if isinstance(i, str)})} if isinstance(ids, list) else {}),
        **({"previous_unverified": prev} if isinstance(prev, str) and _RELEASE.fullmatch(prev) else {}),
        "kind": KIND, "release": release, "ran_at": ran_at, "scope": SCOPE,
        "base_commit": base if isinstance(base, str) and _SHA.fullmatch(base) else "",
        "verdict": verdict if verdict in _VERDICTS else "unknown",
        "open_findings": _count(block.get("open_findings")),
        "checks": {k: n for k in _CHECK_KEYS if isinstance(checks, dict) and (n := _count(checks.get(k))) is not None},
        "verified": block.get("verified", True) is True,   # a missing key is an older record; anything but a true boolean is not verified
    }


def load(root: Path | str, rel: str = REL) -> tuple[str, dict | None]:
    """``(status, record)``: ABSENT / VALID / INVALID. A damaged file is never "no audit"."""
    path = Path(root) / rel
    if not path.is_file():
        return ABSENT, None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))   # a BOM from a Windows editor is not damage
    except (OSError, ValueError):
        return INVALID, None
    record = parse(data.get(SLOT)) if isinstance(data, dict) else None
    return (VALID, record) if record else (INVALID, None)


def write(root: Path | str, record: dict, rel: str = REL) -> Path:
    """Atomic replace; raises ``OSError`` (the caller decides what a failed bookkeeping write means)."""
    path = Path(root) / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(root) / RUNTIME_REL
    scratch.parent.mkdir(parents=True, exist_ok=True)
    part = scratch.with_name(f"{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.part")   # never beside a tracked slot: a torn temp file there would block the release as an unrelated change
    try:
        part.write_text(json.dumps({"schema": 1, SLOT: record}, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        os.replace(part, path)
    except OSError:
        part.unlink(missing_ok=True)
        raise
    return path


def promote(root: Path | str, local_root: Path | str | None = None, loaded: tuple[str, dict | None] | None = None) -> bool:
    """Copy the local post-commit record into the committed slot when it is newer. ``True`` = the file changed.

    ``local_root`` is where the local record lives (the main checkout: releases run in per-session worktrees that are
    deleted after the merge); the slot is always written under ``root``. A committed stamp from the future (clock skew,
    a hand edit) never freezes the slot. ``loaded`` is the ``(status, record)`` a caller already judged: it is copied as is,
    never read a second time (another worktree may have swapped the file in between).
    """
    status, local = loaded or load(local_root or root, RUNTIME_REL)
    if status != VALID or local is None:
        return False
    status, committed = load(root)
    if status == VALID and committed is not None and _utc(local["ran_at"]) <= _utc(committed["ran_at"]) <= datetime.now(timezone.utc) + timedelta(days=1):
        return False   # the committed slot is as new (or newer): nothing to carry
    try:
        write(root, local)
    except OSError:
        return False
    return True


def line(record: dict) -> str:
    """The banner sentence: ``Audit for release v0.38.0 (base abc1234), ran 2026-12-04: 3 open findings`` (+ ``, unverified``)."""
    base = f" (base {record['base_commit'][:7]})" if record.get("base_commit") else ""
    open_n = record.get("open_findings")
    if record.get("verdict") == "incomplete":
        said = "audit did not complete"
    elif open_n is None:
        said = "open findings not reported"
    else:
        said = f"{open_n} open finding{'' if open_n == 1 else 's'}"
    tail = "" if record.get("verified", True) else ", unverified"
    if record.get("previous_unverified"):   # the release before this one ended with an audit that could not be verified
        tail += f"; previous release audit ({record['previous_unverified']}) unverified"
    try:
        ran = f", ran {_utc(record['ran_at']).date().isoformat()}"
    except (KeyError, TypeError, ValueError):
        ran = ""
    return f"Audit for release {record['release']}{base}{ran}: {said}{tail}"
