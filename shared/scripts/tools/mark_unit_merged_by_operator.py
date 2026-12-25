"""Record that a person merged a campaign unit's pull request by hand. For a person only.

    mark_unit_merged_by_operator.py --campaign-worktree <path> --unit <id> --pr <number>
        --operator <name> --reason "<why>"

Verifies the pull request is merged, marks the unit ``merged`` with its merge
commit, notes whether the spec and code reviews were completed, clears the
campaign's hard blocker and fast-forwards the campaign worktree. Safe to run again.
Exit 0: done; 1: refused or failed; 2: usage.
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

from lib.iterate_stop_guard import clear_hard_blocker  # noqa: E402
from lib.operator_terminal import require_person  # noqa: E402
from lib.repo_root import resolve_main_repo_root  # noqa: E402

_LOOP_CLAIM = _SCRIPTS_ROOT / "lib" / "loop_claim.py"


def _run(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", timeout=120)


def pull_request(cwd: Path, number: int) -> dict:
    done = _run(["gh", "pr", "view", str(number), "--json", "state,mergeCommit,headRefName,title"], cwd)
    if done.returncode:
        raise ValueError(f"cannot read pull request {number}: {done.stderr.strip()}")
    return json.loads(done.stdout)


def review_state(cwd: Path, commit: str) -> str:
    """``completed`` only when the merged record shows both spec and code reviews done."""
    changed = _run(["git", "diff", "--name-only", f"{commit}^1", commit], cwd).stdout.splitlines()
    for path in (p for p in changed if p.endswith("/reviews.json")):
        shown = _run(["git", "show", f"{commit}:{path}"], cwd)
        try:
            rows = json.loads(shown.stdout)["reviews"]
            if all(rows[kind]["status"] == "completed" for kind in ("spec", "code")):
                return "completed"
        except (ValueError, KeyError, TypeError):
            continue
    return "missing"


def unit_branch(worktree: Path, unit: str) -> str | None:
    state = json.loads((worktree / ".shipwright" / "loop_state.json").read_text(encoding="utf-8"))
    return next((u.get("branch") for u in state["units"] if u.get("id") == unit), None)


def mark(worktree: Path, unit: str, number: int, operator: str, reason: str) -> str:
    pr = pull_request(worktree, number)
    commit = (pr.get("mergeCommit") or {}).get("oid")
    if pr.get("state") != "MERGED" or not commit:
        raise ValueError(f"pull request {number} is not merged")
    branch = unit_branch(worktree, unit)
    if branch and pr.get("headRefName") != branch:
        raise ValueError(f"pull request {number} is from {pr.get('headRefName')}, unit {unit} builds on {branch}")
    require_person(unit, f"PR {number} ({pr.get('headRefName')}): {pr.get('title')}\n"
                   f"Mark unit {unit} merged at {commit[:12]}. Confirm no agent is still working on it.",
                   min_reason=reason)
    _run(["git", "fetch", "origin"], worktree)
    reviews = review_state(worktree, commit)
    done = _run([sys.executable, str(_LOOP_CLAIM), "mark",
                 "--state", str(worktree / ".shipwright" / "loop_state.json"), "--unit", unit, "--status", "merged",
                 "--merged-commit", commit, "--operator", operator, "--reason", f"{reason} [reviews: {reviews}]",
                 "--campaign-worktree", str(worktree), "--force", "--confirm-no-task-running"], worktree)
    if done.returncode:
        raise ValueError(f"mark failed: {(done.stderr or done.stdout).strip()}")
    clear_hard_blocker(resolve_main_repo_root(worktree) or worktree, worktree.name)
    head = _run(["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"], worktree).stdout.strip() or "origin/main"
    if _run(["git", "merge", "--ff-only", head], worktree).returncode:
        print(f"warning: the campaign worktree could not fast-forward to {head}; update it by hand", file=sys.stderr)
    return reviews


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--campaign-worktree", required=True)
    parser.add_argument("--unit", required=True)
    parser.add_argument("--pr", required=True, type=int)
    parser.add_argument("--operator", required=True)
    parser.add_argument("--reason", required=True)
    args = parser.parse_args(argv)
    try:
        reviews = mark(Path(args.campaign_worktree).resolve(), args.unit, args.pr, args.operator, args.reason)
    except (OSError, ValueError, EOFError, subprocess.TimeoutExpired) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    print(f"unit {args.unit} marked merged; reviews: {reviews}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
