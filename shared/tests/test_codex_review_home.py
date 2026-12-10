"""The Codex review leg runs in the panel's separate empty Codex home and refuses one holding a global instruction file
(FR-01.11.AC158): resolution order, the refusal, the unchanged default and the environment of the spawned command."""

import subprocess
import sys
from pathlib import Path

import pytest

_LIB_DIR = Path(__file__).resolve().parents[1] / "scripts" / "lib"
if str(_LIB_DIR) not in sys.path:
    sys.path.insert(0, str(_LIB_DIR))

import cmd_resolver  # noqa: E402
import codex_review_home as home_mod  # noqa: E402
import external_review_default_legs as legs  # noqa: E402

_CONFIG = {"models": {"codex": "gpt-6.2-sol"}, "codex": {"max_retries": 0}}
pytestmark = pytest.mark.covers("FR-01.11/AC158")


def _fake_home(monkeypatch, tmp_path):
    """HOME is tmp_path (the autouse fixture already points it somewhere empty; this names it)."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    for key in (home_mod.HOME_VAR, "CODEX_HOME"):
        monkeypatch.delenv(key, raising=False)
    return tmp_path


def test_panel_home_variable_wins_over_codex_home_and_panel_dir(monkeypatch, tmp_path):
    _fake_home(monkeypatch, tmp_path)
    (tmp_path / ".codex-panel").mkdir()
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "other"))
    monkeypatch.setenv(home_mod.HOME_VAR, str(tmp_path / "named"))
    assert home_mod.codex_home() == (tmp_path / "named").resolve()


def test_codex_home_variable_wins_over_the_panel_dir(monkeypatch, tmp_path):
    _fake_home(monkeypatch, tmp_path)
    (tmp_path / ".codex-panel").mkdir()
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "other"))
    assert home_mod.codex_home() == (tmp_path / "other").resolve()


def test_the_panel_dir_is_used_only_when_it_exists(monkeypatch, tmp_path):
    _fake_home(monkeypatch, tmp_path)
    assert home_mod.codex_home() == (tmp_path / ".codex").resolve()
    (tmp_path / ".codex-panel").mkdir()
    assert home_mod.codex_home() == (tmp_path / ".codex-panel").resolve()


@pytest.mark.parametrize("name", ["AGENTS.md", "AGENTS.override.md"])
def test_a_home_with_a_global_instruction_file_is_refused_with_cause_and_fix(monkeypatch, tmp_path, name):
    _fake_home(monkeypatch, tmp_path)
    (tmp_path / ".codex").mkdir()
    (tmp_path / ".codex" / name).write_text("private notes", encoding="utf-8")
    monkeypatch.setattr(cmd_resolver.shutil, "which", lambda _n: "/usr/bin/codex")
    ran = []
    monkeypatch.setattr(legs.subprocess, "run", lambda *a, **k: ran.append(a) or pytest.fail("codex must not run"))
    available, reason = legs.is_codex_available()
    assert available is False and name in reason and "separate empty home" in reason and home_mod.HOME_VAR in reason
    assert "private notes" not in reason and ran == []
    result = legs.review_codex("p", "s", {})
    assert result["status"] == "error" and result["via"] == "codex" and name in result["reason"]


def test_an_empty_instruction_file_does_not_refuse(monkeypatch, tmp_path):
    _fake_home(monkeypatch, tmp_path)
    (tmp_path / ".codex").mkdir()
    (tmp_path / ".codex" / "AGENTS.md").write_text("  \n", encoding="utf-8")
    assert home_mod.refusal(tmp_path / ".codex") == ""


def test_a_refused_home_sends_the_route_down_the_existing_fallback_chain(monkeypatch, tmp_path):
    _fake_home(monkeypatch, tmp_path)
    (tmp_path / ".codex").mkdir()
    (tmp_path / ".codex" / "AGENTS.md").write_text("private notes", encoding="utf-8")
    monkeypatch.setattr(cmd_resolver.shutil, "which", lambda _n: "/usr/bin/codex")
    route, note = legs.resolve_openai_route(
        {"external_review": {"gpt_leg": {"provider": "codex"}}}, has_openrouter_key=True, has_openai_key=False)
    assert route == "openrouter" and "AGENTS.md" in note


def test_without_a_private_file_the_default_home_is_used_unchanged(monkeypatch, tmp_path):
    _fake_home(monkeypatch, tmp_path)
    monkeypatch.setattr(cmd_resolver.shutil, "which", lambda _n: "/usr/bin/codex")
    seen = []
    monkeypatch.setattr(legs.subprocess, "run", lambda argv, **k: seen.append(k["env"]) or subprocess.CompletedProcess(argv, 0, "", ""))
    assert legs.is_codex_available() == (True, "")
    assert Path(seen[0]["CODEX_HOME"]) == (tmp_path / ".codex").resolve()


def test_the_spawned_exec_carries_the_chosen_home_and_keeps_the_ambient_environment(monkeypatch, tmp_path):
    _fake_home(monkeypatch, tmp_path)
    chosen = tmp_path / "panel-home"
    chosen.mkdir()
    monkeypatch.setenv(home_mod.HOME_VAR, str(chosen))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "ambient-codex-home"))
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:3128")
    monkeypatch.setenv("SSL_CERT_FILE", "ca.pem")
    monkeypatch.setattr(cmd_resolver.shutil, "which", lambda _n: "/usr/bin/codex")
    calls = []

    def _run(argv, input=None, **kw):  # noqa: A002
        calls.append((argv, kw["env"]))
        if "exec" in argv:
            Path(argv[argv.index("-o") + 1]).write_text("SHIPWRIGHT_VERDICT: approve", encoding="utf-8")
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(legs.subprocess, "run", _run)
    result = legs.review_codex("prompt", "system", _CONFIG)
    assert result["status"] == "success", result
    assert [("exec" in argv) for argv, _ in calls] == [False, True]   # login status, then exec
    for _argv, env in calls:   # both the login probe and the exec run in the chosen home, everything else as before
        assert Path(env["CODEX_HOME"]) == chosen.resolve()
        assert env["HTTPS_PROXY"] == "http://proxy.invalid:3128" and env["SSL_CERT_FILE"] == "ca.pem"


def test_the_panel_and_the_review_leg_share_one_resolver(monkeypatch):
    monkeypatch.syspath_prepend(str(_LIB_DIR.parent))
    from lib import codex_review_home as packaged
    from lib import conversion_panel_codex_preflight as pre
    assert pre.codex_home is packaged.codex_home and pre.HOME_VAR == packaged.HOME_VAR == home_mod.HOME_VAR


def test_an_unreadable_instruction_file_counts_as_present(monkeypatch, tmp_path):
    (tmp_path / "AGENTS.md").mkdir()   # read_bytes() raises on a directory: fail closed, never send it along
    assert home_mod.global_instructions(tmp_path) == "AGENTS.md" and home_mod.refusal(tmp_path)


def test_a_named_home_that_does_not_exist_is_reported_as_such(monkeypatch, tmp_path):
    _fake_home(monkeypatch, tmp_path)
    monkeypatch.setenv(home_mod.HOME_VAR, str(tmp_path / "typo"))
    monkeypatch.setattr(cmd_resolver.shutil, "which", lambda _n: "/usr/bin/codex")
    monkeypatch.setattr(legs.subprocess, "run", lambda *a, **k: pytest.fail("codex must not run"))
    available, reason = legs.is_codex_available()
    assert available is False and "does not exist" in reason and home_mod.HOME_VAR in reason


def test_an_unresolvable_home_makes_the_leg_unavailable_instead_of_raising(monkeypatch, tmp_path):
    _fake_home(monkeypatch, tmp_path)
    monkeypatch.setattr(cmd_resolver.shutil, "which", lambda _n: "/usr/bin/codex")

    def _no_home():
        raise RuntimeError("no home directory")

    monkeypatch.setattr(home_mod.Path, "home", staticmethod(_no_home))
    available, reason = legs.is_codex_available()
    assert available is False and "cannot be resolved" in reason
