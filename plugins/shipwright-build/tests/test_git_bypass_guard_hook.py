"""git_bypass_guard.py through its entry points: off switch, shell hook, and the instructions Shipwright gives."""

import importlib.util
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

_hooks_spec = importlib.util.spec_from_file_location("build_hook_tests", Path(__file__).with_name("test_hooks.py"))
_hooks = importlib.util.module_from_spec(_hooks_spec)
_hooks_spec.loader.exec_module(_hooks)
HOOKS_DIR, _bash, _git = _hooks.HOOKS_DIR, _hooks._bash, _hooks._git

_spec = importlib.util.spec_from_file_location("git_bypass_guard", HOOKS_DIR / "git_bypass_guard.py")
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)

# The usual agent form: a quoted heredoc inside $( ) inside double quotes.
BODY = "\n".join([
    "docs: guard (K1)",
    "",
    "We don't run `git reset --hard`.",
    ")",
    "( never --no-verify",
    '- "quoted" text; git commit -n && true',
])
NESTED = [
    "git commit -m \"$(cat <<'EOF'\n" + BODY + "\nEOF\n)\"",
    "gh pr create --title t --body \"$(cat <<'EOF'\n" + BODY + "\nEOF\n)\"",
]


# --- the entry point and the off switch -----------------------------------

def _run_main(monkeypatch, command, project):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(project))
    monkeypatch.setattr(sys, "stdin", type("In", (), {"buffer": io.BytesIO(command.encode("utf-8"))})())
    return guard.main()


def _project(tmp_path, config, relative=".shipwright/config/shipwright_iterate_config.json"):
    (tmp_path / ".git").mkdir()
    if config is not None:
        target = tmp_path / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(config if isinstance(config, str) else json.dumps(config), encoding="utf-8")
    return tmp_path


OFF = {"command_guard": {"enabled": False}}


@pytest.mark.covers("FR-01.05/AC12")
@pytest.mark.parametrize("config", [
    None, {}, {"command_guard": {}}, {"command_guard": {"enabled": True}},
    {"command_guard": {"enabled": "false"}}, {"command_guard": False}, [], "{not json",
])
def test_guard_is_on_unless_the_project_says_false(monkeypatch, tmp_path, config):
    assert _run_main(monkeypatch, "git reset --hard", _project(tmp_path, config)) == guard.BLOCK_EXIT


@pytest.mark.covers("FR-01.05/AC12")
@pytest.mark.parametrize("relative", [
    ".shipwright/config/shipwright_iterate_config.json", "shipwright_iterate_config.json",
])
def test_project_setting_switches_the_guard_off(monkeypatch, tmp_path, relative):
    project = _project(tmp_path, OFF, relative)
    (project / "sub").mkdir()
    for start in (project, project / "sub"):
        assert _run_main(monkeypatch, "git reset --hard; git commit -n", start) == 0
        assert _run_main(monkeypatch, "git reset --hard 'unterminated", start) == 0


@pytest.mark.covers("FR-01.05/AC12")
def test_setting_of_an_enclosing_project_is_not_read(monkeypatch, tmp_path):
    _project(tmp_path, OFF)
    inner = tmp_path / "inner"
    inner.mkdir()
    (inner / ".git").mkdir()
    assert _run_main(monkeypatch, "git reset --hard", inner) == guard.BLOCK_EXIT


@pytest.mark.covers("FR-01.05/AC11")
def test_unparsable_command_is_undecided(monkeypatch, tmp_path):
    assert _run_main(monkeypatch, 'git reset --hard "', _project(tmp_path, None)) == guard.UNDECIDED_EXIT


# --- through the registered shell hook ------------------------------------

def _hook(script, command, project):
    import os
    return subprocess.run(
        [_bash(), str(script)], input=json.dumps({"tool_input": {"command": command}}),
        capture_output=True, text=True, encoding="utf-8", cwd=project,
        env={**os.environ, "CLAUDE_PROJECT_DIR": str(project)},
    )


@pytest.mark.covers("FR-01.05/AC11")
@pytest.mark.parametrize("command,rule", [
    ("git reset --hard", "never-reset-hard"),
    ("git commit --no-verify -m x", "never-no-verify"),
    ("git -C . reset --hard", "never-reset-hard"),
])
def test_hook_blocks_and_names_the_rule_on_both_streams(tmp_path, command, rule):
    result = _hook(HOOKS_DIR / "validate_command.sh", command, _project(tmp_path, None))
    assert result.returncode == 2
    assert f"[{rule}]" in result.stderr
    assert rule in json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"]


@pytest.mark.covers("FR-01.05/AC12")
def test_hook_switched_off_keeps_the_other_guards_on(tmp_path):
    project = _project(tmp_path, OFF)
    script = HOOKS_DIR / "validate_command.sh"
    assert _hook(script, "git reset --hard", project).returncode == 0
    assert _hook(script, "git push --force origin main", project).returncode == 2
    assert _hook(script, "git reset --hard && git push -f origin main", project).returncode == 2


