"""SubagentStop salvage: a handback-only verdict is recovered, and a replaced
session pointer does not lose the run's worktree.

Handback-only: the reviewer delivers through ``SubagentHandback`` and leaves no
final assistant text, so the stop payload has no ``last_assistant_message``. A
pinned assignment then used to find nothing to write.
"""
from __future__ import annotations

import importlib.util
import io
import json
import subprocess
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parent.parent / "scripts" / "hooks"
RUN_ID = "iterate-2026-12-18-handback-salvage"
PIN = "a" * 40
VERDICT = '{"section": "x\u00e9 \\u00e9 \\"q\\"",\n  "review": [],\t"verdict":"pass"}'  # non-ASCII, escapes, newline, odd spacing: byte-identical


def _load():
    spec = importlib.util.spec_from_file_location("write_review_payload_handback", HOOKS / "write-review-payload-on-stop.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


hook = _load()


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                   capture_output=True, text=True, check=True)


def _project(tmp_path: Path) -> Path:
    root = tmp_path / "main"
    root.mkdir()
    _git(root, "init", "-q")
    _git(root, "commit", "-q", "--allow-empty", "-m", "init")
    run_dir = root / ".shipwright" / "planning" / "iterate" / RUN_ID
    run_dir.mkdir(parents=True)
    (run_dir / "reviews.json").write_text(json.dumps({"reviews": {"code": {"status": "pending"}}}), encoding="utf-8")
    return root


def _stop(monkeypatch, tmp_path: Path, root: Path, rows: list[dict], **payload_extra) -> int:
    transcript = tmp_path / "agent.jsonl"
    transcript.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
    payload = {"agent_transcript_path": str(transcript), **payload_extra}
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(payload)))
    monkeypatch.setattr("sys.stderr", io.StringIO())
    monkeypatch.setenv("SHIPWRIGHT_PROJECT_ROOT", str(root))
    return hook.main(["--review-type", "code"])


def _rows(assignment: str, *tail: dict) -> list[dict]:
    return [{"type": "user", "message": {"role": "user", "content": assignment}}, *tail]


def _handback(message) -> dict:
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "name": "SubagentHandback", "input": {"message": message}}]}}


PINNED = f"Review {RUN_ID}.\nReview pin: {PIN}\n"


@pytest.mark.covers("FR-01.29/AC28")
def test_pinned_handback_without_final_text_is_salvaged_byte_unchanged(tmp_path, monkeypatch):
    root = _project(tmp_path)
    assert _stop(monkeypatch, tmp_path, root, _rows(PINNED, _handback(VERDICT))) == 0
    out = root / ".shipwright" / "runs" / RUN_ID / "review-candidates" / PIN / "code_review_reply.json"
    assert out.read_bytes() == VERDICT.encode("utf-8")


@pytest.mark.covers("FR-01.29/AC28")
def test_the_last_handback_wins_over_an_earlier_one(tmp_path, monkeypatch):
    root = _project(tmp_path)
    rows = _rows(PINNED, _handback('{"verdict": "old"}'), _handback(VERDICT))
    assert _stop(monkeypatch, tmp_path, root, rows) == 0
    out = root / ".shipwright" / "runs" / RUN_ID / "review-candidates" / PIN / "code_review_reply.json"
    assert out.read_bytes() == VERDICT.encode("utf-8")


@pytest.mark.covers("FR-01.29/AC28")
def test_the_handback_outranks_even_a_json_final_message(tmp_path, monkeypatch):
    """Under SubagentHandback the handback is the delivered result; a JSON snippet in the text beside it is not."""
    root = _project(tmp_path)
    assert _stop(monkeypatch, tmp_path, root, _rows(PINNED, _handback(VERDICT)),
                 last_assistant_message='Checked ```json\n{"x": 1}\n```') == 0
    out = root / ".shipwright" / "runs" / RUN_ID / "review-candidates" / PIN / "code_review_reply.json"
    assert out.read_bytes() == VERDICT.encode("utf-8")


