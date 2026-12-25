"""Set aside a saved reviewer reply that can never be recorded. For a person only.

    discard_review_candidate.py --project-root <unit worktree> --run-id <id> \\
        --review-type spec|code|doubt --reviewed-commit <full SHA> --reason "<why>"

Only a reply that cannot be recorded for that commit qualifies, and never one that
reads as a rejection (whatever commit it names, or none): that one needs a fix. It runs only in an interactive terminal, outside
a campaign runner, and asks for the word DISCARD. The reply, its digest and the
reason are kept in ``reviews.json`` under ``discarded_candidates``; the file stays.
These guards stop an agent's ordinary tool call; they are not a security boundary.
Exit 0: discarded; 1: refused; 2: usage. Never commits and records no verdict.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.campaign_review_candidates import DISCARDED, candidate_path  # noqa: E402
from lib.file_lock import LockTimeout, file_lock  # noqa: E402
from lib.review_payloads import ReviewFindingsError, round_evidence_from_text  # noqa: E402
from lib.review_record_core import lock_path, new_record, read_record, record_dir, write_record  # noqa: E402
from lib.review_rounds import NATIVE_REVIEWERS  # noqa: E402

_MIN_REASON = 20
# Read on the raw text, so a rejection survives a missing pin, bad citations or broken JSON.
_REJECTION = re.compile(
    r"\bREJECT(?:ED)?\b|\"verdict\"\s*:\s*\"\s*(?i:reject)|\"spec_citations\"\s*:\s*\[\s*\{"
    r"|\"severity\"\s*:\s*\"\s*(?i:high|critical|blocker)")


def _usable(kind: str, text: str, pin: str) -> bool:
    for verdict in ("pass", "reject"):
        try:
            round_evidence_from_text(NATIVE_REVIEWERS[kind], text, verdict, pin)
            return True
        except ReviewFindingsError:
            continue
    return False


def discard(root: Path, run_id: str, kind: str, pin: str, reason: str) -> None:
    if os.environ.get("SHIPWRIGHT_LOOP_UNIT_ID") or not sys.stdin.isatty():
        raise ValueError("a person runs this in their own terminal; an agent or campaign runner may not")
    if len(reason.strip()) < _MIN_REASON:
        raise ValueError(f"give a reason of at least {_MIN_REASON} characters")
    path = candidate_path(root, run_id, kind, pin)
    text = path.read_text(encoding="utf-8")
    if _REJECTION.search(text):
        raise ValueError("this reply reads as a rejection; it can never be set aside")
    if _usable(kind, text, pin):
        raise ValueError("this reply carries a readable verdict; record it instead")
    print(f"--- {path}\n{text}\n---\nReason: {reason}")
    if input("Type DISCARD to set this reply aside: ").strip() != "DISCARD":
        raise ValueError("not confirmed")
    record_dir(root, run_id).mkdir(parents=True, exist_ok=True)
    with file_lock(lock_path(root, run_id)):
        record = read_record(root, run_id) or new_record(run_id)
        record[DISCARDED] = [*record.get(DISCARDED, []), {
            "review_type": kind, "reviewed_commit": pin, "reply": text, "reason": reason.strip(),
            "payload_sha256": sha256(text.encode("utf-8")).hexdigest(),
            "discarded_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}]
        write_record(root, run_id, record)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--review-type", required=True, choices=sorted(NATIVE_REVIEWERS))
    parser.add_argument("--reviewed-commit", required=True)
    parser.add_argument("--reason", required=True)
    args = parser.parse_args(argv)
    try:
        discard(Path(args.project_root).resolve(), args.run_id, args.review_type,
                args.reviewed_commit, args.reason)
    except (OSError, ValueError, RuntimeError, EOFError, LockTimeout) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    print("discarded; commit reviews.json with the unit")
    return 0


if __name__ == "__main__":
    sys.exit(main())
