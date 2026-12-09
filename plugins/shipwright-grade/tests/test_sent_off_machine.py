"""The report names everything a run sent off the machine (FR-01.18/AC08, finding F-04).

Each test counts the requests a stand-in ``gh`` really received and compares them with what the
report lists, so a request that is made and not named fails here.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

import clone
import grade_inputs_projector
from authoritative import try_authoritative_grade
from engine_bridge import load_engine
from gh_bridge import GhResult
from grade import run
from network_policy import NetworkPolicy, recording_gh
from repo_context import RepoContext
from resolve_target import resolve_target
from routing import decide_routing
from test_authoritative import _canonical_repo

pytestmark = [pytest.mark.scenario("SCN-08"), pytest.mark.covers("FR-01.18/AC08")]

_ALL_REQUESTS = [
    "visibility question (o/r)",
    "default branch (o/r)",
    "CI run list (o/r)",
    "merged-pull-request checks (o/r)",
    "code-scanning analyses (o/r)",
    "commit-to-pull-request links (o/r)",
]


def _gh(visibility: str | None, asked: list[list[str]]):
    """A ``gh`` that knows the visibility and fails every other request (``None``: fails all)."""

    def gh(args, *, timeout=30):
        asked.append(list(args))
        if visibility and args[-1] == "visibility":
            return GhResult(ok=True, stdout=json.dumps({"visibility": visibility}))
        if args[:2] == ["repo", "view"] and args[-1] == "defaultBranchRef":
            return GhResult(ok=True, stdout='{"defaultBranchRef": {"name": "main"}}')
        return GhResult(ok=False, error="http_error")

    return gh


@pytest.fixture
def github_repo(well_run_repo: Path, tmp_path: Path) -> Path:
    """A private copy of the well-run repository with a github.com remote."""
    repo = tmp_path / "github"
    shutil.copytree(well_run_repo, repo)
    subprocess.run(["git", "-C", str(repo), "remote", "add", "origin", "https://github.com/o/r"],
                   check=True, capture_output=True, text=True)
    return repo


def _fake_clone(monkeypatch, source: Path, origin_url: str) -> None:
    def fake(raw, dest, **kwargs):
        clone._run_clone(str(source), dest, allow_local=True)
        subprocess.run(["git", "-C", str(dest), "remote", "set-url", "origin", origin_url],
                       check=True, capture_output=True, text=True)
        return dest

    monkeypatch.setattr(clone, "clone_repo", fake)


def _report(capsys, argv: list[str], **seams) -> dict:
    assert run([*argv, "--format", "json"], **seams) == 0
    return json.loads(capsys.readouterr().out)


def test_the_visibility_question_alone_is_named(github_repo: Path, capsys):
    asked: list[list[str]] = []
    report = _report(capsys, [str(github_repo), "--allow-network"], gh=_gh("PRIVATE", asked))
    assert len(asked) == 1
    assert report["network_enrichments"] == ["visibility question (o/r)"]
    assert report["network_enabled"] is False


def test_requests_that_produce_no_score_are_named(github_repo: Path, capsys):
    asked: list[list[str]] = []
    report = _report(capsys, [str(github_repo), "--allow-network"], gh=_gh("PUBLIC", asked))
    named = [e.removesuffix(" (no answer)") for e in report["network_enrichments"]]
    assert sorted(named) == sorted(_ALL_REQUESTS)
    assert "code-scanning analyses (o/r) (no answer)" in report["network_enrichments"]
    assert "default branch (o/r)" in report["network_enrichments"]
    # asked more than once, named once: the list says what left, not how often
    assert len(asked) > len(named) == len(set(named))


def test_an_answered_request_that_scores_nothing_is_named(github_repo: Path, capsys):
    def gh(args, *, timeout=30):
        if args[-1] == "visibility":
            return GhResult(ok=True, stdout='{"visibility": "PUBLIC"}')
        if args[-1] == "defaultBranchRef":
            return GhResult(ok=True, stdout='{"defaultBranchRef": {"name": "main"}}')
        return GhResult(ok=True, stdout="[]")  # answered, with nothing to score

    report = _report(capsys, [str(github_repo), "--allow-network"], gh=gh)
    assert "code-scanning analyses (o/r)" in report["network_enrichments"]
    security = next(d for d in report["dimensions"] if d["key"] == "security")
    assert security["score"] is None


def test_a_failed_visibility_question_is_named(github_repo: Path, capsys):
    report = _report(capsys, [str(github_repo), "--allow-network"], gh=_gh(None, []))
    assert report["network_enrichments"] == ["visibility question (o/r) (no answer)"]


def test_without_the_gh_program_nothing_is_listed(github_repo: Path, capsys):
    report = _report(capsys, [str(github_repo), "--allow-network"],
                     gh=lambda args, *, timeout=30: GhResult(ok=False, error="not_found"))
    assert report["network_enrichments"] == []


def test_a_local_run_without_consent_lists_nothing(well_run_repo: Path, capsys):
    report = _report(capsys, [str(well_run_repo)])
    assert report["network_enrichments"] == []


@pytest.mark.parametrize("flags", [[], ["--allow-network"]])
def test_the_fetch_of_an_address_on_another_server_is_named(
    well_run_repo: Path, monkeypatch, capsys, flags
):
    url = "https://code.example.invalid/acme/app"
    _fake_clone(monkeypatch, well_run_repo, url)
    report = _report(capsys, [url + "?token=abc#frag", *flags], gh=_gh("PUBLIC", []))
    assert report["network_enrichments"] == [f"repository fetched from {url}"]
    assert "local-only" not in report["network_note"]
    assert "no GitHub enrichment" in report["network_note"]


def test_the_fetch_is_named_before_the_requests(well_run_repo: Path, monkeypatch, capsys):
    _fake_clone(monkeypatch, well_run_repo, "https://github.com/o/r")
    report = _report(capsys, ["https://github.com/o/r"], gh=_gh("PRIVATE", []))
    assert report["network_enrichments"] == [
        "repository fetched from https://github.com/o/r", "visibility question (o/r)"]


@pytest.mark.parametrize("fmt", ["terminal", "markdown", "html"])
def test_every_text_form_names_what_was_sent_when_enrichment_stays_off(
    github_repo: Path, capsys, fmt
):
    assert run([str(github_repo), "--allow-network", "--format", fmt], gh=_gh("PRIVATE", [])) == 0
    out = capsys.readouterr().out
    assert "Sent off this machine:" in out
    assert "visibility question (o/r)" in out
    assert "enrichment auto-disabled" in out


def test_a_grade_from_the_repositorys_own_records_keeps_the_list(
    well_run_repo: Path, monkeypatch
):
    seen: dict = {}

    def authoritative(context, engine, routing, *, sent=()):
        seen["sent"] = sent
        return "the authoritative report"

    monkeypatch.setattr(grade_inputs_projector, "try_authoritative_grade", authoritative)
    monkeypatch.setattr(
        grade_inputs_projector, "decide_routing",
        lambda *a, **k: type("R", (), {"detected_mode": "authoritative"})())
    policy = NetworkPolicy(enabled=False, requested=True, owner="o", repo="r",
                           visibility="private", note="n",
                           enrichments=["visibility question (o/r)"])
    context = RepoContext(resolve_target(str(well_run_repo)))
    assert grade_inputs_projector.grade_context(context, policy=policy) == "the authoritative report"
    assert seen["sent"] == ("visibility question (o/r)",)


def test_the_authoritative_report_carries_what_it_is_given(tmp_path: Path):
    context = RepoContext(resolve_target(str(_canonical_repo(tmp_path / "auth"))))
    report = try_authoritative_grade(
        context, load_engine(), decide_routing(context.root, head_sha=context.head_sha),
        sent=("visibility question (o/r)",))
    assert report is not None and report.mode == "authoritative"
    assert report.network_enrichments == ("visibility question (o/r)",)


def test_a_request_that_raises_is_named():
    def boom(args, *, timeout=30):
        raise OSError("broken pipe")

    policy = NetworkPolicy(enabled=True, requested=True, owner="o", repo="r",
                           visibility="public", note="n")
    with pytest.raises(OSError):
        recording_gh(boom, policy)(["api", "something-new"])
    assert policy.enrichments == ["GitHub request: gh api something-new (o/r) (no answer)"]
