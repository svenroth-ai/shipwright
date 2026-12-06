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
    queue = _model(monkeypatch, {"summary": SUMMARY}, DRIFT, {"summary": SUMMARY}, DRIFT)
    assert tool.main(_args(project, "--evidence", str(project / "ev.json"))) == 0
    assert capsys.readouterr().out.startswith("FR-01.01: checked drift [other_cap] profile rules (card: would be written)")
    assert queue == []                                           # exactly four calls (two readings): FR-01.01 is the only routed requirement
    evidence = json.loads((project / "ev.json").read_text(encoding="utf-8"))["results"][0]
    assert evidence["routed_by_code"] is True and len(evidence["flagged"]) >= 6 and len(evidence["trace"]) == 4 and evidence["agreement"] == "agreed"
    assert not read_all_items(project)                           # without --emit-triage nothing is written to triage


def test_emit_triage_writes_one_card_and_a_second_run_adds_none(project, monkeypatch, capsys):
    _model(monkeypatch, *[{"summary": SUMMARY}, DRIFT] * 4)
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
    _model(monkeypatch, {"summary": SUMMARY}, DRIFT, {"summary": SUMMARY}, DRIFT)
    assert tool.main(_args(tmp_path, "--emit-triage")) == 1          # a card that could not be written is a failure of the run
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
    _model(monkeypatch, {"summary": SUMMARY}, DRIFT, {"summary": SUMMARY}, DRIFT)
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

def _git_project(tmp_path: Path) -> Path:
    import subprocess
    tmp_path.mkdir(parents=True, exist_ok=True)
    run = lambda *a: subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True)  # noqa: E731
    spec = tmp_path / ".shipwright" / "planning" / "01-x" / "spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("### FR-01.01 - Alpha\n\n- [AC01] Alpha one.\n- [AC02] Alpha two.\n\n### FR-01.02 - Beta\n\n- [AC01] Beta one.\n\n### FR-01.03 - Gamma\n\n- [AC01] Gamma one.\n", encoding="utf-8")
    (tmp_path / "shipwright_run_config.json").write_text("{}", encoding="utf-8")
    run("init"), run("add", "-A"), run("commit", "-m", "base")
    return tmp_path


def _touch_args(project: Path, *extra: str) -> list[str]:
    return ["--project-root", str(project), "--changed-since", "HEAD", "--intent-json", str(FIX / "intent_fixture.json"), "--intent-key", "shipwright_catalog", *extra]


def test_a_change_runs_the_reviewer_on_the_requirements_it_touches_and_on_no_other(tmp_path, monkeypatch, capsys):
    project = _git_project(tmp_path)
    spec = project / ".shipwright" / "planning" / "01-x" / "spec.md"
    spec.write_text(spec.read_text(encoding="utf-8").replace("- [AC02] Alpha two.", "- [AC02] Alpha two.\n- [AC03] Alpha three."), encoding="utf-8")
    (project / "test_x.py").write_text("# covers FR-01.02/AC01\n", encoding="utf-8")
    (project / ".shipwright" / "runs").mkdir(parents=True, exist_ok=True)
    (project / ".shipwright" / "runs" / "event.json").write_text(json.dumps({"affected_frs": ["FR-01.03"]}), encoding="utf-8")
    fine = {"verdict": "consistent", "kind": None, "cap": None, "non_goal": None, "theme": "", "reason": "On topic."}
    _model(monkeypatch, *[{"summary": SUMMARY}, fine] * 3)
    assert tool.main(_touch_args(project, "--event-json", str(project / ".shipwright" / "runs" / "event.json"), "--json")) == 0
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [(r["fr"], r["touched_by"]) for r in rows] == [("FR-01.01", ["spec"]), ("FR-01.03", ["event"]), ("FR-01.02", ["mention"])]


def test_a_change_that_touches_no_requirement_reviews_nothing_and_calls_no_model(tmp_path, monkeypatch, capsys):
    project = _git_project(tmp_path)
    (project / "readme.txt").write_text("hello", encoding="utf-8")
    monkeypatch.setattr(rm, "make_runner", lambda *a, **k: pytest.fail("no model call when nothing is touched"))
    assert tool.main(_touch_args(project)) == 0 and capsys.readouterr().out == ""


def test_main_leaves_sys_path_and_the_plugins_packages_as_it_found_them(tmp_path, monkeypatch):
    """The project readers load the compliance plugin's `scripts` package; none of it may outlive the call (a later `from scripts.lib import x` would resolve to it)."""
    project = _git_project(tmp_path)
    (project / "readme.txt").write_text("hello", encoding="utf-8")
    monkeypatch.setattr(rm, "make_runner", lambda *a, **k: pytest.fail("no model call when nothing is touched"))
    path_before, modules_before = list(sys.path), set(sys.modules)
    assert tool.main(_touch_args(project)) == 0
    assert sys.path == path_before
    left = [n for n in set(sys.modules) - modules_before if "shipwright-compliance" in str(getattr(sys.modules[n], "__file__", "") or "")]
    assert left == []


def test_the_review_is_capped_and_the_rest_is_named(tmp_path, monkeypatch, capsys):
    project = _git_project(tmp_path)
    (project / "event.json").write_text(json.dumps({"affected_frs": ["FR-01.01", "FR-01.02", "FR-01.03"]}), encoding="utf-8")
    fine = {"verdict": "consistent", "kind": None, "cap": None, "non_goal": None, "theme": "", "reason": "On topic."}
    _model(monkeypatch, *[{"summary": SUMMARY}, fine] * 2)
    assert tool.main(_touch_args(project, "--event-json", str(project / "event.json"), "--max-frs", "2")) == 0
    assert "not reviewed" in capsys.readouterr().err


