"""Acceptance-criterion sentence form at the CLI decision and freeze boundaries."""

import json

import pytest

from lib import ac_decision as decision, ac_freeze_revision
from lib.ac_record import append_record, read_records, record_path
from tools import ac_decision as cli, write_plan_stub

pytestmark = pytest.mark.covers("FR-01.11/AC162", "FR-01.11/AC163")

_RUN = "iterate-2026-12-12-test-shape"
_ID = "FR-01.03.AC05"
_OLD = "A saved draft survives a restart."
_NEW = "Given a saved draft, when the app restarts, then the draft is still available."
_CATALOG = {"acs": {_ID: _OLD}, "frs": {"FR-01.03"}, "unparsed": False}


@pytest.mark.parametrize("mode", ["ask", "auto"])
@pytest.mark.parametrize("kind", ["add", "change"])
@pytest.mark.parametrize("bad", [
    _OLD,
    "Given a saved draft, when the app restarts, then",
    "Given a saved draft, when the app restarts and then shuts down.",
    "Given the timer shows when the app restarts, then the draft is available.",
    "Given ..., when ..., then ...",
    "Given a saved draft, when ..., then it is kept",
    'Given a saved draft, when the user clicks "Save and then close".',
    "Given a saved draft, when the app shows the label 'Don't save and then close'.",
    'Given "", when "", then "".',
    "Notes about the form: Given a draft, when saved, then it is kept",
])
def test_new_text_must_have_three_clauses_before_asking_or_deciding(mode, kind, bad):
    item = {"kind": kind, "new_text": bad}
    if kind == "change":
        item.update(ac=_ID, old_text=_OLD)
    calls = []
    result = decision.decide([item], _CATALOG, mode=mode, suggest=lambda *args: calls.append(args))
    assert result["status"] == "invalid"
    assert result["errors"] == ["item 0: new_text must use the form Given ..., when ..., then ... (with text in each clause)"]
    assert "resolved_items" not in result and "questions" not in result and not calls


def test_legacy_catalog_text_can_still_be_changed_removed_or_restored():
    changed = {"kind": "change", "ac": _ID, "old_text": _OLD, "new_text": _NEW}
    assert decision.decide([changed], _CATALOG)["status"] == "ask"
    for item in ({"kind": "remove", "ac": _ID, "old_text": _OLD}, {"kind": "restore", "restores_ac": _ID}):
        assert decision.decide([item], _CATALOG, mode="auto")["status"] == "ok"


@pytest.fixture
def legacy(tmp_path):
    item = {"kind": "change", "ac": _ID, "old_text": "A draft is saved.", "new_text": _OLD,
            "decided_by": "operator", "confirmed": True}
    decision_row = {"kind": "change", "ac": _ID, "mode": "asked", "answer": "yes", "answered_via": "operator",
                    "decided_by": "operator", "confirmed": True}
    first = append_record(tmp_path, _RUN, {"resolved_items": [item], "ac_decisions": [decision_row], "unattended": True})
    stub = record_path(tmp_path, _RUN).with_name("plan.md")
    stub.write_text("Goal: Keep drafts\nReason: Avoid data loss\nReference: Drafts\n", encoding="utf-8")
    return first, stub


def repair(root, monkeypatch, payload):
    path = root / "repair.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["write_plan_stub.py", "--project-root", str(root), "--run-id", _RUN,
                                    "--repair-ac-shape", str(path)])
    return write_plan_stub.main()


def test_shape_repair_appends_and_preserves_the_original_decision(tmp_path, monkeypatch, legacy):
    first, stub = legacy
    original = record_path(tmp_path, _RUN).read_bytes()
    inputs = []
    reason = "The saved draft stays available. The trigger is unchanged."
    monkeypatch.setenv("SHIPWRIGHT_AC_SHAPE_REVIEW", "1")
    monkeypatch.setattr(ac_freeze_revision, "make_runner", lambda *a, **kw: lambda data: (
        inputs.append(json.loads(data)) or {"text": json.dumps({"verdict": "equivalent", "reason": reason})}))
    assert repair(tmp_path, monkeypatch, {"item": 0, "old_text": _OLD, "new_text": _NEW}) == 0
    assert inputs == [{"old_text": _OLD, "new_text": _NEW}] * 2
    before, after = read_records(tmp_path, _RUN)
    assert before == first and after["supersedes"] == first["seq"]
    assert after["items"] == [{**first["items"][0], "new_text": _NEW}]
    assert after["decisions"] == first["decisions"] and after["unattended"] is True
    assert after["shape_repair"] == {"item": 0, "old_text": _OLD, "reason": reason}
    assert record_path(tmp_path, _RUN).read_bytes().startswith(original)
    assert _NEW in stub.read_text(encoding="utf-8") and "Goal: Keep drafts" in stub.read_text(encoding="utf-8")


