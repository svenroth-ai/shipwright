"""The header line of a dashboard the release wrote (agent-docs C1): ``| Release: vX.Y.Z (changelog)``.

The release passes ``Release: vX.Y.Z`` where an iterate passes its run id.
"""

from __future__ import annotations

from pathlib import Path

__all__ = ["RELEASE_MARK", "is_release_dashboard", "release_header", "release_run_id"]

RELEASE_MARK = "Release: "
_REL = ".shipwright/agent_docs/build_dashboard.md"


def release_run_id(version: str) -> str:
    """The value the renderer takes in place of a run id; ``version`` is the release tag, e.g. ``v1.2.3``."""
    return f"{RELEASE_MARK}{version}"


def release_header(now: str, run_id: str) -> str:
    # "changelog" is the phase that cuts a release; the C2 dashboard check looks for the phase name.
    return f"> Updated: {now} | {run_id} (changelog)"


def is_release_dashboard(project_root: Path) -> bool:
    """The dashboard on disk was written by a release (its second line is the release header)."""
    try:
        head = (Path(project_root) / _REL).read_text(encoding="utf-8", errors="ignore").splitlines()[:2]
    except OSError:
        return False
    return len(head) == 2 and head[1].startswith("> Updated: ") and f"| {RELEASE_MARK}" in head[1]
