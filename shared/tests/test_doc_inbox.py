"""The doc inbox: a release routes waiting notes on an answer and never copies them into the docs (agent-docs B1)."""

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

from lib import architecture_doc, doc_bullets, doc_inbox, doc_inbox_text  # noqa: E402
from lib.agent_doc_budget import entry_date  # noqa: E402
from tools import aggregate_decisions, route_bullets  # noqa: E402
from tools.write_doc_bullet import write_doc_bullet  # noqa: E402

ARCH = (
    "# Architecture\n\n## Data Flow\n\nprose\n\n## Architecture Updates\n\n"
    "- **iterate-2026-06-01-old** (2026-06-01): Component — old. → decision_log (x)\n"
)
CONV = (
    "# Conventions\n\n## Naming\n\n- files are kebab-case\n\n## Convention Updates\n\n"
    "- **iterate-2026-06-01-old** (2026-06-01): Convention — old. → archive\n\n"
    "## Learnings\n\n- (2026-06-01) build — rule. → x\n"
)


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.delenv("SHIPWRIGHT_LOOP_UNIT_ID", raising=False)
    root = tmp_path / "repo"
    docs = root / ".shipwright" / "agent_docs"
    docs.mkdir(parents=True)
    (docs / "architecture.md").write_bytes(ARCH.encode())
    (docs / "conventions.md").write_bytes(CONV.encode())
    (root / ".gitignore").write_text(".shipwright/locks/\n*.lock\n", encoding="utf-8")
    _git(root, "init", "-q", "-b", "feat")
    _git(root, "config", "user.email", "t@t")
    _git(root, "config", "user.name", "t")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "base")
    return root


def _docs(root: Path) -> tuple[bytes, bytes]:
    base = root / ".shipwright" / "agent_docs"
    return (base / "architecture.md").read_bytes(), (base / "conventions.md").read_bytes()


def _note(root: Path, run: str, target: str = "conventions", summary: str = "keep ids stable") -> Path:
    if target == "learnings":
        return write_doc_bullet(root, target, run, text=f"- (2026-11-06) build — {summary}. → run_id {run}")
    impact = "convention" if target == "conventions" else "component"
    return write_doc_bullet(root, target, run, impact=impact, summary=summary, entry_date="2026-11-06")


def _drop(root: Path, run: str, impact: str = "component") -> Path:
    path = aggregate_decisions.drop_dir(root) / f"{run}_001.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"run_id": run, "date": "2026-11-06", "section": "S", "title": "T",
                                "decision": "D", "architecture_impact": impact}), encoding="utf-8")
    return path


def _cards(root: Path) -> list[dict]:
    from triage import read_all_items
    return [i for i in read_all_items(root) if i.get("source") == "doc-inbox"]


@pytest.mark.covers("FR-01.32/AC119")
def test_a_release_with_nobody_answering_changes_no_doc_and_keeps_every_note(repo: Path) -> None:
    notes = [_note(repo, "iterate-2026-11-06-a"), _note(repo, "iterate-2026-11-06-b", "architecture"),
             _note(repo, "iterate-2026-11-06-c", "learnings")]
    before = _docs(repo)
    res = aggregate_decisions.aggregate(repo)
    assert _docs(repo) == before and all(p.exists() for p in notes) and not res["errors"]
    assert len(res["routing"]["pending"]) == 3 and res["routing"]["applied"] == []
    record = json.loads(doc_inbox.record_path(repo, notes[0].name).read_text(encoding="utf-8"))
    assert record["answer"] == "" and record["proposal"] in doc_inbox.ANSWERS
    # a second release rewrites nothing
    stamp = doc_inbox.record_path(repo, notes[0].name).stat().st_mtime_ns
    aggregate_decisions.aggregate(repo)
    assert doc_inbox.record_path(repo, notes[0].name).stat().st_mtime_ns == stamp and _docs(repo) == before
    assert aggregate_decisions.main(["--project-root", str(repo)]) == 0


