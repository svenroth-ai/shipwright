"""git_bypass_guard.py: which commands it stops and which it must leave alone."""

import ast
import importlib.util
import time
from pathlib import Path

import pytest

_hooks_spec = importlib.util.spec_from_file_location("build_hook_tests", Path(__file__).with_name("test_hooks.py"))
_hooks = importlib.util.module_from_spec(_hooks_spec)
_hooks_spec.loader.exec_module(_hooks)
HOOKS_DIR = _hooks.HOOKS_DIR

_spec = importlib.util.spec_from_file_location("git_bypass_guard", HOOKS_DIR / "git_bypass_guard.py")
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)

BLOCKED_RESET = [
    "git reset --hard",
    "git reset --hard HEAD~1",
    "git reset -q --hard origin/main",
    "git reset --har HEAD",
    'git reset "--hard"',
    "git -C /some/repo reset --hard",
    'git -C "C:/a path/repo" -c core.autocrlf=false reset --hard HEAD^',
    "cd repo && git fetch && git reset --hard origin/main",
    "FOO=1 sudo git reset --hard",
    "timeout 60 git reset --hard",
    "if true; then git reset --hard; fi",
    'echo "$(git reset --hard)"',
    "echo `git reset --hard`",
    'bash -c "git reset --hard"',
    "eval 'git reset --hard'",
    "bash <<'EOF'\ngit reset --hard\nEOF",
    "git status\ngit reset --hard",
    'git commit -m "first line\nsecond line" && git reset --hard',
    "git reset \\\n  --hard",
    "git reset HEAD~1 --hard",
    'echo "#"; git reset --hard',
    "echo '#' && git reset --hard",
    "echo $((1<<2))\ngit reset --hard",
    "(( x <<= 1 ))\ngit reset --hard",
    "cat <<< text\ngit reset --hard",
    "cat <<EOF\n$(git reset --hard)\nEOF",
]
BLOCKED_NO_VERIFY = [
    "git commit --no-verify -m wip",
    "git commit -m wip --no-verify",
    "git commit --no-veri -m wip",
    "git commit -n -m wip",
    "git commit -an -m wip",
    "git commit -nm wip",
    "git -C ../other commit --no-verify -m wip",
    "git push --no-verify origin HEAD",
    "git merge --no-verify feature",
    "git pull --no-verify",
    "git rebase --no-verify main",
    "git am --no-verify patch.mbox",
    "git am -n patch.mbox",
    'git rebase -x "git commit --amend --no-verify" main',
    "git commit --no-verif -m x",
    "git commit -S --no-verify -m x",
    "git commit -u --no-verify -m x",
    "git commit -anm x",
    "git rebase -X theirs --no-verify main",
    "files=($(git commit -n -m x))",
    "git commit -m \"$(cat <<'EOF'\nfeat: x\nEOF\n)\" --no-verify",
]
ALLOWED = [
    "git reset",
    "git reset --soft HEAD~1",
    "git reset --keep HEAD^",
    "git reset --mixed origin/main",
    "git reset -- --hard",
    "git commit -m 'never run git reset --hard'",
    'git commit -m "no --no-verify here"',
    'git commit -m "--no-verify"',
    "git commit -mn",
    "git commit -C HEAD",
    "git commit -uno -m x",
    "git commit --no-verbose -m x",
    "git push -n origin HEAD",
    "git merge -n feature",
    "git merge --no-verify-signatures feature",
    "git rebase -n main",
    "git log --grep=--no-verify",
    "git grep -n -e --no-verify -- docs",
    'echo "git reset --hard"',
    "grep -rn 'reset --hard' .",
    "# git reset --hard\ngit status",
    "git status  # not git reset --hard",
    "git commit -m \"docs: rules\n\nNever git reset --hard and never --no-verify.\"",
    "git commit -m \"$(cat <<'EOF'\ndocs: never use --no-verify\n\ngit reset --hard is forbidden; don't (ever) `run` it.\nEOF\n)\"",
    "git commit -F - <<EOF\ngit reset --hard\ngit commit --no-verify\nEOF",
    "cat > note.md <<'EOF'\ngit reset --hard\nEOF",
    "python - <<'PY'\nprint('git reset --hard')\nPY",
    "echo $((1 << 2))\ngit status",
    'gh pr create --body "Never bypass git hooks: no `no verify` flag"',
    "git commit -m 'You work inside the worktree: no `--no-verify`, no `core.hooksPath` override'",
    "bash scripts/update-marketplace.sh",
    "git commit -m --no-verify",
    "rg -- --no-verify",
    "git commit --mess --no-verify",
    "example=(git reset --hard)",
    "cmds+=(git commit --no-verify)\ngit status",
]


@pytest.mark.covers("FR-01.05/AC11")
@pytest.mark.parametrize("command", BLOCKED_RESET)
def test_hard_reset_is_stopped_with_its_rule_id(command):
    assert guard.violations(command) == [guard.RESET_HARD]
    assert "[never-reset-hard]" in guard.RESET_HARD


@pytest.mark.covers("FR-01.05/AC11")
@pytest.mark.parametrize("command", BLOCKED_NO_VERIFY)
def test_skipping_hooks_is_stopped_with_its_rule_id(command):
    assert guard.violations(command) == [guard.NO_VERIFY]
    assert "[never-no-verify]" in guard.NO_VERIFY


@pytest.mark.covers("FR-01.05/AC11")
@pytest.mark.parametrize("command", ALLOWED)
def test_mentions_and_other_flags_pass(command):
    assert guard.violations(command) == []


@pytest.mark.covers("FR-01.05/AC11")
def test_one_command_can_break_both_rules():
    assert guard.violations("git reset --hard && git push --no-verify") == [guard.RESET_HARD, guard.NO_VERIFY]


@pytest.mark.covers("FR-01.05/AC11")
@pytest.mark.parametrize("command", [
    "(" * 20_000,
    "echo " + "((" * 10_000,
    "echo " + "a" * 1_000_000,
], ids=["paren-run", "spaced-paren-run", "megabyte-word"])
def test_long_input_is_judged_in_linear_time(command):
    """Quadratic splitting took minutes here; the bound leaves a slow host room."""
    started = time.perf_counter()
    assert guard.violations(command) == []
    assert time.perf_counter() - started < 10


@pytest.mark.covers("FR-01.05/AC11")
@pytest.mark.parametrize("name", ["git_bypass_guard.py", "shell_commands.py", "force_push_guard.py"])
def test_guard_parses_on_an_old_system_python(name):
    ast.parse((HOOKS_DIR / name).read_text(encoding="utf-8"), feature_version=(3, 6))
