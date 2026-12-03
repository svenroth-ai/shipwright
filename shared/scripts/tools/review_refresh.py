"""Report which of spec / code / doubt reviews went stale at a head, and how to re-record them.

    review_refresh.py refresh --project-root <worktree> --run-id <id> [--head <commit>] [--diff-lines N]
    review_refresh.py commit  --project-root <worktree> --run-id <id> [--diff-lines N] [--write]

``refresh`` prints one JSON object: per review ``state`` (``current | stale | missing``),
the ``reason`` and, for a stale one, the ``files`` that changed and an ``evidence`` line
when the head carries the reviewed code (a squash). Only a stale review whose reviewed code
is unchanged at head (or only ``docs/`` moved) gets the exact ``record_review_pass.py`` line
that re-binds its pass; changed code or a missing review gets ``next_step`` (re-run the
reviewer) and no line. It decides nothing: whether to re-record is the orchestrator's call. The attestation rule is ``lib.review_attestation``'s.

``commit`` builds a temporary commit object (HEAD + the working-tree ``reviews.json``, in
a temporary index; no ref moves, nothing is pushed) and prints the attestation result
against it. ``--write`` then commits ONLY ``reviews.json`` (``git commit --only``, hooks
run as always) and prints the result at the new HEAD; a hook that refuses leaves
``reviews.json`` staged and the error printed. ``--write`` also commits when the preview says
not attested; to see the answer first, run without ``--write``.

Exit codes: ``0`` the report was printed (``attested`` carries the answer) - ``1`` a git
step failed - ``2`` usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.review_record_core import record_path  # noqa: E402
from lib.review_record_schema import is_safe_run_id  # noqa: E402
from lib.review_attestation import _git, attest  # noqa: E402
from lib.review_refresh import refresh_report, temp_commit  # noqa: E402

_SUBJECT = "chore(reviews): refresh the review record"


def _head(root: Path, given: str | None) -> str | None:
    """A full SHA: ``given`` resolved (a short SHA or ``HEAD`` is fine), else ``HEAD``; ``None`` if git cannot."""
    if given and given.startswith("-"):
        return None
    done = _git(root, "rev-parse", "--verify", "--quiet", f"{given or 'HEAD'}^{{commit}}")
    return done.stdout.strip() if done.returncode == 0 else None


def _cmd_refresh(args: argparse.Namespace) -> int:
    root = Path(args.project_root).resolve()
    head = _head(root, args.head)
    if head is None:
        print(json.dumps({"success": False, "error": f"cannot resolve {args.head or 'HEAD'} to a commit"}))
        return 1
    print(json.dumps(refresh_report(root, args.run_id, head, args.diff_lines), indent=2))
    return 0


def _cmd_commit(args: argparse.Namespace) -> int:
    root = Path(args.project_root).resolve()
    message = f"{_SUBJECT}\n\nRun-ID: {args.run_id}"
    sha, error = temp_commit(root, args.run_id, message)
    if sha is None:
        print(json.dumps({"success": False, "error": error}))
        return 1
    attested, reason = attest(root, args.run_id, sha, args.diff_lines)
    out: dict = {"temporary_commit": sha, "attested": attested, "reason": reason, "written": False}
    if args.write:
        path = str(record_path(root, args.run_id))
        if _git(root, "diff", "--quiet", "HEAD", "--", path).returncode == 0 and _git(
                root, "ls-files", "--error-unmatch", "--", path).returncode == 0:
            print(json.dumps({**out, "note": "reviews.json already equals HEAD's copy: nothing to write"}, indent=2))
            return 0
        steps = (("add", "--", path), ("commit", "--only", "-q", "-m", message, "--", path))
        for step in steps:
            done = _git(root, *step)
            if done.returncode != 0:
                print(json.dumps({**out, "success": False, "error": f"git {step[0]} failed: "
                                  f"{(done.stderr or done.stdout).strip()}"}))
                return 1
        new_head = _head(root, None) or ""
        out.update(written=True, head=new_head)
        out["attested"], out["reason"] = attest(root, args.run_id, new_head, args.diff_lines)
    print(json.dumps(out, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    for name, handler in (("refresh", _cmd_refresh), ("commit", _cmd_commit)):
        p = sub.add_parser(name)
        p.add_argument("--project-root", required=True)
        p.add_argument("--run-id", required=True)
        p.add_argument("--diff-lines", type=int, default=None,
                       help="3f-bis's own diff size; omitted = unknown, so doubt must have completed")
        p.set_defaults(handler=handler)
        if name == "refresh":
            p.add_argument("--head", default=None, help="commit to judge at: a SHA (short is fine) or a ref; default HEAD")
        else:
            p.add_argument("--write", action="store_true", help="commit ONLY reviews.json (hooks run)")
    args = parser.parse_args(argv)
    if not is_safe_run_id(args.run_id):
        print(json.dumps({"success": False, "error": "unsafe --run-id"}))
        return 2
    for name in ("GIT_DIR", "GIT_INDEX_FILE", "GIT_WORK_TREE"):  # act on --project-root, not an enclosing git process
        os.environ.pop(name, None)
    try:
        return args.handler(args)
    except Exception as exc:  # noqa: BLE001 -- a malformed record is an error line, never a traceback
        print(json.dumps({"success": False, "error": f"{type(exc).__name__}: {exc}"}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
