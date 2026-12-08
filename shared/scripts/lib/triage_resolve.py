"""`resolve` — close a triage item because its fix shipped (trg-71bbdb84).

Stored as `dismissed` plus `fixRef`, deliberately not as a status of its own:
every reader skips a status it does not know, so a new one would leave the card
open in the Command Center and in older plugin caches. The reason repeats the
reference (`fixed by <ref>`) for readers that do not know `fixRef`.

Unlike `dismiss`, it does not silence the finding: a producer that reports it
again on another commit files a new card (`triage_defer.is_durable_decision`).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from lib.triage_cli_commands import _command_error, _optional_reason, _status_flip  # noqa: E402
from tools.triage_promote import (  # noqa: E402
    _REASON_MAX_LEN,
    DEFERRABLE_STATUSES,
    TransitionPreconditionError,
    _sanitize_single_line,
    _transition,
)

_FIX_REF_MAX_LEN = 200


def resolve(
    project_root: Path,
    *,
    item_id: str,
    fixed_by: str,
    reason: str | None = None,
    by: str = "manualResolve",
    include_item: bool = False,
) -> dict:
    """Close an open or deferred item as fixed by ``fixed_by`` (commit, PR, run id).

    ``reason`` is an optional note. Raises as ``triage_promote.dismiss`` does.
    """
    ref = _sanitize_single_line(fixed_by, label="--fixed-by", max_len=_FIX_REF_MAX_LEN)
    text = f"fixed by {ref}"
    if reason:
        room = _REASON_MAX_LEN - len(text) - 2
        if len(reason) > room:
            raise ValueError(f"--reason too long ({len(reason)} chars; room for {room} after the reference)")
        text = f"{text}: {reason}"
    try:
        return _transition(
            project_root, item_id=item_id, new_status="dismissed",
            allowed=DEFERRABLE_STATUSES, by=by, include_item=include_item,
            reason=text, fix_ref=ref,
        )
    except TransitionPreconditionError as exc:  # the shared wording names the stored status
        raise TransitionPreconditionError(str(exc).replace("dismissable", "resolvable")) from exc


def cmd_resolve(args: argparse.Namespace) -> int:
    try:
        args.reason = _optional_reason(args.reason)
    except ValueError as exc:
        return _command_error(exc)
    return _status_flip(resolve, args, "resolved", "resolve", fixed_by=args.fixed_by)