def test_a_finding_the_second_reading_does_not_confirm_writes_no_card(project, monkeypatch, capsys):
    fine = {"verdict": "consistent", "kind": None, "cap": None, "non_goal": None, "theme": "", "reason": "On topic."}
    _model(monkeypatch, {"summary": SUMMARY}, DRIFT, {"summary": SUMMARY}, fine)
    assert tool.main(_args(project, "--emit-triage", "--json")) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["verdict"] == "disputed" and out["card"] == "none" and not read_all_items(project)


def test_changed_since_bad_arguments_are_exit_2_and_a_project_without_criteria_is_not_applicable(project, tmp_path, monkeypatch, capsys):
    assert tool.main(_args(project, "--changed-since", "HEAD")) == 2                                  # a fixture catalog has no diff to read
    git_project = _git_project(tmp_path / "g")
    assert tool.main(_touch_args(git_project)[:2] + ["--changed-since", "no-such-ref"] + _touch_args(git_project)[4:]) == 2
    assert "cannot work out what the change touches" in capsys.readouterr().err
    assert tool.main(["--project-root", str(git_project), "--changed-since=--output=x"]) == 2   # a ref that is an option is refused
    assert tool.main(["--project-root", str(project), "--changed-since", "HEAD"]) == 0              # no spec.md at all: nothing to review


def test_a_negative_cap_is_exit_2_and_a_change_touching_nothing_needs_no_agent_file(tmp_path, monkeypatch, capsys):
    project = _git_project(tmp_path)
    assert tool.main(_touch_args(project, "--max-frs", "-1")) == 2
    monkeypatch.setattr(rm, "system_prompt", lambda *a, **k: pytest.fail("no agent file read when nothing is touched"))
    assert tool.main(_touch_args(project)) == 0


def test_a_dead_model_stops_the_remaining_requirements_after_the_first_transport_failure(tmp_path, monkeypatch, capsys):
    project = _git_project(tmp_path)
    (project / ".shipwright" / "runs").mkdir(parents=True, exist_ok=True)
    (project / ".shipwright" / "runs" / "event.json").write_text(json.dumps({"affected_frs": ["FR-01.01", "FR-01.02", "FR-01.03"]}), encoding="utf-8")
    _model(monkeypatch, *[rv.ModelCallError("claude CLI timed out")] * rv.ATTEMPTS)          # only the first requirement may reach the model
    assert tool.main(_touch_args(project, "--event-json", str(project / ".shipwright" / "runs" / "event.json"))) == 1
    out = capsys.readouterr().out
    assert out.count("not_checked") == 3 and out.count("stopped: a model call failed in transport") == 2


def test_the_deadline_stops_further_model_calls(tmp_path, monkeypatch, capsys):
    project = _git_project(tmp_path)
    (project / ".shipwright" / "runs").mkdir(parents=True, exist_ok=True)
    (project / ".shipwright" / "runs" / "event.json").write_text(json.dumps({"affected_frs": ["FR-01.01"]}), encoding="utf-8")
    monkeypatch.setattr(rm, "make_runner", lambda *a, **k: pytest.fail("no model call after the deadline"))
    assert tool.main(_touch_args(project, "--event-json", str(project / ".shipwright" / "runs" / "event.json"), "--deadline-seconds", "-1")) == 1
    assert "stopped: the deadline" in capsys.readouterr().out


def test_after_a_change_a_project_without_usable_intent_is_not_applicable(tmp_path, monkeypatch, capsys):
    project = _git_project(tmp_path)
    monkeypatch.setattr(rm, "make_runner", lambda *a, **k: pytest.fail("no model call without intent"))
    assert tool.main(["--project-root", str(project), "--changed-since", "HEAD"]) == 0
    assert "not applicable after a change" in capsys.readouterr().err

def test_a_call_never_gets_more_time_than_the_deadline_has_left(tmp_path, monkeypatch):
    project = _git_project(tmp_path)
    (project / ".shipwright" / "runs").mkdir(parents=True, exist_ok=True)
    (project / ".shipwright" / "runs" / "event.json").write_text(json.dumps({"affected_frs": ["FR-01.01"]}), encoding="utf-8")
    seen = []
    fine = {"verdict": "consistent", "kind": None, "cap": None, "non_goal": None, "theme": "", "reason": "On topic."}
    queue = [{"summary": SUMMARY}, fine]

    def make(_instructions, *a, timeout=None, **k):
        seen.append(timeout)
        return lambda user: {"text": json.dumps(queue.pop(0)), "meta": {}}
    monkeypatch.setattr(rm, "make_runner", make)
    assert tool.main(_touch_args(project, "--event-json", str(project / ".shipwright" / "runs" / "event.json"), "--deadline-seconds", "20")) == 0
    assert seen and all(1.0 <= t <= 20.0 for t in seen)


def test_a_bad_intent_fixture_is_exit_2_even_after_a_change(tmp_path, capsys):
    project = _git_project(tmp_path)
    assert tool.main(["--project-root", str(project), "--changed-since", "HEAD", "--intent-json", str(tmp_path / "missing.json"), "--intent-key", "x"]) == 2
