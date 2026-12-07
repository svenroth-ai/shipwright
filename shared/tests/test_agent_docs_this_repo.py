"""The state of this repository's own always-loaded agent docs (agent-docs B4).

They hold no history list and no dated bullet, they fit the size ceiling, which is required here,
and git merges them line by line instead of keeping both sides.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "shared" / "scripts"))

from lib.agent_doc_budget import SECTIONS, entry_date  # noqa: E402
from lib.gitattributes_union import merge_into  # noqa: E402
from tools import check_agent_doc_ceiling  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")

_DOCS = ("architecture.md", "conventions.md")


def _doc(name: str) -> str:
    return (_REPO / ".shipwright" / "agent_docs" / name).read_text(encoding="utf-8")


@pytest.mark.parametrize("filename,header", SECTIONS)
def test_the_history_lists_are_gone(filename: str, header: str):
    assert header not in _doc(filename).splitlines()


@pytest.mark.parametrize("name", _DOCS)
def test_no_dated_bullet_is_left(name: str):
    bullets = [ln for ln in _doc(name).splitlines() if re.match(r"\s*[-*] ", ln)]
    assert [ln[:100] for ln in bullets if entry_date(ln)] == []


def test_the_rules_block_stands_before_the_rules():
    doc = _doc("conventions.md")
    assert doc.index("shipwright:architecture-rules:end") < doc.index("\n## Rules")


@pytest.mark.covers("FR-01.11/AC111")
def test_the_size_ceiling_is_required_here_and_every_doc_fits(capsys):
    assert check_agent_doc_ceiling.main(["--project-root", str(_REPO)]) == 0
    out = capsys.readouterr().out
    assert '"blocking": true' in out and '"any_exceeds": false' in out


@pytest.mark.parametrize("name", _DOCS)
def test_the_agent_doc_merges_normally_and_the_self_heal_leaves_it_so(name: str):
    attributes = (_REPO / ".gitattributes").read_text(encoding="utf-8")
    probe = subprocess.run(["git", "-C", str(_REPO), "check-attr", "merge", "--",
                            f".shipwright/agent_docs/{name}"], capture_output=True, text=True, check=True)
    assert probe.stdout.strip().endswith("merge: text")
    assert merge_into(attributes) == (attributes, False)


@pytest.mark.parametrize("name", _DOCS)
def test_two_parallel_edits_of_one_agent_doc_sentence_conflict(tmp_path: Path, name: str):
    git = ["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    doc = tmp_path / ".shipwright" / "agent_docs" / name
    doc.parent.mkdir(parents=True)
    (tmp_path / ".gitattributes").write_bytes((_REPO / ".gitattributes").read_bytes())

    def commit(text: str) -> None:
        doc.write_text(text, encoding="utf-8")
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-q", "-m", "c"], check=True)

    subprocess.run([*git, "init", "-q", "-b", "main"], check=True)
    commit("The gate blocks.\n")
    subprocess.run([*git, "checkout", "-q", "-b", "other"], check=True)
    commit("The gate warns.\n")
    subprocess.run([*git, "checkout", "-q", "main"], check=True)
    commit("The gate is off.\n")
    assert subprocess.run([*git, "merge", "-q", "other"], capture_output=True).returncode == 1
    assert "<<<<<<<" in doc.read_text(encoding="utf-8")
