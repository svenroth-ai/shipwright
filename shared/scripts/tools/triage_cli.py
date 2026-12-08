#!/usr/bin/env python3
"""Triage Inbox CLI — operate on `.shipwright/triage.jsonl` from the shell.

CLI = first-class operation interface. Every decision the requirement promises
can be made here — ``triage_promote.promote`` / ``.dismiss`` / ``.defer``, and
since iterate-2026-08-01-triage-defer-lifecycle ``.unpark``, which reverses the
third one. The shipwright-webui Triage tab reaches the same store through its
OWN implementation and mirrors these semantics rather than sharing the code —
see ``triage_promote``'s header for the known divergence.

Subcommands (positional ``<id>`` for every decision):

  list [--json]                         open items, then any deferred ones in their
                                        own capped section. ``--json`` is the machine
                                        contract for the WebUI: an envelope with
                                        `contractVersion`, `open`, `deferred`,
                                        `corruption`, and both undelivered blocks;
                                        rows carry pendingDelivery + independent
                                        pendingStatusDelivery/pendingAmendDelivery.
                                        `lib.triage_contract`
  show <id> [--json]                    fetch one resolved card
  promote <id> --task-ref EXT:<ref> [--json]
                                        promote → backlog task
  dismiss <id> [--reason <reason>] [--json]
                                        dismiss (false-positive / won't-fix)
  resolve <id> --fixed-by <ref> [--reason NOTE] [--json]
                                        close because the fix shipped; records
                                        the commit, PR or run that fixed it
  defer   <id> --reason <r> --revisit D [--json]
                                        defer until day D (YYYY-MM-DD), after
                                        which it returns to the open list by
                                        itself; until then the same finding is
                                        not recorded a second time
  snooze  <id> [--reason R] [--revisit D] [--json]
                                        WebUI-compatible deferral; reason and
                                        revisit date are intentionally optional
  unpark  <id> --reason <reason> [--json]
                                        reverse a defer, back onto the open list
  amend   <id> [--title T] [--detail D] [--severity S] [--kind K] [--json]
                                        correct title/detail/severity/kind in
                                        place (id stable, prior lines never
                                        mutated) — at least one required

Fix-now flow: operators open ``.shipwright/agent_docs/triage_inbox.md`` (or run
``triage_cli.py list``), copy the ``launchPayload`` fence into a new Claude
session, the matching slash command (``/shipwright-security``,
``/shipwright-iterate --type bug``, ...) auto-fires there, and the lifecycle hook
flips this item once the resulting run completes.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from triage import KINDS, SEVERITIES  # noqa: E402
from lib.triage_cli_commands import (  # noqa: E402
    cmd_amend,
    cmd_defer,
    cmd_dismiss,
    cmd_list,
    cmd_promote,
    cmd_show,
    cmd_snooze,
    cmd_unpark,
)
from lib.triage_resolve import cmd_resolve  # noqa: E402

# ---------------------------------------------------------------------------
# Argparse wiring
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="triage_cli",
        description=(
            "Operate on the Triage Inbox from the shell. "
            "First-class CLI surface (parallel to the WebUI Triage tab)."
        ),
    )
    parser.add_argument(
        "--project-root", default=".", help="Project root (default: .)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser(
        "list", help="list open triage items, then any deferred ones",
    )
    p_list.add_argument(
        "--json", action="store_true",
        help="emit the machine contract for the WebUI: an envelope with "
             "contractVersion, plus complete `open` and `deferred` arrays "
             "(never capped). Each item carries pendingDelivery and independent "
             "pendingStatusDelivery/pendingAmendDelivery booleans; the envelope "
             "also reports capped undelivered decisions and amends. Shape and "
             "version: lib/triage_contract.py",
    )
    p_list.set_defaults(func=cmd_list)

    p_show = sub.add_parser("show", help="show one resolved triage item")
    p_show.add_argument("item_id", help="triage item id (e.g. trg-abc12345)")
    p_show.add_argument("--json", action="store_true", help="emit the resolved item as JSON")
    p_show.set_defaults(func=cmd_show)

    p_promote = sub.add_parser(
        "promote", help="promote a triage item to a backlog task",
    )
    p_promote.add_argument(
        "item_id", help="triage item id (e.g. trg-abc12345)",
    )
    p_promote.add_argument("--json", action="store_true", help="emit the resulting resolved item as JSON")
    p_promote.add_argument(
        "--task-ref", dest="task_ref", required=True,
        help='external task reference, e.g. "EXT:linear-ENG-123"',
    )
    p_promote.add_argument(
        "--reason", default=None,
        help="optional rationale (default: manualPromote)",
    )
    p_promote.set_defaults(func=cmd_promote)

    p_dismiss = sub.add_parser(
        "dismiss", help="dismiss a triage item (false-positive / won't-fix)",
    )
    p_dismiss.add_argument(
        "item_id", help="triage item id (e.g. trg-abc12345)",
    )
    p_dismiss.add_argument("--json", action="store_true", help="emit the resulting resolved item as JSON")
    p_dismiss.add_argument(
        "--reason", default=None,
        help="rationale for dismissal (required for human output; optional with --json)",
    )
    p_dismiss.set_defaults(func=cmd_dismiss)

    p_resolve = sub.add_parser(
        "resolve", help="close a triage item because its fix shipped",
    )
    p_resolve.add_argument("item_id", help="triage item id (e.g. trg-abc12345)")
    p_resolve.add_argument(
        "--fixed-by", dest="fixed_by", required=True, metavar="REF",
        help='the change that fixed it: commit, PR or run id, e.g. "PR #12"',
    )
    p_resolve.add_argument("--reason", default=None, help="optional note")
    p_resolve.add_argument("--json", action="store_true", help="emit the resulting resolved item as JSON")
    p_resolve.set_defaults(func=cmd_resolve)

    p_defer = sub.add_parser(
        "defer", help="defer a triage item (decided, but deliberately not now)",
    )
    p_defer.add_argument(
        "item_id", help="triage item id (e.g. trg-abc12345)",
    )
    p_defer.add_argument("--json", action="store_true", help="emit the resulting resolved item as JSON")
    p_defer.add_argument(
        "--reason", required=True,
        help="rationale for deferring (required)",
    )
    p_defer.add_argument(
        "--revisit", required=True, metavar="YYYY-MM-DD",
        help="the day this comes back to the open list by itself (required). "
             "It returns from 00:00 UTC on that date, and until then the same "
             "finding will not be recorded a second time. Re-run defer with a "
             "different date to change it.",
    )
    p_defer.set_defaults(func=cmd_defer)

    p_unpark = sub.add_parser(
        "unpark", help="reverse a defer — put a parked item back on the open list",
    )
    p_unpark.add_argument(
        "item_id", help="triage item id (e.g. trg-abc12345)",
    )
    p_unpark.add_argument("--json", action="store_true", help="emit the resulting resolved item as JSON")
    p_unpark.add_argument(
        "--reason", required=True,
        help="rationale for un-parking (required)",
    )
    p_unpark.set_defaults(func=cmd_unpark)

    p_snooze = sub.add_parser("snooze", help="WebUI-compatible optional-date deferral")
    p_snooze.add_argument("item_id", help="triage item id (e.g. trg-abc12345)")
    p_snooze.add_argument("--reason", default=None, help="optional rationale")
    p_snooze.add_argument("--revisit", default=None, metavar="YYYY-MM-DD", help="optional revisit date")
    p_snooze.add_argument("--json", action="store_true", help="emit the resulting resolved item as JSON")
    p_snooze.set_defaults(func=cmd_snooze)

    p_amend = sub.add_parser(
        "amend", help="correct a triage item's title/detail/severity/kind in place",
    )
    p_amend.add_argument("item_id", help="triage item id (e.g. trg-abc12345)")
    p_amend.add_argument("--title", default=None, help="corrected title")
    p_amend.add_argument("--detail", default=None, help="corrected detail")
    p_amend.add_argument("--severity", default=None, choices=SEVERITIES, help="corrected severity")
    p_amend.add_argument("--kind", default=None, choices=KINDS, help="corrected category")
    p_amend.add_argument("--json", action="store_true", help="emit the resulting resolved item as JSON")
    p_amend.set_defaults(func=cmd_amend)

    # The root is accepted before AND after the subcommand. SUPPRESS keeps the
    # subparser from writing its own default over a value given before the verb
    # (the documented WebUI form); the parent's "." default still applies.
    for sp in {id(q): q for q in sub.choices.values()}.values():
        sp.add_argument("--project-root", default=argparse.SUPPRESS, help="Project root (same as before the subcommand)")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
