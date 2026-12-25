"""Confirm the size of a campaign unit that its wording escalated, and requeue it. For a person only.

    confirm_unit_complexity.py --campaign-worktree <path> --unit <id> --spec <unit spec>
        --level trivial|small|medium --operator <name> --reason "<why>"

Writes ``Complexity confirmed: <level> - <reason> (<date>)`` into the spec header:
Stage 1 then ignores keyword and history estimates, while the declared level and
every risk floor still apply. Then removes the stopped attempt's empty worktree,
reopens the campaign with this unit and every never-started unit ``pending``, and
clears the campaign's hard blocker.
Exit 0: done; 1: refused; 2: usage. Never commits.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.iterate_stop_guard import clear_hard_blocker  # noqa: E402
from lib.loop_reopen import old_unit_checkout, remove_checkout, reopen  # noqa: E402
from lib.loop_state import find_unit_row  # noqa: E402
from lib.operator_terminal import require_person  # noqa: E402
from lib.repo_root import resolve_main_repo_root  # noqa: E402

LEVELS = ("trivial", "small", "medium")


def write_confirmation(spec: Path, level: str, reason: str) -> None:
    text = spec.read_text(encoding="utf-8-sig")
    line = f"Complexity confirmed: {level} - {reason} ({date.today().isoformat()})\n\n"
    body = re.search(r"^## ", text, re.MULTILINE)
    at = body.start() if body else len(text)
    # one confirmation at a time, in any spelling the reader accepts; the body is never touched
    head = re.sub(r"^[^\n\w]*complexity confirmed\b.*(\n\n?|$)", "", text[:at], flags=re.MULTILINE | re.IGNORECASE)
    head = head.rstrip("\n") + "\n\n" if head.strip() else ""
    spec.write_text(head + line + text[at:], encoding="utf-8", newline="\n")


def confirm(worktree: Path, unit: str, spec: Path, level: str, operator: str, reason: str) -> list[str]:
    state = json.loads((worktree / ".shipwright" / "loop_state.json").read_text(encoding="utf-8"))
    row = find_unit_row(state, unit)
    if row is None or row["status"] not in ("failed", "held", "pending"):
        raise ValueError(f"unit {unit} is not a stopped unit of this campaign")
    if not spec.is_file():
        raise ValueError(f"{spec} is not a file")
    main_root = resolve_main_repo_root(worktree) or worktree
    checkout = old_unit_checkout(main_root, worktree, row)
    reason = " ".join(reason.split())
    require_person(level, f"{spec}\nConfirm unit {row['id']} as {level} and reopen the campaign: {reason}",
                   min_reason=reason)
    write_confirmation(spec, level, reason)
    if checkout:
        remove_checkout(worktree, checkout)
    requeued = reopen(worktree, operator, f"confirmed {level}: {reason}", requeue=row["id"])
    clear_hard_blocker(main_root, worktree.name)
    return requeued


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    for flag in ("--campaign-worktree", "--unit", "--spec", "--operator", "--reason"):
        parser.add_argument(flag, required=True)
    parser.add_argument("--level", required=True, choices=LEVELS)
    args = parser.parse_args(argv)
    try:
        requeued = confirm(Path(args.campaign_worktree).resolve(), args.unit, Path(args.spec),
                           args.level, args.operator, args.reason)
    except (OSError, ValueError, EOFError, subprocess.TimeoutExpired) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    print(f"confirmed; pending again: {', '.join(requeued)}. A higher 'Complexity:' line or a risk check "
          "still wins. Run the campaign again to continue.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
