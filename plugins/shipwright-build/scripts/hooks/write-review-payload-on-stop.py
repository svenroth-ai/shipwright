#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Best-effort SubagentStop backstop for the three build review agents.

The orchestrator owns validation and review recording (SKILL.md Step 8).
This hook recovers only the raw reply, under the same canonical filename,
while the run has a review record and that pass is not terminal. The spawn
prompt names the run ID; hook subprocesses cannot rely on a shell export.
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
from review_transcript import entry_text, last_assistant_reply, read_transcript_with_retry, transcript_path  # noqa: E402
from review_unit_root import resolve_run_root  # noqa: E402

RUN_ID_RE = re.compile(r"iterate-\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*")
TERMINAL_STATUSES = {"completed", "not_run", "not_applicable"}
_FENCE_RE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL)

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
    if already_recorded(project_root, run_id, args.review_type):
        _diag(f"{args.review_type} already recorded in reviews.json — hook is a no-op", run_id=run_id)
        return 0

    reply = last_assistant_reply(entries, looks_like_review_payload)
    if not reply:
        _diag("no salvageable review payload found in transcript", run_id=run_id)
        return 0

    out_path = salvage_path(project_root, run_id, args.review_type)
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        # Link only after the complete write: atomic publication without replacing a reply.
        with tempfile.TemporaryDirectory(prefix=".review-", dir=out_path.parent, ignore_cleanup_errors=True) as scratch:
            staged = Path(scratch) / out_path.name
            staged.write_text(reply, encoding="utf-8")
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
    except (OSError, UnicodeError):
        _diag("could not write salvage file — hook must not block on it", run_id=run_id)
        return 0
    _diag(f"salvaged {args.review_type} reviewer reply: {out_path}", run_id=run_id)
    return 0


if __name__ == "__main__":
    sys.exit(main())
