"""The setup check's verdict and the installer's closing step (FR-01.23 AC05-AC07).

``verify-setup.sh`` is run for real under ``bash``, from a temporary copy of the
repository layout with one valid plugin, on a PATH that holds only stub tools and
wrappers for the plain shell utilities the script itself needs. The verdict then
depends on nothing the test machine has installed (no host ``claude``, ``uv``,
``git``, ``gh`` or ``node`` can be found). The installer's closing step is pinned
on its source, as ``test_installer_shell_scripts.py`` does for the other promises.
"""

from __future__ import annotations

import functools
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))

from test_hygiene import skip_or_fail_on_missing_binary  # noqa: E402

VERIFY_SH = REPO_ROOT / "scripts" / "verify-setup.sh"
INSTALL_SH = REPO_ROOT / "scripts" / "install.sh"
_STUBS = {
    "claude": "echo 2.0.0",
    "python3": "echo Python 3.12.0",
    "uv": "echo uv 0.9.0",
    "git": "echo git version 2.45.0",
}
#: plain utilities verify-setup.sh and the stubs call; wrapped so nothing else leaks in
_UTILS = ("awk", "cut", "wc", "tr", "ls", "head", "basename", "dirname", "grep", "sed", "cat")


@functools.lru_cache(maxsize=1)
def _host_tools() -> tuple[str, str, dict[str, str]]:
    """Resolve bash and every utility path once per module, in ONE bash spawn."""
    skip_or_fail_on_missing_binary("bash", "bash ships on every CI runner; install Git Bash locally")
    bash = shutil.which("bash")
    names = ("bash", *_UTILS)
    res = subprocess.run([bash, "-c", "for n in " + " ".join(names) + '; do command -v "$n" || echo MISSING; done'],
                         capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
    paths = res.stdout.decode("utf-8", errors="replace").split()
    assert len(paths) == len(names) and "MISSING" not in paths, f"a needed tool is missing: {paths}"
    found = dict(zip(names, paths))
    return bash, found["bash"], {n: found[n] for n in _UTILS}


def _run_check(tmp_path: Path, tools: tuple[str, ...], python: str = "3.12.0",
               broken_plugin: bool = False) -> tuple[int, str]:
    bash, shebang, utils = _host_tools()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, found in utils.items():
        _write_exec(bin_dir / name, f'exec "{found}" "$@"', shebang)
    for name in tools:
        _write_exec(bin_dir / name, _STUBS[name].replace("3.12.0", python), shebang)
    repo = tmp_path / "repo"
    (repo / "scripts").mkdir(parents=True)
    script = repo / "scripts" / "verify-setup.sh"
    script.write_bytes(VERIFY_SH.read_bytes())
    manifest = repo / "plugins" / "shipwright-run" / ".claude-plugin"
    manifest.mkdir(parents=True)
    (manifest / "plugin.json").write_text("{}", encoding="utf-8")
    if broken_plugin:
        (repo / "plugins" / "shipwright-broken").mkdir()
    work = tmp_path / "project"
    work.mkdir()
    env = {k: v for k, v in os.environ.items()
           if k not in ("OPENROUTER_API_KEY", "OPENAI_API_KEY", "JELASTIC_TOKEN", "SUPABASE_ACCESS_TOKEN",
                        "BASH_ENV", "ENV") and not k.startswith("BASH_FUNC_")}
    env["PATH"] = bin_dir.as_posix()
    res = subprocess.run([bash, script.as_posix()], cwd=work, env=env, capture_output=True,
                         timeout=120, stdin=subprocess.DEVNULL)
    return res.returncode, (res.stdout + res.stderr).decode("utf-8", errors="replace")


def _write_exec(path: Path, body: str, shebang: str) -> None:
    path.write_text(f"#!{shebang}\n{body}\n", encoding="utf-8", newline="\n")
    path.chmod(0o755)


@pytest.mark.covers("FR-01.23/AC06", "FR-01.23/AC07")
def test_ready_when_required_tools_are_present_and_optional_ones_are_not_needed(tmp_path):
    code, out = _run_check(tmp_path, ("claude", "python3", "uv", "git"))
    assert code == 0, out
    assert "Ready to go" in out
    # optional tools and keys are shown as a warning or as skipped, never as an error
    assert "[??] GitHub CLI: not found (optional" in out
    assert "[--] Node.js: not found" in out
    assert "[--] External review: no API keys set" in out
    assert "[--] JELASTIC_TOKEN: not set" in out
    assert "[--] SUPABASE_ACCESS_TOKEN: not set" in out


@pytest.mark.covers("FR-01.23/AC06")
def test_fails_with_the_number_of_missing_required_tools(tmp_path):
    code, out = _run_check(tmp_path, ("python3", "git"))
    assert code == 2, out
    assert "2 error(s) found" in out
    assert "[!!] Claude Code: not found" in out
    assert "[!!] uv: not found" in out


@pytest.mark.covers("FR-01.23/AC06")
def test_python_older_than_3_11_is_an_error(tmp_path):
    code, out = _run_check(tmp_path, ("claude", "python3", "uv", "git"), python="3.10.0")
    assert code == 1, out
    assert "[!!] Python: 3.10.0 (need 3.11+)" in out


@pytest.mark.covers("FR-01.23/AC06")
def test_a_plugin_without_its_manifest_is_an_error(tmp_path):
    code, out = _run_check(tmp_path, ("claude", "python3", "uv", "git"), broken_plugin=True)
    assert code == 1, out
    assert "[!!] shipwright-broken (missing plugin.json)" in out


@pytest.mark.covers("FR-01.23/AC05")
def test_installer_ends_by_running_the_check_without_aborting_on_red():
    src = INSTALL_SH.read_text(encoding="utf-8")
    assert 'bash "$REPO_ROOT/scripts/verify-setup.sh" || true' in src
    assert "Reload your shell:" in src
    assert re.search(r"Then run:\s+shipwright", src)
