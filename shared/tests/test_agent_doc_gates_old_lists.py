"""A project that still holds the old dated lists is neither failed nor rewritten (agent-docs B4).

The lists are closed. The two finishing checks judge only the notes waiting in the doc inbox; what a
project's documents already hold is left alone, however long or oddly written.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from lib.agent_doc_budget import ENTRY_MAX_CHARS  # noqa: E402
from tools import check_agent_doc_budget, check_agent_doc_shape, render_architecture_rules  # noqa: E402
from tools.verifiers.agent_doc_budget_check import check_agent_doc_budget as f11_budget  # noqa: E402
from tools.verifiers.agent_doc_shape_check import check_agent_doc_shape as f11_shape  # noqa: E402
from tools.write_doc_bullet import write_doc_bullet  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC128")

_LONG = "y" * (ENTRY_MAX_CHARS + 200)
ARCH = (
    "# Architecture\n\n## Data Flow\n\nprose\n\n## Architecture Updates\n\n"
    f"- **Campaign foo** (2026-07-01): odd and long {_LONG}\n"
    "- (2026-07-02) a line with no anchor at all\n"
)
CONV = (
    "# Conventions\n\n## Convention Updates\n\n"
    f"- **Some free title** (2026-07-03): {_LONG}\n\n"
    f"## Learnings\n\n- (2026-07-04) build - {_LONG}\n"
)


def _git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True)


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "customer"
    docs = root / ".shipwright" / "agent_docs"
    docs.mkdir(parents=True)
    (docs / "architecture.md").write_bytes(ARCH.encode("utf-8"))
    (docs / "conventions.md").write_bytes(CONV.encode("utf-8"))
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "t@t")
    _git(root, "config", "user.name", "t")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    _git(root, "checkout", "-q", "-b", "feat")
    return root


def _docs(root: Path) -> tuple[bytes, bytes]:
    base = root / ".shipwright" / "agent_docs"
    return (base / "architecture.md").read_bytes(), (base / "conventions.md").read_bytes()


@pytest.mark.parametrize("full_corpus", [False, True])
def test_old_entries_fail_neither_check_and_stay_byte_identical(project: Path, full_corpus: bool) -> None:
    before = _docs(project)
    for tool in (check_agent_doc_budget, check_agent_doc_shape):
        assert tool.find_violations(project, full_corpus=full_corpus, base_ref="main")[0] == []
    assert f11_budget(project).ok and f11_shape(project).ok
    assert _docs(project) == before


def test_rewording_an_old_entry_from_its_first_word_fails_neither_check(project: Path) -> None:
    conv = project / ".shipwright" / "agent_docs" / "conventions.md"
    conv.write_bytes(conv.read_bytes().replace(b"- (2026-07-04) build", b"- (2026-07-04) reworded build"))
    assert check_agent_doc_budget.find_violations(project, base_ref="main")[0] == []
    assert check_agent_doc_shape.find_violations(project, base_ref="main")[0] == []


def test_a_waiting_note_is_still_held_to_length_and_form(project: Path) -> None:
    write_doc_bullet(project, "conventions", "iterate-2026-11-06-a", impact="convention",
                     summary="short", entry_date="2026-11-06")
    assert check_agent_doc_budget.find_violations(project, base_ref="main")[0] == []
    assert check_agent_doc_shape.find_violations(project, base_ref="main")[0] == []
    bullets = project / ".shipwright" / "agent_docs" / "decision-drops" / "bullets"
    (bullets / "learnings--iterate-2026-11-06-big--aaaaaaaa--bbbbbbbb.md").write_text(
        f"- no date at all {_LONG}\n", encoding="utf-8")
    (bullets / "architecture--camp--aaaaaaaa--cccccccc.md").write_text(
        "- **Campaign foo** (2026-11-06): hand written\n", encoding="utf-8")
    budget = check_agent_doc_budget.find_violations(project, base_ref="main")[0]
    shape = check_agent_doc_shape.find_violations(project, base_ref="main")[0]
    assert [(f, "bbbbbbbb.md" in m) for f, _, m in budget] == [("conventions.md", True)]
    assert [(f, "cccccccc.md" in m) for f, _, m in shape] == [("architecture.md", True)]


def test_two_waiting_notes_under_one_anchor_are_both_judged(project: Path) -> None:
    bullets = project / ".shipwright" / "agent_docs" / "decision-drops" / "bullets"
    bullets.mkdir(parents=True)
    head = "- **iterate-2026-11-06-a** (2026-11-06): Convention — "
    (bullets / "conventions--iterate-2026-11-06-a--aaaaaaaa--11111111.md").write_text(
        head + "fine. → archive\n", encoding="utf-8")
    (bullets / "conventions--iterate-2026-11-06-a--aaaaaaaa--22222222.md").write_text(
        head + _LONG + ". → archive\n", encoding="utf-8")
    assert len(check_agent_doc_budget.find_violations(project, base_ref="main")[0]) == 1


def test_the_rules_block_is_added_without_losing_an_old_entry(project: Path) -> None:
    text = (project / ".shipwright" / "agent_docs" / "conventions.md").read_text(encoding="utf-8")
    block = f"{render_architecture_rules.BEGIN}\nRULES\n{render_architecture_rules.END}"
    text += "\n## Rules\n\n- a rule\n"  # both anchors: the earlier one in the document wins
    out = render_architecture_rules.apply_block(text, block)
    assert out.index("RULES") < out.index("## Convention Updates") < out.index("## Rules")
    for line in CONV.splitlines():
        assert line in out.splitlines()
