#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Campaign Stop hook -- keeps an autonomous campaign going until it is really over.

Decides from durable campaign state (run pointer, session lock, ``loop_state.json``),
not from the ``--campaign`` flag in the transcript. The logic lives in
``shared/scripts/lib/campaign_stop_guard.py``. Fail-open on any error: this hook must
never trap a session. Diagnostics go to stderr; stdout carries the block JSON only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path


def _find_shared_scripts() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "shared" / "scripts"
        if candidate.is_dir():
            return candidate
    return here.parents[4] / "shared" / "scripts"


sys.path.insert(0, str(_find_shared_scripts()))


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:  # noqa: BLE001
        return 0
    if not isinstance(payload, dict):
        return 0
    try:
        from lib import campaign_stop_guard as guard

        decision = guard.run(payload, cwd=Path.cwd())
    except Exception as exc:  # noqa: BLE001
        print(f"[campaign_stop_guard] skipped: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 0
    if decision:
        print(json.dumps(decision))
    return 0


if __name__ == "__main__":
    sys.exit(main())
