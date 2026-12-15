"""Record one review pass into the run's review record.

    .shipwright/planning/iterate/<run_id>/reviews.json

Every review closes its own row. F11 stops the run while any row is ``pending``.

Subcommands: ``init`` (create-if-absent) · ``record`` (close one type, handing
over the reviewer's reply verbatim) · ``close-missing`` (close every still-open
type in one command — for a run that predates this record) · ``repair-markers``
· ``show``. Per-pass invocations and the payload shape per reviewer live in
``plugins/shipwright-iterate/skills/iterate/references/iteration-reviews.md``
→ "Recording each review pass"; ``--help`` covers the flags.

Exit codes: ``0`` ok · ``1`` error · ``2`` usage · ``3`` immutable (the type is
already recorded with a terminal status).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.atomic_write import durable_atomic_write  # noqa: E402
from lib.file_lock import LockTimeout  # noqa: E402
from lib.model_tier_config import TIERS  # noqa: E402
from lib.review_companion import MARKER_TYPES, force_strands_marker, marker_reason, repair_markers, write_markers  # noqa: E402
from lib.review_entry_checks import REVIEW_FAMILY, default_disposition  # noqa: E402
from lib.review_findings import ProseOverflowError, ReviewFindingsError  # noqa: E402
from lib.reason_codes import REASON_CODES  # noqa: E402
from lib.review_marker import ALLOWED_STATUSES  # noqa: E402
from lib.review_payloads import ADAPTERS, build_review_evidence, build_round_evidence, canonical_basename_error, entry_extras  # noqa: E402
from lib.review_rounds import REJECTION_CODES, native_review_pin_error, round_args_error  # noqa: E402
from lib.review_capture_redact import redact_unavailable_stderr  # noqa: E402
from lib.review_unavailable import write_time_error  # noqa: E402
from lib.review_record import (  # noqa: E402
    RECORDABLE_TYPES,
    STATUS_COMPLETED, TERMINAL_STATUSES, TRANSPORTS,
    ImmutableReviewError, ReviewRecordError,
    close_pending, entry_for,
    init_record,
    make_entry,
    pending_types,
    read_record,
    record_path,
    upsert_and_write,
)

EXIT_OK, EXIT_ERROR, EXIT_USAGE, EXIT_IMMUTABLE = 0, 1, 2, 3


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _fail(error: str, message: str, code: int = EXIT_ERROR) -> int:
    print(json.dumps({"success": False, "error": error, "message": message}))
    return code


def _disposition(args: argparse.Namespace) -> str | None:
    """The free-text half; a bare ``--reason-code`` supplies a rule-naming default."""
    code = getattr(args, "reason_code", None)  # `repair-markers` has no --reason-code
    if args.disposition or not code:
        return args.disposition
    return default_disposition(code)


def _cmd_init(args: argparse.Namespace) -> int:
    try:
        record, created = init_record(Path(args.project_root), args.run_id)
        path = str(record_path(Path(args.project_root), args.run_id))
    except ReviewRecordError as exc:
        return _fail("init_failed", str(exc))
    print(json.dumps({
        "success": True, "created": created, "path": path,
        "pending": pending_types(record),
    }, indent=2))
    return EXIT_OK


def _cmd_repair_markers(
    args: argparse.Namespace, already_recorded_error: Exception | None = None
) -> int:
    """Re-write the legacy marker from the ALREADY-RECORDED entry."""
    if args.marker_status not in ALLOWED_STATUSES:
        return _fail("invalid_arguments",
                     f"--marker-status must be one of {sorted(ALLOWED_STATUSES)}",
                     EXIT_USAGE)
    try:
        markers = repair_markers(
            Path(args.project_root), args.run_id, args.review_type,
            marker_status=args.marker_status, provider=args.provider,
            reason=_disposition(args),  # a bare --reason-code re-run keeps its default text
        )
    except ReviewRecordError as exc:
        if already_recorded_error is not None:
            return _fail("immutable", str(already_recorded_error), EXIT_IMMUTABLE)
        return _fail("repair_failed", str(exc))
    except OSError as exc:
        return _fail("marker_write_failed", str(exc))

    print(json.dumps({
        "success": True, "repaired": True, "record_unchanged": True,
        "review_type": args.review_type, "markers": markers,
    }, indent=2))
    return EXIT_OK


def _validate_record_args(args: argparse.Namespace) -> str | None:
    """Return an error message, or ``None`` when the arguments are coherent."""
    if args.review_type not in RECORDABLE_TYPES:
        return f"--review-type must be one of {list(RECORDABLE_TYPES)}"
    if args.status not in TERMINAL_STATUSES:
        return (f"--status must be one of {sorted(TERMINAL_STATUSES)} — 'pending' "
                "is the absence of a record, not a way to close one")
    if args.marker_status and args.review_type not in MARKER_TYPES:
        return f"--marker-status applies only to {sorted(MARKER_TYPES)}"
    if args.marker_status and (
            (args.status == STATUS_COMPLETED) != (args.marker_status == "completed")):
        return (f"record status {args.status!r} conflicts with marker status "
                f"{args.marker_status!r}")
    if (args.review_type in MARKER_TYPES and args.status == STATUS_COMPLETED
            and not args.marker_status):
        # Completed marker-backed reviews must leave evidence for legacy gates.
        return (f"--marker-status is required when recording {args.review_type} "
                f"as completed (one of {sorted(ALLOWED_STATUSES)})")
    if (args.review_type in MARKER_TYPES and args.status == STATUS_COMPLETED
            and args.review_from != "external-review-json"):
        return (f"completed {args.review_type} markers require --from "
                "external-review-json so reviewer verdicts are provable")
    if args.reason_code and args.status == STATUS_COMPLETED:
        return "--reason-code explains a not_run / not_applicable pass; a completed one has none"
    if args.transport_note and not args.transport:
        return "--transport-note requires --transport"
    if args.transport == "codex" and args.model_tier:
        # The tier verifier exempts Codex rows; they must not claim a Claude tier.
        return "--transport codex carries no legal Claude --model-tier; omit --model-tier"
    if (args.force and not args.marker_status and
            force_strands_marker(Path(args.project_root), args.run_id, args.review_type, args.status)):
        # Forced corrections must not leave the old companion marker behind.
        return (f"--force on {args.review_type} also requires --marker-status, so the "
                "companion marker cannot be left stating the superseded result")
    if args.marker_status and args.marker_status not in ALLOWED_STATUSES:
        return (f"--marker-status must be one of {sorted(ALLOWED_STATUSES)}, "
                f"got {args.marker_status!r}")
    return (round_args_error(args)
            or (canonical_basename_error(args.review_type, args.payload_file) if args.payload_file else None)
            or write_time_error(args.project_root, args.run_id, args.review_type, args.reason_code))


def _cmd_record(args: argparse.Namespace) -> int:
    invalid = _validate_record_args(args)
    if invalid:
        return _fail("invalid_arguments", invalid, EXIT_USAGE)

    try:  # BEFORE the row lands: an `unavailable` row must never exist beside an unmasked capture
        masked = redact_unavailable_stderr(Path(args.project_root), args.run_id, args.review_type, args.reason_code)
    except OSError as exc:
        return _fail("redaction_failed", f"could not mask the stderr capture ({exc}); nothing was recorded")
    evidence, reply = {}, None
    try:
        if args.verdict and args.review_from in ("spec-reviewer", "code-reviewer", "doubt-reviewer"):
            findings, evidence, raw, reply = build_round_evidence(
                args.review_from, args.payload_file, args.verdict, args.reviewed_commit)
            parse_status, verdicts = "structured", None
        elif args.status == STATUS_COMPLETED:
            findings, parse_status, raw, verdicts = build_review_evidence(args.review_from, args.payload_file)
        else:
            findings, parse_status, raw, verdicts = [], None, None, None
    except (ReviewFindingsError, ProseOverflowError) as exc:
        return _fail("payload_unreadable", str(exc))
    if args.campaign_recheck and not evidence:
        return _fail("invalid_arguments", "--campaign-recheck requires a pinned native verdict and reply", EXIT_USAGE)
    if evidence and (error := native_review_pin_error(args.project_root, args.reviewed_commit, args.run_id, campaign=args.campaign_recheck)):
        return _fail("invalid_arguments", error, EXIT_USAGE)

    try:
        entry = make_entry(
            args.review_type, args.status,
            findings=findings, provider=args.provider, disposition=_disposition(args),
            completed_at=_now(), recorded_by=args.recorded_by or args.review_from,
            parse_status=parse_status, raw_excerpt=raw, verdicts=verdicts,
            contradiction_resolution=args.contradiction_resolution, model_tier=args.model_tier,
            transport=args.transport, transport_note=args.transport_note,
            reason_code=args.reason_code or None,
        )
    except ReviewRecordError as exc:
        return _fail("invalid_entry", str(exc), EXIT_USAGE)
    entry.update(entry_extras(args, native_reply=reply), **evidence)

    project_root = Path(args.project_root)
    markers: list[str] = []

    record_written = False
    publish_reply = reply is not None

    def write_companion(_record: dict) -> None:
        nonlocal record_written
        record_written = True
        if publish_reply:
            path = record_path(project_root, args.run_id).with_name(Path(args.payload_file).name)
            durable_atomic_write(path, reply)
        if args.marker_status:
            markers.extend(write_markers(
                project_root, args.run_id, args.review_type,
                marker_status=args.marker_status, findings_count=len(findings),
                record_status=args.status, provider=args.provider,
                reason=marker_reason(_disposition(args), parse_status, len(findings)),
                partial_legs=entry.get("partial_legs"),
                verdicts=verdicts,
                contradiction_resolution=args.contradiction_resolution,
            ))

    try:
        record = upsert_and_write(project_root, args.run_id, entry,
                                  force=args.force, after_write=write_companion,
                                  native_reply=reply,
                                  campaign_reply=reply if args.campaign_recheck else None)
    except ImmutableReviewError as exc:
        return _repair_or_reject(project_root, args, exc)
    except ReviewRecordError as exc:
        return _fail("record_write_failed", str(exc))
    except OSError as exc:
        if not record_written:
            return _fail("record_write_failed",
                         f"nothing was written ({exc}) — the record did not land")
        if publish_reply:
            return _fail("reply_write_failed", f"the record landed but the accepted reply was not published ({exc})")
        hint = (f" Repair it with `{Path(__file__).name} repair-markers --run-id "
                f"{args.run_id} --review-type {args.review_type} --marker-status "
                f"{args.marker_status}`." if args.marker_status else "")
        return _fail("marker_write_failed", f"the record was written but the marker was not ({exc}).{hint}")

    result = {"success": True, "review_type": args.review_type, "status": args.status,
              "findings_count": len(findings), "parse_status": parse_status,
              "markers": markers, "pending": pending_types(record)}
    result.update({"redacted": masked} if masked else {})  # URLs/secrets masked in the shipped stderr capture
    print(json.dumps(result, indent=2))
    return EXIT_OK


def _repair_or_reject(
    project_root: Path, args: argparse.Namespace, exc: ImmutableReviewError
) -> int:
    """A marker retry may repair a matching recorded status, not restate it."""
    if not args.marker_status:
        return _fail("immutable", str(exc), EXIT_IMMUTABLE)
    try:
        record = read_record(project_root, args.run_id)
    except ReviewRecordError:
        record = None
    recorded = entry_for(record or {}, args.review_type)
    if recorded.get("status") != args.status:
        return _fail(
            "immutable",
            f"{args.review_type} is recorded as {recorded.get('status')!r}, so "
            f"asking to record it as {args.status!r} is a restatement, not a "
            f"marker repair — {exc}",
            EXIT_IMMUTABLE,
        )
    return _cmd_repair_markers(args, already_recorded_error=exc)


def _cmd_close_missing(args: argparse.Namespace) -> int:
    if args.status not in TERMINAL_STATUSES or args.status == STATUS_COMPLETED:
        return _fail("invalid_status",
                     "--status must be not_run or not_applicable — "
                     "'completed' cannot be asserted in bulk", EXIT_USAGE)
    if args.reason_code in REJECTION_CODES.values():
        return _fail("invalid_arguments", "a rejection must be recorded with its reviewer reply", EXIT_USAGE)
    if not (args.disposition or args.reason_code):
        return _fail("invalid_arguments", "close-missing needs --disposition or --reason-code", EXIT_USAGE)
    project_root = Path(args.project_root)
    try:
        record = read_record(project_root, args.run_id)
    except ReviewRecordError as exc:
        return _fail("record_unreadable", str(exc))
    if record is None:
        record, _ = init_record(project_root, args.run_id)

    targets = pending_types(record)
    if args.only:
        requested = [t.strip() for t in args.only.split(",") if t.strip()]
        unknown = [t for t in requested if t not in RECORDABLE_TYPES]
        if unknown:
            return _fail("invalid_arguments",
                         f"--only names unknown review type(s): {', '.join(unknown)}",
                         EXIT_USAGE)
        targets = [t for t in targets if t in requested]

    try:  # mask any unavailable capture first, as `record` does
        for t in targets:
            redact_unavailable_stderr(project_root, args.run_id, t, args.reason_code)
    except OSError as exc:
        return _fail("redaction_failed", f"cannot mask the stderr capture: {exc}")
    try:
        # ONE batch write under ONE lock: a per-type write leaves an irreversible half-closed state on a mid-loop failure
        entries = [
            make_entry(t, args.status, disposition=_disposition(args), completed_at=_now(),
                       recorded_by="close-missing", reason_code=args.reason_code or None)
            for t in targets
        ]
        record = close_pending(project_root, args.run_id, entries)
    except ImmutableReviewError as exc:
        return _fail("immutable", f"a type was closed concurrently: {exc}",
                     EXIT_IMMUTABLE)
    except ReviewRecordError as exc:
        return _fail("invalid_entry", str(exc), EXIT_USAGE)

    print(json.dumps({"success": True, "closed": targets,
                      "pending": pending_types(record)}, indent=2))
    return EXIT_OK


def _cmd_show(args: argparse.Namespace) -> int:
    try:
        record = read_record(Path(args.project_root), args.run_id)
    except ReviewRecordError as exc:
        return _fail("record_unreadable", str(exc))
    if record is None:
        return _fail("record_missing",
                     f"no review record for {args.run_id} — run `init` first")
    print(json.dumps(record, indent=2, ensure_ascii=False))
    return EXIT_OK


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--project-root", default=".")
        p.add_argument("--run-id", required=True)

    common(sub.add_parser("init", help="create the record if absent"))
    common(sub.add_parser("show", help="print the record"))

    rec = sub.add_parser("record", help="record one review pass")
    common(rec)
    rec.add_argument("--review-type", required=True, choices=list(RECORDABLE_TYPES))
    rec.add_argument("--status", required=True)
    rec.add_argument("--from", dest="review_from", default="none", choices=list(ADAPTERS),
                     help="how to read --payload-file")
    rec.add_argument("--payload-file",
                     help="the reviewer's reply — raw JSON, a ```json block, or prose")
    rec.add_argument("--provider", default=None)
    rec.add_argument("--disposition", default=None,
                     help="required for not_run / not_applicable unless --reason-code is given; must name the rule")
    rec.add_argument("--reason-code", default=None, choices=sorted(REASON_CODES[REVIEW_FAMILY]),
                     help="closed-vocabulary why a not_run / not_applicable pass did not run")
    rec.add_argument("--recorded-by", default=None)
    rec.add_argument("--force", action="store_true",
                     help="overwrite an already-terminal record (corrections only)")
    rec.add_argument("--marker-status", default=None, help="also write the legacy external_*review_state.json marker")
    rec.add_argument("--contradiction-resolution", default=None)
    rec.add_argument("--verdict", choices=("pass", "reject"), default=None, help="the reviewer's verdict (3f-bis attestation)")
    rec.add_argument("--reviewed-commit", default=None, help="full SHA of HEAD when the reviewed diff was taken")
    rec.add_argument("--campaign-recheck", action="store_true", help="record a pinned cascade reply without replacing an accepted PASS")
    rec.add_argument("--model-tier", default=None, choices=sorted(TIERS), help="resolved model tier this spawn used")
    rec.add_argument("--transport", default=None, choices=sorted(TRANSPORTS),
                     help="which harness answered this pass; omit for the default same-session agent spawn")
    rec.add_argument("--transport-note", default=None,
                     help="required when --transport codex fell back or failed; explains why")

    close = sub.add_parser("close-missing", help="close every still-pending type")
    common(close)
    close.add_argument("--status", required=True)
    close.add_argument("--disposition", default=None)
    close.add_argument("--reason-code", default=None, choices=sorted(REASON_CODES[REVIEW_FAMILY]))
    close.add_argument("--only", default=None,
                       help="comma-separated review types to close "
                            "(default: every still-pending type)")

    repair = sub.add_parser("repair-markers",
                            help="re-write the legacy marker from an already-recorded entry")
    common(repair)
    repair.add_argument("--review-type", required=True, choices=sorted(MARKER_TYPES))
    repair.add_argument("--marker-status", required=True, choices=sorted(ALLOWED_STATUSES))
    repair.add_argument("--provider", default=None)
    repair.add_argument("--disposition", default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # `show` prints non-ASCII; a cp1252 console would crash
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = _parse_args(argv)
    handlers = {"init": _cmd_init, "record": _cmd_record,
                "close-missing": _cmd_close_missing, "show": _cmd_show,
                "repair-markers": _cmd_repair_markers}
    try:
        return handlers[args.command](args)
    except LockTimeout as exc:
        # Not a ReviewRecordError, so it would otherwise escape every handler
        # and break the JSON-on-stdout contract the orchestrator parses.
        return _fail("lock_timeout", str(exc))


if __name__ == "__main__":
    sys.exit(main())
