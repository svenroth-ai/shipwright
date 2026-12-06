"""SCN-09: on a fresh machine, one command installs Shipwright and its own setup check says the machine is ready (U8c).

The scenario test of the release suite for installation. The REAL ``scripts/install.sh`` and ``scripts/verify-setup.sh`` run on a
throw-away machine (``shared/testkit/install_scratch.py``): a clone with a space in its path, an empty HOME, a PATH that holds only
what the scripts need plus stand-ins for ``claude``, ``uv`` and ``curl``. The real plugin cache, the real shell profile and the
network are never touched. The static checks of the same scripts stay in ``test_installer_shell_scripts.py``.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared" / "testkit"))
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))

import install_scratch as ins  # noqa: E402
from test_hygiene import is_ci  # noqa: E402

pytestmark = pytest.mark.scenario("SCN-09")

PLUGINS = tuple(sorted(m.parents[1].name for m in (REPO_ROOT / "plugins").glob("shipwright-*/.claude-plugin/plugin.json")))


def _machine(tmp_path: Path, **kwargs) -> ins.Machine:
    bash = ins.find_bash()
    if bash is None:
        message = "no usable bash (Git Bash on Windows): install it to run the install scenario"
        pytest.fail(message) if is_ci() else pytest.skip(message)
    return ins.build(tmp_path, bash=bash, **kwargs)


def _shortcut(m: ins.Machine) -> subprocess.CompletedProcess:
    """Load the profile the installer wrote and type ``shipwright``, as a new shell would."""
    return subprocess.run([m.bash, "-c", 'source "$HOME/.bashrc"; shipwright --check'], cwd=str(m.home), env=ins.environment(m),
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, stdin=subprocess.DEVNULL)


@pytest.mark.covers("FR-01.23/AC05", "FR-01.23/AC06", "FR-01.23/AC07", "FR-01.23/AC10")
def test_one_command_installs_and_the_setup_check_says_the_machine_is_ready(tmp_path):
    m = _machine(tmp_path)
    done = ins.run_script(m, "install.sh")
    assert done.returncode == 0, done.stdout[-1500:] + done.stderr[-500:]
    assert "Ready to go! Run: shipwright" in done.stdout and "Installation complete!" in done.stdout
    assert f"Plugins: {len(PLUGINS)} found" in done.stdout
    assert [c for c in m.log("uv") if c.startswith("sync")] == ["sync --quiet"] and m.log("curl") == []  # synced once, nothing downloaded
    assert (m.home / ".bashrc").is_file()  # the profile of the throw-away HOME, not the real one
    assert "[??] GitHub CLI" in done.stdout  # optional tools missing: a warning, the check still ready (AC07)


@pytest.mark.covers("FR-01.23/AC03")
def test_the_shortcut_starts_claude_with_every_plugin_of_the_clone_also_with_a_space_in_the_path(tmp_path):
    m = _machine(tmp_path)
    assert ins.run_script(m, "install.sh").returncode == 0
    typed = _shortcut(m)
    assert typed.returncode == 0, typed.stderr
    args = [line[len("ARG:"):] for line in m.log("claude")]
    dirs = [a for a in args if a != "--plugin-dir" and a != "--check"]
    assert sorted(Path(d).name for d in dirs) == list(PLUGINS)
    assert all("Shipwright Clone" in d for d in dirs)  # the path with the space arrived as one argument each
    assert args.count("--plugin-dir") == len(PLUGINS)


@pytest.mark.covers("FR-01.23/AC04")
def test_a_second_install_replaces_an_old_shortcut_keeps_the_profile_and_backs_it_up(tmp_path):
    m = _machine(tmp_path)
    rc = m.home / ".bashrc"
    rc.write_text('export KEEP_ME=1\n\n# Shipwright SDLC Framework\nshipwright() {\n  claude --plugin-dir "/old/plugins/shipwright-run" "$@"\n}\n',
                  encoding="utf-8", newline="\n")
    assert ins.run_script(m, "install.sh").returncode == 0
    text = rc.read_text(encoding="utf-8")
    assert text.count("shipwright() {") == 1 and "/old/plugins" not in text and "export KEEP_ME=1" in text
    assert len(re.findall(r"--plugin-dir", text)) == len(PLUGINS)
    assert "KEEP_ME" in (m.home / ".bashrc.shipwright.bak").read_text(encoding="utf-8")


@pytest.mark.covers("FR-01.23/AC01")
def test_a_machine_without_claude_and_git_gets_both_named_and_nothing_is_installed(tmp_path):
    m = _machine(tmp_path, with_claude=False, with_git=False)
    done = ins.run_script(m, "install.sh")
    assert done.returncode == 1
    assert "Claude Code CLI not found" in done.stdout and "git not found" in done.stdout  # every missing tool, not only the first
    assert "2 prerequisite(s) missing" in done.stdout
    assert m.log("uv") == [] and not (m.home / ".bashrc").exists()  # no dependency install, no profile touched


@pytest.mark.covers("FR-01.23/AC02")
def test_a_machine_without_uv_gets_it_installed_for_the_rest_of_the_same_run(tmp_path):
    m = _machine(tmp_path, with_uv=False)
    done = ins.run_script(m, "install.sh")
    assert done.returncode == 0, done.stdout[-1500:]
    assert len(m.log("curl")) == 1 and "astral.sh/uv/install.sh" in m.log("curl")[0]  # the stand-in answered; no network
    assert m.log("uv")[0] == "sync --quiet"  # the next step found the freshly installed uv
    assert (m.home / ".local" / "bin" / "uv").is_file()


@pytest.mark.covers("FR-01.23/AC06")
def test_the_setup_check_names_each_problem_and_fails_with_their_count(tmp_path):
    m = _machine(tmp_path, with_claude=False, with_git=False)
    assert ins.run_script(m, "install.sh").returncode == 1
    checked = ins.run_script(m, "verify-setup.sh")
    assert checked.returncode == 2 and "2 error(s) found" in checked.stdout
    assert "Claude Code: not found" in checked.stdout and "Git: not found" in checked.stdout


@pytest.mark.covers("FR-01.23/AC09")
def test_the_setup_check_skips_a_placeholder_python_and_uses_the_next_one_that_works(tmp_path):
    m = _machine(tmp_path, broken_python3=True)
    checked = ins.run_script(m, "verify-setup.sh")
    assert checked.returncode == 0 and "Ready to go!" in checked.stdout
    assert re.search(r"\[OK\] Python: 3\.\d+\.\d+ \(python\)", checked.stdout)


@pytest.mark.covers("FR-01.23/AC08")
def test_the_setup_check_reads_the_private_settings_as_data_and_never_runs_them(tmp_path):
    m = _machine(tmp_path)
    project = tmp_path / "project"
    project.mkdir()
    sentinel = project / "PWNED"
    (project / ".env.local").write_text(f'OPENROUTER_API_KEY=a b $(: > "{sentinel.as_posix()}")\nnot a name=1\n', encoding="utf-8")
    checked = ins.run_script(m, "verify-setup.sh", cwd=project)
    assert checked.returncode == 0, checked.stdout[-1200:]
    assert "OPENROUTER_API_KEY: set" in checked.stdout and not sentinel.exists()


# every command the two scripts run (found by tracing both with ``bash -x`` on the scratch machine): each must resolve on the
# machine's own PATH, whatever the host PATH looks like
COMMANDS = ("awk", "basename", "bash", "cat", "chmod", "claude", "cp", "curl", "cut", "dirname", "git", "grep", "head", "ls", "mkdir",
            "mktemp", "mv", "python3", "rm", "sed", "sh", "tr", "uname", "uv", "wc")


@pytest.mark.covers("FR-01.23/AC10")
def test_every_command_the_scripts_run_resolves_on_the_machines_own_path_and_git_really_runs(tmp_path):
    m = _machine(tmp_path)
    script = "for c in " + " ".join(COMMANDS) + '; do command -v "$c" >/dev/null || echo "MISSING $c"; done; git --version'
    done = subprocess.run([m.bash, "-c", script], env=ins.environment(m), capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    assert "MISSING" not in done.stdout and "git version" in done.stdout, done


@pytest.mark.covers("FR-01.23/AC10")
def test_a_host_without_git_is_named_not_built_into_a_machine_that_only_looks_complete(tmp_path, monkeypatch):
    monkeypatch.setattr(ins.shutil, "which", lambda _name: None)
    monkeypatch.setattr(ins, "_bash_root", lambda _bash, _windows=None: None)  # the PATH-based branch (Linux, macOS)
    with pytest.raises(ins.PrerequisiteMissing, match="git is required"):
        ins.find_git("/usr/bin/bash")


def _git_for_windows(tmp_path: Path, *git_dirs: str, tools: tuple[str, ...] = ins.SYSTEM_TOOLS) -> Path:
    """A fake Git for Windows install of empty marker files: ``usr/bin/<tool>.exe`` and ``<dir>/git.exe`` per ``git_dirs``."""
    root = tmp_path / "Git"
    (root / "usr" / "bin").mkdir(parents=True)
    for tool in tools:
        (root / "usr" / "bin" / f"{tool}.exe").write_bytes(b"")
    for rel in git_dirs:
        (root / rel).mkdir(parents=True, exist_ok=True)
        (root / rel / "git.exe").write_bytes(b"")
    return root


@pytest.mark.covers("FR-01.23/AC10")
def test_git_is_taken_from_the_install_of_bash_in_the_order_cmd_mingw64_bin_on_any_host(tmp_path):
    root = _git_for_windows(tmp_path, "bin", "mingw64/bin", "cmd")
    bash = str(root / "usr" / "bin" / "bash.exe")
    assert ins.find_git(bash, windows=True) == (root / "cmd" / "git.exe").as_posix()
    (root / "cmd" / "git.exe").unlink()
    assert ins.find_git(bash, windows=True) == (root / "mingw64" / "bin" / "git.exe").as_posix()
    (root / "mingw64" / "bin" / "git.exe").unlink()
    assert ins.find_git(bash, windows=True) == (root / "bin" / "git.exe").as_posix()


@pytest.mark.covers("FR-01.23/AC10")
def test_a_git_shim_or_cmd_on_the_host_path_never_wins_and_a_host_path_without_git_still_finds_it(tmp_path, monkeypatch):
    root = _git_for_windows(tmp_path, "cmd")
    bash = str(root / "usr" / "bin" / "bash.exe")
    monkeypatch.setattr(ins.shutil, "which", lambda _name: str(tmp_path / "shim" / "git.cmd"))
    assert ins.find_git(bash, windows=True) == (root / "cmd" / "git.exe").as_posix()
    monkeypatch.setattr(ins.shutil, "which", lambda _name: None)  # a host PATH without git at all
    assert ins.find_git(bash, windows=True) == (root / "cmd" / "git.exe").as_posix()
    found = ins._system_tool_paths(bash, ins.SYSTEM_TOOLS, windows=True)
    assert found == {t: f"/usr/bin/{t}" for t in ins.SYSTEM_TOOLS}


@pytest.mark.covers("FR-01.23/AC10")
def test_a_missing_git_or_tool_is_named_with_the_place_searched_on_any_host(tmp_path, monkeypatch):
    monkeypatch.setattr(ins.shutil, "which", lambda _name: None)
    root = _git_for_windows(tmp_path, tools=tuple(t for t in ins.SYSTEM_TOOLS if t != "awk"))
    bash = str(root / "usr" / "bin" / "bash.exe")
    with pytest.raises(ins.PrerequisiteMissing, match=r"git is required.*Git for Windows' folders next to"):
        ins.find_git(bash, windows=True)
    assert "awk" not in ins._system_tool_paths(bash, ins.SYSTEM_TOOLS, windows=True)
    with pytest.raises(ins.PrerequisiteMissing, match=r"needs awk, .*not found in .*Git[/\\]usr/bin"):
        ins.build(tmp_path / "m", bash=bash, windows=True)