@pytest.mark.parametrize("payload", [
    {"item": 1, "old_text": _OLD, "new_text": _NEW},
    {"item": 0, "old_text": "Stale text.", "new_text": _NEW},
    {"item": 0, "old_text": _OLD, "new_text": "Still prose."},
    {"item": 0, "old_text": _OLD, "new_text": _NEW, "owner_fr": "FR-02.01"},
    {"item": 0, "old_text": _OLD, "new_text": "Given a saved draft, when the app restarts, then it is deleted.", "verdict": "changed"},
    {"item": 0, "old_text": _OLD, "new_text": _NEW, "verdict": "uncertain"},
    {"item": 0, "old_text": _OLD, "new_text": _NEW, "verdict": "equivalent"},  # caller verdicts are never trusted
])
def test_invalid_repair_leaves_both_files_alone(tmp_path, monkeypatch, legacy, payload):
    _, stub = legacy
    record = record_path(tmp_path, _RUN)
    original = record.read_bytes(), stub.read_bytes()
    monkeypatch.setenv("SHIPWRIGHT_AC_SHAPE_REVIEW", "1")
    monkeypatch.setattr(write_plan_stub, "review_shape", lambda *_: pytest.fail("invalid proposal reached the reviewer"))
    with pytest.raises(SystemExit) as exc:
        repair(tmp_path, monkeypatch, payload)
    assert exc.value.code == 2
    assert (record.read_bytes(), stub.read_bytes()) == original


@pytest.mark.parametrize("response", [{"verdict": "changed", "reason": "The draft is lost."},
                                     {"verdict": "uncertain", "reason": "The timing is ambiguous."},
                                     {"verdict": "equivalent", "reason": ""}])
def test_only_positive_independent_review_may_change_the_record(tmp_path, monkeypatch, legacy, response):
    _, stub = legacy
    record = record_path(tmp_path, _RUN)
    original = record.read_bytes(), stub.read_bytes()
    monkeypatch.setenv("SHIPWRIGHT_AC_SHAPE_REVIEW", "1")
    monkeypatch.setattr(ac_freeze_revision, "make_runner", lambda *a, **kw: lambda data: {"text": json.dumps(response)})
    with pytest.raises(SystemExit) as exc:
        repair(tmp_path, monkeypatch, {"item": 0, "old_text": _OLD, "new_text": _NEW})
    assert exc.value.code == 2
    assert (record.read_bytes(), stub.read_bytes()) == original


@pytest.mark.parametrize("case", ["disabled", "unavailable", "disagreement"])
def test_repair_fails_closed_under_review_failures(tmp_path, monkeypatch, legacy, case):
    _, stub = legacy
    record = record_path(tmp_path, _RUN)
    original = record.read_bytes(), stub.read_bytes()
    monkeypatch.setenv("SHIPWRIGHT_AC_SHAPE_REVIEW", "0" if case == "disabled" else "1")
    prompts = []

    def runner(prompt, **kwargs):
        prompts.append(prompt)
        if case == "disabled":
            pytest.fail("disabled review called a model")
        if case == "unavailable":
            raise ac_freeze_revision.ModelCallError("not available")
        verdict = "equivalent" if len(prompts) == 1 else "changed"
        return lambda _: {"text": json.dumps({"verdict": verdict, "reason": "Observed result."})}

    monkeypatch.setattr(ac_freeze_revision, "make_runner", runner)
    with pytest.raises(SystemExit) as exc:
        repair(tmp_path, monkeypatch, {"item": 0, "old_text": _OLD, "new_text": _NEW})
    assert exc.value.code == 2 and (record.read_bytes(), stub.read_bytes()) == original
    assert len(set(prompts)) == {"disabled": 0, "unavailable": 1, "disagreement": 2}[case]


