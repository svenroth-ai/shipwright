"""Curated agent-docs (`architecture.md`, `conventions.md`) merge as text, and the self-heal
moves an old `merge=union` line (AC147): pure `merge_into` rules plus real-git repros.
Split out of `test_gitattributes_union.py` to stay within the size limit."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lib import gitattributes_union as gu  # noqa: E402
from lib.churn_merge import EVENTS_LOG, TRIAGE_LOG  # noqa: E402
from test_gitattributes_union import HEADER, _git  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC147")

_DOC_ARCH = ".shipwright/agent_docs/architecture.md"


_DOC_CONV = ".shipwright/agent_docs/conventions.md"


_OLD_UNION_FILE = (
    f"{EVENTS_LOG} merge=union\n{TRIAGE_LOG} merge=union\n"
    f"{_DOC_ARCH} merge=union\n{_DOC_CONV} merge=union\n"
    f"{gu.NON_TEXT_PATHS[0]} -text -diff\n"
)


def test_fresh_fragment_never_declares_union_for_the_curated_docs():
    text, _ = gu.merge_into(None)
    for path in gu.CURATED_DOC_TEXT_PATHS:
        assert gu._effective_merge(text, path) == "text"
    assert gu.missing_text_paths(text) == []


def test_old_union_line_gets_a_later_text_line_and_the_union_line_stays():
    text, changed = gu.merge_into(_OLD_UNION_FILE)

    assert changed is True
    assert gu.missing_managed_paths(_OLD_UNION_FILE) == list(gu.CURATED_DOC_TEXT_PATHS)
    for path in gu.CURATED_DOC_TEXT_PATHS:
        assert f"{path} merge=union" in text  # user lines are never rewritten
        assert text.rindex(f"{path} merge=text") > text.rindex(f"{path} merge=union")
        assert gu._effective_merge(text, path) == "text"
    assert text.startswith(_OLD_UNION_FILE.rstrip("\n"))
    assert gu.merge_into(text) == (text, False)  # idempotent: the heal does not repeat


def test_existing_trailing_blank_lines_stay_byte_for_byte():
    existing = f"*.png binary\n\n\n{EVENTS_LOG} merge=union\n\n\n"
    text, changed = gu.merge_into(existing)
    assert changed is True
    assert text.startswith(existing)


def test_no_root_file_but_git_gives_a_doc_another_driver_writes_only_the_rest():
    resolved = {gu.CURATED_DOC_TEXT_PATHS[0]: "ours", gu.CURATED_DOC_TEXT_PATHS[1]: "unspecified"}
    text, changed = gu.merge_into(None, resolved)
    assert changed is True
    assert f"{gu.CURATED_DOC_TEXT_PATHS[0]} merge=text" not in text
    assert f"{gu.CURATED_DOC_TEXT_PATHS[1]} merge=text" in text
    assert f"{EVENTS_LOG} merge=union" in text


def test_a_driver_the_project_chose_itself_is_left_alone():
    existing = _OLD_UNION_FILE + f"{_DOC_ARCH} merge=mydriver\n{_DOC_CONV} merge=ours\n"
    assert gu.missing_text_paths(existing) == []
    assert gu.merge_into(existing) == (existing, False)


@pytest.mark.parametrize("line", [
    f"{_DOC_ARCH} -merge", f"{_DOC_ARCH} binary", f"/{_DOC_ARCH} merge=mydriver",
])
def test_unset_binary_and_anchored_choices_are_left_alone(line):
    existing = _OLD_UNION_FILE + line + "\n"
    assert _DOC_ARCH not in gu.missing_text_paths(existing)


def test_bang_merge_resets_to_unspecified_and_is_healed():
    existing = f"{_DOC_ARCH} merge=other\n{_DOC_ARCH} !merge\n"
    assert _DOC_ARCH in gu.missing_text_paths(existing)


def test_effective_merge_takes_the_last_matching_line_and_ignores_comments():
    text = f"{_DOC_ARCH} merge=union\n# {_DOC_ARCH} merge=text\n{_DOC_ARCH} -diff\n"
    assert gu._effective_merge(text, _DOC_ARCH) == "union"
    assert gu._effective_merge(text + f"{_DOC_ARCH} merge=text\n", _DOC_ARCH) == "text"
    assert gu._effective_merge("", _DOC_ARCH) is None


_CURATED_DOC_CASES = [
    (".shipwright/agent_docs/architecture.md", "## Architecture Updates"),
    (".shipwright/agent_docs/conventions.md", "## Learnings"),
]


def _init_curated_repo(root: Path, path: str, anchor: str, *, with_union: bool) -> None:
    root.mkdir(parents=True, exist_ok=True)
    _git(root, "init", "-b", "main")
    _git(root, "config", "user.email", "ga@test.invalid")
    _git(root, "config", "user.name", "GA Test")
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    # A tracked append-log too, so this is a "managed" repo (JSONL beside agent-docs).
    (root / TRIAGE_LOG).write_text(HEADER + "\n", encoding="utf-8")
    (root / path).write_text(
        f"# Doc\n\n{anchor}\n\n- **iterate-base** (2026-06-01): base entry\n",
        encoding="utf-8",
    )
    if with_union:
        (root / ".gitattributes").write_text(gu.merge_into(None)[0], encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-m", "base")


def _two_edits_of_one_sentence(repo: Path, path: str) -> subprocess.CompletedProcess:
    base = (repo / path).read_text(encoding="utf-8")
    _git(repo, "checkout", "-b", "branch-a")
    (repo / path).write_text(base.replace("base entry", "entry A"), encoding="utf-8")
    _git(repo, "commit", "-am", "A edit")
    _git(repo, "checkout", "main")
    (repo / path).write_text(base.replace("base entry", "entry B"), encoding="utf-8")
    _git(repo, "commit", "-am", "B edit")
    return _git(repo, "merge", "--no-edit", "branch-a", check=False)


@pytest.mark.parametrize("path,anchor", _CURATED_DOC_CASES)
def test_shipped_fragment_makes_a_same_sentence_edit_conflict(tmp_path, path, anchor):
    # What merge=union got wrong: both versions of one edited sentence were kept silently.
    repo = tmp_path / "repo"
    _init_curated_repo(repo, path, anchor, with_union=True)

    merge = _two_edits_of_one_sentence(repo, path)

    assert merge.returncode != 0
    assert "<<<<<<<" in (repo / path).read_text(encoding="utf-8")


@pytest.mark.parametrize("path,anchor", _CURATED_DOC_CASES)
def test_negative_control_old_union_line_keeps_both_versions_silently(tmp_path, path, anchor):
    # Proves the attribute is the mechanism: the OLD fragment merged the same edits "cleanly".
    repo = tmp_path / "repo"
    _init_curated_repo(repo, path, anchor, with_union=False)
    (repo / ".gitattributes").write_text(_OLD_UNION_FILE, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "old union attributes")

    merge = _two_edits_of_one_sentence(repo, path)

    assert merge.returncode == 0, merge.stderr
    merged = (repo / path).read_text(encoding="utf-8")
    assert "entry A" in merged and "entry B" in merged  # silent double keep


@pytest.mark.parametrize("path,anchor", _CURATED_DOC_CASES)
def test_healed_old_project_conflicts_on_a_same_sentence_edit(tmp_path, path, anchor):
    repo = tmp_path / "repo"
    _init_curated_repo(repo, path, anchor, with_union=False)
    (repo / ".gitattributes").write_text(gu.merge_into(_OLD_UNION_FILE)[0], encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "healed attributes")

    merge = _two_edits_of_one_sentence(repo, path)

    assert merge.returncode != 0
    assert "<<<<<<<" in (repo / path).read_text(encoding="utf-8")
