"""Doc inbox and closed lists: subfolder projects, untrusted text, crash windows (agent-docs B1 fix round)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.covers("FR-01.11")

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from lib import agent_doc_shape, doc_bullets, doc_inbox, git_blob  # noqa: E402
from tools import aggregate_decisions, check_agent_doc_budget, check_agent_doc_shape, route_bullets  # noqa: E402
from tools.write_doc_bullet import DocBulletError, write_doc_bullet  # noqa: E402

ESC = chr(27)
LEGACY = "- (2026-06-01) build — old lesson. → x\n"
CONV = "# Conventions\n\n## Learnings\n\n" + LEGACY


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


def _project(top: Path, sub: str = "") -> Path:
    """A project at ``top`` or in a subfolder of that repository, committed on branch ``base``, now on ``work``."""
    root = top / sub if sub else top
    docs = root / ".shipwright" / "agent_docs"
    docs.mkdir(parents=True)
    (docs / "conventions.md").write_bytes(CONV.encode())
    (top / ".gitignore").write_text("*.lock\n.shipwright/locks/\n", encoding="utf-8")
    (root / ".shipwright" / "triage.jsonl").write_text('{"v":1,"schema":"triage"}\n', encoding="utf-8")
    _git(top, "init", "-q", "-b", "base")
    _git(top, "config", "user.email", "t@t")
    _git(top, "config", "user.name", "t")
    _git(top, "add", "-A")
    _git(top, "commit", "-q", "-m", "base")
    _git(top, "checkout", "-q", "-b", "work")
    return root


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.delenv("SHIPWRIGHT_LOOP_UNIT_ID", raising=False)
    return _project(tmp_path / "repo")


def _conv(root: Path) -> Path:
    return root / ".shipwright" / "agent_docs" / "conventions.md"


def _note(root: Path, run: str = "iterate-2026-11-06-a", summary: str = "keep ids stable") -> Path:
    return write_doc_bullet(root, "conventions", run, impact="convention", summary=summary, entry_date="2026-11-06")


def _cards(root: Path) -> list[dict]:
    from triage import read_all_items
    return [i for i in read_all_items(root) if i.get("source") == "doc-inbox"]


def test_a_project_in_a_subfolder_compares_its_own_files(tmp_path: Path) -> None:
    root = _project(tmp_path / "top", "apps/web")
    assert git_blob.blob_at(root, "HEAD", ".shipwright/agent_docs/conventions.md") == CONV
    assert git_blob.blob_at(root, "HEAD", "nope.md") is None
    _note(root)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "note")
    assert check_agent_doc_budget.waiting_notes(root, "HEAD") == []  # read from the base under the subfolder
    assert [n.key for n in check_agent_doc_budget.waiting_notes(root, "base")] == ["iterate-2026-11-06-a"]
    assert check_agent_doc_shape.find_violations(root, base_ref="base")[0] == []  # the legacy bullet is not new
    assert check_agent_doc_budget.find_violations(root, base_ref="base")[0] == []
    note = _note(root, "iterate-2026-11-06-b")
    doc_inbox.answer_note(root, note.name, "check")
    res = doc_inbox.route(root)
    assert res["commit_paths"] == [doc_inbox.TRIAGE_REL] and not res["warnings"]


def test_a_failing_git_is_not_read_as_an_absent_file(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(git_blob.GitReadError):
        git_blob.blob_at(repo, "no-such-rev", "x")

    def boom(*_a, **_k):
        raise git_blob.GitReadError("boom")

    note = _note(repo)  # with nothing waiting the budget check has nothing to compare
    monkeypatch.setattr(check_agent_doc_shape, "blob_at", boom)
    monkeypatch.setattr(check_agent_doc_budget, "files_at", boom)  # the base inbox, for both checks
    for module in (check_agent_doc_shape, check_agent_doc_budget):
        found = module.find_violations(repo, base_ref="base")[0]
        assert found and all("could not be read" in message for *_, message in found), found
    monkeypatch.setattr(doc_inbox, "blob_at", boom)
    doc_inbox.answer_note(repo, note.name, "check")
    res = doc_inbox.route(repo)
    assert res["commit_paths"] == [] and any("not part of the release commit" in w for w in res["warnings"])


def test_control_characters_are_refused_and_never_printed(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    for bad in (ESC + "[2J", chr(0x202E), chr(0x9B), chr(0xFEFF)):
        with pytest.raises(DocBulletError):
            _note(repo, summary=f"x {bad}")
    note = _note(repo)
    with pytest.raises(doc_inbox.InboxError):
        doc_inbox.answer_note(repo, note.name, "rule", text=f"x {ESC}]0;t")
    doc_inbox.answer_note(repo, note.name, "rule")
    record = doc_inbox.record_path(repo, note.name)
    data = json.loads(record.read_text(encoding="utf-8"))
    record.write_text(json.dumps({**data, "why": ESC + "[31m", "answer": ESC + "c" + chr(0x9B)}), encoding="utf-8")
    capsys.readouterr()
    for argv in (["--list"], ["--list", "--json"]):
        assert route_bullets.main(["--project-root", str(repo), *argv]) == 0
        out = capsys.readouterr().out
        assert ESC not in out and chr(0x9B) not in out
    # a hand-made note with an escape is ignored, named safely, and keeps an answer already on file
    note.write_text(note.read_text(encoding="utf-8").replace("stable", ESC), encoding="utf-8")
    res = doc_inbox.route(repo)
    assert res["pending"] == [] and note.exists() and record.exists()
    assert any("control characters" in w for w in res["warnings"]) and not any(ESC in w for w in res["warnings"])


def test_a_tab_or_a_soft_hyphen_does_not_cost_the_note(repo: Path) -> None:
    soft, joiner = chr(0xAD), chr(0x200D)
    note = _note(repo, summary=f"co{soft}operate with{joiner}care")
    note.write_text(note.read_text(encoding="utf-8").replace("with", chr(9) + "with"), encoding="utf-8")
    assert [b.path for b in doc_bullets.pending(repo)[0]] == [note]
    doc_inbox.answer_note(repo, note.name, "rule", text=f"keep{chr(9)}it{soft}")
    res = doc_inbox.route(repo)
    assert not res["warnings"] and f"- keep it{soft}" in _conv(repo).read_text(encoding="utf-8")


@pytest.mark.parametrize("answer", ["rule", "delete"])
def test_a_failed_record_write_is_reported_as_it_is_and_finished_later(
    repo: Path, monkeypatch: pytest.MonkeyPatch, answer: str,
) -> None:
    note = _note(repo)
    doc_inbox.answer_note(repo, note.name, answer)
    real = doc_inbox._write

    def full_disk(*_a, **_k):
        raise OSError("disk full")

    monkeypatch.setattr(doc_inbox, "_write", full_disk)
    res = doc_inbox.route(repo)
    assert note.exists()
    [warning] = res["warnings"]
    if answer == "delete":  # nothing was done, and that is what it says
        assert "not applied, still waiting" in warning and res["applied"] == []
    else:
        assert "applied, record not updated; the next release finishes it" in warning
        assert [e["file"] for e in res["applied"]] == [note.name] and res["pending"] == []
    monkeypatch.setattr(doc_inbox, "_write", real)
    assert not doc_inbox.route(repo)["warnings"] and not note.exists()
    assert _conv(repo).read_text(encoding="utf-8").count("keep ids stable") == (answer == "rule")


def test_a_reworded_dated_line_is_not_new_and_an_added_one_is_refused(repo: Path) -> None:
    conv = _conv(repo)
    conv.write_bytes(CONV.replace("old lesson", "the same lesson, said better").encode())
    assert check_agent_doc_shape.find_violations(repo, base_ref="base")[0] == []
    conv.write_bytes((conv.read_bytes().decode() + "- (2026-06-01) build — one more. → x\n").encode())
    found = check_agent_doc_shape.find_violations(repo, base_ref="base")[0]
    assert len(found) == 1 and "one more" in found[0][2]


def test_a_branch_in_flight_does_not_turn_the_full_scan_red() -> None:
    text = "## Learnings\n\n- (2026-12-13) a — b\n- (2026-12-14) c — d\n"
    assert agent_doc_shape.dated_since(text, "## Learnings") == ["- (2026-12-14) c — d"]


def test_the_record_says_applied_before_the_note_goes(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    note = _note(repo)
    doc_inbox.answer_note(repo, note.name, "rule")
    seen = []
    real = Path.unlink

    def unlink(self: Path, *a, **k):
        if self == note:
            seen.append(json.loads(doc_inbox.record_path(repo, note.name).read_text(encoding="utf-8")).get("applied"))
        return real(self, *a, **k)

    monkeypatch.setattr(Path, "unlink", unlink)
    doc_inbox.route(repo)
    assert seen == [True]


def test_an_answered_record_is_not_overwritten_and_the_release_says_so(
    repo: Path, capsys: pytest.CaptureFixture[str],
) -> None:
    note = _note(repo)
    doc_inbox.answer_note(repo, note.name, "delete")
    record = doc_inbox.record_path(repo, note.name)
    before = record.read_bytes()
    note.write_text(note.read_text(encoding="utf-8").replace("stable", "forever"), encoding="utf-8")
    capsys.readouterr()
    assert aggregate_decisions.main(["--project-root", str(repo)]) == 0
    line = next(ln for ln in capsys.readouterr().out.splitlines() if ln.startswith("ROUTING: "))
    assert "answer it again" in json.loads(line.removeprefix("ROUTING: "))["warnings"][0]
    assert record.read_bytes() == before and note.exists()
    assert doc_inbox.answer_note(repo, note.name, "rule")["replaced"] == "delete"


def test_no_card_is_filed_when_the_document_cannot_be_read(repo: Path) -> None:
    note = _note(repo)
    doc_inbox.answer_note(repo, note.name, "check")
    _conv(repo).write_bytes(b"\xff\xfe bad")
    assert doc_inbox.route(repo)["pending"] == [note.name]
    assert _cards(repo) == []


@pytest.mark.parametrize("section", ["## Imported from README", "## API Updates", "## Team learnings", "## Learnings"])
def test_a_rule_cannot_be_aimed_at_a_closed_or_imported_section(repo: Path, section: str) -> None:
    note = _note(repo)
    with pytest.raises(doc_inbox.InboxError):
        doc_inbox.answer_note(repo, note.name, "rule", section=section)
    assert not doc_inbox.record_path(repo, note.name).exists()


def test_a_control_character_in_a_decision_title_does_not_lose_its_note(repo: Path) -> None:
    assert doc_inbox.add_note(repo, "convention", "ADR-001", f"split {ESC}the writer")
    assert [b.target for b in doc_bullets.pending(repo)[0]] == ["conventions"]
