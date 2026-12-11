"""Before GPT is asked: the panel shows that the Codex program gets no tool and adds nothing, else it refuses (FR-01.27 AC127). Fake program only."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from lib import conversion_panel_codex as codex  # noqa: E402
from lib import conversion_panel_codex_preflight as pre  # noqa: E402
from lib import external_review_default_legs as legs  # noqa: E402

MODEL = "gpt-6.2-sol"
ENTRY = {"slug": MODEL, "shell_type": "unified_exec", "experimental_supported_tools": ["clock"], "base_instructions": "You are an agent", "tool_mode": "code_mode_only",
         "apply_patch_tool_type": "freeform", "context_window": 1}
INERT = {"type": "additional_tools", "tools": [{"name": "functions", "tools": [{"name": "request_user_input"}]}]}


def message(role: str, text: str) -> dict:
    return {"type": "message", "role": role, "content": [{"type": "input_text", "text": text}]}


GOOD = [INERT, message("developer", pre.BASE_INSTRUCTIONS), message("user", "panel preflight probe")]


class Program:
    """Stands in for the ``codex`` binary of the preflight."""

    def __init__(self, rendered=GOOD, models=None, version="codex-cli 9.9.9", fail=""):
        self.rendered, self.models, self.version, self.fail, self.calls = rendered, {"models": [ENTRY]} if models is None else models, version, fail, []

    def __call__(self, argv, **kw):
        self.calls.append((argv, kw))
        what = "--version" if argv[1] == "--version" else argv[2]
        if what == self.fail:
            return subprocess.CompletedProcess(argv, 2, "", "bad")
        out = {"--version": self.version, "models": "WARNING: x\n" + json.dumps(self.models), "prompt-input": json.dumps(self.rendered)}[what]
        return subprocess.CompletedProcess(argv, 0, out, "")


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(legs, "_resolve_codex_binary", lambda: "codex-bin")
    monkeypatch.setattr(legs, "is_codex_available", lambda *, env=None: (True, ""))
    path = tmp_path / "home"
    path.mkdir()
    return path


def prepare(home, program):
    return pre.prepare(MODEL, run=program, environ={pre.HOME_VAR: str(home), "CODEX_HOME": "another"})


@pytest.mark.covers("FR-01.27/AC127")
def test_a_locked_down_program_is_ready_and_the_catalog_is_cut_to_text(home):
    program = Program()
    ready, why = prepare(home, program)
    assert why == "" and ready["home"] == home.resolve() and ready["version"] == "codex-cli 9.9.9"
    (entry,) = ready["catalog"]["models"]
    assert entry["shell_type"] == "disabled" and entry["experimental_supported_tools"] == [] and entry["tool_mode"] == "direct" and entry["apply_patch_tool_type"] is None
    assert entry["base_instructions"] == pre.BASE_INSTRUCTIONS and entry["context_window"] == 1


@pytest.mark.covers("FR-01.27/AC127")
def test_the_check_runs_with_the_same_settings_as_the_call_and_in_an_empty_home(home):
    program = Program()
    prepare(home, program)
    (rendered_argv, kw), (again, live) = [(a, k) for a, k in program.calls if "prompt-input" in a]
    assert again == rendered_argv and Path(live["env"]["CODEX_HOME"]) == home.resolve()
    catalog = next(a.split("=", 1)[1] for a in rendered_argv if a.startswith("model_catalog_json="))
    checked = pre.settings(Path(catalog))
    call = codex.argv_for("codex-bin", MODEL, Path("work"), Path(catalog))
    for argv in (rendered_argv, call):
        assert [argv[i:i + 2] for i in range(len(argv) - 1) if argv[i] in ("--disable", "-c") and argv[i + 1] in checked] == [checked[i:i + 2] for i in range(0, len(checked), 2)]
    assert Path(kw["env"]["CODEX_HOME"]) != home and "OPENROUTER_API_KEY" not in kw["env"]


@pytest.mark.covers("FR-01.27/AC127")
@pytest.mark.parametrize("rendered, word", [
    ([{"type": "additional_tools", "tools": [{"name": "functions", "tools": [{"name": "exec"}]}]}, *GOOD[1:]], "functions.exec"),
    ([{"type": "additional_tools", "tools": [{"name": "collaboration", "tools": [{"name": "spawn_agent"}]}]}, *GOOD[1:]], "spawn_agent"),
    ([*GOOD, message("user", "# AGENTS.md instructions")], "context of its own"),
    ([INERT, message("developer", "You are Codex"), GOOD[2]], "context of its own"),
    ([*GOOD, {"type": "something_new"}], "something_new"),
    ("not a list", "cannot be read"),
])
def test_a_tool_or_added_context_refuses(home, rendered, word):
    ready, why = prepare(home, Program(rendered=rendered))
    assert ready is None and word in why and "9.9.9" in why


@pytest.mark.covers("FR-01.27/AC127")
@pytest.mark.parametrize("program", [
    Program(models={"models": [{**ENTRY, "slug": "other"}]}), Program(models={"models": [{"slug": MODEL}]}), Program(models=[]),
    Program(fail="models"), Program(fail="prompt-input"), Program(fail="--version"),
])
def test_an_unknown_or_failing_program_refuses(home, program):
    ready, why = prepare(home, program)
    assert ready is None and why


@pytest.mark.covers("FR-01.27/AC127")
@pytest.mark.parametrize("name", ["AGENTS.md", "AGENTS.override.md"])
def test_global_instructions_refuse_and_nothing_is_run(home, name):
    (home / name).write_text("my private notes", encoding="utf-8")
    program = Program()
    ready, why = prepare(home, program)
    assert ready is None and name in why and pre.HOME_VAR in why and "private notes" not in why and program.calls == []


@pytest.mark.covers("FR-01.27/AC127")
def test_missing_program_missing_home_and_no_login_refuse(home, tmp_path, monkeypatch):
    assert "does not exist" in pre.prepare(MODEL, run=Program(), environ={pre.HOME_VAR: str(tmp_path / "nowhere")})[1]
    monkeypatch.setattr(legs, "is_codex_available", lambda *, env=None: (False, "codex CLI is not authenticated"))
    assert "not authenticated" in prepare(home, Program())[1]
    monkeypatch.setattr(legs, "_resolve_codex_binary", lambda: None)
    assert "not installed" in prepare(home, Program())[1]


@pytest.mark.covers("FR-01.27/AC127")
def test_a_home_whose_own_content_adds_a_tool_refuses_although_the_empty_one_is_clean(home):
    class Leaky(Program):
        def __call__(self, argv, **kw):
            done = super().__call__(argv, **kw)
            if "prompt-input" in argv and Path(kw["env"]["CODEX_HOME"]) == home.resolve():
                return subprocess.CompletedProcess(argv, 0, json.dumps([*GOOD, message("developer", "a skill of this home")]), "")
            return done

    ready, why = prepare(home, Leaky())
    assert ready is None and "context of its own" in why


@pytest.mark.covers("FR-01.27/AC127")
def test_a_relative_codex_home_is_made_absolute(home, monkeypatch):
    monkeypatch.chdir(home.parent)
    ready, why = pre.prepare(MODEL, run=Program(), environ={pre.HOME_VAR: home.name})
    assert why == "" and ready["home"].is_absolute() and ready["home"] == home.resolve()


@pytest.mark.covers("FR-01.27/AC127")
def test_every_codex_call_goes_through_the_launcher_that_kills_the_whole_tree():
    for fn in (pre.prepare, pre.version_of, codex.ask):
        assert (fn.__kwdefaults__ or {}).get("run", (fn.__defaults__ or [None])[-1]) is pre.run_tree


@pytest.mark.covers("FR-01.27/AC127")
def test_the_launcher_ends_a_hung_program_and_its_child(tmp_path):
    child = "import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); time.sleep(60)"
    started = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        pre.run_tree([sys.executable, "-c", child], input="", timeout=2, env=dict(os.environ), cwd=tmp_path)
    assert time.monotonic() - started < 30   # the grandchild holds the pipes: without the tree kill this waits the full minute


# bound to no criterion: it is skipped where Codex is not asked for, and a skipped test is no proof
@pytest.mark.skipif(os.environ.get("SHIPWRIGHT_PANEL_CODEX_LIVE") != "1", reason="opt-in: runs the installed Codex program (locally, no model call, no login)")
def test_the_installed_codex_program_is_locked_down_by_these_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(legs, "is_codex_available", lambda *, env=None: (True, ""))
    ready, why = pre.prepare(MODEL, environ={pre.HOME_VAR: str(tmp_path)})
    assert ready, why


@pytest.mark.covers("FR-01.27/AC127")
def test_a_program_that_changed_since_the_check_is_not_asked(home, monkeypatch):
    monkeypatch.setattr(pre, "version_of", lambda *a, **k: "codex-cli 10.0.0")
    reply = codex.ask({"binary": "codex-bin", "home": home, "catalog": {}, "version": "codex-cli 9.9.9"}, "s", "u", model=MODEL,
                      run=lambda *a, **k: pytest.fail("a changed program must not run"))
    assert reply["status"] == "skipped" and "changed" in reply["reason"]
