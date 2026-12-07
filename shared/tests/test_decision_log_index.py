"""Renderer rules for the two decision-log indexes — parsing and rendering only.

The call sites that drive it (write_decision_log.py, aggregate_decisions.py)
and the drift guard live in ``test_decision_log_index_producers.py``. Writing
mechanics (atomicity, locking, LF-exactness) live in
``test_decision_log_index_writing.py``. This file mirrors
``test_adr_index.py``'s split.

@covers FR-01.11/AC115
"""

from __future__ import annotations

import pytest

from lib.decision_log_index import (
    TITLE_MAX_BYTES,
    _entries,
    render_decision_log_index,
    render_superseded_index,
)

pytestmark = pytest.mark.covers("FR-01.11/AC115")


def _rows(out: str) -> list[str]:
    return [ln for ln in out.splitlines() if ln.startswith("- ")]


def _in_force(text: str) -> list[str]:
    return _rows(render_decision_log_index(text))


def _retired(text: str) -> list[str]:
    return _rows(render_superseded_index(text))


def test_no_entries_renders_the_empty_state():
    out = render_decision_log_index("# Decision Log\n\nnothing here\n")
    assert "No decisions yet" in out


def test_a_row_is_id_date_title_without_a_link():
    text = "### ADR-009: Adopt this repository\n\n- **Status**: accepted\n- **Date**: 2026-05-02\n"
    assert _in_force(text) == ["- ADR-009 2026-05-02 Adopt this repository"]
    assert "decision_log.md#" not in render_decision_log_index(text)


@pytest.mark.parametrize("body, date", [
    ("- **Date:** 2026-01-02\n", "2026-01-02"),
    ("**Date:** 2026-01-03\n", "2026-01-03"),
    ("- **Context:** on 2026-01-04 we met\n", "undated"),
    ("", "undated"),
])
def test_the_date_comes_from_the_entry_body(body, date):
    assert _in_force(f"### ADR-001: X\n{body}") == [f"- ADR-001 {date} X"]


def test_an_old_form_entry_takes_its_date_from_the_heading():
    text = "## ADR-001 | 2025-12-01 | auth | Commit abc\n\n### Status\nAccepted\n"
    assert _in_force(text) == ["- ADR-001 2025-12-01 auth"]


def test_a_bare_heading_with_no_title_still_renders():
    assert _in_force("### ADR-042\n") == ["- ADR-042 undated"]


@pytest.mark.parametrize("title", ["x" * 200, "ä" * 100, "a" + "€" * 60, "🙂" * 40, "x" * 84 + "ö"])
def test_a_long_title_is_capped_between_characters(title):
    row = _in_force(f"### ADR-10000: {title}\n- **Date:** 2026-01-01\n")[0]
    shown = row.split(" ", 3)[3]
    assert len(shown.encode("utf-8")) <= TITLE_MAX_BYTES and shown.endswith("…")
    assert title.startswith(shown[:-1])
    assert len(row.encode("utf-8")) <= 125


def test_a_title_of_exactly_the_cap_is_not_cut():
    assert _in_force(f"### ADR-001: {'x' * TITLE_MAX_BYTES}\n")[0].endswith("x" * TITLE_MAX_BYTES)


@pytest.mark.parametrize("status", ["superseded", "deprecated", "rejected", "Superseded by the new one"])
def test_a_retired_status_moves_the_entry_to_the_second_file(status):
    text = f"### ADR-001: Gone\n- **Status:** {status}\n\n### ADR-002: Stays\n- **Status:** proposed\n"
    assert _in_force(text) == ["- ADR-002 undated Stays"]
    assert _retired(text) == [f"- ADR-001 undated Gone ({status.split()[0].lower()})"]


@pytest.mark.parametrize("old, new", [
    ("### ADR-001: Old\n- **Superseded-by:** ADR-002\n", "### ADR-002: New\n"),
    ("### ADR-001: Old\n", "### ADR-002: New\n- **Supersedes:** ADR-001\n"),
    ("### ADR-001: Old\n", "### ADR-002: New (supersedes ADR-001)\n"),
])
def test_either_side_of_the_link_or_the_title_marker_retires(old, new):
    text = f"{old}\n{new}"
    assert [r.split(" ")[1] for r in _in_force(text)] == ["ADR-002"]
    assert _retired(text) == ["- ADR-001 undated Old (superseded by ADR-002)"]


