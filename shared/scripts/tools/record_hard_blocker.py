#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Record the one legitimate reason an --autonomous iterate may stop early.

The Stop-guard (``lib/iterate_stop_guard.py``) blocks every Stop while an
autonomous run's PR is not MERGED. A recorded hard blocker lifts the guard for
that run; ``--clear`` re-arms it once the blocker is resolved. Use it only for a
blocker the agent cannot resolve itself -- the F12 summary must name it.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lib.iterate_stop_guard import (  # noqa: E402
    DEPENDENCY_BLOCKER,
    HARD_BLOCKER_CODES,
    clear_hard_blocker,
    record_hard_blocker,
)
from lib.campaign_stop_state import lock_owner as _lock_owner  # noqa: E402
from lib.repo_root import resolve_main_repo_root  # noqa: E402


def _run_has_live_pointer(main_root: Path, run_id: str) -> bool:
    for path in (main_root / ".shipwright" / "iterate_active").glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue  # unreadable or retired mid-glob: not a match
        if isinstance(data, dict) and data.get("run_id") == run_id:
            return True
    return False


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project-root", default=".")
    p.add_argument("--run-id", help="the iterate run id (a live run pointer must name it)")
    p.add_argument("--campaign", help="campaign worktree name (campaign-<slug>): records the blocker for that campaign, "
                                      "stable across the per-unit run pointer rewrites")
    p.add_argument("--clear", action="store_true", help="remove a resolved blocker and re-arm the guard")
    p.add_argument("--reason-code", choices=HARD_BLOCKER_CODES)
    p.add_argument("--detail", help="one sentence: what blocks and what must happen next")
    p.add_argument("--card", help=f"existing triage card id, required for {DEPENDENCY_BLOCKER}")
    args = p.parse_args(argv)
    if not args.clear and not (args.reason_code and args.detail):
        p.error("--reason-code and --detail are required unless --clear is given")
    root = Path(args.project_root).resolve()
    main_root = resolve_main_repo_root(root) or root
    if args.campaign and args.run_id:
        p.error("--campaign and --run-id are alternatives: a campaign-wide blocker or one for a unit's run")
    if args.campaign:
        if not args.campaign.startswith("campaign-") or "--" in args.campaign \
                or not (main_root / ".worktrees" / args.campaign).is_dir():
            print(f"no campaign worktree {args.campaign!r}; nothing changed", file=sys.stderr)
            return 2
        owner = _lock_owner(main_root, args.campaign)
        caller = os.environ.get("SHIPWRIGHT_SESSION_ID", "")
        if owner and caller and owner != caller:
            print(f"the lock of {args.campaign!r} names another session; nothing changed", file=sys.stderr)
            return 2
        if owner and not caller:
            print("warning: SHIPWRIGHT_SESSION_ID is unset, the campaign lock owner could not be verified", file=sys.stderr)
        args.run_id = args.campaign  # the guard reads a campaign blocker under the worktree name
    elif not args.run_id:
        p.error("--run-id or --campaign is required")
    elif not _run_has_live_pointer(main_root, args.run_id):
        print(f"no live run pointer names run_id {args.run_id!r}; nothing changed", file=sys.stderr)
        return 2
    if args.clear:
        print(json.dumps({"success": True, "run_id": args.run_id,
                          "cleared": clear_hard_blocker(main_root, args.run_id)}))
        return 0
    if args.reason_code == DEPENDENCY_BLOCKER:
        if not args.card:
            p.error(f"{DEPENDENCY_BLOCKER} requires --card <triage id>")
        from triage import read_all_items

        try:
            found = any(item.get("id") == args.card for tree in dict.fromkeys((main_root, root))
                        for item in read_all_items(tree))
        except OSError:
            p.error("could not read the triage store to verify --card; nothing changed")
        if not found:
            p.error(f"--card {args.card!r} was not found in triage; file the dependency first")
    try:
        state = record_hard_blocker(main_root, args.run_id, args.reason_code, args.detail, card=args.card)
    except ValueError as exc:
        p.error(str(exc))
    print(json.dumps({"success": True, "run_id": args.run_id, "blocker": state["blocker"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
