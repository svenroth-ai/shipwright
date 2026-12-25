"""Write an immutable campaign review-specification binding.

    bind_campaign_review_spec.py --project-root <unit worktree> --run-id <id> --spec-path <unit spec>

Commit the returned ``path`` and ``spec`` before taking the review pin
(``git add -f``: the campaign folder is usually ignored). A specification the
unit worktree does not track yet may be given by its absolute path in another
worktree of this repository; it is copied to the same relative path. A tracked
one must match HEAD. The JSON response contains the repo-relative ``path`` and ``spec``. With ``--reviewed-commit <full SHA>``,
verify the assigned spec against the committed binding without writing.
Add ``--assignment`` to return the committed spec text for inline Agent input.
Exit 0: ready; 1: binding refused; 2: usage. Never commits or records a verdict.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.atomic_write import durable_atomic_write  # noqa: E402
from lib.campaign_paths import relativize_spec_path  # noqa: E402
from lib.campaign_unit_spec import take_unit_spec  # noqa: E402
from lib.file_lock import LockTimeout, file_lock  # noqa: E402
from lib.review_record_schema import is_safe_run_id  # noqa: E402
from lib.review_rounds import commit_descends  # noqa: E402
from lib.review_subject import (  # noqa: E402
    campaign_review_spec_bytes, campaign_scope_at, campaign_scope_path, check_campaign_spec_input,
    require_campaign_review_spec,
)
from lib.shipwright_paths import lock_beside  # noqa: E402


def _bind(root: Path, run_id: str, spec_path: str) -> dict[str, str | bool]:
    if not is_safe_run_id(run_id):
        raise ValueError("unsafe run id")
    spec, copied = take_unit_spec(root, spec_path)
    if not copied:
        check_campaign_spec_input(root, spec)
    rel = campaign_scope_path(run_id)
    path = root / rel
    if path.resolve() != path:
        raise ValueError("campaign review binding path is redirected")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"run_id": run_id, "spec": spec}
    with file_lock(lock_beside(path)):
        pinned = campaign_scope_at(root, "HEAD", run_id)
        if pinned is not None and pinned != spec:
            raise ValueError("the committed campaign review binding names a different specification")
        if path.exists():
            if json.loads(path.read_bytes()) != data:
                raise ValueError("the campaign review binding names a different specification")
        else:
            durable_atomic_write(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return {"success": True, "path": rel, "spec": spec}


def _verify(root: Path, run_id: str, spec_path: str, reviewed: str, *, assignment: bool) -> dict[str, str | bool]:
    if not is_safe_run_id(run_id) or not commit_descends(root, reviewed, reviewed):
        raise ValueError("expected a safe run id and a full reviewed Git commit")
    spec = require_campaign_review_spec(root, reviewed, run_id)
    if spec != relativize_spec_path(spec_path):
        raise ValueError("the committed campaign binding does not match the assigned specification")
    result = {"success": True, "spec": spec, "reviewed_commit": reviewed}
    if assignment:
        return {**result, "spec_text": campaign_review_spec_bytes(root, reviewed, spec).decode("utf-8")}
    check_campaign_spec_input(root, spec, commit=reviewed)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--spec-path", required=True)
    parser.add_argument("--reviewed-commit", help="verify the assigned spec at this full SHA")
    parser.add_argument("--assignment", action="store_true", help="include exact pinned spec text for Agent input")
    args = parser.parse_args(argv)
    if args.assignment and not args.reviewed_commit:
        parser.error("--assignment requires --reviewed-commit")
    root = Path(args.project_root).resolve()
    try:
        result = (_bind(root, args.run_id, args.spec_path) if args.reviewed_commit is None
                  else _verify(root, args.run_id, args.spec_path, args.reviewed_commit, assignment=args.assignment))
    except (OSError, ValueError, RuntimeError, LockTimeout) as exc:
        print(json.dumps({"success": False, "error": str(exc)}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
