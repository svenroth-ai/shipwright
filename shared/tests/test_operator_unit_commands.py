"""The two campaign commands only a person runs: confirm a size, record a hand merge (#1345)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

_SHARED = Path(__file__).resolve().parents[1] / "scripts"
_ITERATE_LIB = Path(__file__).resolve().parents[2] / "plugins" / "shipwright-iterate" / "scripts" / "lib"
for _p in (_SHARED, _SHARED / "tools"):
    sys.path.insert(0, str(_p))

import confirm_unit_complexity as confirm_tool  # noqa: E402
import mark_unit_merged_by_operator as mark_tool  # noqa: E402
from lib import loop_reopen  # noqa: E402

REASON = "one helper function, checked by me"
SPEC = "# Unit\n\nComplexity: small\n\n## Goal\n\nRewrite the parser helper.\n"


def _person(monkeypatch: pytest.MonkeyPatch, typed: str) -> None:
    monkeypatch.delenv("SHIPWRIGHT_LOOP_UNIT_ID", raising=False)
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda _prompt="": typed)


def _confirm(tmp_path: Path, spec: Path, level: str, reason: str) -> int:
    work = tmp_path / "campaign-demo"
    if not work.exists():
        state = work / ".shipwright" / "loop_state.json"
        state.parent.mkdir(parents=True)
        state.write_text(json.dumps({"loop_id": "l", "kind": "sub_iterate",
                                     "units": [{"id": "U1", "status": "failed"}]}), encoding="utf-8")
    return confirm_tool.main(["--campaign-worktree", str(work), "--unit", "U1", "--spec", str(spec),
                              "--level", level, "--operator", "me", "--reason", reason])


def _classify(project: Path, spec: Path) -> dict:
    done = subprocess.run(
        [sys.executable, str(_ITERATE_LIB / "classify_complexity.py"), "--project-root", str(project),
         "--message", spec.read_text(encoding="utf-8"), "--spec", str(spec)],
        capture_output=True, text=True, encoding="utf-8", check=True,
    )
    return json.loads(done.stdout)


@pytest.mark.covers("FR-01.29/AC146")
def test_confirmed_size_replaces_the_wording_estimate(tmp_path, monkeypatch):
    spec = tmp_path / "unit.md"
    spec.write_text(SPEC, encoding="utf-8")
    assert _classify(tmp_path, spec)["estimate"] == "large"

    _person(monkeypatch, "small")
    assert _confirm(tmp_path, spec, "small", REASON) == 0

    assert f"Complexity confirmed: small - {REASON}" in spec.read_text(encoding="utf-8").split("## ")[0]
    result = _classify(tmp_path, spec)
    assert (result["estimate"], result["signals"]["prior_source"]) == ("small", "operator")


@pytest.mark.covers("FR-01.29/AC146")
def test_declared_level_and_body_text_are_not_overridden(tmp_path):
    spec = tmp_path / "unit.md"
    spec.write_text("# U\n\nComplexity: medium\nComplexity confirmed: small - because I say so here\n\n## Goal\n",
                    encoding="utf-8")
    assert _classify(tmp_path, spec)["estimate"] == "medium"
    spec.write_text("# U\n\n## Goal\n\nComplexity confirmed: small - quoted in the body\n\nRewrite it.\n",
                    encoding="utf-8")
    assert _classify(tmp_path, spec)["estimate"] == "large"


@pytest.mark.covers("FR-01.29/AC146")
@pytest.mark.parametrize("unit_env,typed,reason", [("U1", "small", REASON), (None, "no", REASON), (None, "small", "short")])
def test_refusals_leave_the_spec_alone(tmp_path, monkeypatch, unit_env, typed, reason):
    spec = tmp_path / "unit.md"
    spec.write_text(SPEC, encoding="utf-8")
    _person(monkeypatch, typed)
    if unit_env:
        monkeypatch.setenv("SHIPWRIGHT_LOOP_UNIT_ID", unit_env)
    assert _confirm(tmp_path, spec, "small", reason) == 1
    assert spec.read_text(encoding="utf-8") == SPEC


@pytest.mark.covers("FR-01.29/AC146")
def test_a_second_confirmation_replaces_the_first(tmp_path, monkeypatch):
    spec = tmp_path / "unit.md"
    spec.write_text(SPEC, encoding="utf-8")
    for level in ("trivial", "medium"):
        _person(monkeypatch, level)
        assert _confirm(tmp_path, spec, level, REASON) == 0
    assert spec.read_text(encoding="utf-8").count("Complexity confirmed:") == 1
    assert _classify(tmp_path, spec)["estimate"] == "medium"


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def _campaign(tmp_path: Path, reviews: dict | None) -> tuple[Path, str]:
    origin, work = tmp_path / "origin.git", tmp_path / "campaign-demo"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    for key, value in (("user.email", "t@example.invalid"), ("user.name", "t")):
        _git(work, "config", key, value)
    (work / "a.txt").write_text("a", encoding="utf-8")
    _git(work, "add", "a.txt")
    _git(work, "commit", "-qm", "base")
    _git(work, "push", "-q", "origin", "HEAD:main")
    if reviews is not None:
        path = work / ".shipwright" / "planning" / "iterate" / "run" / "reviews.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"reviews": reviews}), encoding="utf-8")
    (work / "b.txt").write_text("b", encoding="utf-8")
    _git(work, "add", "-A")
    _git(work, "commit", "-qm", "unit")
    _git(work, "push", "-q", "origin", "HEAD:main")
    merged = _git(work, "rev-parse", "HEAD")
    _git(work, "remote", "set-head", "origin", "main")
    state = work / ".shipwright" / "loop_state.json"
    state.parent.mkdir(exist_ok=True)
    state.write_text(json.dumps({"loop_id": "l", "kind": "sub_iterate",
                                 "units": [{"id": "U1", "status": "failed"}]}), encoding="utf-8")
    return work, merged


def _mark(work: Path) -> int:
    return mark_tool.main(["--campaign-worktree", str(work), "--unit", "U1", "--pr", "7",
                           "--operator", "me", "--reason", REASON])


def _row(work: Path) -> dict:
    return json.loads((work / ".shipwright" / "loop_state.json").read_text(encoding="utf-8"))["units"][0]


DONE = {"status": "completed"}


@pytest.mark.covers("FR-01.29/AC147")
@pytest.mark.parametrize("reviews,expected", [({"spec": DONE, "code": DONE}, "spec=completed, code=completed"),
                                              ({"spec": DONE}, "spec=completed, code=missing"),
                                              (None, "spec=missing, code=missing")])
@pytest.mark.covers("FR-01.29/AC147")
def test_hand_merge_is_recorded_with_the_review_state(tmp_path, monkeypatch, reviews, expected):
    work, merged = _campaign(tmp_path, reviews)
    cleared: list[str] = []
    monkeypatch.setattr(mark_tool, "clear_hard_blocker", lambda _root, run_id: cleared.append(run_id))
    monkeypatch.setattr(mark_tool, "pull_request", lambda _cwd, _n: {
        "state": "MERGED", "mergeCommit": {"oid": merged}, "headRefName": "iterate/u1", "title": "unit"})
    _person(monkeypatch, "U1#7")

    assert _mark(work) == 0

    row = _row(work)
    assert (row["status"], row["merged_commit"]) == ("merged", merged)
    assert row["mark_audit"][-1]["reason"] == f"{REASON} [reviews: {expected}]"
    assert cleared == ["campaign-demo"]


@pytest.mark.covers("FR-01.29/AC147")
def test_open_pull_request_is_refused(tmp_path, monkeypatch):
    work, _ = _campaign(tmp_path, None)
    monkeypatch.setattr(mark_tool, "pull_request", lambda _cwd, _n: {"state": "OPEN", "mergeCommit": None})
    _person(monkeypatch, "U1")
    assert _mark(work) == 1
    assert _row(work)["status"] == "failed"


@pytest.mark.covers("FR-01.29/AC147")
def test_another_units_pull_request_is_refused(tmp_path, monkeypatch):
    work, merged = _campaign(tmp_path, None)
    state = work / ".shipwright" / "loop_state.json"
    state.write_text(state.read_text(encoding="utf-8").replace('"failed"', '"failed", "branch": "iterate/u1"'),
                     encoding="utf-8")
    monkeypatch.setattr(mark_tool, "pull_request", lambda _cwd, _n: {
        "state": "MERGED", "mergeCommit": {"oid": merged}, "headRefName": "iterate/u2", "title": "other"})
    _person(monkeypatch, "U1")
    assert _mark(work) == 1
    assert _row(work)["status"] == "failed"


@pytest.mark.covers("FR-01.29/AC146")
def test_without_a_terminal_nothing_is_confirmed(tmp_path, monkeypatch):
    spec = tmp_path / "unit.md"
    spec.write_text(SPEC, encoding="utf-8")
    _person(monkeypatch, "small")
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False, raising=False)
    assert _confirm(tmp_path, spec, "small", REASON) == 1
    assert spec.read_text(encoding="utf-8") == SPEC


@pytest.mark.covers("FR-01.29/AC146")
def test_only_header_confirmations_are_replaced_and_the_reason_raises_nothing(tmp_path, monkeypatch):
    spec = tmp_path / "unit.md"
    spec.write_text("# U\n\ncomplexity confirmed: trivial - typed by hand earlier\n\n## Goal\n\n"
                    "Complexity confirmed: is the line we document.\n", encoding="utf-8")
    _person(monkeypatch, "small")
    reason = "no schema or auth change involved here"
    assert _confirm(tmp_path, spec, "small", reason) == 0
    text = spec.read_text(encoding="utf-8")
    assert "typed by hand" not in text and "is the line we document" in text
    result = _classify(tmp_path, spec)
    assert (result["estimate"], result["risk_flags"]) == ("small", [])


@pytest.mark.covers("FR-01.29/AC147")
def test_unit_id_in_another_case_still_checks_the_branch(tmp_path, monkeypatch):
    work, merged = _campaign(tmp_path, None)
    state = work / ".shipwright" / "loop_state.json"
    state.write_text(state.read_text(encoding="utf-8").replace('"failed"', '"failed", "branch": "iterate/u1"'),
                     encoding="utf-8")
    monkeypatch.setattr(mark_tool, "pull_request", lambda _cwd, _n: {
        "state": "MERGED", "mergeCommit": {"oid": merged}, "headRefName": "iterate/u2", "title": "other"})
    _person(monkeypatch, "u1")
    assert mark_tool.main(["--campaign-worktree", str(work), "--unit", "u1", "--pr", "7",
                           "--operator", "me", "--reason", REASON]) == 1
    assert _row(work)["status"] == "failed"


@pytest.mark.covers("FR-01.29/AC147")
def test_unreadable_merge_commit_is_unknown_not_missing(tmp_path):
    work, _ = _campaign(tmp_path, None)
    assert mark_tool.review_state(work, "0" * 40) == "spec=unknown, code=unknown"


@pytest.mark.covers("FR-01.29/AC147")
def test_a_finalized_campaign_claims_the_next_unit_after_a_hand_merge(tmp_path, monkeypatch):
    work, merged = _campaign(tmp_path, None)
    state = work / ".shipwright" / "loop_state.json"
    state.write_text(json.dumps({
        "loop_id": "l", "kind": "sub_iterate", "branch_strategy": "serial", "finalized": True,
        "units": [{"id": "U1", "status": "failed"},
                  {"id": "U2", "status": "held", "reason_code": "swept_never_started", "depends_on": ["U1"]}],
    }), encoding="utf-8")
    monkeypatch.setattr(mark_tool, "pull_request", lambda _cwd, _n: {
        "state": "MERGED", "mergeCommit": {"oid": merged}, "headRefName": "iterate/u1", "title": "unit"})
    _person(monkeypatch, "U1#7")

    assert _mark(work) == 0

    after = json.loads(state.read_text(encoding="utf-8"))
    assert "finalized" not in after
    assert [u["status"] for u in after["units"]] == ["merged", "pending"]
    claimed = subprocess.run(
        [sys.executable, str(_SHARED / "lib" / "loop_claim.py"), "next-batch", "--state", str(state),
         "--campaign-worktree", str(work), "--max-parallel", "1"],
        cwd=work, capture_output=True, text=True, encoding="utf-8")
    assert claimed.returncode == 0, claimed.stdout + claimed.stderr
    assert "U2" in claimed.stdout


@pytest.mark.covers("FR-01.29/AC146")
def test_a_stopped_attempt_with_work_is_never_removed(tmp_path, monkeypatch):
    work, _ = _campaign(tmp_path, None)
    old = tmp_path / "campaign-demo--U1"
    _git(work, "worktree", "add", "-q", "-b", "iterate/u1", str(old))
    (old / "wip.txt").write_text("wip", encoding="utf-8")
    monkeypatch.setattr("lib.loop_reopen.resolved_worktree_path", lambda *_a, **_k: old)
    spec = tmp_path / "unit.md"
    spec.write_text(SPEC, encoding="utf-8")
    _person(monkeypatch, "small")

    assert _confirm(tmp_path, spec, "small", REASON) == 1
    assert (old / "wip.txt").exists() and spec.read_text(encoding="utf-8") == SPEC

    (old / "wip.txt").unlink()
    assert _confirm(tmp_path, spec, "small", REASON) == 0
    assert not old.exists()
    assert _git(work, "branch", "--list", "iterate/u1") == ""
    assert _row(work)["status"] == "pending"


@pytest.mark.covers("FR-01.29/AC146")
def test_confirm_refuses_a_busy_campaign_another_spec_and_a_built_unit(tmp_path, monkeypatch):
    spec = tmp_path / "unit.md"
    spec.write_text(SPEC, encoding="utf-8")
    _person(monkeypatch, "small")
    work = tmp_path / "campaign-demo"
    state = work / ".shipwright" / "loop_state.json"
    state.parent.mkdir(parents=True)
    failed = {"id": "U1", "status": "failed"}
    for units in ([failed, {"id": "U2", "status": "running"}], [{**failed, "spec_path": "other.md"}],
                  [{**failed, "commit": "abc"}], [{"id": "U1", "status": "held", "reason_code": "swept_after_build"}]):
        state.write_text(json.dumps({"loop_id": "l", "kind": "sub_iterate", "units": units}), encoding="utf-8")
        assert _confirm(tmp_path, spec, "small", REASON) == 1, units
    assert spec.read_text(encoding="utf-8") == SPEC


@pytest.mark.covers("FR-01.29/AC147")
def test_a_unit_left_behind_is_named(tmp_path):
    work = tmp_path / "campaign-demo"
    (work / ".shipwright").mkdir(parents=True)
    (work / ".shipwright" / "loop_state.json").write_text(json.dumps({"units": [
        {"id": "U2", "status": "failed", "reason_code": "drain_timeout"}]}), encoding="utf-8")
    assert "U2 is failed (drain_timeout)" in loop_reopen.still_stopped(work)

