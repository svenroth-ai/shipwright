"""Shell ``# @covers`` tags in the gates and the requirement-split tool (#1342)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(_SCRIPTS))
sys.path.insert(0, str(_SCRIPTS / "tools"))

from lib.fr_cluster_evidence import collect_evidence  # noqa: E402
from lib.fr_split_tags import rewrite_tags  # noqa: E402
from lib.fr_tag_grammar_shell import check_lines, parse_shell  # noqa: E402
from tools import fr_split  # noqa: E402
from verifiers._layer_coverage_regen import clear_regen_cache, regenerate_base_head  # noqa: E402
from verifiers._layer_coverage_removal import evaluate_removal  # noqa: E402
from verifiers._tag_binding_identity import body_digests, sibling_tag_sets  # noqa: E402

COVERS = pytest.mark.covers("FR-01.10/AC32")


def _req(status: str, tests: list[str]) -> dict:
    return {"01::FR-01.01": {"id": "FR-01.01", "status": status,
                             "tests": {"unit": [{"path": t, "id": t} for t in tests]}}}


@COVERS
def test_a_shell_check_that_lost_its_tag_is_not_read_as_deleted():
    base = {"requirements": _req("active", ["tests/s.sh::blocks"])}
    head = {"requirements": _req("removed", []), "shell_checks": ["tests/s.sh::blocks"]}
    verdict = evaluate_removal(base, head)
    assert [t for _fr, t, _why in verdict.hard] == ["tests/s.sh::blocks"]
    assert evaluate_removal(base, {"requirements": _req("removed", [])}).hard == []


@COVERS
def test_an_unrelated_new_command_does_not_block_a_real_removal():
    base = {"requirements": _req("active", ["tests/s.sh::blocks"])}
    head = {"requirements": _req("removed", []), "shell_checks": ["tests/s.sh::out"]}  # mkdir "out"
    assert evaluate_removal(base, head).hard == []
    moved = {"requirements": _req("removed", []), "shell_checks": ["qa/t.sh::blocks"]}
    assert evaluate_removal(base, moved).hard
    python = {"requirements": _req("active", ["tests/test_a.py::blocks"])}
    assert evaluate_removal(python, moved).hard == []


@COVERS
def test_a_comment_ending_in_a_backslash_does_not_swallow_the_check():
    assert [label for label, _ in check_lines("# note \\\ncheck 'kept' true\n")] == ["kept"]


@COVERS
def test_heredoc_text_is_data_not_tags():
    text = ("cat > s.sh <<'EOF'\n# @covers FR-99.01\ncheck 'sample' true\nEOF\n"
            "n=$((1 << n))\n# @covers FR-01.01\ncheck 'real' true\n")
    assert [h.test for h in parse_shell(text, "s.sh").hits] == ["s.sh::real"]
    assert [label for label, _ in check_lines(text)] == ["real"]


@COVERS
def test_two_checks_with_one_label_report_their_tags_separately():
    text = "# @covers FR-01.01\ncheck 'same' a\n# @covers FR-01.01\ncheck 'same' b\n"
    assert sibling_tag_sets(text, "s.sh", "same") == [frozenset({"FR-01.01"})] * 2


@COVERS
def test_a_moved_check_with_a_double_colon_in_its_label_is_still_seen():
    base = {"requirements": _req("active", ["tests/s.sh::hook::blocks"])}
    head = {"requirements": _req("removed", []), "shell_checks": ["qa/t.sh::hook::blocks"]}
    assert evaluate_removal(base, head).hard


@COVERS
def test_switching_shell_tests_off_cannot_hide_the_base_links(tmp_path):
    def git(*args: str) -> str:
        done = subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                               "-c", "commit.gpgsign=false", *args], capture_output=True, text=True, check=True)
        return done.stdout.strip()

    def write(rel: str, text: str) -> None:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(text, encoding="utf-8")

    config = ".shipwright/config/shipwright_compliance_config.json"
    write(".shipwright/planning/01-a/spec.md", "# Spec\n\n## Functional Requirements\n\n| ID | Priority | Requirement "
          "| Description |\n|---|---|---|---|\n| FR-01.01 | Must | Guard | Block |\n")
    write("tests/s.sh", "# @covers FR-01.01\ncheck 'blocks' true\n")
    write(config, '{"traceability": {"shell_tests": true}}')
    git("init", "-q", "-b", "main")
    git("add", "-A")
    git("commit", "-qm", "base")
    git("checkout", "-qb", "work")
    write(config, '{"traceability": {"shell_tests": false}}')
    git("commit", "-qam", "switch off")
    clear_regen_cache()
    base, head, _renames = regenerate_base_head(tmp_path, git("rev-parse", "HEAD"), with_evidence=False)
    for manifest in (base, head):
        assert "tests/s.sh::blocks" in json.dumps(manifest["requirements"])


@COVERS
def test_a_relabelled_or_moved_check_keeps_its_digest():
    before = body_digests("check 'old words' test -f a \\\n  -a -f b\n", "s.sh", "old words")
    after = body_digests("# @covers FR-01.01\ncheck 'new words' test -f a -a -f b\n", "t.sh", "new words")
    assert before == after and before
    assert body_digests("check 'new words' test -f other\n", "t.sh", "new words") != before
    assert body_digests("check 'x' true\n", "t.sh", "gone") == ()


@COVERS
def test_the_split_tool_reads_and_rewrites_shell_tags(tmp_path):
    text = "# @covers FR-01.11/AC21\ncheck 'mentions FR-01.11/AC21' true\n"
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "s.sh").write_text(text, encoding="utf-8")
    assert collect_evidence(tmp_path)[0] == {}  # not opted in: shell scripts are not read
    config = tmp_path / ".shipwright" / "config" / "shipwright_compliance_config.json"
    config.parent.mkdir(parents=True)
    config.write_text('{"traceability": {"shell_tests": true}}', encoding="utf-8")
    tests, _files = collect_evidence(tmp_path)
    assert tests == {"FR-01.11.AC21": {"tests/s.sh::mentions FR-01.11/AC21"}}
    assert fr_split.holds_tags("qa/suite.sh") and not fr_split.holds_tags("qa/suite.py")
    assert rewrite_tags("tests/s.sh", text, {"FR-01.11/AC21": "FR-01.22/AC21"}) == (
        "# @covers FR-01.22/AC21\ncheck 'mentions FR-01.11/AC21' true\n")
