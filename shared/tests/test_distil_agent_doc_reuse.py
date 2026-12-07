"""What B3 and B4 rely on when they reuse the distillation tool: one section at a time, no drop or
held record lost, and code deletes only what is certainly gone."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "scripts"))
sys.path.insert(0, str(_REPO / "shared" / "scripts"))

import distil_agent_doc  # noqa: E402
from distil_bullets import RepoIndex, headings, parse_history, prepass, references, strip_history  # noqa: E402
from lib.architecture_doc import missing_entries, read_target_texts, scan_drops  # noqa: E402
from lib.gitattributes_union import merge_into  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")

CONVENTIONS = """# Conventions

## Learnings

- (2026-01-01) a lesson from iterate-2026-01-01-lesson.

---
- (2026-01-02) another lesson.

## Contributing

Prose.


## Convention Updates

> One line per change.

- **iterate-2026-01-03-rule** (2026-01-03): Convention — a thing. → iterate-2026-01-09-after-arrow
"""


def _project(tmp_path: Path, doc: str = CONVENTIONS, newline: str = "\n") -> tuple[Path, Path, list[str]]:
    docs = tmp_path / ".shipwright" / "agent_docs"
    (docs / "decision-drops").mkdir(parents=True)
    (docs / "conventions.md").write_bytes(doc.replace("\n", newline).encode("utf-8"))
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    args = ["--project-root", str(tmp_path), "--doc", "conventions.md", "--ledger", str(tmp_path / "l.jsonl")]
    return tmp_path, docs / "conventions.md", args


def _judge(tmp_path: Path, args: list[str], **extra) -> None:
    rows = [json.loads(x) for x in (tmp_path / "l.jsonl").read_text(encoding="utf-8").splitlines()]
    verdicts = tmp_path / "v.json"
    verdicts.write_text(json.dumps([{"id": r["id"], "disposition": "delete", "reason": "history", **extra}
                                    for r in rows if not r["disposition"]]), encoding="utf-8")
    assert distil_agent_doc.main(["verdicts", *args, "--file", str(verdicts)]) == 0


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
@pytest.mark.parametrize("section,other", [("Convention Updates", "Learnings"), ("Learnings", "Convention Updates")])
def test_stripping_one_section_leaves_the_other_byte_identical(tmp_path, section, other, newline):
    _, doc, args = _project(tmp_path, newline=newline)
    before = doc.read_bytes().decode("utf-8")

    def part(text: str) -> str:
        start = text.index(f"## {other}")
        end = text.find("## Contributing", start)
        return text[start:end] if end > 0 else text[start:]

    assert distil_agent_doc.main(["prepass", *args, "--section", section]) == 0
    _judge(tmp_path, args)
    assert distil_agent_doc.main(["strip", *args, "--section", section]) == 0
    after = doc.read_bytes().decode("utf-8")
    assert part(after) == part(before)
    assert parse_history(after, (section,)) == [] and parse_history(after, (other,))
    assert f"## {section}" not in after and "Prose." in after
    if section == "Learnings":
        assert "---" not in after  # the leftover thematic break goes with its list


def test_an_unknown_section_is_refused_not_silently_empty(tmp_path):
    _, _, args = _project(tmp_path)
    assert distil_agent_doc.main(["prepass", *args, "--section", "Learning"]) == 1


def test_a_run_named_only_after_the_arrow_stays_documented(tmp_path):
    root, doc, args = _project(tmp_path)
    drops = doc.parent / "decision-drops"
    (drops / "iterate-2026-01-09-after-arrow_001.json").write_text(
        json.dumps({"run_id": "iterate-2026-01-09-after-arrow", "architecture_impact": "convention"}),
        encoding="utf-8")
    assert distil_agent_doc.main(["prepass", *args]) == 0
    _judge(tmp_path, args)
    assert distil_agent_doc.main(["strip", *args]) == 0
    records, _ = scan_drops(drops)
    assert missing_entries(records, read_target_texts(doc.parent)) == []


def test_strip_refuses_to_undocument_a_drop_that_no_bullet_accounts_for(tmp_path):
    root, doc, _ = _project(tmp_path)
    (doc.parent / "decision-drops" / "iterate-2026-01-05-prose_001.json").write_text(
        json.dumps({"run_id": "iterate-2026-01-05-prose", "architecture_impact": "convention"}), encoding="utf-8")
    text = CONVENTIONS.replace("> One line per change.", "> Since iterate-2026-01-05-prose.")
    doc.write_text(text, encoding="utf-8")
    rows = [{"id": b.id, "disposition": "delete"} for b in parse_history(text)]
    with pytest.raises(ValueError, match="iterate-2026-01-05-prose"):
        distil_agent_doc.keep_drops_documented(root, "conventions.md", rows, text, strip_history(text))
    assert not (doc.parent / "decision-drops" / "routing").exists()


def test_prepass_does_not_overwrite_judged_verdicts_without_force(tmp_path):
    _, _, args = _project(tmp_path)
    assert distil_agent_doc.main(["prepass", *args]) == 0
    assert distil_agent_doc.main(["prepass", *args]) == 0  # nothing judged yet
    _judge(tmp_path, args)
    judged = (tmp_path / "l.jsonl").read_bytes()
    assert distil_agent_doc.main(["prepass", *args]) == 1
    assert (tmp_path / "l.jsonl").read_bytes() == judged
    assert distil_agent_doc.main(["prepass", *args, "--force"]) == 0


def test_a_held_record_cannot_be_deleted_without_another_carrier(tmp_path):
    root, doc, args = _project(tmp_path)
    held = root / distil_agent_doc.HELD
    held.parent.mkdir(parents=True)
    held.write_text(json.dumps({"runs": ["iterate-2026-01-01-lesson"]}) + "\n", encoding="utf-8")
    assert distil_agent_doc.main(["prepass", *args]) == 0
    _judge(tmp_path, args)
    assert distil_agent_doc.main(["check", *args]) == 1
    assert distil_agent_doc.main(["strip", *args]) == 1
    (root / "carrier.py").write_text("x = 1\n", encoding="utf-8")
    assert distil_agent_doc.main(["prepass", *args, "--force"]) == 0
    _judge(tmp_path, args, carrier="carrier.py")
    assert distil_agent_doc.main(["strip", *args]) == 0


@pytest.mark.parametrize("token", [
    "z-ai/glm-4.6", "openai/gpt-5.4", "plugins/*/hooks.json", "tests/test_?.py", "src/app/page.tsx",
    "e2e/login.spec.ts", ".worktrees/x/run.py", "scratch/output.py", "old/home/kept.py",
])
def test_what_is_not_a_gone_file_of_this_repo_never_gets_a_bullet_deleted(tmp_path, token):
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "kept.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / ".gitignore").write_text("scratch/\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    doc = f"## Learnings\n\n- **iterate-2026-01-01-x** (2026-01-01): about `{token}` only.\n"
    [row] = prepass(parse_history(doc), RepoIndex.build(tmp_path, ["lib/kept.py"]), "")
    assert (row["disposition"], row["missing"]) == ("", [])
    assert references("`lib/module.some_function`")[1] == ["module.some_function"]


@pytest.mark.parametrize("successor_status,decided", [("accepted", ""), ("deprecated", "delete")])
def test_a_replaced_decision_is_judged_by_the_model_while_its_successor_holds(successor_status, decided):
    log = ("### ADR-001: old\n- **Status:** superseded\n- **Superseded-by:** ADR-002\n"
           "- **Run-ID:** iterate-2026-01-01-x\n\n"
           f"### ADR-002: new\n- **Status:** {successor_status}\n")
    doc = "## Learnings\n\n- **iterate-2026-01-01-x** (2026-01-01): a thing.\n"
    [row] = prepass(parse_history(doc), RepoIndex(), log)
    assert row["disposition"] == decided


@pytest.mark.parametrize("name", ["architecture.md", "conventions.md"])
def test_this_repo_merges_the_agent_doc_normally_and_the_self_heal_leaves_it_so(name):
    attributes = (_REPO / ".gitattributes").read_text(encoding="utf-8")
    probe = subprocess.run(["git", "-C", str(_REPO), "check-attr", "merge", "--",
                            f".shipwright/agent_docs/{name}"], capture_output=True, text=True, check=True)
    assert probe.stdout.strip().endswith("merge: text")
    assert merge_into(attributes) == (attributes, False)


@pytest.mark.parametrize("name", ["architecture.md", "conventions.md"])
def test_two_parallel_edits_of_one_agent_doc_sentence_conflict(tmp_path, name):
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


def test_this_repos_conventions_doc_has_rules_and_no_convention_updates_list():
    doc = (_REPO / ".shipwright" / "agent_docs" / "conventions.md").read_text(encoding="utf-8")
    assert "Convention Updates" not in headings(doc) and "Rules" in headings(doc)
    # the whole slice: a "###" subsection is its own nearest heading, so a section filter misses it
    rules = doc[doc.index("## Rules"):doc.index("## Learnings")]
    assert "### Tests" in rules and parse_history(rules) == []
    assert re.findall(r"(?m)^- (?:\*\*.*?)?\(20\d\d-\d\d-\d\d.*", rules) == []  # the Learnings shape too
    assert doc.index("shipwright:architecture-rules:end") < doc.index("## Rules")
    assert distil_agent_doc.dead_adr_pointers(_REPO, doc) == []
