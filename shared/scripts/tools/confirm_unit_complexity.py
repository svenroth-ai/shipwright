"""Confirm the size of a campaign unit that its wording escalated. For a person only.

    confirm_unit_complexity.py --spec <unit spec> --level trivial|small|medium --reason "<why>"

Writes ``Complexity confirmed: <level> - <reason> (<date>)`` into the spec header.
Stage 1 then ignores keyword and history estimates for this unit; its declared
level and every risk floor still apply, and Step 3.4 still re-checks the diff.
Exit 0: written; 1: refused; 2: usage. Never commits.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from lib.operator_terminal import require_person  # noqa: E402

LEVELS = ("trivial", "small", "medium")


def confirm(spec: Path, level: str, reason: str) -> None:
    text = spec.read_text(encoding="utf-8-sig")
    require_person(level, f"{spec}\nConfirm this unit as {level}: {reason}", min_reason=reason)
    line = f"Complexity confirmed: {level} - {' '.join(reason.split())} ({date.today().isoformat()})\n\n"
    body = re.search(r"^## ", text, re.MULTILINE)
    at = body.start() if body else len(text)
    # one confirmation at a time, in any spelling the reader accepts; the body is never touched
    head = re.sub(r"^[^\n\w]*complexity confirmed\b.*(\n\n?|$)", "", text[:at], flags=re.MULTILINE | re.IGNORECASE)
    head = head.rstrip("\n") + "\n\n" if head.strip() else ""
    spec.write_text(head + line + text[at:], encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--spec", required=True)
    parser.add_argument("--level", required=True, choices=LEVELS)
    parser.add_argument("--reason", required=True)
    args = parser.parse_args(argv)
    try:
        confirm(Path(args.spec), args.level, args.reason)
    except (OSError, ValueError, EOFError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 1
    print("confirmed; a higher 'Complexity:' line or a risk check still wins. Resume with:\n"
          "  loop_claim.py mark --state <campaign worktree>/.shipwright/loop_state.json --unit <id> "
          "--status pending --operator <name> --reason <why>\n"
          "  record_hard_blocker.py --campaign campaign-<slug> --clear")
    return 0


if __name__ == "__main__":
    sys.exit(main())
