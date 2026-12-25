"""Which saved reviewer replies a person may set aside, and which rows count.

One predicate for the tool that writes a ``discarded_candidates`` row and for the
candidate check that reads it, so a row for a rejection is ignored wherever it
came from. A reply that reads as a rejection is never discardable.
"""

from __future__ import annotations

import json
import re

from .review_finding_shape import coerce_severity
from .review_payloads import ReviewFindingsError, round_evidence_from_text
from .review_rounds import NATIVE_REVIEWERS

DISCARDED = "discarded_candidates"
_BLOCKING = {"high", "critical", "blocker"}
_SHAPE_KEYS = ("verdict", "review", "doubts", "spec_citations")
# For a reply with no readable JSON shape: strict, over-refusing on purpose.
_REJECTION_PROSE = re.compile(
    r"(?i)\breject\w*|\bseverity\b\W*(?:high|critical|blocker)\b|\"spec_citations\"\s*:\s*\[\s*[^\]\s]")


def reads_as_rejection(text: str) -> bool:
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict) or not any(key in data for key in _SHAPE_KEYS):
        return bool(_REJECTION_PROSE.search(text))
    verdict = str(data.get("verdict", "")).strip().lower()
    if verdict.startswith(("reject", "fail", "block")) or data.get("spec_citations"):
        return True
    findings = [item for key in ("review", "doubts") if isinstance(data.get(key), list) for item in data[key]]
    for item in findings:
        severity = item.get("severity") if isinstance(item, dict) else None
        word = coerce_severity(severity) or str(severity or "").strip(" *[]()_`").lower()
        if word.startswith(tuple(_BLOCKING)):
            return True
    return False


def has_usable_verdict(kind: str, text: str, pin: str) -> bool:
    for verdict in ("pass", "reject"):
        try:
            round_evidence_from_text(NATIVE_REVIEWERS[kind], text, verdict, pin)
            return True
        except ReviewFindingsError:
            continue
    return False


def is_discarded(record: dict, kind: str, pin: str, text: str) -> bool:
    rows = record.get(DISCARDED)
    return (not reads_as_rejection(text)
            and any(isinstance(row, dict) and (row.get("review_type"), row.get("reviewed_commit"), row.get("reply"))
                    == (kind, pin, text) for row in (rows if isinstance(rows, list) else [])))
