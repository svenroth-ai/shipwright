"""The skill text, its safety reference and the command help say what the code does (FR-01.18/AC01, finding F-14).

Each sentence that was corrected is held twice: the words are looked for in the text, and the
statement itself is run against the code, so a text and a behaviour that drift apart fail here.
Nothing in this file changes behaviour.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
from pathlib import Path

import pytest
from conftest import build_repo, require_git

import grade
import git_exec
import routing
from repo_context import RepoContext
from resolve_target import resolve_target
from grade_inputs_projector import grade_context
from test_authoritative import _RTM, _WORK_EVENTS, _canonical_repo
from test_sent_off_machine import _fake_clone, _gh, github_repo  # noqa: F401  (github_repo is a fixture)

pytestmark = pytest.mark.covers("FR-01.18/AC01")

_PLUGIN = Path(__file__).resolve().parents[1]
_SKILL = (_PLUGIN / "skills/grade/SKILL.md").read_text(encoding="utf-8")
_SAFETY = (_PLUGIN / "skills/grade/references/safety.md").read_text(encoding="utf-8")


def _flat(text: str) -> str:
    return " ".join(text.split())


def _grade_parser():
    """The argument parser ``grade._parse_args`` builds, caught as it parses."""
    caught = []
    real = argparse.ArgumentParser.parse_args

    def spy(self, *args, **kwargs):
        caught.append(self)
        return real(self, *args, **kwargs)

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(argparse.ArgumentParser, "parse_args", spy)
        grade._parse_args(["."])
    return caught[0]

def test_the_help_and_the_header_name_remote_targets_and_all_four_formats():
    parser = _grade_parser()
    formats = next(a for a in parser._actions if a.dest == "format").choices
    assert len(formats) == 4
    path_help = next(a for a in parser._actions if a.dest == "path").help
    for needle in ("local git repository", "remote", "https://", "git@host:owner/repo", "is not fetched"):
        assert needle in path_help
    assert "or owner/repo" not in path_help  # the short form is not an address (finding F-15)
    assert "a local one or a remote" in parser.description
    header = grade.__doc__
    usage = next(line for line in header.splitlines() if "scripts/tools/grade.py" in line)
    assert "<path-or-url>" in usage and "<path-to-repo>" not in header
    for name in formats:
        assert name in usage, f"the header usage line leaves out the format {name!r}"
    assert "``grade.py <path-or-url>" in header


def test_the_skill_text_names_the_same_formats_and_a_remote_in_its_first_sentence():
    parser = _grade_parser()
    formats = next(a for a in parser._actions if a.dest == "format").choices
    line = next(l for l in _SKILL.splitlines() if l.startswith("`<format>` is"))
    assert sorted(re.findall(r"`(\w+)`", line)) == sorted(formats)
    opening = _flat(_SKILL[_SKILL.index("# Shipwright Grade"):].split("\n> ")[0])
    assert "local path or a web address of a repository" in opening
    assert "local path or a GitHub address" in _flat(_SKILL.split("---", 2)[1])


def test_a_github_address_is_graded_with_github_calls_and_no_flag_but_a_local_path_is_not(
        github_repo: Path, monkeypatch, capsys):  # noqa: F811
    # the skill text: "a github.com address typed as the target counts as that consent"
    flat = _flat(_SKILL)
    assert "a github.com address typed as the target counts as that consent" in flat
    assert "`gh` call is likewise list-argument, and none is made without the first consent" in _flat(_SAFETY)
    assert "or a github.com address typed as the target" in _flat(_SAFETY)
    asked: list[list[str]] = []
    assert grade.run([str(github_repo), "--format", "json"], gh=_gh("PUBLIC", asked)) == 0
    capsys.readouterr()
    assert asked == [], "a local path asked GitHub without a consent"
    _fake_clone(monkeypatch, github_repo, "https://github.com/o/r")
    assert grade.run(["https://github.com/o/r", "--format", "json"], gh=_gh("PUBLIC", asked)) == 0
    capsys.readouterr()
    assert asked, "a github.com address typed as the target did not count as the first consent"


def test_a_grade_from_the_projects_own_records_runs_every_git_call_through_the_hardened_runner(tmp_path: Path, monkeypatch):
    # finding F-17 (a): the compliance reader's git log used to start git itself
    seen: list[list[str]] = []
    real_run, real_popen = subprocess.run, subprocess.Popen

    def spy_run(args, *a, **k):
        if isinstance(args, (list, tuple)) and args and args[0] == "git":
            seen.append(list(args))
        return real_run(args, *a, **k)

    def spy_popen(args, *a, **k):
        if isinstance(args, (list, tuple)) and args and args[0] == "git":
            seen.append(list(args))
        return real_popen(args, *a, **k)

    root = _canonical_repo(tmp_path / "auth")
    monkeypatch.setattr(subprocess, "run", spy_run)
    monkeypatch.setattr(subprocess, "Popen", spy_popen)
    model = grade_context(RepoContext(resolve_target(str(root))))
    assert model.mode == "authoritative"
    assert seen, "no git call was seen"
    direct = [a for a in seen if "core.fsmonitor=false" not in a]
    assert not direct, f"git is started outside the hardened runner: {direct}"
    logs = [a for a in seen if "log" in a and "--no-show-signature" in a]
    assert logs, "the compliance reader's git log did not run (or not through the runner)"
    assert all(f"core.hooksPath={os.devnull}" in a and "safe.directory=*" in a for a in logs)
    # the texts say so
    flat = _flat(_SAFETY)
    assert "Every `git` call goes through one hardened runner" in flat
    assert "`change_history.py`" in _SAFETY and "the grader hands it the runner" in flat
    assert "One call is outside that runner" not in flat
    assert "All `git` calls go through one hardened runner" not in _SAFETY
    assert "is handed this runner for its one ``git log``" in _flat(git_exec.__doc__)
    assert "the one exception is the compliance collector" not in _flat(git_exec.__doc__)


_LOCATIONS = {
    "root file": "shipwright_events.jsonl",
    "per-run drops": ".shipwright/events/drops/run-a--aaaaaaaa--00000001.jsonl",
    "per-run archive": ".shipwright/events/archive/run-a--aaaaaaaa--00000001.jsonl",
}
_MATRICES = (".shipwright/compliance/traceability-matrix.md", ".shipwright/compliance/rtm.md",
             ".shipwright/compliance/traceability_matrix.md")


@pytest.mark.parametrize("where", sorted(_LOCATIONS))
def test_every_event_log_place_the_skill_text_names_gives_an_authoritative_grade(tmp_path: Path, where):
    require_git()
    root = build_repo(tmp_path / "r", [{"subject": "chore: seed (#1)", "date": "2024-01-01T09:00:00", "files": {
        "pyproject.toml": '[project]\nname = "sample"\n', _LOCATIONS[where]: _WORK_EVENTS, _MATRICES[0]: _RTM}}])
    # the check for a healthy .shipwright/ accepts the place and the reader that grades reads it
    assert routing.decide_routing(root).state == routing.STATE_VALID
    graded = grade_context(RepoContext(resolve_target(str(root)))).mode
    place = _LOCATIONS[where]
    assert graded == "authoritative"
    named = place if where == "root file" else place.rsplit("/", 1)[0]
    assert f"`{named}`" in _SKILL, f"the skill text no longer names {named}"

@pytest.mark.parametrize("matrix", _MATRICES[1:])
def test_the_two_older_matrix_names_still_count(tmp_path: Path, matrix):
    require_git()
    root = build_repo(tmp_path / "r", [{"subject": "chore: seed (#1)", "date": "2024-01-01T09:00:00", "files": {
        "pyproject.toml": '[project]\nname = "sample"\n', "shipwright_events.jsonl": _WORK_EVENTS, matrix: _RTM}}])
    assert routing.decide_routing(root).state == routing.STATE_VALID
    assert grade_context(RepoContext(resolve_target(str(root)))).mode == "authoritative"
    assert "or one of its two older names" in _flat(_SKILL)
    assert "a root-level `shipwright_events.jsonl`" not in _flat(_SKILL)


def test_the_routing_header_no_longer_says_the_grade_is_always_an_estimate(tmp_path: Path):
    header = _flat(routing.__doc__)
    assert "G1 always" not in header and "ingestion lands in G4" not in header
    assert "reads the grade from the project's own records when the source is healthy" in header
    # what it says is what happens: the routing alone stays heuristic, the caller reads the records
    root = _canonical_repo(tmp_path / "auth")
    decision = routing.decide_routing(root)
    assert (decision.detected_mode, decision.effective_mode) == ("authoritative", "heuristic")
    assert grade_context(RepoContext(resolve_target(str(root)))).mode == "authoritative"

_SPEC = ("# Spec\n\n## Functional Requirements\n\n| ID | Title | Priority | Description |\n|---|---|---|---|\n"
         "| FR-01.01 | Thing | Must | Does a thing |\n")


@pytest.mark.parametrize("with_spec", [False, True])
def test_a_log_kept_only_in_dot_shipwright_passes_the_check_but_is_not_read_by_the_grader(tmp_path: Path, with_spec):
    require_git()
    files = {"pyproject.toml": '[project]\nname = "sample"\n', ".shipwright/events.jsonl": _WORK_EVENTS, _MATRICES[0]: _RTM}
    if with_spec:
        files[".shipwright/planning/01-adopted/spec.md"] = _SPEC
    root = build_repo(tmp_path / "r", [{"subject": "chore: seed (#1)", "date": "2024-01-01T09:00:00", "files": files}])
    assert routing.decide_routing(root).state == routing.STATE_VALID
    model = grade_context(RepoContext(resolve_target(str(root))))
    # no event is read; the grade rests on the requirements alone, and without any it is an estimate
    assert model.mode == ("authoritative" if with_spec else "heuristic")
    text = _flat(_SKILL)
    assert "A log kept only as `.shipwright/events.jsonl` passes the check" in text
    assert "the reader that grades does not read it: the grade is then read without any event, and only when the project declares requirements" in text
    assert "with none it is an estimate from the outside" in text


def test_the_other_headers_and_references_no_longer_say_what_the_code_stopped_doing():
    import resolve_target as rt
    assert "refuses a web address" in rt.__doc__ and "open_target" in rt.__doc__
    assert "deferred (G4)" not in rt.__doc__ and "deferred to G4" not in rt.resolve_target.__doc__
    with pytest.raises(rt.TargetError):
        rt.resolve_target("https://github.com/o/r")  # an address is refused here and cloned by open_target
    assert "the compliance reader that grades does not read it" in _flat(routing._events_path.__doc__)
    assert "(in G4)" not in Path(routing.__file__).read_text(encoding="utf-8")
    how = _flat((_PLUGIN / "skills/grade/references/how-it-grades.md").read_text(encoding="utf-8"))
    assert "Scored with GitHub enrichment (`--allow-network`, or a github.com address typed as the target)" in how
    assert "ssh://git@host/owner/repo" in next(a for a in _grade_parser()._actions if a.dest == "path").help
