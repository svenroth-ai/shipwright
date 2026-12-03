#!/usr/bin/env python3
"""Campaign merge helpers: a verdict before the merge, a thin close after it.

    campaign_merge.py merge-readiness --pr-url URL --head SHA --state loop_state.json \
        --unit-id ID --project-root DIR --campaign-worktree DIR --loop-id LOOP
    campaign_merge.py close --pr-url URL --state loop_state.json --unit-id ID \
        --attempt-id TOKEN --campaign-dir DIR --branch BRANCH

``merge-readiness`` prints one JSON object (``verdict`` = ``merge`` |
``review_red_only`` | ``stop``, the reason, the literal ``gh pr merge`` line) and
exits 0 / 10 / 20 (2 = structural error). **It never merges** (P4): the agent
runs the printed line. For ``review_red_only`` the review's own reasons are
printed; the standing admin-merge grant applies only after they were read.

``close`` is a thin wrapper over two existing writers: ``loop_claim.py
mark-merged`` (with the real merge commit) and ``campaign_progress.py
update-status``. It refuses a PR GitHub does not report as MERGED. If the second
write fails it exits non-zero and prints ``retry_command``; re-running it is safe
(a unit already merged at the same commit skips the first write).

Reference: ``skills/iterate/references/campaign-step-3g-merge-readiness.md``.
"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

_HERE = Path(__file__).resolve()
sys.path.insert(0, str(_HERE.parents[1] / "lib"))


def _shared_scripts() -> Path:
    for parent in _HERE.parents:
        if (parent / "shared" / "scripts").is_dir():
            return parent / "shared" / "scripts"
    return _HERE.parents[4] / "shared" / "scripts"


SHARED_SCRIPTS = _shared_scripts()
sys.path.insert(0, str(SHARED_SCRIPTS))

import merge_readiness as mr  # noqa: E402
from lib.review_attribution import ReviewAttributionError, verify  # noqa: E402

EXIT_MERGE, EXIT_REVIEW_RED_ONLY, EXIT_STOP, EXIT_ERROR = 0, 10, 20, 2
_EXIT = {"merge": EXIT_MERGE, "review_red_only": EXIT_REVIEW_RED_ONLY, "stop": EXIT_STOP}


def _gh(args: list[str]) -> str:
    """Run ``gh`` and return stdout. A non-zero exit is an error, with ONE exception:
    ``gh pr checks`` exits 1 (a check failed) or 8 (pending) while still printing
    the JSON this tool needs. ``gh api`` exits 1 on any HTTP error and writes the
    error body to stdout, so for every other call a failure raises with both
    streams (the caller reads "HTTP 404" from the message)."""
    try:
        proc = subprocess.run(["gh", *args], capture_output=True, text=True,
                              encoding="utf-8", timeout=60)
    except (OSError, subprocess.SubprocessError) as exc:  # gh missing, or it timed out
        raise RuntimeError(f"gh {' '.join(args[:2])} could not run: {exc}") from exc
    ok_nonzero = args[:2] == ["pr", "checks"] and proc.returncode in (1, 8) and proc.stdout.strip()
    if proc.returncode != 0 and not ok_nonzero:
        raise RuntimeError(f"gh {' '.join(args[:2])} failed (exit {proc.returncode}): "
                           f"{proc.stderr.strip()} {proc.stdout.strip()[:300]}".strip())
    return proc.stdout


_PR_URL = re.compile(r"^https://github\.com/([^/\s]+/[^/\s]+)/pull/(\d+)/?$")


def _bind_repo(repo: str, gh):
    """Every gh call names the PR's own repo (taken from its URL), never the one the
    working directory happens to point at."""
    def bound(args: list[str]) -> str:
        args = [a.replace("{owner}/{repo}", repo) for a in args]
        return gh(args + ["--repo", repo] if args[0] == "pr" else args)
    return bound


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=120)


def cmd_merge_readiness(args, *, gh=None, verify_fn=None) -> tuple[int, dict]:
    gh, verify_fn = gh or _gh, verify_fn or verify
    try:
        v = verify_fn(args.state, args.unit_id, project_root=args.project_root,
                      campaign_worktree=args.campaign_worktree, loop_id=args.loop_id,
                      against="shipped_head")
        ok, detail = bool(v["ok"]), str(v["detail"])
        pinned = (v.get("pin") or {}).get("shipped_head")
        if ok and pinned != args.head:
            ok, detail = False, f"--head {args.head} is not the pinned shipped_head {pinned}"
        found = _PR_URL.match(args.pr_url)
        if not found:
            raise ValueError(f"--pr-url {args.pr_url!r} is not a https://github.com/<owner>/<repo>/pull/<n> URL")
        out = mr.decide(int(found.group(2)), args.head, _bind_repo(found.group(1), gh),
                        attribution_ok=ok, attribution_detail=detail)
    except (ReviewAttributionError, RuntimeError, ValueError, KeyError) as exc:
        return EXIT_ERROR, {"verdict": "error", "error": str(exc)}
    return _EXIT[out["verdict"]], out


def cmd_close(args, *, gh=None, run=None) -> tuple[int, dict]:
    gh, run = gh or _gh, run or _run
    found = _PR_URL.match(args.pr_url)
    if not found:
        return EXIT_ERROR, {"closed": False, "error": f"--pr-url {args.pr_url!r} is not a "
                            "https://github.com/<owner>/<repo>/pull/<n> URL"}
    number = found.group(2)
    try:
        view = json.loads(_bind_repo(found.group(1), gh)(
            ["pr", "view", number, "--json", "state,mergeCommit,headRefName"]))
    except (RuntimeError, ValueError) as exc:
        return EXIT_ERROR, {"closed": False, "error": str(exc)}
    if view.get("headRefName") != args.branch:
        return EXIT_STOP, {"closed": False, "error": (
            f"PR {number} is branch {view.get('headRefName')!r}, not {args.branch!r}: "
            "refusing to record another PR's merge for this unit")}
    sha = ((view.get("mergeCommit") or {}).get("oid")) or ""
    if view.get("state") != "MERGED" or not sha:
        return EXIT_STOP, {"closed": False, "error": (
            f"PR {number} is {view.get('state')} (merge commit {sha or 'unknown'}): "
            "refusing to record it as merged")}
    retry = shlex.join(["uv", "run", str(_HERE), "close", "--pr-url", args.pr_url,
                        "--state", args.state, "--unit-id", args.unit_id,
                        "--attempt-id", args.attempt_id, "--campaign-dir", args.campaign_dir,
                        "--branch", args.branch])
    row = _unit_row(args.state, args.unit_id)
    if row.get("status") == "merged" and row.get("merged_commit") == sha:
        pass  # a retry after update-status failed: mark-merged already took effect
    elif row.get("status") == "merged":
        return EXIT_ERROR, {"closed": False, "error": (
            f"unit {args.unit_id} is already merged at {row.get('merged_commit')}, "
            f"not at this PR's merge commit {sha}")}
    else:
        marked = run([sys.executable, str(SHARED_SCRIPTS / "lib" / "loop_claim.py"), "mark-merged",
                      "--state", args.state, "--unit", args.unit_id,
                      "--attempt-id", args.attempt_id, "--merged-commit", sha])
        if marked.returncode != 0:
            return EXIT_ERROR, {"closed": False, "step": "mark-merged", "exit": marked.returncode,
                                "error": (marked.stderr or marked.stdout).strip()}
    status = run([sys.executable, str(_HERE.parent / "campaign_progress.py"), "update-status",
                  "--campaign-dir", args.campaign_dir, "--sub-iterate-id", args.unit_id,
                  "--status", "complete", "--commit", sha, "--branch", args.branch])
    if status.returncode != 0:
        return EXIT_ERROR, {"closed": False, "step": "update-status", "exit": status.returncode,
                            "merged_commit": sha, "partial": "mark-merged is done",
                            "error": (status.stderr or status.stdout).strip(),
                            "retry_command": retry}
    return EXIT_MERGE, {"closed": True, "unit": args.unit_id, "merged_commit": sha}


def _unit_row(state_path: str, unit_id: str) -> dict:
    try:
        state = json.loads(Path(state_path).read_text(encoding="utf-8"))
        return next((u for u in state.get("units", []) if u.get("id") == unit_id), {})
    except (OSError, ValueError):
        return {}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("merge-readiness")
    r.add_argument("--pr-url", required=True)
    r.add_argument("--head", required=True)
    for flag in ("state", "unit-id", "project-root", "campaign-worktree", "loop-id"):
        r.add_argument(f"--{flag}", required=True)
    c = sub.add_parser("close")
    c.add_argument("--pr-url", required=True)
    for flag in ("state", "unit-id", "attempt-id", "campaign-dir", "branch"):
        c.add_argument(f"--{flag}", required=True)
    args = p.parse_args(argv)
    try:
        code, out = (cmd_merge_readiness if args.command == "merge-readiness" else cmd_close)(args)
    except Exception as exc:  # noqa: BLE001 - any surprise is exit 2, never a traceback with exit 1
        code, out = EXIT_ERROR, {"verdict": "error", "error": f"{type(exc).__name__}: {exc}"}
    sys.stdout.write(json.dumps(out, indent=2) + "\n")  # ASCII-escaped: safe on a cp1252 console
    return code


if __name__ == "__main__":
    sys.exit(main())
