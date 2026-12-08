"""The release's dashboard producer (agent-docs C1, decision 6c-6; supersedes F10 for this one file).

Called by ``refresh_compliance_docs.py --stage --release``: that is the release's evidence step, run before the
release commit in a hand-invoked and in a dispatched release. The dashboard is written, staged, and reported in
the evidence pathspec, which is what the release commit names. A failure never stops the release: the committed
dashboard then stays as it was and the result says so.
"""

from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS_DIR = Path(__file__).resolve().parent.parent  # shared/scripts
sys.path.insert(0, str(_SCRIPTS_DIR))

from lib.release_dashboard_header import release_run_id  # noqa: E402

__all__ = ["REL", "report", "rewind", "snapshot", "stage"]

REL = ".shipwright/agent_docs/build_dashboard.md"


def snapshot(root: Path, git) -> tuple[bytes | None, str]:
    """The file's bytes and index entry before :func:`stage`, for :func:`rewind`."""
    path = root / REL
    listed = (git(root, "ls-files", "-s", "--", REL).stdout or "").split()
    return (path.read_bytes() if path.is_file() else None), " ".join(listed[:2])


def rewind(root: Path, before: tuple[bytes | None, str] | None, git, result: dict) -> None:
    """A release that is not delivered leaves the dashboard as it found it. ``before=None``: nothing was staged.

    Never raises: what could not be put back is named in ``result["dashboard_rewind_failed"]``.
    """
    if before is None:
        return
    content, entry = before
    failed = []
    try:
        if entry:
            mode, sha = entry.split()
            done = git(root, "update-index", "--add", "--cacheinfo", f"{mode},{sha},{REL}")
        else:
            done = git(root, "update-index", "--force-remove", "--", REL)
        if done.returncode != 0:
            failed.append(f"index: {(done.stderr or '').strip()[:200]}")
    except OSError as exc:
        failed.append(f"index: {exc}"[:200])
    try:
        if content is None:
            (root / REL).unlink(missing_ok=True)
        else:
            (root / REL).write_bytes(content)
    except OSError as exc:
        failed.append(f"file: {exc}"[:200])
    if failed:
        result["dashboard_rewind_failed"] = "; ".join(failed)


def stage(root: Path, release: str, git) -> str | None:
    """Write and ``git add`` the dashboard of ``release``. ``None`` on success, else why nothing was staged."""
    path = root / REL
    before = path.read_bytes() if path.is_file() else None
    try:
        from tools.update_build_dashboard import generate_dashboard  # noqa: PLC0415

        content = generate_dashboard(root, run_id=release_run_id(release))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        added = git(root, "add", "--", REL)
        if added.returncode == 0:
            return None
        problem = f"git add failed: {(added.stderr or '').strip()[:200]}"
    except Exception as exc:  # noqa: BLE001 - a derived view never stops a release
        problem = f"{type(exc).__name__}: {exc}"[:300]
    try:
        if before is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(before)
    except OSError:
        pass
    return problem


def report(delivered: dict, problem: str | None) -> dict:
    """Add the dashboard to the result of the evidence step (after the audit rebuilt its pathspec)."""
    if problem:
        delivered["dashboard_problem"] = problem
        print(f"release dashboard not rebuilt, the committed one stays: {problem}", file=sys.stderr)
    elif delivered.get("status") == "ok":
        delivered["evidence_pathspec"] = [*delivered.get("evidence_pathspec", []), REL]
    return delivered
