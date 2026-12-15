"""Append-only receipts for fresh campaign reviews of an already accepted stage.

The active PASS and its canonical reply do not change. A supplemental REJECT is
binding on both delivery gates until a later, content-distinct same-stage PASS.
"""

from __future__ import annotations

from pathlib import Path

from .review_payloads import ReviewFindingsError, round_evidence_from_text
from .review_rounds import COMMIT_SHA, NATIVE_REVIEWERS, REJECTION_CODES, commit_descends
from .review_subject import subject_changes

KEY = "campaign_rechecks"


def receipt_for(entry: dict, reply: str) -> dict:
    return {key: entry[key] for key in ("review_type", "reviewed_commit", "verdict", "payload_sha256")} | {
        "reply": reply,
    }


def evaluate(root: Path | str, record: dict, head: str) -> tuple[dict[str, str], dict[str, str]]:
    """Return supplemental PASS pins and blocking REJECT pins; bad evidence raises ValueError."""
    run_id = str(record.get("run_id") or "")

    def changes(before: str, after: str) -> set[str]:
        return subject_changes(root, before, after, run_id=run_id)

    receipts = record.get(KEY, [])
    if not isinstance(receipts, list):
        raise ValueError(f"{KEY} is not a list")
    passed: dict[str, str] = {}
    blocked: dict[str, str] = {}
    rejected: dict[str, set[str]] = {}
    accepted_fixes: dict[str, dict[str, set[str]]] = {}
    previous: dict[str, str] = {}

    def restored_rejection(kind: str, pin: str) -> str | None:
        return next((rejected_pin for rejected_pin, fixed in accepted_fixes.get(kind, {}).items()
                     if fixed - subject_changes(root, rejected_pin, pin, run_id=run_id, protected_paths=fixed)), None)

    for row in receipts:
        if not isinstance(row, dict):
            raise ValueError("campaign recheck is not an object")
        kind, pin, verdict, text = (row.get(k) for k in ("review_type", "reviewed_commit", "verdict", "reply"))
        if (not isinstance(kind, str) or kind not in NATIVE_REVIEWERS or not isinstance(pin, str)
                or not COMMIT_SHA.fullmatch(pin) or not isinstance(text, str)
                or not (verdict == "pass" or (verdict == "reject" and kind in REJECTION_CODES))):
            raise ValueError("invalid campaign recheck")
        if not commit_descends(root, previous.get(kind, pin), pin) or not commit_descends(root, pin, head):
            raise ValueError("campaign recheck does not follow the reviewed history")
        previous[kind] = pin
        try:
            _, evidence, _ = round_evidence_from_text(NATIVE_REVIEWERS[kind], text, verdict, pin)
        except ReviewFindingsError as exc:
            raise ValueError("invalid campaign recheck reply") from exc
        if evidence["payload_sha256"] != row.get("payload_sha256"):
            raise ValueError("campaign recheck reply differs from its recorded digest")
        if verdict == "reject":
            rejected.setdefault(kind, set()).add(pin)
            blocked[kind] = pin
            passed.pop(kind, None)
        else:
            if any(not changes(prior, pin) for prior in rejected.get(kind, ())):
                raise ValueError("campaign PASS has unchanged reviewed content from an archived rejection")
            if restored := restored_rejection(kind, pin):
                raise ValueError(f"campaign stage is still rejected: PASS restores an accepted fix for {restored[:12]}")
            # A rejection is closed by its first acceptable PASS. Keep every closed fix.
            if pending := blocked.pop(kind, None):
                accepted_fixes.setdefault(kind, {})[pending] = changes(pending, pin)
            passed[kind] = pin
    for kind, pins in rejected.items():
        if kind not in blocked:
            restored = restored_rejection(kind, head)
            if restored is None:
                restored = next((pin for pin in sorted(pins) if not changes(pin, head)), None)
            if restored:
                blocked[kind] = restored
    return passed, blocked


def blocker(blocked: dict[str, str]) -> str:
    return ", ".join(f"campaign `{kind}` rejected {pin[:12]}" for kind, pin in blocked.items())
