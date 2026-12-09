"""Record the verdicts and operator decisions the F11 tag gate needs for lost test links.

    verdict   --run-id R --entry 'file::test::FR-xx.yy=accept|refuse' [--entry ...]
              Attach the code-reviewer's verdict on each ``tag-misfit`` to the run's already-recorded
              ``code`` review row (its ``reviewed_commit`` binds them). Run it with the reviewer's
              answers only - never write a verdict the reviewer did not give.
    operator  --run-id R --decision 'deliberately-uncovered=FR-xx.yy[/ACnn]' | 'lost-link-share=change' ...
              [--reviewed-commit SHA]  (default: HEAD)
              Record what only the operator may decide; the F11 result prints every honoured one.

Both write ``.shipwright/planning/iterate/<run_id>/reviews.json`` under the run's lock. The shapes and
what the gate honours: ``lib/misfit_records.py``. Exit codes: ``0`` ok, ``1`` error, ``2`` usage.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.file_lock import file_lock  # noqa: E402
from lib.misfit_records import operator_block_error, verdicts_error  # noqa: E402
from lib.review_record_core import ReviewRecordError, lock_path, read_record, write_record  # noqa: E402


def _fail(error: str, message: str, code: int = 1) -> int:
    print(json.dumps({"success": False, "error": error, "message": message}))
    return code


def _split(pair: str) -> tuple[str, str] | None:
    left, sep, right = pair.rpartition("=")
    return (left, right) if sep and left and right else None


def _head(project_root: str) -> str | None:
    done = subprocess.run(["git", "-C", project_root, "rev-parse", "HEAD"], capture_output=True,
                          encoding="utf-8", errors="replace", timeout=30, check=False)
    return done.stdout.strip() if done.returncode == 0 else None


def _cmd_verdict(args: argparse.Namespace) -> int:
    items = []
    for raw in args.entry:
        pair = _split(raw)
        if pair is None:
            return _fail("invalid_arguments", f"--entry {raw!r} must be '<file>::<test>::<FR>=accept|refuse'", 2)
        items.append({"kind": "verdict", "scope": pair[0], "reason_code": pair[1]})
    if (err := verdicts_error(items, "--entry")):
        return _fail("invalid_arguments", err, 2)
    codes: dict[str, set[str]] = {}
    for item in items:
        codes.setdefault(item["scope"], set()).add(item["reason_code"])
    if any(len(c) > 1 for c in codes.values()):
        return _fail("conflict", "one scope is given two different verdicts in this call", 1)
    root = Path(args.project_root)
    with file_lock(lock_path(root, args.run_id), timeout_seconds=10.0):
        record = read_record(root, args.run_id)
        code = ((record or {}).get("reviews") or {}).get("code")
        if not isinstance(code, dict) or code.get("status") != "completed" or code.get("verdict") != "pass":
            return _fail("code_row_missing", "record the code-reviewer pass first (status completed, --verdict pass, "
                         "--reviewed-commit): the verdicts bind to that row")
        if code.get("recorded_by") != "code-reviewer":
            return _fail("code_row_source", "the code row was not recorded from code-reviewer; the gate would refuse these verdicts")
        known = {i["scope"]: i["reason_code"] for i in code.get("misfit_verdicts") or []}
        for item in items:
            if known.get(item["scope"], item["reason_code"]) != item["reason_code"]:
                return _fail("conflict", f"{item['scope']} already carries the verdict {known[item['scope']]!r}")
        merged = list(code.get("misfit_verdicts") or []) + [i for i in items if i["scope"] not in known]
        record["reviews"]["code"] = {**code, "misfit_verdicts": merged}
        write_record(root, args.run_id, record)
    print(json.dumps({"success": True, "verdicts": len(merged)}))
    return 0


def _cmd_operator(args: argparse.Namespace) -> int:
    items = []
    for raw in args.decision:
        pair = _split(raw)
        if pair is None:
            return _fail("invalid_arguments", f"--decision {raw!r} must be '<reason-code>=<scope>'", 2)
        items.append({"kind": "operator_decision", "scope": pair[1], "reason_code": pair[0]})
    commit = args.reviewed_commit or _head(args.project_root)
    if not commit:
        return _fail("head_unresolved", "could not resolve HEAD; pass --reviewed-commit", 2)
    root = Path(args.project_root)
    with file_lock(lock_path(root, args.run_id), timeout_seconds=10.0):
        record = read_record(root, args.run_id)
        if record is None:
            return _fail("record_missing", f"no review record for {args.run_id} - run record_review_pass.py init first")
        block = record.get("operator_records") or {"reviewed_commit": commit, "items": []}
        if (err := operator_block_error(block)):
            return _fail("record_error", f"the stored operator_records is malformed: {err}")
        superseded: list[dict] = []
        if block.get("reviewed_commit") != commit:  # a block binds to ONE commit; a later one restates it whole
            superseded, block = block["items"], {"reviewed_commit": commit, "items": []}
        have = {(i["scope"], i["reason_code"]) for i in block["items"]}
        block["items"] += [i for i in items if (i["scope"], i["reason_code"]) not in have]
        if (err := operator_block_error(block)):
            return _fail("invalid_arguments", err, 2)
        record["operator_records"] = block
        write_record(root, args.run_id, record)
    print(json.dumps({"success": True, "operator_records": len(block["items"]), "reviewed_commit": commit,
                      "superseded": superseded}))  # decisions bound to an older commit, no longer honoured: restate them
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name, handler in (("verdict", _cmd_verdict), ("operator", _cmd_operator)):
        p = sub.add_parser(name)
        p.add_argument("--project-root", default=".")
        p.add_argument("--run-id", required=True)
        p.set_defaults(handler=handler)
        if name == "verdict":
            p.add_argument("--entry", action="append", required=True)
        else:
            p.add_argument("--decision", action="append", required=True)
            p.add_argument("--reviewed-commit", default=None)
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except ReviewRecordError as exc:
        return _fail("record_error", str(exc))


if __name__ == "__main__":
    sys.exit(main())