@pytest.mark.covers("FR-01.32/AC120")
def test_one_answer_of_each_kind_is_applied_once(repo: Path) -> None:
    rule = _note(repo, "iterate-2026-11-06-rule", summary="ids never change")
    check = _note(repo, "iterate-2026-11-06-check", "architecture", "one writer per file")
    gone = _note(repo, "iterate-2026-11-06-gone", "learnings", "old gotcha")
    const = _note(repo, "iterate-2026-11-06-const", summary="never force push")
    waits = _note(repo, "iterate-2026-11-06-waits", summary="still open")
    for note, answer in ((rule, "rule"), (check, "check"), (gone, "delete"), (const, "constitution")):
        assert route_bullets.main(["--project-root", str(repo), "--answer", note.name, answer]) == 0
    res = doc_inbox.route(repo)
    assert sorted(a["answer"] for a in res["applied"]) == ["check", "constitution", "delete", "rule"]
    assert res["pending"] == [waits.name] and not res["warnings"]
    arch, conv = (t.decode() for t in _docs(repo))
    cards = {i["dedupKey"]: i["id"] for i in _cards(repo)}
    assert "\n- ids never change.\n" in conv  # no anchor, date or pointer
    assert f"- never force push. (pending constitution change: card {cards['doc-inbox:' + const.name]})\n" in conv
    assert f"- one writer per file. (pending check: card {cards['doc-inbox:' + check.name]})\n" in arch
    assert "old gotcha" not in conv and conv.index("## Rules") < conv.index("## Convention Updates")
    assert [p.exists() for p in (rule, check, gone, const, waits)] == [False, False, False, False, True]
    assert res["commit_paths"] == [doc_inbox.TRIAGE_REL]
    after = _docs(repo)
    again = doc_inbox.route(repo)
    assert again["applied"] == [] and _docs(repo) == after and len(_cards(repo)) == 2


