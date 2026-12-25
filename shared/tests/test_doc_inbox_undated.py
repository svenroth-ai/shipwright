"""A rule written from a doc note carries no parenthesised date (the agent docs refuse one)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from lib import doc_bullets, doc_inbox, doc_inbox_text  # noqa: E402
from lib.agent_doc_budget import entry_date  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.09")


@pytest.mark.parametrize("text,expected", [
    ("keep it. (iterate-2026-12-09-s1a-tag)", "keep it. [-> iterate-2026-12-09-s1a-tag]"),
    ("(2026-12-06) Release audit runs first.", "Release audit runs first."),
    ("decide from state (operator decision, 2026-12-09) here.", "decide from state [operator decision, 2026-12-09] here."),
    ("no  date (at all).", "no  date (at all)."),
    ("x (see (iterate-2026-12-09-foo) why).", "x [see [-> iterate-2026-12-09-foo] why]."),
    ("x (decided, 2026-12-09 (PR 12)).", "x [decided, 2026-12-09 [PR 12]]."),
    ("x (open 2026-12-09 (y)", "x [open 2026-12-09 [y]"),
    ("x (open 2026-12-09", "x [open 2026-12-09"),
    ("see [spec](planning/2026-12-25-x.md).", "see spec `planning/2026-12-25-x.md`."),
])
def test_a_rule_line_carries_no_parenthesised_date(text: str, expected: str) -> None:
    out = doc_inbox_text.undated(text)
    assert out == expected and entry_date(f"- {out}") is None


def test_applying_a_dated_note_writes_an_undated_rule(tmp_path: Path) -> None:
    bullet = doc_bullets.Bullet("conventions", "k", "- decide from state. (iterate-2026-12-09-foo)", tmp_path / "n.md")
    (tmp_path / "n.md").write_text(bullet.text, encoding="utf-8")
    (tmp_path / ".shipwright" / "agent_docs").mkdir(parents=True)
    doc_inbox._apply(tmp_path, bullet, {"answer": "rule"}, [])
    written = (tmp_path / ".shipwright" / "agent_docs" / "conventions.md").read_text(encoding="utf-8")
    assert "- decide from state. [-> iterate-2026-12-09-foo]" in written and entry_date(written.splitlines()[-1]) is None


def test_a_note_that_is_only_a_date_stays_waiting(tmp_path: Path) -> None:
    bullet = doc_bullets.Bullet("conventions", "k", "- (2026-12-06)", tmp_path / "n.md")
    with pytest.raises(doc_inbox_text.InboxError, match="nothing but a date"):
        doc_inbox._apply(tmp_path, bullet, {"answer": "rule", "rule_text": "(2026-12-06)"}, [])


def test_the_card_mark_does_not_close_an_open_dated_group() -> None:
    out = doc_inbox_text.undated("x (operator decision, 2026-12-09")
    assert entry_date(f"- {out} (pending check: card trg-1)") is None
