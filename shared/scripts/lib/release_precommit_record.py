"""The release audit record the release COMMIT carries, read back after the commit (agent-docs A1b).

The audit runs before the release commit and its record goes into that commit (``release_audit_candidate``). The post-commit
audit runs again and must find the same open findings, so it needs the ids of the first run. They travel in the record itself
(``open_ids``), read from the commit object and not from a file next to the working tree: it is the very bytes the release
ships, it survives a re-run, a retry and a deleted worktree, and nothing local can go stale.

The record counts only for the same release and only when its ``base_commit`` is the PARENT of the audited commit; anything
else (a record of another release, a damaged file) is no record. A record of this release whose base is not the parent (a commit
rebuilt on another base) is returned as not proved: the audit after the commit then reports a mismatch, never "verified".
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from lib import release_audit_record as record_lib


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=30)


def read(root: Path, release: str, audited: str) -> tuple[dict | None, bool]:
    """``(record, proved)``: the parsed record ``audited`` carries for ``release`` (read once) and whether its base commit is the
    parent of ``audited``. ``(None, False)``: the commit carries no record of this release. ``(record, False)``: it does, but
    its origin cannot be proven (an amended or rebuilt commit): the caller must not call that release verified."""
    try:   # "./" makes the path relative to the project, which may sit below the repository root
        shown, parent = _git(root, "show", f"{audited}:./{record_lib.REL}"), _git(root, "rev-parse", "-q", "--verify", f"{audited}^")
    except (OSError, subprocess.SubprocessError):
        return None, False
    if shown.returncode != 0 or parent.returncode != 0 or not release:
        return None, False
    try:
        data = json.loads(shown.stdout.lstrip("\ufeff"))
    except ValueError:
        return None, False
    record = record_lib.parse(data.get(record_lib.SLOT)) if isinstance(data, dict) else None
    if record is None or record["release"] != release:
        return None, False
    return record, bool(record["base_commit"]) and record["base_commit"] == parent.stdout.strip()
