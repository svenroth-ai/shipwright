"""Ask a person, in their own terminal, to confirm an operator-only action.

Refuses inside a campaign runner and without an interactive terminal, so an
agent's ordinary tool call cannot confirm. This is not a security boundary.
"""

from __future__ import annotations

import os
import sys


def require_person(word: str, summary: str, *, min_reason: str | None = None) -> None:
    """Raise ``ValueError`` unless a person types ``word``; ``min_reason`` must be 20 characters or more."""
    if os.environ.get("SHIPWRIGHT_LOOP_UNIT_ID") or not sys.stdin.isatty():
        raise ValueError("a person runs this in their own terminal; an agent or campaign runner may not")
    if min_reason is not None and len(min_reason.strip()) < 20:
        raise ValueError("give a reason of at least 20 characters")
    print(summary)
    if input(f"Type {word} to confirm: ").strip() != word:
        raise ValueError("not confirmed")
