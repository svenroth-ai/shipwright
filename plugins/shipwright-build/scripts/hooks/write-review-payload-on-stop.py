#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Best-effort SubagentStop backstop for the three build review agents.

The orchestrator owns validation and review recording (SKILL.md Step 8).
This hook recovers only the raw reply. Pinned assignments use a separate
candidate even beside a terminal PASS. Legacy unpinned assignments only
fill an absent canonical payload while the row is pending.
The spawn prompt names the run ID; hooks cannot rely on a shell export.
The local imports avoid the shared/plugin ``lib`` collision (ADR-044).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_transcript import (  # noqa: E402
    entry_text, last_assistant_reply, last_handback_message, read_transcript_with_retry, transcript_path,
)
from review_unit_root import resolve_run_root  # noqa: E402

RUN_ID_RE = re.compile(r"iterate-\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*")
_ASSIGNMENT_PIN_RE = re.compile(r"^(?:Review pin|Campaign recheck pin): ([0-9a-f]{40})\r?$", re.MULTILINE)
TERMINAL_STATUSES = {"completed", "not_run", "not_applicable"}
_FENCE_RE = re.compile(r"```(?:json)?[ \t]*\r?\n(.*?)```", re.DOTALL | re.IGNORECASE)

# Mirrors lib.review_payloads.CANONICAL_PAYLOAD_BASENAMES without importing lib.
CANONICAL_BASENAME = {
    "spec": "spec_review_reply.json",
    "code": "code_review_reply.json",
    "doubt": "doubt_review_reply.json",
}


def _diag(message: str, **detail: Any) -> None:
    sys.stderr.write(f"[shipwright:review-payload] {message}\n")
    if detail:
        sys.stderr.write(f"[shipwright:review-payload] detail={json.dumps(detail)}\n")


def extract_run_id(entries: list[dict]) -> str | None:
    """Take the run ID from the assignment, before looking at legacy replies."""
    for role in ("user", "assistant"):
        for entry in entries:
            if entry.get("role") == role and (match := RUN_ID_RE.search(entry_text(entry))):
                return match.group(0)
    return None


def looks_like_review_payload(text: str) -> bool:
    """Cheap plausibility check; the recorder applies the review-type adapter."""
    for candidate in [text, *_FENCE_RE.findall(text)]:
        try:
            if isinstance(json.loads(candidate), dict):
                return True
        except ValueError:
            continue
    return False


def reviews_json_path(project_root: Path, run_id: str) -> Path:
    return project_root / ".shipwright" / "planning" / "iterate" / run_id / "reviews.json"


def already_recorded(project_root: Path, run_id: str, review_type: str) -> bool:
    """Check current records and the legacy spec-only gates section."""
    try:
        record = json.loads(reviews_json_path(project_root, run_id).read_text(encoding="utf-8"))
        sections = ("reviews", "gates") if review_type == "spec" else ("reviews",)
        for section in sections:
            entry = (record.get(section) or {}).get(review_type)
            if entry:
                return entry.get("status", "pending") in TERMINAL_STATUSES
    except (OSError, ValueError, AttributeError, TypeError):
        return False
    return False


def salvage_path(project_root: Path, run_id: str, review_type: str) -> Path:
    return reviews_json_path(project_root, run_id).with_name(CANONICAL_BASENAME[review_type])


def assignment_pin(entries: list[dict], run_id: str) -> str | None:
    """Route only from the assignment, never from the reviewer's answer or a tool result."""
    pins = {pin for entry in entries if entry.get("role") == "user"
            if run_id in (text := entry_text(entry)) for pin in _ASSIGNMENT_PIN_RE.findall(text)}
    return next(iter(pins)) if len(pins) == 1 else None


def resolve_project_root() -> Path:
    env = os.environ.get("SHIPWRIGHT_PROJECT_ROOT", "").strip()
    return Path(env) if env else Path.cwd()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--review-type", required=True, choices=CANONICAL_BASENAME)
    args = parser.parse_args(argv)
    try:
        payload = json.load(sys.stdin)
    except (OSError, ValueError):
        _diag("could not parse SubagentStop stdin payload")
        return 0

    path = transcript_path(payload)
    if not path:
        _diag("no reviewer transcript path in payload")
        return 0
    entries = read_transcript_with_retry(path, looks_like_review_payload)
    if not entries:
        _diag("transcript empty or unreadable — nothing to salvage")
        return 0

    run_id = extract_run_id(entries)
    if not run_id:
        _diag("no run_id found in transcript — orchestrator prompt must state it", review_type=args.review_type)
        return 0

    project_root = resolve_run_root(resolve_project_root(), run_id, reviews_json_path, payload.get("session_id"))
    if not reviews_json_path(project_root, run_id).exists():
        _diag("no reviews.json for this run under the resolved project root — refusing to salvage", run_id=run_id)
        return 0
    pin = assignment_pin(entries, run_id)
    if pin is None and already_recorded(project_root, run_id, args.review_type):
        _diag(f"{args.review_type} already recorded in reviews.json — hook is a no-op", run_id=run_id)
        return 0

    # A supplied final response is authoritative, even when it is not recordable.
    final_text = payload.get("last_assistant_message")
    reply = final_text if isinstance(final_text, str) and final_text.strip() else None
    handback = last_handback_message(entries)  # a verdict delivered through SubagentHandback
    commentary_only = (reply is not None and handback is not None
                       and not looks_like_review_payload(reply) and looks_like_review_payload(handback))
    if handback is not None and (reply is None or commentary_only):
        reply = handback  # no final text, or only commentary beside the handback
    if reply is None and pin is None:
        reply = last_assistant_reply(entries, looks_like_review_payload)  # legacy, unpinned only
    # A pinned review must see an unrecordable final answer rather than reuse an older PASS.
    if not reply or (pin is None and not looks_like_review_payload(reply)):
        _diag("no salvageable review payload in the final reply", run_id=run_id)
        return 0

    out_path = salvage_path(project_root, run_id, args.review_type)
    if pin is not None:
        out_path = project_root / ".shipwright" / "runs" / run_id / "review-candidates" / pin / out_path.name
    try:
        if not out_path.parent.resolve().is_relative_to(project_root.resolve()):
            _diag("reply directory escapes the review worktree — refusing to salvage", run_id=run_id)
            return 0
        out_path.parent.mkdir(parents=True, exist_ok=True)
        # Link only after the complete write: atomic publication without replacing a reply.
        with tempfile.TemporaryDirectory(prefix=".review-", dir=out_path.parent, ignore_cleanup_errors=True) as scratch:
            staged = Path(scratch) / out_path.name
            staged.write_bytes(reply.encode("utf-8"))  # bytes, not text: no newline translation
            try:
                os.link(staged, out_path)
            except FileExistsError:
                raise
            except OSError:
                # Some mounts cannot hard-link. Exclusive creation still never replaces a reply.
                data = staged.read_bytes()
                output = out_path.open("xb")
                try:
                    with output:
                        output.write(data)
                except OSError:
                    out_path.unlink(missing_ok=True)
                    raise
    except FileExistsError:
        _diag("canonical reply already exists — hook is a no-op", run_id=run_id)
        return 0
    except (OSError, RuntimeError, UnicodeError):
        _diag("could not write salvage file — hook must not block on it", run_id=run_id)
        return 0
    _diag(f"salvaged {args.review_type} reviewer reply: {out_path}", run_id=run_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
