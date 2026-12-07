"""The GPT voice of the conversion panel through a locked-down ``codex exec``: the event check, the command line, one call (FR-01.11 AC122).

The Codex program is always a fake (a stand-in for ``subprocess.run`` and recorded event lines); no provider is ever called.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from lib import conversion_panel_codex as codex  # noqa: E402
from lib import conversion_panel_codex_events as events  # noqa: E402

VERDICT = '{"disposition": "remove", "reason": "r", "needs_promise": false}'
OK = [{"type": "thread.started", "thread_id": "t"}, {"type": "turn.started"},
      {"type": "item.completed", "item": {"id": "item_0", "type": "reasoning", "text": "hm"}},
      {"type": "item.completed", "item": {"id": "item_1", "type": "agent_message", "text": VERDICT}},
      {"type": "turn.completed", "usage": {}}]


def stream(rows=OK) -> str:
    return "".join(json.dumps(r) + "\n" for r in rows)


def item(kind: str, event: str = "item.completed") -> dict:
    return {"type": event, "item": {"id": "x", "type": kind}}


@pytest.mark.covers("FR-01.11/AC122")
def test_a_stream_of_text_only_gives_the_last_message():
    answer = events.parse_events(stream([*OK[:2], item("agent_message") | {"item": {"type": "agent_message", "text": "thinking aloud"}}, *OK[2:]]))
    assert answer == (VERDICT, "", "")


@pytest.mark.covers("FR-01.11/AC122")
@pytest.mark.parametrize("kind", ["command_execution", "mcp_tool_call", "web_search", "file_change", "collab_tool_call", "todo_list", "spawned_agent", "something_new"])
@pytest.mark.parametrize("event", ["item.started", "item.updated", "item.completed"])
def test_any_other_item_throws_the_answer_away(kind, event):
    text, cause, why = events.parse_events(stream([*OK[:2], item(kind, event), *OK[2:]]))
    assert (text, cause) == ("", "tool_use") and kind in why


@pytest.mark.covers("FR-01.11/AC122")
@pytest.mark.parametrize("raw, cause", [
    (stream() + "not json\n", "error"),
    (stream([*OK, {"type": "tool.called"}]), "tool_use"),
    (stream(OK[:-1]), "error"),                                              # no completed turn
    (stream([*OK, OK[-1]]), "error"),                                        # two completed turns
    (stream([*OK[:-1], {"type": "turn.failed", "error": {"message": "m"}}]), "error"),
    (stream([OK[0], OK[1], OK[-1]]), "error"),                               # no message
    (stream([[1]]), "error"),
    (stream([*OK[:2], {"type": "item.completed", "item": "text"}, OK[-1]]), "error"),
    ("", "error"),
])
def test_an_unreadable_or_unfinished_stream_gives_no_answer(raw, cause):
    text, got, why = events.parse_events(raw)
    assert text == "" and got == cause and why


@pytest.mark.covers("FR-01.11/AC122")
def test_a_reconnect_notice_does_not_spoil_a_finished_turn():
    assert events.parse_events(stream([*OK[:2], {"type": "error", "message": "Reconnecting... 1/5"}, *OK[2:]]))[0] == VERDICT


class FakeCodex:
    """Stands in for ``subprocess.run`` of ``codex exec`` and keeps what it was handed."""

    def __init__(self, stdout=None, returncode=0, raises=None):
        self.stdout, self.returncode, self.raises, self.seen = stream() if stdout is None else stdout, returncode, raises, {}

    def __call__(self, argv, **kw):
        work = Path(argv[argv.index("--cd") + 1])
        catalog = next(a.split("=", 1)[1] for a in argv if a.startswith("model_catalog_json="))
        self.seen = {"argv": argv, "work": work, "work_listing": list(work.iterdir()), "catalog": json.loads(Path(catalog).read_text(encoding="utf-8")),
                     "catalog_inside_work": Path(catalog).parent == work, **kw}
        if self.raises:
            raise self.raises
        return subprocess.CompletedProcess(argv, self.returncode, self.stdout, "boom\nlast line")


READY = {"binary": "codex-bin", "home": Path("panel-home"), "catalog": {"models": [{"slug": "gpt-6.2-sol"}]}}


def call(fake, **kw):
    return codex.ask(READY, "SYSTEM", "USER", model="gpt-6.2-sol", run=fake, **kw)


@pytest.mark.covers("FR-01.11/AC122")
def test_the_command_line_locks_the_program_down_and_the_prompt_goes_in_on_stdin(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "must-not-travel")
    monkeypatch.setenv("CODEX_HOME", "ambient-home")
    fake = FakeCodex()
    reply = call(fake)
    assert reply["status"] == "success" and reply["feedback"] == VERDICT and reply["route"] == "codex" and reply["model"] == "gpt-6.2-sol"
    argv = fake.seen["argv"]
    assert argv[:2] == ["codex-bin", "exec"]
    for flag in ("--json", "--strict-config", "--ignore-user-config", "--ignore-rules", "--ephemeral", "--skip-git-repo-check"):
        assert flag in argv
    assert argv[argv.index("--sandbox") + 1] == "read-only" and argv[argv.index("-m") + 1] == "gpt-6.2-sol"
    off = {argv[i + 1] for i, a in enumerate(argv) if a == "--disable"}
    assert off >= {"shell_tool", "unified_exec", "view_image", "apps", "plugins", "browser_use", "browser_use_external", "computer_use",
                   "image_generation", "multi_agent", "in_app_browser", "sleep_tool", "tool_suggest", "hooks", "memories"}
    config = {argv[i + 1] for i, a in enumerate(argv) if a == "-c"}
    assert config >= {"web_search=disabled", "agents.enabled=false", "include_environment_context=false", "project_doc_max_bytes=0"}
    assert fake.seen["work_listing"] == [] and not fake.seen["catalog_inside_work"] and fake.seen["catalog"] == READY["catalog"]
    assert fake.seen["cwd"] == fake.seen["work"] and not fake.seen["work"].exists()     # a fresh directory, removed afterwards
    assert "USER" in fake.seen["input"] and "SYSTEM" in fake.seen["input"] and "Do not call any tool" in fake.seen["input"]
    assert all("USER" not in a and "SYSTEM" not in a for a in argv)
    env = fake.seen["env"]
    assert "OPENROUTER_API_KEY" not in env and env["CODEX_HOME"] == "panel-home"


@pytest.mark.covers("FR-01.11/AC122")
@pytest.mark.parametrize("fake, cause", [
    (FakeCodex(stdout=stream([*OK[:2], item("command_execution"), *OK[2:]])), "tool_use"),
    (FakeCodex(returncode=1), "error"),
    (FakeCodex(raises=subprocess.TimeoutExpired("codex", 1)), "error"),
    (FakeCodex(raises=OSError("no")), "error"),
])
def test_a_violation_or_a_failure_gives_a_cause_and_a_reason_and_no_text(fake, cause):
    reply = call(fake)
    assert reply["status"] != "success" and not reply.get("feedback") and reply["cause"] == cause and reply["reason"]


@pytest.mark.covers("FR-01.11/AC122")
def test_the_global_instructions_that_appear_after_the_preflight_stop_the_call(tmp_path):
    fake = FakeCodex()
    (tmp_path / "AGENTS.md").write_text("read my notes", encoding="utf-8")
    reply = codex.ask({**READY, "home": tmp_path}, "s", "u", model="gpt-6.2-sol", run=fake)
    assert reply["status"] == "skipped" and not fake.seen


@pytest.mark.covers("FR-01.11/AC122")
def test_an_error_item_gives_no_verdict_and_is_not_called_tool_use():
    lines = [{"type": "turn.started"}, {"type": "item.completed", "item": {"type": "error", "message": "a notice"}},
             {"type": "item.completed", "item": {"type": "agent_message", "text": "{}"}}, {"type": "turn.completed"}]
    answer, cause, why = events.parse_events("\n".join(json.dumps(x) for x in lines))
    assert (answer, cause) == ("", "error") and "error item" in why
