"""The panel's routes: GPT through Codex, GLM through OpenRouter; the setup is checked before the first reservation (FR-01.11 AC127)."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

from conversion_panel_helpers import ID, Fake, reply  # noqa: E402
from lib import conversion_gate1_panel as gate  # noqa: E402
from lib import conversion_panel as panel  # noqa: E402
from lib import conversion_panel_auth as auth  # noqa: E402
from lib import conversion_panel_codex as codex  # noqa: E402
from lib import conversion_panel_codex_preflight as pre  # noqa: E402
from lib import conversion_panel_dossier as doss  # noqa: E402
from lib import conversion_panel_voices as voices  # noqa: E402
from lib import external_review_default_legs as legs  # noqa: E402
from lib.external_review_config import load_review_config  # noqa: E402
from test_conversion_panel_cli import T0, flow, grant, project, record, run  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC127")

#: byte for byte what the operator committed for the grade conversion (``.shipwright/planning/campaigns/dfp-grade-t0/panel_authorization.json``)
OPERATOR = """{
  "version": 1,
  "repo": "61d268d302a23a60",
  "external": "yes",
  "routes": {"gpt": ["codex"], "glm": ["openrouter"]},
  "payload_class": "candidate-source-and-acceptance-criteria",
  "call_budget": 2000,
  "expires": "2027-01-06T23:59:59+00:00",
  "confirmed_by": "svroch"
}
"""
CHECKED_IN = ROOT / ".shipwright/planning/campaigns/dfp-grade-t0/panel_authorization.json"


def accepted(tmp_path, text: str):
    root = project(tmp_path, json.loads(text))
    data = json.loads(text)
    when = datetime.fromisoformat(data["expires"]) - timedelta(days=1)
    return auth.authorization(root, f"{T0}/{auth.AUTH_FILE}", identity=data["repo"], now=when)


def test_the_operators_authorization_is_accepted_exactly_as_written(tmp_path):
    got, why = accepted(tmp_path, OPERATOR)
    assert why == "" and got["routes"] == {"gpt": ["codex"], "glm": ["openrouter"]} and got["call_budget"] == 2000


def test_the_checked_in_authorization_is_accepted(tmp_path):
    if not CHECKED_IN.is_file():
        pytest.skip("the grade conversion campaign is over: its authorization is gone")
    assert accepted(tmp_path, CHECKED_IN.read_text(encoding="utf-8"))[1] == ""


@pytest.mark.parametrize("routes", [
    {"gpt": ["openrouter"], "glm": ["openrouter"]}, {"gpt": ["codex", "openrouter"], "glm": ["openrouter"]},
    {"gpt": ["codex"], "glm": ["codex"]}, {"gpt": [], "glm": ["openrouter"]}, {"gpt": [{}], "glm": ["openrouter"]}, {"gpt": "codex", "glm": ["openrouter"]}])
def test_any_other_route_is_refused_and_nothing_is_sent(tmp_path, routes):
    root = project(tmp_path, grant(routes=routes))
    fake = Fake()
    assert run(root, "prepare")[0] == 0
    rc, out, _ = run(root, "external", transport=fake)
    assert rc == 0 and fake.calls == [] and "gpt: codex only" in out


def test_a_setup_problem_stops_before_anything_is_reserved_or_sent(tmp_path):
    root = project(tmp_path, grant())
    fake = Fake()
    fake.preflight = lambda: "the Codex home holds AGENTS.md"
    assert run(root, "prepare")[0] == 0
    before = (root / T0 / "panel.json").read_bytes()
    rc, out, err = run(root, "external", transport=fake)
    assert rc == 2 and fake.calls == [] and "nothing was sent or reserved" in err and "AGENTS.md" in err
    assert not (root / T0 / auth.LEDGER_FILE).exists() and (root / T0 / "panel.json").read_bytes() == before


def test_with_nothing_left_to_ask_a_broken_setup_does_not_stop_the_panel(tmp_path):
    root = project(tmp_path, grant())
    assert flow(root, Fake())[0] == 0
    fake = Fake()
    fake.preflight = lambda: "no login"
    rc, out, _ = run(root, "external", transport=fake, commit_ledger=False)
    assert rc == 0 and fake.calls == [] and "0 external answer(s)" in out


def many(tmp_path, count=5):
    """A record with ``count`` eligible candidates and a ledger, for driving the loop itself."""
    cands = {f"t.py::test_{i}": {"id": f"T-{i:02d}", "dossier": f"{i}" * 64, "eligible": True, "screen": []} for i in range(count)}
    rec = {"candidates": cands, "answers": []}
    by = {t: doss.build(t, "x", {}, []) for t in cands}
    return rec, by, auth.Ledger(tmp_path / "l.json", 100)


def test_a_voice_that_stops_working_stops_the_run_before_the_rest_is_spent(tmp_path):
    rec, by, ledger = many(tmp_path)
    fake = Fake(gpt={"status": "error", "reason": "usage limit", "route": "codex"})
    with pytest.raises(voices.PanelStopped, match="usage limit"):
        panel.external(rec, by, ledger=ledger, transport=fake, authorized={"call_budget": 100}, why="")
    assert [c[0] for c in fake.calls] == ["gpt", "glm", "gpt", "glm", "gpt"]
    assert len(json.loads((tmp_path / "l.json").read_text(encoding="utf-8"))) == 5


def test_a_program_that_keeps_using_tools_stops_the_run_before_the_rest_is_spent(tmp_path):
    rec, by, ledger = many(tmp_path)
    fake = Fake(gpt={"status": "violation", "cause": "tool_use", "reason": "item web_search", "route": "codex"})
    with pytest.raises(voices.PanelStopped, match="web_search"):
        panel.external(rec, by, ledger=ledger, transport=fake, authorized={"call_budget": 100}, why="")
    assert [c[0] for c in fake.calls] == ["gpt", "glm", "gpt", "glm", "gpt"]


def test_a_program_that_changed_stops_the_run_before_the_reservation(tmp_path):
    rec, by, ledger = many(tmp_path)
    fake = Fake()
    fake.recheck = lambda voice: "the Codex program changed" if voice == "gpt" else ""
    with pytest.raises(voices.PanelStopped, match="changed"):
        panel.external(rec, by, ledger=ledger, transport=fake, authorized={"call_budget": 100}, why="")
    assert fake.calls == [] and not (tmp_path / "l.json").exists()


def test_the_command_ends_with_exit_2_when_the_run_is_stopped(tmp_path):
    root = project(tmp_path, grant())
    fake = Fake()
    fake.recheck = lambda voice: "the Codex home now holds AGENTS.md"
    assert run(root, "prepare")[0] == 0
    rc, _, err = run(root, "external", transport=fake, commit_ledger=False)
    assert rc == 2 and "stopped before the next call" in err and fake.calls == []


def test_a_codex_answer_with_tool_use_leaves_the_test_for_later_and_says_why(tmp_path):
    root = project(tmp_path, grant())
    fake = Fake(gpt={"status": "violation", "cause": "tool_use", "reason": "item web_search", "route": "codex", "events": "{}"})
    assert flow(root, fake)[0] == 0
    assert run(root, "finish")[0] == 0
    rec = record(root)
    entry = next(a for a in rec["answers"] if a["voice"] == "gpt")
    assert entry["cause"] == "tool_use" and entry["verdict"] is None and entry["route"] == "codex"
    assert rec["resolved"][ID] == {"id": "T-01", "outcome": "later", "cause": "tool_use", "needs_promise": False}
    assert "thrown away" in "\n".join(gate.section(rec, True))
    raw = [json.loads(x) for x in (root / ".shipwright/panel-raw/raw_hashes.jsonl").read_text(encoding="utf-8").splitlines()]
    assert next(x for x in raw if x["voice"] == "gpt")["why"] == "item web_search"


def test_a_unanimous_remove_through_codex_and_openrouter(tmp_path):
    root = project(tmp_path, grant())
    fake = Fake(gpt={**reply(), "route": "codex", "model": "gpt-6.2-sol"})
    assert flow(root, fake)[0] == 0 and run(root, "finish")[0] == 0
    assert record(root)["resolved"][ID]["outcome"] == "remove" and run(root, "check")[0] == 0


@pytest.fixture
def transport(monkeypatch):
    """The default transport with every outward step replaced."""
    sent = []
    monkeypatch.setattr("lib.env.load_shipwright_env", lambda *a, **k: None)   # never load the machine's real env files into the test process
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    monkeypatch.setattr(legs, "review_openrouter", lambda *a, **k: sent.append(("openrouter", a[5])) or {"status": "error", "reason": "x"})
    monkeypatch.setattr(legs, "review_codex", lambda *a, **k: pytest.fail("the code-review Codex leg has tools and is never used by the panel"))
    monkeypatch.setattr(pre, "prepare", lambda model: ({"model": model}, ""))
    monkeypatch.setattr(codex, "ask", lambda ready, system, user, *, model: sent.append(("codex", model)) or {"status": "error", "route": "codex", "model": model})
    return voices.default_transport(load_review_config(), {"gpt": ["codex"], "glm": ["openrouter"]}), sent


def test_the_default_transport_sends_gpt_through_codex_only_and_glm_through_openrouter(transport):
    send, sent = transport
    assert send.preflight() == ""
    assert send("gpt", "s", "u")["route"] == "codex" and send("glm", "s", "u")["route"] == "openrouter"
    assert sent == [("codex", "gpt-6.2-sol"), ("openrouter", "glm")]   # one reservation, one run
    assert voices.MODEL_OK["gpt"].match("gpt-6.2-sol") and not voices.MODEL_OK["gpt"].match("codex")


def test_the_preflight_of_the_default_transport_names_a_missing_key_or_a_codex_problem(monkeypatch):
    monkeypatch.setattr("lib.env.load_shipwright_env", lambda *a, **k: None)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(pre, "prepare", lambda model: (None, "no login"))
    config = load_review_config()
    send = voices.default_transport(config, {"gpt": ["codex"], "glm": ["openrouter"]})
    assert "OPENROUTER_API_KEY" in send.preflight()
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    assert send.preflight() == "no login"
    assert send("gpt", "s", "u") == {"status": "skipped", "reason": "no login", "route": "codex", "model": "gpt-6.2-sol"}


def test_a_model_id_that_is_not_gpt_is_refused_before_anything_is_paid(monkeypatch):
    monkeypatch.setattr("lib.env.load_shipwright_env", lambda *a, **k: None)
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    monkeypatch.setattr(voices, "_model", lambda *a: "openai/gpt-6.2-sol")
    monkeypatch.setattr(pre, "prepare", lambda model: pytest.fail("a bad id needs no check of the program"))
    assert "no GPT model" in voices.default_transport({}, {"gpt": ["codex"], "glm": ["openrouter"]}).preflight()


def test_a_gpt_voice_the_authorization_does_not_route_through_codex_is_not_asked(monkeypatch):
    monkeypatch.setattr(pre, "prepare", lambda model: pytest.fail("not routed"))
    send = voices.default_transport(load_review_config(), {"gpt": ["openrouter"], "glm": ["openrouter"]})
    assert send("gpt", "s", "u")["status"] == "skipped"
