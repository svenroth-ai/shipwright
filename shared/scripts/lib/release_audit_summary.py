"""What a release audit found, as one small record the release summary can show.

The release audit (``audit_compliance_lifecycle.py --scope release``) writes its findings to the triage
backlog and exits 0 unless its coverage is incomplete, so a release goes through whatever it found. By
operator decision (2026-12-03) it must not block; it must not be overlooked either. The audit hands this
record to its caller through a file (``--summary-out``): the caller sees the audit's stdout only as a
truncated head, so the counts cannot ride on it.
"""

from __future__ import annotations

import json
from pathlib import Path

TRIAGE = ".shipwright/triage.jsonl"


def _count(value: object) -> int:
    """A non-negative integer count; a bool, a string or None is no count."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else 0


def summarize(result: dict) -> dict:
    """``{"failing", "mirrored", "triage", "ids", "checks", "complete"}`` from the lifecycle result.

    ``ids`` (the failing check ids, sorted) and ``checks`` (status counts) feed the release audit record
    (``release_audit_record``); ``complete`` is the audit's own coverage verdict.
    """
    findings = [f for f in (result.get("findings") or {}).get("findings") or [] if isinstance(f, dict)]
    failing = sum(1 for f in findings if f.get("status") == "fail")
    mirror = result.get("mirror") or {}
    mirrored = _count(mirror.get("appended")) + _count(mirror.get("amended"))   # a rolling bundle is amended, not appended
    ids = sorted({str(f.get("check_id")) for f in findings if f.get("status") == "fail" and f.get("check_id")})
    checks = {"total": len(findings), **{s: sum(1 for f in findings if f.get("status") == s) for s in ("pass", "fail", "skip")}}
    complete = bool((result.get("coverage") or {}).get("complete"))
    return {"failing": failing, "mirrored": mirrored, "triage": TRIAGE, "ids": ids, "checks": checks, "complete": complete}


def write(path: str | Path, result: dict) -> bool:
    """Best-effort: a summary that cannot be written never changes the audit's verdict or exit code."""
    try:
        Path(path).write_text(json.dumps(summarize(result)), encoding="utf-8")
        return True
    except Exception:  # noqa: BLE001 - a summary must never change the audit's verdict, whatever the result looks like
        return False


def read(path: str | Path) -> dict | None:
    """The record ``write`` left, or ``None`` when it is missing or malformed."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("failing"), int) or isinstance(data.get("failing"), bool):
        return None
    mirrored = data.get("mirrored")
    ids = data.get("ids")
    checks = data.get("checks")
    return {"failing": data["failing"], "mirrored": _count(mirrored), "triage": TRIAGE,
            "ids": sorted({i for i in ids if isinstance(i, str)}) if isinstance(ids, list) else None,   # None: an older audit that did not say
            "checks": {k: _count(v) for k, v in checks.items() if k in ("total", "pass", "fail", "skip")} if isinstance(checks, dict) else {},
            "complete": data.get("complete") is True}


def line(summary: dict | None) -> str:
    """The one stderr line a release shows after its audit ran."""
    if summary is None:
        return "[compliance] release audit ran; its findings summary is unavailable (see the audit output above)."
    failing = summary["failing"]
    if failing == 0:
        return "[compliance] release audit: no failing findings."
    return (f"[compliance] release audit: {failing} failing finding(s); {summary['mirrored']} item(s) written to "
            f"{summary['triage']}. The release is NOT blocked by them; fix or triage them.")
