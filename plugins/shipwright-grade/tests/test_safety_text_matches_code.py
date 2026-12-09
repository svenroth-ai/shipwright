"""The safety statements say what the code does (FR-01.18/AC01, finding F-17).

Three sentences claimed more than the code did: that every git call has the hardening flags
and the output cap (the compliance reader's ``git log`` had neither), that repo-derived
strings are stripped before printing (``--format json`` did not), and that a ``gh`` call needs
``--allow-network`` (a typed github.com address counts as that consent). Each statement is
run against the code here, and the words are looked for in both texts.
"""

from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import pytest

import authoritative
import git_exec
import grade
from sanitize import strip_tree
from test_authoritative import _canonical_repo
from test_instruction_text_matches_code import _SAFETY, _SKILL, _flat
from test_render_terminal import _hostile_model
from repo_context import RepoContext
from resolve_target import resolve_target
from grade_inputs_projector import grade_context

pytestmark = pytest.mark.covers("FR-01.18/AC01")

_CONTROL = ("\x1b", "\x07", "\x00", chr(0x202E), chr(0x202C))


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from _strings(k)
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def _shape(value):
    if isinstance(value, dict):
        return {k: _shape(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_shape(v) for v in value[:1]]
    return type(value).__name__


def test_json_output_strips_control_characters_from_a_hostile_report(monkeypatch, tmp_path: Path, capsys):
    model = _hostile_model()
    raw = dataclasses.asdict(model)
    assert any(c in s for s in _strings(raw) for c in _CONTROL), "the hostile model carries nothing hostile"
    repo = _canonical_repo(tmp_path / "r")
    monkeypatch.setattr(grade, "grade_context", lambda *a, **k: model)
    assert grade.run([str(repo), "--format", "json"]) == 0
    printed = json.loads(capsys.readouterr().out)
    for text in _strings(printed):
        assert not any(c in text for c in _CONTROL), f"control character left in {text!r}"
    assert printed["target_display"].startswith("pkg RED")  # the text is kept, only the control characters go
    assert _shape(printed) == _shape(raw), "stripping changed the shape of the report"


def test_strip_tree_keeps_numbers_and_structure_and_strips_keys_and_values():
    value = {"a\x1b[31m": ["x\x07y", {"n": 1.5, "ok": True, "none": None}], "t": ("p\x00q",)}
    assert strip_tree(value) == {"a": ["xy", {"n": 1.5, "ok": True, "none": None}], "t": ["pq"]}


def test_the_compliance_reader_git_log_runs_under_the_hardened_runner_with_the_output_cap(tmp_path: Path, monkeypatch):
    calls: list[tuple[list[str], int | None]] = []
    real = git_exec.run_git

    def spy(args, cwd, *, timeout=30, max_bytes=None, **kw):
        calls.append((list(args), max_bytes))
        return real(args, cwd, timeout=timeout, max_bytes=max_bytes, **kw)

    monkeypatch.setattr(authoritative, "run_git", spy)
    model = grade_context(RepoContext(resolve_target(str(_canonical_repo(tmp_path / "auth")))))
    assert model.mode == "authoritative"
    logs = [c for c in calls if "--no-show-signature" in c[0]]
    assert logs, "the reader's git log did not go through the grader's runner"
    assert all(cap == authoritative.MAX_LOG_BYTES for _, cap in logs)


def test_a_capped_log_changes_nothing_in_the_grade_because_the_grade_does_not_read_the_commits(tmp_path: Path, monkeypatch):
    # the cap may cut the reader's history short: the commits are not an input of the authoritative grade
    root = _canonical_repo(tmp_path / "capped")
    whole = dataclasses.asdict(grade_context(RepoContext(resolve_target(str(root)))))
    monkeypatch.setattr(authoritative, "MAX_LOG_BYTES", 10)
    cut = dataclasses.asdict(grade_context(RepoContext(resolve_target(str(root)))))
    assert whole["mode"] == cut["mode"] == "authoritative"
    assert cut == whole


def test_the_reader_gives_the_same_commits_with_and_without_the_hardened_runner(tmp_path: Path):
    # the default (no runner) and the injected runner read the same log
    from reuse_bridge import load_compliance_ingest
    collect_all, _ = load_compliance_ingest()
    root = _canonical_repo(tmp_path / "plain")
    assert [c.hash for c in collect_all(root).commits] == [
        c.hash for c in collect_all(root, git_runner=authoritative._hardened_git).commits]


def test_both_texts_say_what_the_code_does():
    skill, safety = _flat(_SKILL), _flat(_SAFETY)
    # (a) the git runner
    assert "Every `git` call goes through one hardened runner" in safety
    assert "One call is outside that runner" not in safety
    assert "the `git log` of the compliance reader" in skill and "included, and that one is capped" in skill
    # (b) the JSON form
    assert "`--format json` carries them unstripped" not in skill
    assert "`--format json` included" in safety and "`--format json` included" in skill
    assert "with the control characters stripped from every string" in skill
    # (c) the consent for GitHub calls, the same in both texts
    assert "none is made without the first consent: `--allow-network`, or a github.com address typed as the target" in safety
    assert "a github.com address typed as the target counts as that consent" in skill
    assert "gated behind" not in safety and "gated behind" not in skill


def test_the_bounded_runner_enforces_its_time_limit_even_when_a_child_holds_the_pipe(tmp_path: Path):
    # git on Windows is a launcher around the real git; killing only the launcher would leave the read blocked
    import sys
    import time
    child = "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)']); time.sleep(60)"
    started = time.monotonic()
    code, out = git_exec._run_bounded([sys.executable, "-c", child], tmp_path, timeout=2, max_bytes=1000)
    assert (code, out) == (1, "")
    assert time.monotonic() - started < 30


def test_a_cut_by_time_returns_what_was_read_so_far(tmp_path: Path):
    import sys
    cmd = [sys.executable, "-u", "-c", "import time; print('abc', flush=True); time.sleep(60)"]
    code, out = git_exec._run_bounded(cmd, tmp_path, timeout=3, max_bytes=1000)
    assert code == 0 and out.startswith("abc")


def test_the_bounded_runner_still_returns_the_output_it_read_within_the_time_limit(tmp_path: Path):
    import sys
    cmd = [sys.executable, "-c", "print('x' * 50)"]
    code, out = git_exec._run_bounded(cmd, tmp_path, timeout=20, max_bytes=10)
    assert code == 0 and out == "x" * 10


def test_an_older_compliance_reader_stops_the_run_instead_of_starting_git_unhardened(tmp_path: Path, monkeypatch):
    from engine_bridge import EngineUnavailableError, load_engine
    from routing import RoutingDecision
    monkeypatch.setattr(authoritative, "load_compliance_ingest", lambda: (lambda _root: None, lambda data: None))
    ctx = RepoContext(resolve_target(str(_canonical_repo(tmp_path / "old"))))
    routing = RoutingDecision(detected_mode="authoritative", effective_mode="heuristic", state="valid", reason="x")
    with pytest.raises(EngineUnavailableError, match="older than this grader"):
        authoritative.try_authoritative_grade(ctx, load_engine(), routing)
