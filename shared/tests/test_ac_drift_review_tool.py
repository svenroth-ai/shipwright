"""The drift reviewer tool (intent pyramid U3b): routing, the dry run, the triage card, the exit codes. A stub plays the model.

Runs in process on the U3a fixtures (the tool then loads nothing from the compliance plugin, so no foreign ``scripts`` package leaks in).
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.covers("FR-01.10")  # advisory drift information; no AC is claimed

_SHARED = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_SHARED / "scripts"))
from lib import ac_drift_review as rv  # noqa: E402
from lib import ac_drift_review_model as rm  # noqa: E402
from triage import read_all_items  # noqa: E402

_spec = importlib.util.spec_from_file_location("ac_drift_review_tool", _SHARED / "scripts" / "tools" / "ac_drift_review.py")
tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tool)

FIX = _SHARED / "scripts" / "tests" / "fixtures" / "ac_drift"
SUMMARY = "The criteria require ordered delivery phases and, as a second subject, stack profile rules."
DRIFT = {"verdict": "drift", "kind": "other_cap", "cap": "CAP-06", "non_goal": None, "theme": "profile rules", "reason": "Profile rules fit CAP-06."}


@pytest.fixture
def project(tmp_path: Path) -> Path:
    (tmp_path / "shipwright_run_config.json").write_text("{}", encoding="utf-8")  # the marker of a Shipwright project
    return tmp_path


def _model(monkeypatch, *answers):
    queue = list(answers)

    def make(_instructions, *a, **k):
        def run(user):
            item = queue.pop(0)
            if isinstance(item, Exception):
                raise item
            return {"text": json.dumps(item), "meta": {"cost_usd": 0.01}}
        return run
    monkeypatch.setattr(rm, "make_runner", make)
    return queue


def _args(project: Path, *extra: str) -> list[str]:
    return ["--project-root", str(project), "--catalog-file", str(FIX / "shipwright_catalog.md"), "--intent-json", str(FIX / "intent_fixture.json"),
            "--intent-key", "shipwright_catalog", *extra]


def test_by_default_only_the_requirement_the_code_routes_is_reviewed(project, monkeypatch, capsys):
    queue = _model(monkeypatch, {"summary": SUMMARY}, DRIFT)
    assert tool.main(_args(project, "--evidence", str(project / "ev.json"))) == 0
    assert capsys.readouterr().out.startswith("FR-01.01: checked drift [other_cap] profile rules (card: would be written)")
    assert queue == []                                           # exactly two calls: FR-01.01 is the only routed requirement
    evidence = json.loads((project / "ev.json").read_text(encoding="utf-8"))["results"][0]
    assert evidence["routed_by_code"] is True and len(evidence["flagged"]) >= 6 and len(evidence["trace"]) == 2
    assert not read_all_items(project)                           # without --emit-triage nothing is written to triage


def test_emit_triage_writes_one_card_and_a_second_run_adds_none(project, monkeypatch, capsys):
    _model(monkeypatch, {"summary": SUMMARY}, DRIFT, {"summary": SUMMARY}, DRIFT)
    assert tool.main(_args(project, "--emit-triage", "--json")) == 0
    first = json.loads(capsys.readouterr().out)
    assert first["card"].startswith("new:")
    items = read_all_items(project)
    assert len(items) == 1 and items[0]["source"] == "drift" and items[0]["dedupKey"] == "drift:FR-01.01:ac-theme" and "profile rules" in items[0]["title"]
    assert tool.main(_args(project, "--emit-triage", "--json")) == 0
    assert json.loads(capsys.readouterr().out)["card"] == "duplicate" and len(read_all_items(project)) == 1


def test_a_named_requirement_is_reviewed_even_when_the_code_did_not_route_it(project, monkeypatch, capsys):
    fine = {"verdict": "consistent", "kind": None, "cap": None, "non_goal": None, "theme": "", "reason": "On topic."}
    _model(monkeypatch, {"summary": SUMMARY}, fine)
    assert tool.main(_args(project, "--fr", "FR-01.03", "--emit-triage", "--json")) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "consistent" and out["routed_by_code"] is False and out["card"] == "none" and not read_all_items(project)


def test_a_model_that_cannot_answer_is_exit_1_with_the_reason_and_no_card(project, monkeypatch, capsys):
    _model(monkeypatch, *[rv.ModelCallError("claude CLI exited 1")] * rv.ATTEMPTS)
    assert tool.main(_args(project, "--emit-triage")) == 1
    assert "not_checked call 1: claude CLI exited 1" in capsys.readouterr().out and not read_all_items(project)


def test_a_card_is_not_written_into_a_foreign_tree(tmp_path, monkeypatch, capsys):
    _model(monkeypatch, {"summary": SUMMARY}, DRIFT)
    assert tool.main(_args(tmp_path, "--emit-triage")) == 0
    assert "card: skipped: not a Shipwright project" in capsys.readouterr().out and not (tmp_path / ".shipwright").exists()


def test_dry_run_prints_call_1_and_calls_no_model(project, monkeypatch, capsys):
    monkeypatch.setattr(rm, "make_runner", lambda *a, **k: pytest.fail("no model call in a dry run"))
    assert tool.main(_args(project, "--fr", "FR-01.02", "--dry-run")) == 0
    out = capsys.readouterr().out
    assert out.startswith("MODE: back_translate\n<criteria>\n[AC01]") and "FR-01.02" not in out


@pytest.mark.parametrize("extra", [["--fr", "FR-99.99"], ["--intent-json", "x.json"]])
def test_bad_arguments_are_exit_2(project, extra, capsys):
    argv = _args(project, *extra) if extra[0] == "--fr" else ["--project-root", str(project), *extra]
    assert tool.main(argv) == 2 and "ac_drift_review:" in capsys.readouterr().err

def test_the_tool_writes_only_triage_and_the_evidence_file_and_never_touches_the_intent(project, monkeypatch):
    intent = project / ".shipwright" / "planning" / "intent.md"
    intent.parent.mkdir(parents=True)
    intent.write_text("---\nintent_version: 1\nproduct: X\n---\n\n- CAP-01 Name: Sentence. [confirmed]\n", encoding="utf-8")
    before = {p.relative_to(project).as_posix(): p.read_bytes() for p in project.rglob("*") if p.is_file()}
    _model(monkeypatch, {"summary": SUMMARY}, DRIFT)
    assert tool.main(_args(project, "--emit-triage", "--evidence", str(project / "ev.json"))) == 0
    after = {p.relative_to(project).as_posix(): p.read_bytes() for p in project.rglob("*") if p.is_file()}
    assert all(after[k] == v for k, v in before.items())                       # nothing that existed was changed, the intent included
    assert {k for k in after if k not in before and not k.endswith(".lock")} <= {"ev.json", ".shipwright/triage.jsonl"}

def test_the_project_readers_work_for_real_in_a_process_of_their_own():
    """Not stubbed: the audit helpers the project mode borrows (group P's spec reader) must still exist and answer."""
    import subprocess
    repo = _SHARED.parent
    done = subprocess.run([sys.executable, str(_SHARED / "scripts" / "tools" / "ac_drift_review.py"), "--project-root", str(repo), "--fr", "FR-01.02", "--dry-run"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    assert done.returncode == 0, done.stderr[-400:]
    assert done.stdout.startswith("MODE: back_translate\n<criteria>\n[AC01]")