def test_repair_refuses_to_overwrite_a_revision_that_arrived_during_review(tmp_path, monkeypatch, legacy):
    first, stub = legacy
    later = {**first["items"][0], "new_text": "Given a saved draft, when the account closes, then the draft is deleted."}
    monkeypatch.setenv("SHIPWRIGHT_AC_SHAPE_REVIEW", "1")

    def concurrent_review(old, new):
        with write_plan_stub._freeze_lock(str(tmp_path), _RUN):
            append_record(tmp_path, _RUN, {"resolved_items": [later], "ac_decisions": first["decisions"], "unattended": True})
            stub.write_text("Goal: Preserve the latest revision\n", encoding="utf-8")
        return "The reviewed sentences promise the same outcome."

    monkeypatch.setattr(write_plan_stub, "review_shape", concurrent_review)
    with pytest.raises(SystemExit) as exc:
        repair(tmp_path, monkeypatch, {"item": 0, "old_text": _OLD, "new_text": _NEW})
    assert exc.value.code == 2
    assert [r["items"] for r in read_records(tmp_path, _RUN)] == [first["items"], [later]]
    assert stub.read_text(encoding="utf-8") == "Goal: Preserve the latest revision\n"


def test_replacing_a_frozen_promise_requires_a_signed_answer(tmp_path, monkeypatch, capsys, legacy):
    first, stub = legacy
    decided = tmp_path / "decided.json"
    changed = {**first["items"][0], "new_text": _NEW}
    result = {"status": "ok", "run_id": _RUN, "resolved_items": [changed], "ac_decisions": first["decisions"]}
    decided.write_text(json.dumps(result), encoding="utf-8")
    argv = ["write_plan_stub.py", "--project-root", str(tmp_path), "--run-id", _RUN, "--force",
            "--goal", "Keep drafts", "--reason", "Avoid data loss", "--ref", "Drafts", "--ac-decision", str(decided)]
    monkeypatch.setattr("sys.argv", argv)
    record = record_path(tmp_path, _RUN)
    original = record.read_bytes(), stub.read_bytes()
    assert write_plan_stub.main() == 10
    answer_path, question = tmp_path / "operator.json", tmp_path / "question.json"
    question.write_text(capsys.readouterr().out, encoding="utf-8")
    monkeypatch.setenv("SHIPWRIGHT_AC_KEY_FILE", str(tmp_path / "key"))
    monkeypatch.setenv("SHIPWRIGHT_AC_OPERATOR_CHANNEL", "1")
    assert cli.main(["answer", "--decided", str(question), "--item", "0", "--choice", "1", "--answers", str(answer_path)]) == 0
    monkeypatch.setattr("sys.argv", [*argv, "--freeze-answers", str(answer_path)])
    stale = {**changed, "new_text": "Given a saved draft, when the app restarts, then the draft is deleted."}
    decided.write_text(json.dumps({**result, "resolved_items": [stale]}), encoding="utf-8")
    assert write_plan_stub.main() == 10 and (record.read_bytes(), stub.read_bytes()) == original
    decided.write_text(json.dumps(result), encoding="utf-8")
    assert write_plan_stub.main() == 0
    final = read_records(tmp_path, _RUN)[-1]
    assert final["items"] == [changed] and final["unattended"] is True
    assert final["approved_replacement"] == json.loads(question.read_text(encoding="utf-8"))["questions"][0]["question_sha256"]
    clone = tmp_path / "other-project"
    replica = record_path(clone, _RUN)
    replica.parent.mkdir(parents=True)
    replica.write_bytes(original[0])
    argv[2] = str(clone)
    monkeypatch.setattr("sys.argv", [*argv, "--freeze-answers", str(answer_path)])
    assert write_plan_stub.main() == 10 and replica.read_bytes() == original[0]


