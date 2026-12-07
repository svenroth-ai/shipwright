"""Unit tests for ``shared/scripts/lib/agent_doc_budget.py``.

The SSoT parsing helpers and limits for the agent docs: multi-line entries split
correctly, the authoring date is read from BOTH a bare ``(YYYY-MM-DD)`` and a
run-id slug, an anchor is only a LEADING run_id/ADR bold span, and the CLAUDE.md
growth cap.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_SHARED_SCRIPTS = _REPO_ROOT / "shared" / "scripts"
if str(_SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SHARED_SCRIPTS))

from lib.agent_doc_budget import (  # noqa: E402
    CLAUDE_MD_MAX_NEW_LINES,
    claude_md_over_growth,
    entry_anchor,
    entry_date,
    iter_entries,
)


# --- iter_entries -----------------------------------------------------------


def test_iter_entries_splits_top_level_bullets_and_continuations():
    text = (
        "## Architecture Updates\n\n"
        "- **a** (2026-06-13): one\n  continued line\n"
        "- **b** (2026-06-13): two\n\n"
        "## Next\n- **c**: ignored\n"
    )
    entries = iter_entries(text, "## Architecture Updates")
    assert len(entries) == 2
    assert entries[0].startswith("- **a**") and "continued line" in entries[0]
    assert entries[1].startswith("- **b**")


def test_iter_entries_absent_section_returns_empty():
    assert iter_entries("# doc\n\nno section here\n", "## Learnings") == []


# --- entry_date: the hole-closing core --------------------------------------


def test_entry_date_bare_paren():
    assert entry_date("- **x** (2026-06-13): foo") == date(2026, 6, 13)


def test_entry_date_run_id_slug_now_parsed():
    # The format the gate used to EXEMPT — date lives only in the slug.
    assert entry_date("- **a rule** (iterate-2026-06-13-foo-bar)") == date(2026, 6, 13)


def test_entry_date_comma_form_parsed():
    assert entry_date("- **x** (2026-06-11, iterate foo, ADR pending): y") == date(
        2026, 6, 11
    )


def test_entry_date_undated_returns_none():
    assert entry_date("- **x** (ADR-100 file): a rule with no date") is None


def test_entry_date_prose_date_not_in_parens_is_ignored():
    # A date in the rule TEXT (not parenthesised) must not count as authoring date.
    assert entry_date("- a lesson about the 2026-05-29 main-redirect change") is None


def test_entry_date_invalid_date_skipped():
    assert entry_date("- **x** (2026-13-99): bad") is None


# --- entry_anchor -----------------------------------------------------------


def test_entry_anchor_prefers_bold():
    assert entry_anchor("- **iterate-2026-06-13-foo** (2026-06-13): x") == (
        "iterate-2026-06-13-foo"
    )


def test_entry_anchor_falls_back_to_body_head_for_date_lead():
    a = entry_anchor("- (2026-06-13) iterate — some rule about things")
    assert a.startswith("(2026-06-13) iterate")


def test_entry_anchor_ignores_incidental_bold_not_at_lead():
    # Regression: a date-lead entry quoting another entry's own bold anchor
    # form in prose (e.g. describing a `- **Run-ID:** <run_id>` bullet shape)
    # must NOT pick that incidental bold span as its identity.
    entry = (
        "- (2026-07-19) iterate/F3+F11 — emits the `- **Run-ID:** <run_id>` "
        "line that F11 resolves through."
    )
    a = entry_anchor(entry)
    assert a != "Run-ID:"
    assert a.startswith("(2026-07-19) iterate")


def test_entry_anchor_leading_bold_requires_run_id_or_adr_shape():
    # A leading bold span that is NOT run_id/ADR-NNN shaped (e.g. free prose)
    # falls back to the body head too — only a canonical anchor qualifies.
    a = entry_anchor("- **not a real anchor** (2026-06-13): x")
    assert a != "not a real anchor"


# --- claude_md_over_growth (CLAUDE.md net-growth rule) -----------------------


def _lines(n: int) -> str:
    return "".join(f"line {i}\n" for i in range(n))


def test_claude_md_growth_over_cap_flags():
    base = _lines(10)
    current = _lines(10 + CLAUDE_MD_MAX_NEW_LINES + 1)
    bad = claude_md_over_growth(current, base)
    assert len(bad) == 1
    assert f"+{CLAUDE_MD_MAX_NEW_LINES + 1}" in bad[0]


def test_claude_md_growth_exactly_at_cap_clean():
    base = _lines(10)
    current = _lines(10 + CLAUDE_MD_MAX_NEW_LINES)
    assert claude_md_over_growth(current, base) == []


def test_claude_md_growth_shrink_and_equal_clean():
    assert claude_md_over_growth(_lines(5), _lines(50)) == []
    assert claude_md_over_growth(_lines(50), _lines(50)) == []


def test_claude_md_growth_crlf_parity():
    # Same logical content with CRLF endings must not count as growth.
    base = _lines(40)
    current = base.replace("\n", "\r\n")
    assert claude_md_over_growth(current, base) == []


def test_claude_md_growth_trailing_newline_only_clean():
    base = _lines(40).rstrip("\n")
    current = base + "\n"
    assert claude_md_over_growth(current, base) == []


def test_claude_md_growth_custom_cap():
    assert claude_md_over_growth(_lines(6), _lines(1), max_new_lines=4)
    assert claude_md_over_growth(_lines(5), _lines(1), max_new_lines=4) == []
