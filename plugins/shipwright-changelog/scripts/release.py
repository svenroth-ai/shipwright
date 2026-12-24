#!/usr/bin/env python3
"""The release CLI of ``/shipwright-changelog``: one call per step, JSON out.

    uv run release.py prepare   [--project-root .] [--phase-task-id ID] [--version X.Y.Z] [--take-over-release] [--autonomous]
                                [--skip-release-suite REASON]
    uv run release.py aggregate [--project-root .] --version X.Y.Z [--dry-run] [--release-date YYYY-MM-DD]
                                [--fallback-entry "Category:text"]...
    uv run release.py cancel         [--project-root .] --version X.Y.Z       (Step 5 Cancel: puts back the drop files an Edit changed)
    uv run release.py sync           [--project-root .] --version X.Y.Z       (event fold, manifests, compliance evidence)
    uv run release.py commit-and-tag [--project-root .] --version X.Y.Z       (Step 6; writes .shipwright/runtime/release_state.json)
    uv run release.py pr-body        [--project-root .] --version X.Y.Z       (Step 7: the PR body as a file, for gh pr create --body-file)
    uv run release.py record-event   [--project-root .] --version X.Y.Z [--pr-url URL]
    uv run release.py merge-ready    [--project-root .] --version X.Y.Z       (Step 7: which merge line an autonomous release runs)
    uv run release.py push-tag       [--project-root .] --version X.Y.Z       (Step 7: the tag push, once the run state allows it)
    uv run release.py close-phase    [--project-root .] --version X.Y.Z [--release-status S --release-url U --release-note N]

Thin wrappers over the existing tools with their own flags (``lib/release_*.py``); the JSON on stdout carries the
answer, ``commands`` lists every tool call with its exit code and output, the exit code is the failing tool's own.
Every ``--version`` is one grammar (Q8): a leading ``v`` is cut off, anything that is not a SemVer number is refused (exit 2).
Imports follow programme P16: this plugin's modules as ``lib.release_*``, shared modules never as ``lib.<x>``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import release_aggregate, release_cancel, release_close, release_commit, release_event, release_merge, release_paths, release_pr_body, release_prepare, release_push, release_sync, release_version  # noqa: E402
from lib.release_runner import Recorder, subprocess_runner  # noqa: E402


def _date(text: str) -> str:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise argparse.ArgumentTypeError(f"{text!r} is not YYYY-MM-DD")
    return text


def _version(text: str) -> str:
    try:
        return release_version.normalize(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def _task_id(text: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a phase task id (letters, digits, . _ : -)")
    return text


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="release.py", description="Release steps of /shipwright-changelog")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "aggregate", "cancel", "sync", "commit-and-tag", "pr-body", "record-event", "merge-ready", "push-tag", "close-phase"):
        p = sub.add_parser(name)
        p.add_argument("--project-root", default=".")
        p.add_argument("--version", required=name != "prepare", type=_version, help="X.Y.Z (a leading v is cut off)")
    sub.choices["sync"].add_argument("--allow-shrink", action="append", default=[], metavar="DOCUMENT",
                                    help="operator-approved: this evidence document may be far shorter than the committed one (repeatable)")
    sub.choices["prepare"].add_argument("--phase-task-id", type=_task_id)
    sub.choices["prepare"].add_argument("--take-over-release", action="store_true",
                                        help="start this hand release although an automatic one is in progress (recorded in the run state)")
    sub.choices["prepare"].add_argument("--skip-release-suite", metavar="REASON", default=None,
                                        help="release although the key-scenario release suite is not green or cannot run (Shipwright's own repository only); the reason is recorded in the run state")
    sub.choices["prepare"].add_argument("--autonomous", action="store_true",
                                        help="this hand-invoked release asks nothing and merges its own PR (default: it asks first); a driven release takes its pipeline run's switch")
    agg = sub.choices["aggregate"]
    agg.add_argument("--dry-run", action="store_true")
    agg.add_argument("--release-date", type=_date, help="YYYY-MM-DD; default: the date prepare stored")
    agg.add_argument("--fallback-entry", action="append", default=[], metavar="CATEGORY:TEXT")
    sub.choices["record-event"].add_argument("--pr-url", default="", help="the release PR's URL (a feature branch); empty on the trunk")
    close = sub.choices["close-phase"]
    close.add_argument("--session-id", default="")
    close.add_argument("--release-status", help="ok | exists | skipped | failed | waiting, as publish_release_notes.py reported it")
    close.add_argument("--release-url")
    close.add_argument("--release-note", help="the reason for skipped / failed / waiting")
    return parser


def _echo_stderr(payload: dict) -> None:
    for note in payload.get("notices", []):
        print(note, file=sys.stderr)
    for cmd in payload.get("commands", []):
        if cmd["stderr"].strip() and (cmd["exit"] != 0 or cmd["key"] in ("aggregate", "aggregate-dry")):
            print(cmd["stderr"].rstrip(), file=sys.stderr)
        elif cmd["key"] == "verify-evidence":
            # The release audit does not block on its findings (operator decision 2026-12-03), so a green run is
            # exactly where its failure count would be buried in the JSON; show that one line, nothing else.
            for line in cmd["stderr"].splitlines():
                if line.startswith("[compliance] release audit"):
                    print(line, file=sys.stderr)


def main(argv: list[str] | None = None, runner=subprocess_runner) -> int:
    args = _parser().parse_args(argv)
    rec = Recorder(runner, Path(args.project_root).resolve())
    try:
        code, payload = _dispatch(args, rec)
    except release_paths.GhUnavailable as exc:  # U7: an unusable gh seam is one refusal, never a traceback
        code, payload = 1, {"status": "refused", "reason": "gh_unavailable", "detail": str(exc), "commands": rec.as_json()}
    for stream in (sys.stdout, sys.stderr):  # the banner has an em dash; a Windows code page would mangle it
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", newline="\n")
    _echo_stderr(payload)
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return code


def _dispatch(args: argparse.Namespace, rec: Recorder) -> tuple[int, dict]:
    if args.command == "prepare":
        code, payload = release_prepare.prepare(rec, PLUGIN_ROOT, phase_task_id=args.phase_task_id, version=args.version,
                                               take_over=args.take_over_release, autonomous=args.autonomous,
                                               skip_release_suite=(args.skip_release_suite or "").strip() or None)
    elif args.command == "cancel":
        code, payload = release_cancel.cancel(rec, PLUGIN_ROOT, version=args.version)
    elif args.command == "sync":
        code, payload = release_sync.sync(rec, PLUGIN_ROOT, version=args.version, allow_shrink=tuple(args.allow_shrink))
    elif args.command == "commit-and-tag":
        code, payload = release_commit.commit_and_tag(rec, PLUGIN_ROOT, version=args.version)
    elif args.command == "pr-body":
        code, payload = release_pr_body.pr_body(rec, version=args.version)
    elif args.command == "record-event":
        code, payload = release_event.record_event(rec, PLUGIN_ROOT, version=args.version, pr_url=args.pr_url)
    elif args.command == "merge-ready":
        code, payload = release_merge.merge_ready(rec, PLUGIN_ROOT, version=args.version)
    elif args.command == "push-tag":
        code, payload = release_push.push_tag(rec, PLUGIN_ROOT, version=args.version)
    elif args.command == "close-phase":
        code, payload = release_close.close_phase(rec, PLUGIN_ROOT, version=args.version, session_id=args.session_id,
                                                  release_status=args.release_status, release_url=args.release_url,
                                                  release_note=args.release_note)
    else:
        bad = [e for e in args.fallback_entry if ":" not in e]
        if bad:
            _parser().error(f"--fallback-entry wants CATEGORY:TEXT, got {bad[0]!r}")
        entries = [tuple(e.split(":", 1)) for e in args.fallback_entry]
        code, payload = release_aggregate.aggregate(rec, PLUGIN_ROOT, version=args.version, dry_run=args.dry_run,
                                                    release_date=args.release_date, fallback_entries=entries)
    return code, payload


if __name__ == "__main__":
    sys.exit(main())
