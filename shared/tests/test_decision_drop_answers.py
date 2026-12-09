"""A decision drop answers two questions, or nothing is written (FR-01.11/AC138, AC139)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools import write_decision_drop as wdd
from tools.aggregate_decisions import aggregate
from tools.finalize_bundle import BundleValidationError, run
from tools.finalize_bundle_lib import f3_argv

_RUN = "iterate-2099-01-01-answers"
_LOG = (
    "# Decision Log\n\n---\n\n### ADR-001: Store sessions on disk\n- **Date:** 2026-01-01\n"
    "- **Section:** s\n- **Context:** c\n- **Decision:** d\n- **Commit:** abc\n"
)
_FIELDS = dict(run_id=_RUN, section="s", title="Split the big module", context="why it was done",
               decision="what was done here", consequences="what follows from it")


def _project(tmp_path: Path) -> Path:
    docs = tmp_path / ".shipwright" / "agent_docs"
    docs.mkdir(parents=True)
    (docs / "decision_log.md").write_text(_LOG, encoding="utf-8", newline="\n")
    return tmp_path


def _drops(root: Path) -> list[Path]:
    return sorted(wdd.drop_dir(root).glob("*.json"))


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _docs(root: Path) -> Path:
    return root / ".shipwright" / "agent_docs"


def _cli(root: Path, *answers: str) -> int:
    argv = ["--project-root", str(root)]
    for key, value in _FIELDS.items():
        argv += [f"--{key.replace('_', '-')}", value]
    return wdd.main(argv + list(answers))


# --- refusals (AC138) -------------------------------------------------------

@pytest.mark.covers("FR-01.11/AC138")
@pytest.mark.parametrize("answers, expected", [
    ([], ["--supersedes", "--kind"]),
    (["--kind", "decision"], ["--supersedes", "decision_log_index.md", "--supersedes none"]),
    (["--supersedes", "none"], ["--kind", "finished-work", "A record of finished work is not a decision"]),
    (["--supersedes", "none,ADR-001", "--kind", "decision"], ["none"]),
    (["--supersedes", "", "--kind", "decision"], ["ADR-NNN"]),
    (["--supersedes", "ADR-001", "--kind", "finished-work"],
     ["A run that replaces a decision is a decision: pass --kind decision",
      "--supersedes none only if it truly replaces nothing"]),
    (["--supersedes", "none", "--kind", "chore"], ["chore", "finished-work"]),
    (["--supersedes", "ADR-999", "--kind", "decision"], ["ADR-999"]),
])
def test_a_drop_without_a_usable_answer_is_refused_and_nothing_is_written(tmp_path, capsys, answers, expected):
    root = _project(tmp_path)
    assert _cli(root, *answers) == 1
    message = " ".join(capsys.readouterr().err.split())
    for phrase in expected:
        assert phrase in message
    assert _drops(root) == []
    assert not wdd.drop_dir(root).exists()


@pytest.mark.covers("FR-01.11/AC138")
def test_the_function_refuses_an_empty_list_as_no_answer(tmp_path):
    root = _project(tmp_path)
    with pytest.raises(wdd.DecisionDropError, match="--supersedes"):
        wdd.write_decision_drop(root, **_FIELDS, supersedes=[], kind="decision")
    assert _drops(root) == []


@pytest.mark.covers("FR-01.11/AC138")
@pytest.mark.parametrize("answers, phrase", [
    ({"kind": "decision"}, "decision_log_index.md"),
    ({"supersedes": "none"}, "finished-work"),
    ({"supersedes": "none", "kind": "chore"}, "chore"),
    ({"supersedes": "ADR-001", "kind": "finished-work"}, "cannot replace"),
    ({"supersedes": ["ADR-001"], "kind": "decision"}, "non-empty string"),
    ({"supersedes": 123, "kind": "decision"}, "ADR ids"),
])
def test_a_finalize_payload_without_usable_answers_runs_no_tool(tmp_path, answers, phrase):
    calls: list = []
    decision = {k: v for k, v in _FIELDS.items() if k != "run_id"}
    payload = {"run_id": _RUN, "decision": {**decision, **answers},
               "changelog": [{"category": "Changed", "bullet": "b"}], "iterate_entry": {"type": "change"},
               "finalize": {"reason": "r", "event_extras": {}}}
    with pytest.raises(BundleValidationError, match=phrase):
        run(payload, tmp_path, runner=lambda argv, cwd: calls.append(argv))
    assert calls == []


@pytest.mark.covers("FR-01.11/AC138")
def test_the_finalize_bundle_hands_both_answers_to_the_writer(tmp_path):
    decision = {**{k: v for k, v in _FIELDS.items() if k != "run_id"}, "supersedes": "ADR-001", "kind": "decision"}
    argv = f3_argv(tmp_path, _RUN, decision)
    assert argv[argv.index("--supersedes") + 1] == "ADR-001"
    assert argv[argv.index("--kind") + 1] == "decision"


@pytest.mark.covers("FR-01.11/AC138")
def test_finished_work_cannot_replace_a_decision_through_its_title(tmp_path):
    root = _project(tmp_path)
    marked = {**_FIELDS, "title": "Split the module (Supersedes ADR-001)"}
    with pytest.raises(wdd.DecisionDropError, match="title.*--kind decision"):
        wdd.write_decision_drop(root, **marked, supersedes="none", kind="finished-work")
    assert _drops(root) == []
    calls: list = []
    decision = {k: v for k, v in marked.items() if k != "run_id"}
    payload = {"run_id": _RUN, "decision": {**decision, "supersedes": "none", "kind": "finished-work"},
               "changelog": [{"category": "Changed", "bullet": "b"}], "iterate_entry": {"type": "change"},
               "finalize": {"reason": "r", "event_extras": {}}}
    with pytest.raises(BundleValidationError, match="title"):
        run(payload, tmp_path, runner=lambda argv, cwd: calls.append(argv))
    assert calls == []
    assert wdd.write_decision_drop(root, **marked, supersedes="none", kind="decision").is_file()


# --- accepted answers are recorded ------------------------------------------

@pytest.mark.covers("FR-01.11/AC138")
@pytest.mark.parametrize("answer", ["none", "None", ["none"]])
def test_none_is_accepted_and_recorded(tmp_path, answer):
    root = _project(tmp_path)
    data = json.loads(_read(wdd.write_decision_drop(root, **_FIELDS, supersedes=answer, kind="decision")))
    assert data["supersedes_none"] is True
    assert data["kind"] == "decision"
    assert "supersedes" not in data  # an older release tool refuses an empty list


@pytest.mark.covers("FR-01.11/AC138")
def test_a_valid_target_is_accepted_and_recorded(tmp_path):
    root = _project(tmp_path)
    assert _cli(root, "--supersedes", "ADR-001", "--kind", "decision") == 0
    data = json.loads(_read(_drops(root)[0]))
    assert data["supersedes"] == ["ADR-001"]
    assert "supersedes_none" not in data


@pytest.mark.covers("FR-01.11/AC138")
@pytest.mark.parametrize("kind", ["decision", "finished-work"])
def test_a_retry_returns_the_same_drop_also_for_a_drop_written_before_the_questions(tmp_path, kind):
    root = _project(tmp_path)
    first = wdd.write_decision_drop(root, **_FIELDS, supersedes="none", kind=kind)
    assert wdd.write_decision_drop(root, **_FIELDS, supersedes="none", kind=kind) == first
    data = json.loads(_read(first))
    del data["kind"], data["supersedes_none"]
    first.write_text(json.dumps(data), encoding="utf-8")
    assert wdd.write_decision_drop(root, **_FIELDS, supersedes="none", kind=kind) == first
    healed = json.loads(_read(first))  # the answers just given are recorded, nothing else moves
    assert healed == {**data, "kind": kind, "supersedes_none": True}
    assert _drops(root) == [first]
    # once answered, another answer is another record, not a retry
    other = "finished-work" if kind == "decision" else "decision"
    assert wdd.write_decision_drop(root, **_FIELDS, supersedes="none", kind=other) != first


# --- release (AC139) --------------------------------------------------------

@pytest.mark.covers("FR-01.11/AC139")
def test_finished_work_keeps_its_text_and_stays_out_of_the_in_force_index(tmp_path):
    root = _project(tmp_path)
    wdd.write_decision_drop(root, **_FIELDS, supersedes="none", kind="finished-work")
    assert aggregate(root)["aggregated"] == 1
    log = _read(_docs(root) / "decision_log.md")
    entry = log.split("### ADR-002: Split the big module")[1]
    assert entry.startswith("\n- **Status:** deprecated\n")
    for text in ("why it was done", "what was done here", "what follows from it", _RUN):
        assert text in entry
    assert "ADR-002" not in _read(_docs(root) / "decision_log_index.md")
    assert "ADR-001" in _read(_docs(root) / "decision_log_index.md")
    assert "ADR-002" in _read(_docs(root) / "decision_log_index_superseded.md")


@pytest.mark.covers("FR-01.11/AC139")
def test_a_decision_stays_in_force_and_carries_no_status_line(tmp_path):
    root = _project(tmp_path)
    wdd.write_decision_drop(root, **_FIELDS, supersedes="none", kind="decision")
    aggregate(root)
    assert "**Status:**" not in _read(_docs(root) / "decision_log.md")
    assert "ADR-002" in _read(_docs(root) / "decision_log_index.md")


@pytest.mark.covers("FR-01.11/AC139")
def test_a_drop_written_before_the_questions_still_folds_as_a_decision(tmp_path):
    root = _project(tmp_path)
    old = {"date": "2099-01-01", "rationale": "", "rejected": "", "commit": "",
           "architecture_impact": "none", "spec_ref": "", **_FIELDS}
    dd = wdd.drop_dir(root)
    dd.mkdir(parents=True)
    (dd / f"{_RUN}_001.json").write_text(json.dumps(old), encoding="utf-8")
    result = aggregate(root)
    assert result["aggregated"] == 1 and result["kept_drops"] == []
    assert "ADR-002" in _read(_docs(root) / "decision_log_index.md")
    assert _drops(root) == []


@pytest.mark.covers("FR-01.11/AC139")
@pytest.mark.parametrize("broken", [
    {"kind": "chore"},
    {"kind": None},
    {"supersedes_none": False},
    {"kind": "finished-work", "supersedes": ["ADR-001"]},
    {"kind": "decision", "supersedes": ["ADR-001"], "supersedes_none": True},
])
def test_a_drop_with_unusable_stored_answers_is_kept_and_reported(tmp_path, broken):
    root = _project(tmp_path)
    path = wdd.write_decision_drop(root, **_FIELDS, supersedes="none", kind="decision")
    data = json.loads(_read(path))
    del data["supersedes_none"]
    path.write_text(json.dumps({**data, **broken}), encoding="utf-8")
    result = aggregate(root)
    assert result["aggregated"] == 0
    assert [k["drop"] for k in result["kept_drops"]] == [path.name]
    assert path.is_file()
    assert _read(_docs(root) / "decision_log.md") == _LOG


@pytest.mark.covers("FR-01.11/AC138")
def test_every_waiting_drop_in_the_repository_carries_a_valid_kind():
    waiting = wdd.drop_dir(Path(__file__).resolve().parents[2])
    bad = []
    for path in sorted(waiting.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.get("kind") not in ("decision", "finished-work"):
            bad.append(path.name)
    assert bad == []