def test_a_superseded_by_that_names_something_else_is_still_out_of_force():
    text = "### ADR-001: Old\n- **Superseded-by:** the newer one\n"
    assert _in_force(text) == [] and _retired(text) == ["- ADR-001 undated Old (superseded)"]


@pytest.mark.parametrize("value", ["", "none", "None.", "n/a", "N/A", "-", "--", "\u2014", "(none)"])
def test_a_placeholder_superseded_by_is_no_field(value):
    text = f"### ADR-001: Old\n- **Superseded-by:** {value}\n"
    assert _in_force(text) == ["- ADR-001 undated Old"] and _retired(text) == []


def test_the_in_force_index_points_at_the_second_file_only_when_it_has_rows():
    assert "decision_log_index_superseded.md" not in render_decision_log_index("### ADR-001: X\n")
    assert "decision_log_index_superseded.md" in render_decision_log_index(
        "### ADR-001: X\n- **Status:** deprecated\n")


def test_entries_keep_file_order_not_sorted():
    text = "### ADR-020: Second\n\n### ADR-005: First\n"
    out = render_decision_log_index(text)
    assert out.index("ADR-020") < out.index("ADR-005")


def test_headings_inside_a_fenced_code_block_are_ignored():
    text = "### ADR-001: Real\n\n```\n### ADR-999: Not a real entry\n```\n"
    out = render_decision_log_index(text)
    assert "ADR-001" in out
    assert "ADR-999" not in out


def test_a_tilde_fence_is_also_respected():
    text = "### ADR-001: Real\n\n~~~\n### ADR-999: Not a real entry\n~~~\n"
    out = render_decision_log_index(text)
    assert "ADR-999" not in out


def test_supersedes_is_case_insensitive():
    text = "### ADR-001: Old\n\n### ADR-002: New (SUPERSEDES ADR-001)\n"
    assert "superseded by ADR-002" in _retired(text)[0]


def test_render_is_lf_only():
    text = "### ADR-001: X\n"
    out = render_decision_log_index(text)
    assert "\r" not in out


def test_entries_helper_returns_num_and_title_in_order():
    text = "### ADR-001: A\n\n### ADR-002: B\n"
    assert _entries(text) == [("ADR", "001", "A"), ("ADR", "002", "B")]


def test_an_unrelated_parenthetical_retires_nothing():
    assert _retired("### ADR-001: Plain\n\n### ADR-002: Another (unrelated parenthetical)\n") == []


def test_design_dr_entries_have_their_own_row_shape():
    """shipwright-design writes `### DR-NNN: Title` into the SAME decision_log.md
    (a second, independently-numbered entry class) — an index that claims to
    list the decisions in force must not silently drop them."""
    text = "### ADR-001: Backend choice\n\n### DR-001: Button color\n**Date:** 2026-02-01\n"
    assert _in_force(text) == [
        "- ADR-001 undated Backend choice", "- DR-001 (design) 2026-02-01 Button color",
    ]


def test_a_dr_entry_never_shares_an_adr_number():
    text = "### DR-042: A design choice\n\n### ADR-307: New rule (supersedes ADR-042)\n"
    assert _retired(text) == []


def test_supersedes_matches_an_unpadded_reference_to_a_zero_padded_heading():
    """A hand-authored ``(supersedes ADR-42)`` must still hit heading ``042``."""
    text = "### ADR-042: Old rule\n\n### ADR-307: New rule (supersedes ADR-42)\n"
    assert "ADR-042" in _retired(text)[0]


def test_every_target_of_a_multi_target_marker_is_retired():
    text = (
        "### ADR-042: First old rule\n\n### ADR-100: Second old rule\n\n"
        "### ADR-310: New rule (supersedes ADR-042 and ADR-100) — follow-up\n"
    )
    assert [r.split(" ")[1] for r in _retired(text)] == ["ADR-042", "ADR-100"]


def test_an_earlier_entrys_marker_cannot_supersede_a_later_entry():
    text = (
        "### ADR-001: Old, mistakenly claims a later entry (supersedes ADR-002)\n\n"
        "### ADR-002: Actually the later, real entry\n"
    )
    assert _retired(text) == []


def test_supersedes_does_not_over_derive_from_an_unrelated_adr_mention():
    text = (
        "### ADR-042: Old rule\n\n### ADR-100: Merely mentioned\n\n"
        "### ADR-307: New rule (supersedes ADR-042, see ADR-100)\n"
    )
    assert [r.split(" ")[1] for r in _retired(text)] == ["ADR-042"]
