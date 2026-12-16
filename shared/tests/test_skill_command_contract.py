"""Skill text is runtime code: every ``uv run`` line of the iterate skill is checked against its script.

A session copies the command lines it reads. A wrong location, a missing required flag or a sub-command the
script lacks surfaces only as an error the session then guesses a correction for. ``lib/skill_command_contract``
reads the lines and the scripts' argparse declarations statically; this file holds the text to it, pins the
parser on synthetic scripts (so a silent loosening of the check fails here), and keeps the item field names and
the script-location table in line with the tools.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from lib import skill_command_contract as scc

pytestmark = pytest.mark.covers("FR-01.11/AC166")

REPO = Path(__file__).resolve().parents[2]
ITERATE = REPO / "plugins" / "shipwright-iterate"
SKILL_REFS = ITERATE / "skills" / "iterate" / "references"
ROOTS = {
    "{shared_root}": REPO / "shared",
    "{plugin_root}": ITERATE,
    "{maintainer_checkout}": REPO,
    "{test_plugin_root}": REPO / "plugins" / "shipwright-test",
}


def _text_files() -> list[Path]:
    return sorted((ITERATE / "skills").rglob("*.md")) + sorted((ITERATE / "agents").glob("*.md"))


def test_every_command_line_in_the_iterate_text_matches_its_script():
    problems = scc.check_files(_text_files(), ROOTS, REPO)
    assert not problems, "\n" + "\n".join(str(p) for p in problems)


def test_the_check_reads_a_real_number_of_commands():
    n = sum(len(scc.extract_commands(f, f.name)) for f in _text_files())
    assert n > 100, f"only {n} command lines found - the extractor stopped reading the text"


# --- the checker itself, on synthetic scripts -------------------------------------------------------------

SCRIPT = '''
import argparse
def common(p):
    p.add_argument("--run-id", required=True)
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True)
    ap.add_argument("--quiet", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("mark")
    m.add_argument("--unit", required=True)
    m.add_argument("--status", required=True)
    mm = sub.add_parser("mark-merged")
    mm.add_argument("--pr", required=True)
    common(sub.add_parser("show"))
    for name in ("touch", "release"):
        q = sub.add_parser(name)
        q.add_argument("--worktree", required=True)
'''


@pytest.fixture()
def tree(tmp_path):
    (tmp_path / "shared" / "scripts" / "lib").mkdir(parents=True)
    (tmp_path / "shared" / "scripts" / "lib" / "tool.py").write_text(SCRIPT, encoding="utf-8")
    return tmp_path, {"{shared_root}": tmp_path / "shared"}


def _check(tree, line: str, *, fence: bool = True) -> list[str]:
    root, roots = tree
    body = f"```bash\n{line}\n```\n" if fence else f"Run `{line}` now.\n"
    md = root / "doc.md"
    md.write_text(body, encoding="utf-8")
    return [p.kind + ":" + p.detail for p in scc.check_files([md], roots, root)]


T = 'uv run "{shared_root}/scripts/lib/tool.py"'


def test_a_complete_line_passes(tree):
    assert _check(tree, f"{T} --state s.json mark --unit u --status pending") == []


def test_missing_required_flag_of_the_subcommand_is_named(tree):
    out = _check(tree, f"{T} --state s.json mark --unit u")
    assert len(out) == 1 and "requires --status" in out[0]


def test_missing_root_flag_is_named(tree):
    assert any("requires --state" in o for o in _check(tree, f"{T} mark --unit u --status x"))


def test_subcommand_token_is_matched_exactly(tree):
    out = _check(tree, f"{T} --state s mark-merged --pr 1")
    assert out == [], "mark-merged must not be read as mark (which would demand --unit and --status)"
    assert any("requires --pr" in o for o in _check(tree, f"{T} --state s mark-merged"))


def test_unknown_subcommand_is_reported(tree):
    assert any(o.startswith("subcommand-unknown") for o in _check(tree, f"{T} bogus --state s"))


def test_subcommands_made_in_a_loop_are_read(tree):
    assert any("requires --worktree" in o for o in _check(tree, f"{T} --state s touch"))
    assert _check(tree, f"{T} --state s release --worktree w") == []


def test_subcommand_after_root_flags_is_found_and_checked(tree):
    assert any(o.startswith("subcommand-unknown") for o in _check(tree, f"{T} --state s bogus --unit u"))
    out = _check(tree, f"{T} --state s mark --unit u")
    assert len(out) == 1 and "requires --status" in out[0], out
    assert _check(tree, f"{T} --state s mark --unit u --status x") == []


def test_a_flag_that_takes_no_value_does_not_swallow_the_subcommand(tree):
    assert _check(tree, f"{T} --quiet --state s mark --unit u --status x") == []
    assert any(o.startswith("subcommand-unknown") for o in _check(tree, f"{T} --quiet --state s bogus"))
    assert any("requires --status" in o for o in _check(tree, f"{T} --state s --quiet mark --unit u"))


def test_flags_added_by_a_helper_function_count(tree):
    assert any("requires --run-id" in o for o in _check(tree, f"{T} --state s show"))


def test_continuation_lines_and_quoted_blocks_are_joined(tree):
    root, roots = tree
    md = root / "doc.md"
    md.write_text(f'> ```bash\n> {T} --state s \\\n>   mark --unit u \\\n>   --status x\n> ```\n', encoding="utf-8")
    assert scc.check_files([md], roots, root) == []


def test_prose_mention_without_flags_is_a_name_and_checks_script_and_subcommand(tree):
    assert _check(tree, f"{T} mark", fence=False) == []
    assert any(o.startswith("subcommand-unknown") for o in _check(tree, f"{T} bogus", fence=False))


def test_prose_command_line_with_flags_is_checked_like_a_fenced_one(tree):
    out = _check(tree, f"{T} --state s mark --unit u", fence=False)
    assert len(out) == 1 and "requires --status" in out[0]
    assert _check(tree, f"{T} --state s mark --unit u --status x", fence=False) == []


def test_inline_code_wrapped_over_lines_is_one_command(tree):
    root, roots = tree
    md = root / "doc.md"
    md.write_text(f"Run `{T} --state s mark\n--unit u --status x` now.\n", encoding="utf-8")
    assert scc.check_files([md], roots, root) == []
    md.write_text(f"Run `{T} --state s mark\n--unit u` now.\n", encoding="utf-8")
    assert any("requires --status" in str(p) for p in scc.check_files([md], roots, root))


def test_ellipsis_marks_a_prefix_that_is_continued_elsewhere(tree):
    assert _check(tree, f"{T} --state s mark --unit u \u2026", fence=False) == []


MODES = '''
import argparse
def run_answer(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--decided", required=True)
    ap.add_argument("--item", required=True)
    return ap.parse_args(argv)
def run_decide(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-json", required=True)
    ap.add_argument("--base-ref", required=True)
    return ap.parse_args(argv)
'''


def test_a_script_with_several_parsers_needs_one_of_them_satisfied(tree):
    root, roots = tree
    (root / "shared" / "scripts" / "lib" / "modes.py").write_text(MODES, encoding="utf-8")
    line = 'uv run "{shared_root}/scripts/lib/modes.py"'
    for ok in ("--from-json a --base-ref b", "answer --decided d --item 0"):
        md = root / "doc.md"
        md.write_text(f"```bash\n{line} {ok}\n```\n", encoding="utf-8")
        assert scc.check_files([md], roots, root) == [], ok
    md.write_text(f"```bash\n{line} --from-json a\n```\n", encoding="utf-8")
    assert scc.check_files([md], roots, root), "one flag short of every mode must fail"


def test_missing_script_and_unknown_root_are_reported(tree):
    assert any(o.startswith("script-missing") for o in _check(tree, 'uv run "{shared_root}/scripts/lib/nope.py"'))
    assert any(o.startswith("root-unknown") for o in _check(tree, 'uv run "{nowhere}/x.py"'))


def test_an_abbreviated_line_is_skipped(tree):
    assert _check(tree, f"{T} --state s mark ...") == []


# --- item field names and the location table ----------------------------------------------------------------

def test_ac_item_fields_in_the_skill_are_the_ones_the_tool_documents():
    doc = (REPO / "shared" / "scripts" / "tools" / "ac_decision.py").read_text(encoding="utf-8")
    block = doc[doc.index('{"items"'):doc.index("With ``--run-id``")]
    fields = set(re.findall(r'"([a-z_]+)":', block))
    assert {"new_text", "old_text", "owner_fr", "restores_ac", "files"} <= fields, fields
    skill = (SKILL_REFS / "path-a-feature.md").read_text(encoding="utf-8")
    missing = sorted(f for f in fields if f"`{f}`" not in skill and f'"{f}"' not in skill)
    assert not missing, f"path-a-feature.md does not name the item field(s) {missing} the ac_decision.py docstring documents"


def _table_rows() -> list[tuple[str, str]]:
    text = (SKILL_REFS / "script-locations.md").read_text(encoding="utf-8")
    return re.findall(r"^\| `([a-z_]+\.py)` \| `(\{[a-z_]+\}/[^`]+)` \|", text, flags=re.MULTILINE)


def test_location_table_paths_exist_and_match_the_command_lines():
    rows = _table_rows()
    assert len(rows) >= 9
    used: dict[str, set[str]] = {}
    for f in _text_files():
        for c in scc.extract_commands(f, f.name):
            used.setdefault(Path(c.script).name, set()).add(c.script)
    for name, written in rows:
        root, rel = written.split("/", 1)
        assert (ROOTS[root] / rel).is_file(), f"{written} does not exist"
        assert Path(written).name == name
        assert used.get(name), f"{name} is in the table but no command line in the skill runs it"
        assert used[name] == {written}, f"{name}: commands write {used[name]}, table says {written}"
    text = (SKILL_REFS / "script-locations.md").read_text(encoding="utf-8")
    assert "`ac_catalog.py`" in text and "library with no command line" in text
    assert (REPO / "shared" / "scripts" / "lib" / "ac_catalog.py").is_file()
