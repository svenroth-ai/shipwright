"""Print whether the runner's review rows let ``3f-bis`` skip its re-review.

    review_attested.py --project-root <unit worktree> --run-id <id> --head <sha>

stdout is one JSON line with booleans ``attested``, ``must_review``,
``doubt_required`` (size floor), and a ``reason``.
An unresolved rejection sets ``must_review`` even below the size floor. Exit
``0`` for any decision (``2`` for a usage error). ``--check-delivery`` checks
a completed cascade with the F11 proof rules; ``--check-candidates`` refuses
an unrecorded reply at an earlier pin. Both exit ``1`` on failure.
Logic and rationale: ``lib.review_attestation``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.review_attestation import (  # noqa: E402
    attest, campaign_candidate_problem, campaign_delivery_problem, campaign_requires_review, doubt_required,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--diff-lines", type=int, default=None,
                        help="3f-bis's own diff size; omitted = unknown, so doubt must have completed")
    parser.add_argument("--check-delivery", action="store_true", help="check the exact campaign commit before push")
    parser.add_argument("--check-candidates", action="store_true", help="refuse unrecorded candidates from earlier pins")
    args = parser.parse_args(argv)
    if (args.diff_lines is None and args.check_delivery) or (args.diff_lines is not None and args.diff_lines < 0):
        parser.error("--check-delivery requires the pinned nonnegative --diff-lines")
    root = Path(args.project_root)
    failed = False
    try:
        recovery = campaign_candidate_problem(root, args.run_id, args.head) if args.check_candidates else None
        if recovery:
            attested, reason, must_review, failed = False, recovery, True, True
        elif args.check_delivery:
            problem = campaign_delivery_problem(root, args.run_id, args.head, args.diff_lines)
            attested, reason, must_review = problem is None, problem or "committed review evidence covers delivery", bool(problem)
        else:
            attested, reason = attest(root, args.run_id, args.head, args.diff_lines)
            must_review = campaign_requires_review(root, args.run_id, args.head, attested)
    except Exception as exc:  # noqa: BLE001 -- a failure cannot permit a skip
        attested, reason, must_review, failed = False, f"attestation error: {exc}", True, args.check_candidates
    print(json.dumps({"attested": attested and not must_review, "reason": reason, "must_review": must_review,
                      "doubt_required": doubt_required(args.diff_lines)}))
    return int(failed or (args.check_delivery and not attested))


if __name__ == "__main__":
    sys.exit(main())
