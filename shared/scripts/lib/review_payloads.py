"""Turn a reviewer's reply *file* into normalized findings.

The layer between "an agent said something" and
:mod:`lib.review_findings` / :mod:`lib.review_prose`: it picks the adapter,
reads the file, and returns ``(findings, parse_status, raw_excerpt)``. Split out
of ``tools/record_review_pass.py`` to keep that CLI under the file limit, and
because deciding *how to read a payload* is reusable independently of the
command that stores it.
"""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Any

from .ac_verdicts import verdict_fields
from .external_review_strict import partial_legs_from_payload
from .review_finding_shape import TRUNCATION_MARKER
from .review_findings import (
    PARSE_PARTIAL,
    PARSE_STRUCTURED,
    PARSE_UNSTRUCTURED,
    ReviewFindingsError,
    extract_json_payload,
    extract_pinned_json_payload,
    from_code_reviewer,
    from_doubt_reviewer,
    from_external_prose,
    from_self_review,
    from_spec_reviewer,
)
from .review_notes import notes_fields
from .review_verdict import CURRENT_REVIEWER_ROSTERS, HISTORICAL_REVIEWER_PAIRS, summarize_reviews

__all__ = [
    "ADAPTERS", "CANONICAL_PAYLOAD_BASENAMES", "MAX_RAW_EXCERPT",
    "canonical_basename_error", "build_round_evidence", "build_findings", "build_review_evidence",
    "build_reviewer_verdicts", "entry_extras",
]

ADAPTERS = (
    "code-reviewer",
    "spec-reviewer",
    "doubt-reviewer",
    "self-review",
    "external-review-json",
    "external-prose",
    "none",
)

#: One canonical basename per review-type that writes a raw payload file under
#: `.shipwright/planning/iterate/<run_id>/` — the producer-side half of closing
#: trg-3b206c08. Measured 40+ ad-hoc basenames for the same handful of
#: review-evidence KINDS on `origin/main` (Round 5,
#: `iterate-2026-09-11-pr-review-evidence-filter-gap`), which is what ruled out
#: both a path-classifier wildcard (too loose) and an exact-basename allowlist
#: (can't keep up with new names) for that family. Enforcing ONE name per kind
#: here — where every completed row with a payload must pass through — is the
#: fix: it does not itself widen the PR-review classifier's allowlist
#: (`pr_review_generated.py`, deliberately untouched by this change), it makes
#: doing so SAFE for a later, separate change.
#:
#: `spec` / `code` / `doubt` reuse the exact `(spec|code|doubt)_review_reply.json`
#: names `pr_review_generated._REVIEW_EVIDENCE_RE_RUN_ANCHORED` already anchors
#: to (closed against a full-history `git log --diff-filter=A` survey, Round 2 of
#: that same iterate) — unchanged by this dict, just finally MANDATORY instead of
#: a free-form "path to the reply". `self` reuses the name that iterate's own
#: spec already treats as established (`self-review-payload.json` — the payload
#: sent to a review stage, deliberately never hidden from one, so it keeps its
#: existing name rather than adopting the `_reply` suffix). `plan` and
#: `external_code` are new: chosen to match the `external-*review*-raw.json`
#: shape `pr_review_generated.py`'s own comments already cite as the running
#: example (`external-code-review-raw.json`). `plan_internal` and
#: `architecture_internal` have no payload file (metadata-only rows — their
#: findings live in `plan.md`/the iterate spec sections instead) and are
#: deliberately absent from this dict.
#:
#: `canonical_basename_error` (below) checks the BASENAME only, not the parent
#: directory — a payload correctly named but written outside
#: `.shipwright/planning/iterate/<run_id>/` still passes here. That is a
#: deliberate boundary, not an oversight: `pr_review_generated.py`'s hide rule
#: is run-anchored on the FULL path already, so this dict closes the naming
#: half of the invariant the classifier needs; a later, separate change that
#: extends the classifier's exact-path allowlist must keep enforcing the
#: directory itself rather than assuming this check already covers it.
CANONICAL_PAYLOAD_BASENAMES: dict[str, str] = {
    "self": "self-review-payload.json",
    "spec": "spec_review_reply.json",
    "code": "code_review_reply.json",
    "doubt": "doubt_review_reply.json",
    "plan": "external-plan-review-raw.json",
    "external_code": "external-code-review-raw.json",
}

MAX_RAW_EXCERPT = 4000


