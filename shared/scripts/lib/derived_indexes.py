"""Refresh the three derived decision indexes, minting none that would only say "nothing yet" (D113(3)).

``aggregate_decisions`` refreshes the ADR folder's ``INDEX.md``, ``decision_log_index.md`` and the decision-drops
``INDEX.md`` on every non-dry-run pass, drops or not (an ADR written straight into its source must still reach its
index). A project with no decisions has nothing to list, so such a pass used to create three empty files. An index is
now written when its source has entries, or when the index already exists (so it can be emptied again, never left stale).
"""

from __future__ import annotations

from pathlib import Path

from lib.adr_index import ADR_INDEX_FILENAME, _entries as _adr_entries, adr_spec_folder, rebuild_adr_index
from lib.decision_drops_index import DROP_INDEX_FILENAME, drop_dir, pending_drops, rebuild_decision_drops_index
from lib.decision_log_index import (
    DECISION_LOG_INDEX_FILENAME,
    DECISION_LOG_PATH,
    _entries as _log_entries,
    rebuild_decision_log_index,
)
from lib.file_lock import LockTimeout


def _log_has_entries(log_path: Path) -> bool:
    try:
        return bool(_log_entries(log_path.read_text(encoding="utf-8")))
    except (OSError, UnicodeDecodeError):
        return True  # unreadable or missing source: leave it to the rebuild, which reports it as before


def refresh_derived_indexes(project_root: Path) -> list[str]:
    """Refresh every derived index; return one error line per refresh that failed (never raises on those)."""
    log_path = project_root / DECISION_LOG_PATH
    adr_folder, dd = adr_spec_folder(project_root), drop_dir(project_root)
    errors: list[str] = []
    for name, rebuild, has_entries, index in (
        ("ADR INDEX.md", rebuild_adr_index, lambda: bool(_adr_entries(adr_folder)) if adr_folder.is_dir() else True,
         adr_folder / ADR_INDEX_FILENAME),
        ("decision_log_index.md", rebuild_decision_log_index, lambda: _log_has_entries(log_path),
         log_path.parent / DECISION_LOG_INDEX_FILENAME),
        ("decision-drops INDEX.md", rebuild_decision_drops_index, lambda: bool(pending_drops(dd)) if dd.is_dir() else True,
         dd / DROP_INDEX_FILENAME),
    ):
        try:
            if not index.exists() and not has_entries():
                continue
            rebuild(project_root)
        except (OSError, LockTimeout, UnicodeDecodeError) as exc:
            # LockTimeout is a RuntimeError: letting it escape would abort a release pass whose aggregation already
            # succeeded, under the wrong message. UnicodeDecodeError comes from decision_log.md's strict-decode read.
            errors.append(f"{name}: regenerate failed: {exc}")
    return errors
