#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.18", "pyyaml>=6.0", "markdown-it-py==4.0.0", "mdurl==0.1.2"]
# ///
"""Confirm the open elements of ``intent.md`` from any open session, and deliver the result (no separate iterate).

    uv run shared/scripts/tools/intent_confirm_run.py prepare --session-id ID [--project-root .]
    uv run shared/scripts/tools/intent_confirm_run.py deliver --session-id ID --project-root WORKTREE --run-id RUN

``prepare`` gives this session its own worktree and run pointer (the recorder writes into the pointer's worktree) and prints JSON:
``status`` ``ready`` (``project_root``, ``run_id``, ``branch``, ``open`` ids), ``nothing_open`` or ``refused`` (``reason``).
The agent then asks the dialog with ``intent_confirm_question.py all --open-only --project-root <project_root>``.
``deliver`` runs ``intent_write.py confirm``'s logic, commits only ``intent.md`` and the records, pushes the ``iterate/intent-confirm-*``
branch, opens the PR and runs ``deliver_pr.py``. Status ``delivered`` | ``not_delivered`` | ``nothing_confirmed`` | ``unresolved`` | ``refused``.
Exit codes: 0 ready / nothing to do / delivered, 1 refused or unresolved, 2 not delivered (read ``detail``). Logic: ``lib/intent_confirm_run.py``.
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

from lib import intent_confirm_run as run  # noqa: E402

_EXIT = {"ready": 0, "nothing_open": 0, "nothing_confirmed": 0, "delivered": 0, "not_delivered": 2}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mode", choices=["prepare", "deliver"])
    ap.add_argument("--session-id", required=True)
    ap.add_argument("--project-root", default=".")
    ap.add_argument("--run-id")
    args = ap.parse_args(argv)
    root = Path(args.project_root)
    if args.mode == "deliver" and not args.run_id:
        print("intent_confirm_run: deliver needs --run-id", file=sys.stderr)
        return 1
    try:
        result = run.prepare(root, args.session_id) if args.mode == "prepare" else run.deliver(root, args.run_id, args.session_id)
    except (ValueError, OSError, RuntimeError, KeyError, subprocess.SubprocessError) as exc:      # GitError is a RuntimeError; a status object always comes back
        result = {"status": "refused", "reason": f"{type(exc).__name__}: {exc} (a worktree or branch may remain: look in .worktrees/)"}
    sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False) + "\n").encode("utf-8"))
    return _EXIT.get(result["status"], 1)


if __name__ == "__main__":
    sys.exit(main())
