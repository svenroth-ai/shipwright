"""Unit tests for the canonical-shape gate (``lib.agent_doc_shape``).

Shape only: an architecture / convention note reads
``- **<run_id|ADR-NNN>** (YYYY-MM-DD): <Impact> — <sentence>. → <pointer>``.
Campaign / sub_iterate / free-text anchors and a missing Impact/arrow are rejected;
learnings notes have a date-first grammar and no shape rule.
"""

from __future__ import annotations

import pytest

from lib.agent_doc_shape import SHAPE_TARGETS, is_canonical

pytestmark = pytest.mark.covers("FR-01.11")

_RUNID = (
    "- **iterate-2026-07-15-foo-bar** (2026-07-16): "
    "Component — did a thing to a module. → decision_log (Run-ID)"
)
_ADR = (
    "- **ADR-042** (2026-07-01): "
    "Convention — direct-path bullet. → decision_log (ADR-042)"
)


def test_canonical_run_id_and_adr_pass():
    assert is_canonical(_RUNID)
    assert is_canonical(_ADR)  # direct build/plan/… path anchor is allowed


def test_campaign_anchor_rejected():
    assert not is_canonical(
        "- **Campaign B1 — modular** (2026-07-01): Component — x. → decision_log (Run-ID)"
    )


def test_sub_iterate_anchor_rejected():
    assert not is_canonical(
        "- **sub_iterate-20260525-211635-B8** (2026-07-01): Component — x. "
        "→ decision_log (Run-ID)"
    )


def test_free_text_anchor_rejected():
    assert not is_canonical(
        "- **Some hand-written title** (2026-07-01): Component — x. → decision_log (Run-ID)"
    )


def test_missing_arrow_pointer_rejected():
    assert not is_canonical(
        "- **iterate-2026-07-01-x** (2026-07-01): Component — no pointer here."
    )


def test_missing_impact_separator_rejected():
    assert not is_canonical(
        "- **iterate-2026-07-01-x** (2026-07-01): no impact word here → decision_log (Run-ID)"
    )


def test_arrow_to_nondecisionlog_pointer_rejected():
    # A bare arrow to something other than decision_log/archive is not a pointer.
    assert not is_canonical(
        "- **iterate-2026-07-01-x** (2026-07-01): Component — thing. → somewhere else"
    )


def test_archive_pointer_accepted():
    assert is_canonical(
        "- **iterate-2026-07-01-x** (2026-07-01): Component — old thing. → archive"
    )


def test_learnings_notes_are_out_of_shape_scope():
    assert SHAPE_TARGETS == ("architecture", "conventions")