@pytest.mark.covers("FR-01.29/AC28")
def test_commentary_beside_the_handback_does_not_hide_the_verdict(tmp_path, monkeypatch):
    root = _project(tmp_path)
    assert _stop(monkeypatch, tmp_path, root, _rows(PINNED, _handback(VERDICT)),
                 last_assistant_message="Delivering the report.") == 0
    out = root / ".shipwright" / "runs" / RUN_ID / "review-candidates" / PIN / "code_review_reply.json"
    assert out.read_bytes() == VERDICT.encode("utf-8")


@pytest.mark.covers("FR-01.29/AC28")
@pytest.mark.parametrize("message", [None, "", "   ", 7])
def test_an_empty_or_malformed_handback_writes_nothing(tmp_path, monkeypatch, message):
    root = _project(tmp_path)
    assert _stop(monkeypatch, tmp_path, root, _rows(PINNED, _handback(message))) == 0
    assert not (root / ".shipwright" / "runs").exists()


@pytest.mark.covers("FR-01.29/AC28")
def test_replaced_session_pointer_still_resolves_through_the_per_run_copy(tmp_path, monkeypatch):
    root = _project(tmp_path)
    wt = tmp_path / "wt"
    _git(root, "worktree", "add", "-q", "-b", "wt", str(wt))
    run_dir = wt / ".shipwright" / "planning" / "iterate" / RUN_ID
    run_dir.mkdir(parents=True)
    (run_dir / "reviews.json").write_text(json.dumps({"reviews": {"code": {"status": "pending"}}}), encoding="utf-8")
    # the main checkout's own copy is not the run's: only the worktree holds it
    (root / ".shipwright" / "planning" / "iterate" / RUN_ID / "reviews.json").unlink()
    session = "sess-1"
    pointers = root / ".shipwright" / "iterate_active"
    (pointers / "by_run").mkdir(parents=True)
    body = {"run_id": RUN_ID, "session_id": session, "worktree_path": str(wt)}
    (pointers / "by_run" / f"{RUN_ID}.json").write_text(json.dumps(body), encoding="utf-8")
    (pointers / f"{session}.json").write_text(  # a later iterate replaced the session file
        json.dumps({**body, "run_id": "iterate-2026-12-18-other"}), encoding="utf-8")

    assert _stop(monkeypatch, tmp_path, root, _rows(PINNED, _handback(VERDICT)), session_id=session) == 0
    assert (wt / ".shipwright" / "runs" / RUN_ID / "review-candidates" / PIN / "code_review_reply.json").exists()
    assert not (root / ".shipwright" / "runs").exists()


@pytest.mark.covers("FR-01.29/AC28")
@pytest.mark.parametrize("flaw", ["other-session", "unregistered-worktree", "main-checkout"])
def test_a_per_run_pointer_that_fails_the_checks_is_never_followed(tmp_path, monkeypatch, flaw):
    root = _project(tmp_path)
    wt = tmp_path / "wt"
    _git(root, "worktree", "add", "-q", "-b", "wt", str(wt))
    rogue = tmp_path / "rogue"
    for holder in (wt, rogue):
        run_dir = holder / ".shipwright" / "planning" / "iterate" / RUN_ID
        run_dir.mkdir(parents=True)
        (run_dir / "reviews.json").write_text(json.dumps({"reviews": {"code": {"status": "pending"}}}), encoding="utf-8")
    (root / ".shipwright" / "planning" / "iterate" / RUN_ID / "reviews.json").unlink()
    session = "sess-1"
    body = {"run_id": RUN_ID, "session_id": session, "worktree_path": str(wt)}
    if flaw == "other-session":
        body["session_id"] = "someone-else"
    elif flaw == "unregistered-worktree":
        body["worktree_path"] = str(rogue)
    else:
        body["worktree_path"] = str(root)
    pointers = root / ".shipwright" / "iterate_active" / "by_run"
    pointers.mkdir(parents=True)
    (pointers / f"{RUN_ID}.json").write_text(json.dumps(body), encoding="utf-8")

    assert _stop(monkeypatch, tmp_path, root, _rows(PINNED, _handback(VERDICT)), session_id=session) == 0
    for holder in (wt, rogue, root):
        assert not (holder / ".shipwright" / "runs").exists()


