"""The checker of ``lib/skill_command_contract`` on synthetic scripts: every rule is pinned, so a silent loosening fails here
even when the real skill text happens not to trip it (the real text is held in ``test_skill_command_contract``)."""

from __future__ import annotations

import pytest

from lib import skill_command_contract as scc

pytestmark = pytest.mark.covers("FR-01.11/AC166")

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


REUSED = '''
import argparse
def build():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("add")
    p.add_argument("--due", required=True)
    p = sub.add_parser("list")
    p = sub.add_parser("due")
    p.add_argument("--until", required=True)
def other():
    p = argparse.ArgumentParser()
    p.add_argument("--never-asked-of-sub-commands", required=True)
'''


def test_a_reassigned_parser_variable_keeps_each_subcommands_own_flags(tree):
    root, roots = tree
    (root / "shared" / "scripts" / "lib" / "reused.py").write_text(REUSED, encoding="utf-8")
    line = 'uv run "{shared_root}/scripts/lib/reused.py"'
    md = root / "doc.md"

    def check(args):
        md.write_text(f"```bash\n{line} {args}\n```\n", encoding="utf-8")
        return [str(p) for p in scc.check_files([md], roots, root)]

    assert any("add requires --due" in o for o in check("add --never-asked-of-sub-commands x"))
    assert check("add --due d --never-asked-of-sub-commands x") == []
    assert check("list --never-asked-of-sub-commands x") == []
    assert any("due requires --until" in o for o in check("due --never-asked-of-sub-commands x"))


PARENTS = '''
import argparse
def common():
    c = argparse.ArgumentParser(add_help=False)
    c.add_argument("--project-root", required=True)
    return c
def build():
    c = argparse.ArgumentParser(add_help=False)
    c.add_argument("--project-root", required=True)
    ap = argparse.ArgumentParser(parents=[c])
    ap.add_argument("--run-id", required=True)
'''


def test_a_parents_fragment_is_folded_into_its_user_not_an_alternative(tree):
    root, roots = tree
    (root / "shared" / "scripts" / "lib" / "par.py").write_text(PARENTS, encoding="utf-8")
    md = root / "doc.md"
    md.write_text('```bash\nuv run "{shared_root}/scripts/lib/par.py" --project-root p\n```\n', encoding="utf-8")
    assert any("requires --run-id" in str(p) for p in scc.check_files([md], roots, root))
    md.write_text('```bash\nuv run "{shared_root}/scripts/lib/par.py" --project-root p --run-id r\n```\n', encoding="utf-8")
    assert scc.check_files([md], roots, root) == []


@pytest.mark.parametrize("line, expect", [
    (f"{T} --state s mark --unit u || echo --status", "requires --status"),
    (f"{T} --state s mark --unit u && echo --status", "requires --status"),
    (f"{T} --state s mark --unit u | tee --status", "requires --status"),
    (f"{T} --state s mark --unit u  # --status in a comment", "requires --status"),
    (f"{T} --state s mark --unit u 2> err --status", "requires --status"),
    (f'X=$({T} --state s mark --unit u)', "requires --status"),
    (f'X=$({T} --state s show)', "requires --run-id"),
    (f"{T} --state s bogus)", "is not one of"),
    (f'{T} --state s mark --unit u --status "$(git rev-parse HEAD)"', None),
    (f'{T} --state s mark --unit "{{project_root}}" --status x', None),
    (f"{T} PATH --state s mark --unit u --status x", None),
])
def test_the_command_ends_where_the_shell_would_end_it(tree, line, expect):
    out = " ".join(_check(tree, line))
    assert (expect in out) if expect else out == "", out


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


GROUPS = '''
import argparse
async def build():
    ap: argparse.ArgumentParser = argparse.ArgumentParser()
    g = ap.add_argument_group("in")
    g.add_argument("--needed", required=True)
'''


def test_annotated_assignment_argument_group_and_async_scope_are_read(tree):
    root, roots = tree
    (root / "shared" / "scripts" / "lib" / "grp.py").write_text(GROUPS, encoding="utf-8")
    md = root / "doc.md"
    md.write_text('```bash\nuv run "{shared_root}/scripts/lib/grp.py" --other x\n```\n', encoding="utf-8")
    assert any("requires --needed" in str(p) for p in scc.check_files([md], roots, root))


def test_a_misspelt_subcommand_is_not_rescued_by_a_later_word_that_is_one(tree):
    assert any(o.startswith("subcommand-unknown") for o in _check(tree, f"{T} --state s shw mark --unit u --status x"))
