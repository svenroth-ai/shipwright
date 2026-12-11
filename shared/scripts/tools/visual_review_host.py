#!/usr/bin/env python3
"""Trusted host check: inspect a PR's Git objects without checking out its code.

Exit 0 = approved or not needed; 10 = evidence refused; 2 = input failure.
Require the published status on the head with strict/up-to-date branch rules
so a green check cannot be reused after the base application changes.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.iterate_visual_evidence import validate_evidence  # noqa: E402
from tools.verifiers.git_helpers import _run_git  # noqa: E402
from tools.verifiers.visual_review_check import (  # noqa: E402
    VisualReceiptError, application_revision, changed_paths, read_visual_receipt, visual_scope,
)

CONTEXT = "Shipwright Visual Review"
_SHA = re.compile(r"[0-9a-f]{40}\Z")
_RECEIPT = re.compile(r"\.shipwright/planning/iterate/([^/]+)/visual-review\.json\Z")
_PLAN = re.compile(r"\.shipwright/planning/iterate/([^/]+)/visual-scope\.json\Z")


def verify_candidate(root: Path, base: str, head: str) -> dict:
    if not _SHA.fullmatch(base) or not _SHA.fullmatch(head):
        raise ValueError("the host check needs exact base and head commit SHAs")
    rc, ancestor, _ = _run_git(root, "merge-base", base, head, timeout=30)
    if rc or not _SHA.fullmatch(ancestor.strip()):
        raise ValueError("cannot resolve the pull request merge base")
    ancestor = ancestor.strip()
    paths = changed_paths(root, ancestor, head)
    frontend, required = visual_scope(root, ancestor, head, paths)
    receipts = [m.group(1) for p in paths if (m := _RECEIPT.fullmatch(p))]
    plans = {m.group(1) for p in paths if (m := _PLAN.fullmatch(p))}
    if not required and not receipts:
        return {"ok": True, "required": False, "detail": "No visual review needed"}
    if ancestor != base:
        return {"ok": False, "required": True, "detail": "Update from the current base and validate visual evidence again"}
    if len(receipts) != 1 or plans - set(receipts):
        return {"ok": False, "required": True, "detail": "One current visual review receipt is required for the declared change"}
    run_id = receipts[0]
    try:
        receipt = read_visual_receipt(root, head, run_id)
    except VisualReceiptError as exc:
        return {"ok": False, "required": True, "detail": str(exc)}
    problem = validate_evidence(receipt, run_id, application_revision(root, head), frontend=frontend)
    return {"ok": not problem, "required": True, "detail": problem or "Current visual review accepted"}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project-root", type=Path, required=True)
    p.add_argument("--base", required=True)
    p.add_argument("--head", required=True)
    a = p.parse_args()
    try:
        result = verify_candidate(a.project_root, a.base, a.head)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        print(json.dumps({"ok": False, "detail": str(exc)}))
        return 2
    print(json.dumps(result))
    return 0 if result["ok"] else 10


if __name__ == "__main__":
    raise SystemExit(main())