@pytest.mark.covers("FR-01.29/AC28")
def test_an_earlier_rounds_handback_is_not_reused_after_a_new_prompt(tmp_path, monkeypatch):
    root = _project(tmp_path)
    rows = _rows(PINNED, _handback('{"verdict": "round-1"}'),
                 {"type": "user", "message": {"role": "user", "content": "Please recheck."}},
                 {"type": "assistant", "message": {"role": "assistant", "content": "Verdict unchanged, see above."}})
    assert _stop(monkeypatch, tmp_path, root, rows) == 0
    assert not (root / ".shipwright" / "runs").exists()


@pytest.mark.covers("FR-01.29/AC28")
def test_a_tool_result_after_the_handback_does_not_end_the_final_turn(tmp_path, monkeypatch):
    root = _project(tmp_path)
    rows = _rows(PINNED, _handback(VERDICT),
                 {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "Handback received."}]}})
    assert _stop(monkeypatch, tmp_path, root, rows) == 0
    out = root / ".shipwright" / "runs" / RUN_ID / "review-candidates" / PIN / "code_review_reply.json"
    assert out.read_bytes() == VERDICT.encode("utf-8")


@pytest.mark.covers("FR-01.29/AC28")
@pytest.mark.parametrize("run_id", ["../evil", "a/b", "a\\b", "..", "x.json/../y", "run id"])
def test_a_traversal_shaped_run_id_never_reaches_the_filesystem(tmp_path, monkeypatch, run_id):
    root = _project(tmp_path)
    opened: list[str] = []
    real_read_text = Path.read_text
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: (opened.append(str(self)), real_read_text(self, *a, **k))[1])
    unit_root = _load_unit_root()
    assert unit_root._session_worktree(root, run_id, "sess-1") is None
    assert not any("by_run" in name for name in opened)


def _load_unit_root():
    spec = importlib.util.spec_from_file_location("review_unit_root_traversal", HOOKS / "review_unit_root.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.covers("FR-01.29/AC28")
def test_a_handback_the_harness_refused_is_not_salvaged(tmp_path, monkeypatch):
    root = _project(tmp_path)
    refused = {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": "toolu_bad", "name": "SubagentHandback", "input": {"message": '{"verdict": "rejected"}'}}]}}
    error = {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "toolu_bad", "is_error": True, "content": "denied"}]}}
    retry = {"type": "assistant", "message": {"role": "assistant", "content": VERDICT}}
    assert _stop(monkeypatch, tmp_path, root, _rows(PINNED, refused, error, retry), last_assistant_message=VERDICT) == 0
    out = root / ".shipwright" / "runs" / RUN_ID / "review-candidates" / PIN / "code_review_reply.json"
    assert out.read_bytes() == VERDICT.encode("utf-8")  # the final text, not the refused handback


@pytest.mark.covers("FR-01.29/AC28")
def test_a_blank_later_handback_does_not_revive_an_earlier_verdict(tmp_path, monkeypatch):
    root = _project(tmp_path)
    assert _stop(monkeypatch, tmp_path, root, _rows(PINNED, _handback(VERDICT), _handback("  "))) == 0
    assert not (root / ".shipwright" / "runs").exists()


@pytest.mark.covers("FR-01.29/AC28")
def test_a_blank_handback_falls_back_to_the_final_text_not_to_an_earlier_verdict(tmp_path, monkeypatch):
    """The pinned rule: a usable handback wins; a blank latest handback yields to the final text."""
    root = _project(tmp_path)
    final = '{"verdict": "final-text"}'
    assert _stop(monkeypatch, tmp_path, root, _rows(PINNED, _handback(VERDICT), _handback("  ")), last_assistant_message=final) == 0
    out = root / ".shipwright" / "runs" / RUN_ID / "review-candidates" / PIN / "code_review_reply.json"
    assert out.read_bytes() == final.encode("utf-8")