@pytest.mark.covers("FR-01.05/AC11")
@pytest.mark.parametrize("guard_body", [None, "raise SystemExit(4)\n", "this is not python\n"])
@pytest.mark.parametrize("command,expected", [
    ("git reset --hard", 2), ("git commit --no-verify -m x", 2), ("git commit -an -m x", 2),
    ("git status", 0), ("git reset --keep HEAD^", 0), ("git push -n origin x", 0),
    ("git log && rg -- --no-verify", 0),
    ("git reset \\\n  --hard", 2),
])
def test_coarse_check_applies_when_the_guard_cannot_run(tmp_path, guard_body, command, expected):
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    for name in ("validate_command.sh", "force_push_guard.py"):
        shutil.copy(HOOKS_DIR / name, hooks / name)
    if guard_body is not None:
        (hooks / "git_bypass_guard.py").write_text(guard_body, encoding="utf-8")
    result = _hook(hooks / "validate_command.sh", command, tmp_path)
    assert result.returncode == expected, result.stderr


# --- the instructions Shipwright gives ------------------------------------

REPO = Path(__file__).resolve().parents[3]
ITERATE_REFS = REPO / "plugins" / "shipwright-iterate" / "skills" / "iterate" / "references"
REWRITTEN = {
    "campaign-mode.md": 'git -C "$unit_wt" reset --keep HEAD^',
    "worktree-setup.md": "git reset --keep HEAD^",
}


@pytest.mark.covers("FR-01.05/AC13")
@pytest.mark.parametrize("name,command", sorted(REWRITTEN.items()))
def test_inventoried_instruction_spells_a_command_the_guard_allows(name, command):
    assert command in (ITERATE_REFS / name).read_text(encoding="utf-8")
    assert guard.violations(command) == []
    assert guard.violations(command.replace("--keep", "--hard")) == [guard.RESET_HARD]


def _fenced_shell_blocks(text):
    block, language = None, ""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            if block is None:
                block, language = [], stripped[3:].strip().lower()
            else:
                if language in ("", "bash", "sh", "shell"):
                    indent = min((len(b) - len(b.lstrip()) for b in block if b.strip()), default=0)
                    yield "\n".join(b[indent:] for b in block)
                block = None
        elif block is not None:
            block.append(line)


@pytest.mark.covers("FR-01.05/AC13")
def test_no_shell_block_of_any_instruction_is_stopped():
    files = [p for pattern in ("plugins/*/skills/**/*.md", "plugins/*/agents/*.md", "shared/prompts/**/*.md")
             for p in REPO.glob(pattern)]
    assert len(files) > 50
    stopped, inspected = [], 0
    for path in files:
        for block in _fenced_shell_blocks(path.read_text(encoding="utf-8")):
            inspected += 1
            try:
                found = guard.violations(block)
            except ValueError:  # pseudo-shell with prose: judge it line by line
                found = []
                for line in block.splitlines():
                    try:
                        found += guard.violations(line)
                    except ValueError:
                        pass
            if found:
                stopped.append((path.relative_to(REPO).as_posix(), found))
    assert inspected > 100 and stopped == []


@pytest.mark.covers("FR-01.05/AC13")
@pytest.mark.parametrize("dirty", [False, True])
def test_keep_reset_drops_the_commit_and_never_local_work(tmp_path, dirty):
    """The replacement for the sanctioned hard reset, run against real git."""
    _git(tmp_path, "init", "-q", "-b", "main")
    record, other = tmp_path / "reviews.json", tmp_path / "other.txt"
    record.write_text("before\n", encoding="utf-8")
    other.write_text("committed\n", encoding="utf-8")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-q", "-m", "base")
    record.write_text("promoted\n", encoding="utf-8")
    _git(tmp_path, "commit", "-q", "-am", "promotion")
    if dirty:
        other.write_text("uncommitted\n", encoding="utf-8")
    _git(tmp_path, "reset", "--keep", "HEAD^")
    assert record.read_text(encoding="utf-8") == "before\n"
    assert other.read_text(encoding="utf-8") == ("uncommitted\n" if dirty else "committed\n")
    head = subprocess.run(["git", "-C", str(tmp_path), "log", "-1", "--format=%s"], capture_output=True, text=True)
    assert head.stdout.strip() == "base"


@pytest.mark.covers("FR-01.05/AC11")
def test_hook_passes_the_usual_heredoc_message_without_the_fallback(tmp_path):
    project = _project(tmp_path, None)
    for command in NESTED:
        assert guard.violations(command) == []
        result = _hook(HOOKS_DIR / "validate_command.sh", command, project)
        assert result.returncode == 0, result.stderr
        assert "fallback" not in result.stderr


@pytest.mark.covers("FR-01.05/AC12")
def test_hook_switched_off_allows_even_an_unparsable_command(tmp_path):
    result = _hook(HOOKS_DIR / "validate_command.sh", "git reset --hard 'open", _project(tmp_path, OFF))
    assert result.returncode == 0, result.stderr


@pytest.mark.covers("FR-01.05/AC12")
def test_off_switch_works_in_the_installed_cache_layout(tmp_path):
    """<cache>/shipwright-build/<version>/scripts/hooks next to <cache>/shared."""
    hooks = tmp_path / "cache" / "shipwright-build" / "9.9.9" / "scripts" / "hooks"
    shutil.copytree(HOOKS_DIR, hooks, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(REPO / "shared" / "scripts" / "lib", tmp_path / "cache" / "shared" / "scripts" / "lib",
                    ignore=shutil.ignore_patterns("__pycache__"))
    project = tmp_path / "project"
    project.mkdir()
    script = hooks / "validate_command.sh"
    assert _hook(script, "git reset --hard", _project(project, OFF)).returncode == 0
    (project / ".shipwright" / "config" / "shipwright_iterate_config.json").write_text("{}", encoding="utf-8")
    result = _hook(script, "git reset --hard", project)
    assert result.returncode == 2 and "fallback" not in result.stderr
