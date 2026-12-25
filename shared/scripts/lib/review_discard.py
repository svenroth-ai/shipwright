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
_MINOR = {"low", "medium"}
_SHAPE_KEYS = ("verdict", "review", "doubts", "spec_citations")
# Strict and over-refusing on purpose: the only text not searched is a finding marked minor.
_LEVEL = r"(?:high|critical|blocker)"
_REJECTION = re.compile(
    r"(?im)\breject\w*|\bverdict\b\W*(?:fail|block)"
    rf"|\bseverity\b\W*{_LEVEL}\b|\b{_LEVEL}\W+severity\b|^[\W\d]*{_LEVEL}\b|\[{_LEVEL}\]"
    r"|\"spec_citations\"\s*:\s*\[\s*[^\]\s]")


def _is_minor(finding: object) -> bool:
    return isinstance(finding, dict) and coerce_severity(finding.get("severity")) in _MINOR


def reads_as_rejection(text: str) -> bool:
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        data = None
    if isinstance(data, dict) and any(key in data for key in _SHAPE_KEYS):
        for key in ("review", "doubts"):
            if isinstance(data.get(key), list):
                data[key] = [item for item in data[key] if not _is_minor(item)]
        text = json.dumps(data, ensure_ascii=False)
    return bool(_REJECTION.search(text))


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
    return (not reads_as_rejection(text) and not has_usable_verdict(kind, text, pin)
            and any(isinstance(row, dict) and (row.get("review_type"), row.get("reviewed_commit"), row.get("reply"))
                    == (kind, pin, text) for row in (rows if isinstance(rows, list) else [])))