@pytest.mark.covers("FR-01.32/AC120")
def test_a_crash_after_the_doc_write_does_not_write_the_rule_twice(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    note = _note(repo, "iterate-2026-11-06-a")
    doc_inbox.answer_note(repo, note.name, "check")
    real = Path.unlink

    def boom(self: Path, *a, **k):
        if self == note:
            raise OSError("killed")
        return real(self, *a, **k)

    monkeypatch.setattr(Path, "unlink", boom)
    first = doc_inbox.route(repo)
    assert first["pending"] == [note.name] and "killed" in first["warnings"][0]
    monkeypatch.undo()
    assert [a["answer"] for a in doc_inbox.route(repo)["applied"]] == ["check"]
    assert _docs(repo)[1].decode().count("keep ids stable") == 1 and len(_cards(repo)) == 1


def test_dry_run_writes_nothing(repo: Path) -> None:
    note = _note(repo, "iterate-2026-11-06-a")
    doc_inbox.answer_note(repo, note.name, "delete")
    _note(repo, "iterate-2026-11-06-b")
    before = _git(repo, "status", "--porcelain", "-uall")
    res = aggregate_decisions.aggregate(repo, dry_run=True)
    assert [a["answer"] for a in res["routing"]["applied"]] == ["delete"] and len(res["routing"]["pending"]) == 1
    assert note.exists() and _git(repo, "status", "--porcelain", "-uall") == before


def test_damaged_files_never_stop_a_release_or_lose_a_note(repo: Path) -> None:
    note = _note(repo, "iterate-2026-11-06-a")
    record = doc_inbox.record_path(repo, note.name)
    record.parent.mkdir(parents=True)
    record.write_text("{not json", encoding="utf-8")
    (note.parent / "stray.md").write_text("no bullet\n", encoding="utf-8")
    _drop(repo, "iterate-2026-11-06-z", "none")
    assert aggregate_decisions.main(["--project-root", str(repo)]) == 0
    assert note.exists() and record.read_text(encoding="utf-8") == "{not json"
    assert "ADR-001" in (repo / ".shipwright" / "agent_docs" / "decision_log.md").read_text(encoding="utf-8")


def test_an_answer_for_other_text_is_not_applied(repo: Path) -> None:
    note = _note(repo, "iterate-2026-11-06-a")
    doc_inbox.answer_note(repo, note.name, "delete")
    note.write_text(note.read_text(encoding="utf-8").replace("stable", "forever"), encoding="utf-8")
    res = doc_inbox.route(repo)
    assert note.exists() and res["applied"] == [] and any("answer it again" in w for w in res["warnings"])


def test_an_unwritable_doc_keeps_the_note(repo: Path) -> None:
    note = _note(repo, "iterate-2026-11-06-a")
    doc_inbox.answer_note(repo, note.name, "rule")
    (repo / ".shipwright" / "agent_docs" / "conventions.md").write_bytes(b"\xff\xfe bad")
    res = doc_inbox.route(repo)
    assert note.exists() and res["pending"] == [note.name] and "not applied" in res["warnings"][0]


def test_answers_are_refused_for_closed_sections_bad_text_and_unattended_units(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    note = _note(repo, "iterate-2026-11-06-a")
    for bad in ({"section": "## Learnings"}, {"section": "## Architecture Rules"}, {"text": "x <!-- y"}):
        with pytest.raises(doc_inbox.InboxError):
            doc_inbox.answer_note(repo, note.name, "rule", **bad)
    with pytest.raises(doc_inbox.InboxError):
        doc_inbox.answer_note(repo, "iterate", "maybe")
    with pytest.raises(doc_inbox.InboxError):
        doc_inbox.answer_note(repo, "no-such-note", "rule")
    monkeypatch.setenv("SHIPWRIGHT_LOOP_UNIT_ID", "B1")
    assert route_bullets.main(["--project-root", str(repo), "--answer", note.name, "delete"]) == 1
    assert "unattended" in capsys.readouterr().err
    assert not doc_inbox.record_path(repo, note.name).exists()


def test_the_listing_shows_proposal_and_answer(repo: Path, capsys: pytest.CaptureFixture[str]) -> None:
    note = _note(repo, "iterate-2026-11-06-a", summary="add a test for `shared/gone.py`")
    assert route_bullets.main(["--project-root", str(repo), "--list", "--json"]) == 0
    row = json.loads(capsys.readouterr().out)[0]
    assert row["file"] == note.name and row["proposal"] == "delete" and row["answer"] == ""
    assert route_bullets.main(["--project-root", str(repo), "--list"]) == 0
    assert "1 waiting note(s)" in capsys.readouterr().out
    assert route_bullets.main(["--project-root", str(repo), "--summary"]) == 0
    assert "Pending notes" in capsys.readouterr().out


@pytest.mark.parametrize("target,text,expected", [
    ("conventions", "- **iterate-2026-11-06-a** (2026-11-06): Convention — keep it. → decision_log (x)", "keep it."),
    ("learnings", "- (2026-11-06) build — quote paths with spaces. [→ ADR-004]", "quote paths with spaces."),
    ("architecture", "- **ADR-007** (2026-11-06): Data-flow — a → b order matters.", "a → b order matters."),
])
def test_rule_wording_drops_anchor_date_and_pointer(target: str, text: str, expected: str) -> None:
    assert doc_inbox_text.rule_text(doc_bullets.Bullet(target, "k", text, Path("x.md"))) == expected


@pytest.mark.parametrize("text,expected", [
    ("keep it. (iterate-2026-12-09-s1a-tag)", "keep it. [-> iterate-2026-12-09-s1a-tag]"),
    ("(2026-12-06) Release audit runs first.", "Release audit runs first."),
    ("decide from state (operator decision, 2026-12-09) here.", "decide from state [operator decision, 2026-12-09] here."),
    ("no date (at all).", "no date (at all)."),
])
def test_a_rule_line_carries_no_parenthesised_date(text: str, expected: str) -> None:
    out = doc_inbox_text.undated(text)
    assert out == expected and entry_date(f"- {out}") is None


def test_a_rule_is_never_written_into_imported_or_generated_text() -> None:
    doc = "# C\r\n\r\n## Architecture Rules\r\n<!-- block -->\r\n\r\n## Imported from README\r\n\r\n## Rules\r\n- theirs\r\n"
    out = doc_inbox_text.add_rule_line(doc, "## Rules", "- ours")
    assert out.index("- ours") < out.index("## Imported from") and out.endswith("- theirs\r\n")
    assert "\n" not in out.replace("\r\n", "")
    assert doc_inbox_text.add_rule_line(out, "## Rules", "- ours") == out


def test_a_routed_note_still_documents_its_run_while_its_drop_is_open(repo: Path) -> None:
    run = "iterate-2026-11-06-a"
    note = _note(repo, run, "architecture")
    drop = _drop(repo, run)
    doc_inbox.answer_note(repo, note.name, "delete")
    doc_inbox.route(repo)
    docs = repo / ".shipwright" / "agent_docs"
    rec = architecture_doc.DropRecord(drop.name, run, "component")
    assert architecture_doc.missing_entries([rec], architecture_doc.read_target_texts(docs)) == []
    assert architecture_doc.run_id_documented_for_impact(docs, "component", run)
    assert not architecture_doc.run_id_documented_for_impact(docs, "convention", run)
    drop.unlink()
    doc_inbox.route(repo)
    assert not doc_inbox.record_path(repo, note.name).exists()


@pytest.mark.covers("FR-01.32/AC118")
def test_a_release_with_an_architecture_drop_writes_nothing_to_the_doc(repo: Path) -> None:
    run = "iterate-2026-11-06-a"
    note = _note(repo, run, "architecture")
    _drop(repo, run)
    _drop(repo, "iterate-2026-11-06-undocumented")
    before = _docs(repo)
    res = aggregate_decisions.aggregate(repo)
    assert res["aggregated"] == 2 and _docs(repo) == before and note.exists()
    waiting = [b.text for b in doc_bullets.pending(repo)[0]]
    assert len(waiting) == 2 and any(t.startswith("- **ADR-002**") for t in waiting)


@pytest.mark.covers("FR-01.32/AC118")
def test_a_directly_recorded_decision_with_impact_goes_to_the_inbox(repo: Path) -> None:
    from tools.write_decision_log import append_decision

    before = _docs(repo)
    append_decision(repo, "Build", "abc123", "c", "Split the writer", "q", architecture_impact="component")
    assert _docs(repo) == before
    assert [b.text[:13] for b in doc_bullets.pending(repo, "architecture")[0]] == ["- **ADR-001**"]


@pytest.mark.covers("FR-01.32/AC117")
def test_a_new_dated_bullet_in_a_closed_list_is_refused_but_waiting_notes_are_not(repo: Path) -> None:
    from tools import check_agent_doc_budget, check_agent_doc_shape

    _git(repo, "checkout", "-q", "-b", "work")
    for i in range(41):
        _note(repo, f"iterate-2026-12-09-r{i:02d}", summary=f"rule {i}")
    assert check_agent_doc_shape.find_violations(repo, base_ref="feat")[0] == []
    assert check_agent_doc_budget.find_violations(repo, base_ref="feat")[0] == []
    conv = repo / ".shipwright" / "agent_docs" / "conventions.md"
    conv.write_text(conv.read_text(encoding="utf-8") + "- (2026-12-09) build — added by hand. → x\n", encoding="utf-8")
    found = check_agent_doc_shape.find_violations(repo, base_ref="feat")[0]
    assert [(f, h) for f, h, _ in found] == [("conventions.md", "## Learnings")]
    assert "write_doc_bullet.py" in found[0][2]


def test_a_rerun_after_a_crash_still_names_the_card_file_and_never_someone_elses_change(repo: Path) -> None:
    note = _note(repo, "iterate-2026-11-06-a")
    doc_inbox.answer_note(repo, note.name, "check")
    assert doc_inbox.route(repo)["commit_paths"] == [doc_inbox.TRIAGE_REL]
    assert doc_inbox.route(repo)["commit_paths"] == [doc_inbox.TRIAGE_REL]  # not committed yet
    triage = repo / doc_inbox.TRIAGE_REL
    triage.write_text(triage.read_text(encoding="utf-8") + '{"event":"append","source":"manual"}\n', encoding="utf-8")
    assert doc_inbox.route(repo)["commit_paths"] == []
