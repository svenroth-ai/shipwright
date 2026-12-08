"""The lines an evidence document carries when git history could not be read.

One source for the two generators that write them (compliance plugin:
``change_history``, ``_change_activity``) and the refresh that refuses to deliver
a document carrying one (``tools/compliance_refresh_produce``). Top-level under
``shared/scripts`` like ``tests_block``, so the plugin can import it without its
own ``lib`` package colliding (ADR-045).
"""

from __future__ import annotations

CHANGE_HISTORY = ".shipwright/compliance/change-history.md"
DASHBOARD = ".shipwright/compliance/dashboard.md"

CHANGE_HISTORY_UNAVAILABLE = "_Commit history unavailable: git history could not be read in this run._"
AI_SHARE_UNAVAILABLE = "AI share: commit history unavailable (git history could not be read in this run)."

_UNAVAILABLE_LINE = {CHANGE_HISTORY: CHANGE_HISTORY_UNAVAILABLE, DASHBOARD: AI_SHARE_UNAVAILABLE}


def unreadable_history_documents(payload: dict[str, bytes]) -> list[str]:
    """Documents in ``payload`` that carry their unavailable line as a WHOLE line."""
    return sorted(
        rel for rel, line in _UNAVAILABLE_LINE.items()
        if line in (raw.strip() for raw in payload.get(rel, b"").decode("utf-8", errors="replace").split("\n"))
    )
