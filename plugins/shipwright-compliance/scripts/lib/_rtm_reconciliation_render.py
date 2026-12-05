"""cc3 (AR-05) RTM reconciliation-rendering helpers.

Extracted from :mod:`rtm_generator` to keep that grandfathered module under its
anti-ratchet ceiling. These render the BP-2 reconciliation signal into the
Requirements Traceability Matrix: the reconciliation lookup behind the status
**Needs re-verification**, and clickable ``evt-`` evidence anchors. (U6a1 removed the
separate **Reconciled?** column, the summary subsection and the legend; the status
column folds them.)

The reconciliation status itself comes from the single SSOT
:func:`_reconciliation.compute_reconciliation` — the very helper the
Control-Grade reconciliation dimension (:func:`_control_block.build_grade_inputs`)
reads — so the matrix and the grade can never disagree, and both are
**age-neutral**: an old change that was re-verified stays reconciled forever;
only an unverified behavior change is surfaced.

Leaf module: top-level imports are stdlib only (the BP-2 helper is imported
lazily), so it never imports :mod:`rtm_generator` and cannot form a cycle.
"""

from __future__ import annotations

import re

# Public surface re-exported by ``rtm_generator``. Declaring it also tells
# CodeQL's py/unused-global-variable that the names (read across the
# module boundary, invisible to intra-file analysis) is intentionally exported.
__all__ = [
    "_EVENT_ID_RE",
    "_NullReconciliation",
    "_compute_reconciliation_safe",
    "_evt_anchor_ref",
]

# Work-event ids follow the `evt-<hex>` shape (see
# `shared/scripts/tools/record_event.py:_generate_id`). cc3 (AR-05) makes the
# "Verified By" iterate refs clickable: each `evt-` id links to a matching
# `<a id="evt-…">` anchor in the Verification Timeline (same document). Validate
# the shape before interpolating so a malformed wire id can't emit a broken
# href or a dangling anchor (mirrors `rtm_generator._TRIAGE_ID_RE`).
_EVENT_ID_RE = re.compile(r"^evt-[0-9a-f]{4,16}$")


def _evt_anchor_ref(event_id: str) -> str | None:
    """`#evt-…` same-document fragment for a canonical event id, else ``None``."""
    if isinstance(event_id, str) and _EVENT_ID_RE.match(event_id):
        return f"#{event_id}"
    return None


class _NullReconciliation:
    """Fallback when the BP-2 helper can't be imported (minimal env): every FR
    reads as untouched, so the column degrades to ``—`` instead of crashing."""

    def status(self, fr_id: str) -> str:  # noqa: ARG002 - uniform interface
        return "untouched"

    @property
    def unreconciled(self) -> set[str]:
        return set()


def _compute_reconciliation_safe(work_events):
    """Lazy-import wrapper around ``_reconciliation.compute_reconciliation``.

    Mirrors ``rtm_generator``'s lazy ``triage`` import: keeps RTM generation
    crash-free in a minimal env and keeps the helper's ``audit_adapters``
    sys.path setup off the import surface. The grade dimension
    (``_control_block.build_grade_inputs``) reads the very same helper, so the
    RTM "Reconciled?" column and the Control-Grade reconciliation dimension can
    never disagree."""
    try:
        from scripts.lib._reconciliation import compute_reconciliation  # noqa: PLC0415
    except ImportError:
        return _NullReconciliation()
    try:
        return compute_reconciliation(work_events)
    except Exception:  # noqa: BLE001 - tolerant; an RTM render must never crash
        return _NullReconciliation()