@pytest.mark.parametrize("with_freeze", [False, True])
def test_writer_refuses_a_stale_decision_with_bad_form(tmp_path, monkeypatch, with_freeze):
    rows = [{"kind": "add", "ac": _ID, "new_text": _NEW}]
    decisions = [{"kind": "add", "ac": _ID, "mode": "auto"}]
    if with_freeze:
        append_record(tmp_path, _RUN, {"resolved_items": rows, "ac_decisions": decisions})
    history = record_path(tmp_path, _RUN)
    original = history.read_bytes() if with_freeze else None
    src = tmp_path / "decided.json"
    src.write_text(json.dumps({"status": "ok", "run_id": _RUN, "resolved_items": [{**rows[0], "new_text": _OLD}],
                               "ac_decisions": decisions}), encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["write_plan_stub.py", "--project-root", str(tmp_path), "--run-id", _RUN,
                                    "--goal", "Keep drafts", "--reason", "Keep promises", "--ref", "Drafts",
                                    "--ac-decision", str(src), "--force"])
    with pytest.raises(SystemExit) as exc:
        write_plan_stub.main()
    assert exc.value.code == 2 and not history.with_name("plan.md").exists()
    assert (history.read_bytes() if history.exists() else None) == original


def test_an_append_failure_does_not_publish_the_repaired_plan(tmp_path, monkeypatch, legacy):
    _, stub = legacy
    record = record_path(tmp_path, _RUN)
    original = record.read_bytes(), stub.read_bytes()
    monkeypatch.setenv("SHIPWRIGHT_AC_SHAPE_REVIEW", "1")
    monkeypatch.setattr(write_plan_stub, "review_shape", lambda *_: "Same promise.")

    def failed_append(*args, **kwargs):
        raise OSError("simulated record write failure")

    monkeypatch.setattr(write_plan_stub, "append_record", failed_append)
    with pytest.raises(SystemExit) as exc:
        repair(tmp_path, monkeypatch, {"item": 0, "old_text": _OLD, "new_text": _NEW})
    assert exc.value.code == 2 and (record.read_bytes(), stub.read_bytes()) == original


def test_reviewed_literal_whitespace_survives_retry_after_plan_write_failure(tmp_path, monkeypatch, legacy):
    _, stub = legacy
    new = 'Given a saved draft titled "A  B", when the app restarts, then the draft titled "A  B" is available.'
    payload = {"item": 0, "old_text": _OLD, "new_text": new + " "}
    calls = []
    monkeypatch.setenv("SHIPWRIGHT_AC_SHAPE_REVIEW", "1")
    monkeypatch.setattr(write_plan_stub, "review_shape", lambda old, text: calls.append((old, text)) or "Same wording.")
    original = stub.read_bytes()
    with monkeypatch.context() as failed:
        def write_failure(*args):
            raise OSError("simulated plan copy failure")

        failed.setattr(write_plan_stub, "durable_atomic_write", write_failure)
        with pytest.raises(SystemExit) as exc:
            repair(tmp_path, failed, payload)
        assert exc.value.code == 2
    assert stub.read_bytes() == original
    assert repair(tmp_path, monkeypatch, payload) == 0
    records = read_records(tmp_path, _RUN)
    assert calls == [(_OLD, new)] and len(records) == 2 and records[-1]["items"][0]["new_text"] == new
    line = next(line for line in stub.read_text(encoding="utf-8").splitlines() if line.startswith("AC item: "))
    assert json.loads(line.removeprefix("AC item: "))["new_text"] == new


def test_a_real_trigger_can_follow_an_embedded_when():
    shaped = "Given the timer shows when the app restarts, when the timer reaches zero, then the draft opens."
    item = {"kind": "add", "owner_fr": "FR-01.03", "new_text": shaped}
    assert decision.decide([item], _CATALOG)["status"] == "ok"


def test_incomplete_history_cannot_be_extended(tmp_path, legacy):
    record = record_path(tmp_path, _RUN)
    raw = record.read_bytes().rstrip(b"\n")
    record.write_bytes(raw)
    with pytest.raises(ValueError, match="incomplete"):
        append_record(tmp_path, _RUN, {"resolved_items": [], "ac_decisions": []})
    assert record.read_bytes() == raw