def canonical_basename_error(review_type: str, payload_file: str) -> str | None:
    """``None`` if ``payload_file``'s basename matches its kind's canonical
    name (or the kind has none); else a CLI usage-error message."""
    expected = CANONICAL_PAYLOAD_BASENAMES.get(review_type)
    actual = Path(payload_file).name
    if not expected or actual == expected:
        return None
    return (f"--payload-file for --review-type {review_type} must be named "
            f"{expected!r}, got {actual!r} — see iteration-reviews.md → "
            "'Recording each review pass' (trg-3b206c08)")


_NATIVE = {
    "code-reviewer": from_code_reviewer,
    "spec-reviewer": from_spec_reviewer,
    "doubt-reviewer": from_doubt_reviewer,
    "self-review": from_self_review,
}


def _read(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ReviewFindingsError(f"cannot read --payload-file {path}: {exc}") from exc


def _bounded(text: str, limit: int) -> str:
    """Bound an excerpt, marking it when it was shortened — a raw excerpt that
    stops mid-sentence with no marker reads as the reviewer's actual ending."""
    if len(text) <= limit:
        return text
    return text[: max(0, limit - len(TRUNCATION_MARKER))] + TRUNCATION_MARKER


def _from_external_review_json(text: str) -> tuple[list[dict[str, Any]], str, str | None]:
    """Adapt ``external_review.py`` output — merge every provider leg.

    Each leg is prose, so each is parsed independently and the results are
    concatenated: two reviewers finding the same defect is two findings, which
    is honest. Deduplicating them would need a similarity judgement this layer
    has no business making.

    ``parse_status`` is per-PAYLOAD but derived per-LEG: ``structured`` only
    when every non-empty leg parsed, ``partial`` when some did and some did not,
    ``unstructured`` when none did. Reporting ``structured`` because one leg of
    two parsed would hide the fact that an entire provider's review was lost.
    Each leg also gets its own slice of the raw-excerpt budget, so a verbose
    first leg cannot crowd out the evidence of the leg that failed to parse.
    """
    payload = extract_json_payload(text)
    if not isinstance(payload, dict):
        raise ReviewFindingsError("external review output is not a JSON object")
    reviews = payload.get("reviews")
    if not isinstance(reviews, dict):
        raise ReviewFindingsError("external review output has no 'reviews' object")

    # EVERY provider leg counts toward the denominator, including one that
    # errored and therefore carries no `feedback` at all. Filtering those out
    # first would let one good leg of two report `structured` — hiding the
    # likelier loss mode (a provider that failed) while guarding only the rarer
    # one (a provider that replied unparseably).
    all_legs = [(p, leg) for p, leg in sorted(reviews.items()) if isinstance(leg, dict)]
    if not all_legs:
        return [], PARSE_UNSTRUCTURED, None

    budget = max(200, MAX_RAW_EXCERPT // len(all_legs))
    findings: list[dict[str, Any]] = []
    excerpts: list[str] = []
    parsed_legs = 0
    for provider, leg in all_legs:
        feedback = leg.get("feedback")
        if not isinstance(feedback, str) or not feedback.strip():
            reason = leg.get("reason") or leg.get("status") or "no feedback returned"
            excerpts.append(f"[{provider}] <no review returned: {reason}>")
            continue
        excerpts.append(f"[{provider}] {_bounded(feedback, budget)}")
        leg_findings, parse_status = from_external_prose(feedback)
        if parse_status == PARSE_STRUCTURED:
            parsed_legs += 1
        findings.extend(leg_findings)

    if parsed_legs == len(all_legs):
        status = PARSE_STRUCTURED
    elif parsed_legs:
        status = PARSE_PARTIAL
    else:
        status = PARSE_UNSTRUCTURED
    return findings, status, "\n\n".join(excerpts) or None


def _findings_from_text(
    adapter: str, text: str
) -> tuple[list[dict[str, Any]], str | None, str | None]:
    if adapter == "none":
        return [], None, None
    if adapter == "external-prose":
        findings, parse_status = from_external_prose(text)
        return findings, parse_status, _bounded(text, MAX_RAW_EXCERPT) or None
    if adapter == "external-review-json":
        return _from_external_review_json(text)

    native = _NATIVE.get(adapter)
    if native is None:
        raise ReviewFindingsError(f"unknown adapter: {adapter}")
    return native(extract_json_payload(text)), None, None


def build_findings(
    adapter: str, payload_file: str | None
) -> tuple[list[dict[str, Any]], str | None, str | None]:
    """Return normalized findings from one payload snapshot."""
    return build_review_evidence(adapter, payload_file)[:3]


def _verdicts_from_text(adapter: str, text: str) -> dict[str, str] | None:
    if adapter != "external-review-json":
        return None
    payload = extract_json_payload(text)
    if not isinstance(payload, dict) or not isinstance(payload.get("reviews"), dict):
        raise ReviewFindingsError("external review output has no 'reviews' object")
    review_schema = payload.get("review_schema")
    # Schema 2's envelope SHAPE never bumped across the DeepSeek->GLM reviewer
    # swap, nor across the --driver codex {glm, opus} addition — it covers
    # every current roster plus DeepSeek's now-historical one, so a schema-2
    # payload written before either change must stay readable.
    expected_candidates = (
        (*CURRENT_REVIEWER_ROSTERS, frozenset(HISTORICAL_REVIEWER_PAIRS[1]))
        if review_schema == 2
        else (frozenset(HISTORICAL_REVIEWER_PAIRS[0]),)
        if review_schema in (None, 1)
        else None
    )
    if expected_candidates is None:
        raise ReviewFindingsError(f"unsupported external review schema {review_schema!r}")
    verdicts = summarize_reviews(payload["reviews"])["verdicts"]
    if frozenset(verdicts) not in expected_candidates:
        raise ReviewFindingsError(
            f"external review schema {review_schema!r} does not match reviewer roster"
        )
    return verdicts


def build_review_evidence(
    adapter: str, payload_file: str | None
) -> tuple[list[dict[str, Any]], str | None, str | None, dict[str, str] | None]:
    """Derive findings and verdicts from one immutable in-memory snapshot."""
    if adapter == "none":
        return [], None, None, None
    if not payload_file:
        raise ReviewFindingsError(f"--from {adapter} requires --payload-file")
    text = _read(payload_file)
    return (*_findings_from_text(adapter, text), _verdicts_from_text(adapter, text))


def build_reviewer_verdicts(
    adapter: str, payload_file: str | None
) -> dict[str, str] | None:
    """Derive verdicts from the full reviewer legs, never a payload summary."""
    if adapter != "external-review-json":
        return None
    if not payload_file:
        raise ReviewFindingsError("--from external-review-json requires --payload-file")
    return _verdicts_from_text(adapter, _read(payload_file))


def build_round_evidence(adapter: str, payload_file: str, verdict: str, reviewed_commit: str | None = None
                         ) -> tuple[list[dict], dict[str, str], str | None, str]:
    text = _read(payload_file)
    return (*round_evidence_from_text(adapter, text, verdict, reviewed_commit), text)


def round_evidence_from_text(adapter: str, text: str, verdict: str, reviewed_commit: str | None
                             ) -> tuple[list[dict], dict[str, str], str | None]:
    payload = extract_pinned_json_payload(text)
    findings = _NATIVE[adapter](payload)
    declared = payload.get("verdict")
    if adapter == "spec-reviewer" or "verdict" in payload:
        if not isinstance(declared, str) or declared.lower() != verdict:
            raise ReviewFindingsError(f"the reviewer reply does not say {verdict}")
    if adapter == "spec-reviewer" and bool(findings) != (verdict == "reject"):
        raise ReviewFindingsError("spec citations do not support the declared verdict")
    if adapter == "code-reviewer":
        blocking = any(item["severity"] == "high" for item in findings)
        if verdict == "pass" and blocking or verdict == "reject" and not (blocking or declared):
            raise ReviewFindingsError(f"code-reviewer findings do not support {verdict}")
    evidence = {"payload_sha256": sha256(text.encode("utf-8")).hexdigest()}
    if not reviewed_commit or payload.get("reviewed_commit") != reviewed_commit:
        raise ReviewFindingsError("the payload reviewed_commit does not match --reviewed-commit")
    evidence["payload_reviewed_commit"] = reviewed_commit
    return findings, evidence, _bounded(text, MAX_RAW_EXCERPT) if verdict == "reject" else None


def entry_extras(args: Any, *, native_reply: str | None = None) -> dict[str, Any]:
    """Read native extras from the same reply used for the findings and digest."""
    payload = extract_pinned_json_payload(native_reply) if native_reply is not None else None
    extras = {k: v for k, v in (("verdict", args.verdict), ("reviewed_commit", args.reviewed_commit)) if v}
    legs = partial_legs_from_payload(args.review_from, args.payload_file) if args.status == "completed" else None
    if legs is not None:
        extras["partial_legs"] = legs
    return extras | notes_fields(args, payload=payload) | verdict_fields(args.review_type, args.status, args.payload_file, payload=payload)
