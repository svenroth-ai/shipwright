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
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.file_lock import LockTimeout  # noqa: E402
from lib.iterate_stop_guard import clear_hard_blocker, read_state  # noqa: E402
from lib.loop_reopen import (  # noqa: E402
    old_unit_checkout, read_loop, remove_checkout, reopen, require_stopped, require_unbuilt, still_stopped,
)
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
    state = read_loop(worktree)
    row = require_unbuilt(state, unit)
    require_stopped(state, row["id"])
    if not spec.is_file():
        raise ValueError(f"{spec} is not a file")
    if row.get("spec_path") and spec.resolve() != (worktree / row["spec_path"]).resolve():
        raise ValueError(f"the runner reads {worktree / row['spec_path']}; pass that file as --spec")
    main_root = resolve_main_repo_root(worktree) or worktree
    old_unit_checkout(main_root, worktree, row)  # refuse early if the old attempt holds work
    reason = " ".join(reason.split())
    if len(reason) > 450:
        raise ValueError("keep the reason under 450 characters")
    summary = f"{spec}\nConfirm unit {row['id']} as {level} and reopen the campaign: {reason}"
    if row.get("failure_reason"):
        summary += f"\nThe unit stopped because: {row['failure_reason']}"
    if not row.get("spec_path"):
        summary += "\nThe unit records no spec path: check that this is the file its runner reads."
    blocker = read_state(main_root, worktree.name).get("blocker")
    if blocker:
        summary += f"\nThis also clears the campaign blocker {blocker.get('reason_code')}: {blocker.get('detail')}"
    require_person(level, summary, min_reason=reason)
    state = read_loop(worktree)  # both again: minutes may have passed at the prompt
    row = require_unbuilt(state, unit)
    require_stopped(state, row["id"])
    checkout = old_unit_checkout(main_root, worktree, row)
    if read_state(main_root, worktree.name).get("blocker") != blocker:
        raise ValueError("the campaign blocker changed while you were typing; run the command again")
    write_confirmation(spec, level, reason)
    try:
        if checkout:
            remove_checkout(worktree, checkout)
        requeued = reopen(worktree, operator, f"confirmed {level}: {reason}", requeue=row["id"])
        clear_hard_blocker(main_root, worktree.name)
    except (OSError, ValueError, LockTimeout, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"the size IS confirmed in the spec, but reopening failed ({exc}); "
                         "run the command again") from exc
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
    except (OSError, ValueError, EOFError, LockTimeout, subprocess.TimeoutExpired) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    print(f"confirmed; pending again: {', '.join(requeued)}. A higher 'Complexity:' line or a risk check "
          "still wins. Run the campaign again to continue."
          + still_stopped(Path(args.campaign_worktree).resolve()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
