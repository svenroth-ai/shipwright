"""Tests for network_policy — the local-only default + private auto-disable."""

from __future__ import annotations

import pytest

from gh_bridge import GhResult
from network_policy import resolve_network_policy

_REMOTE = "https://github.com/octocat/Hello-World.git"


def _gh(visibility="PUBLIC", *, error=""):
    def fake(_args, *, timeout=30):
        if error:
            return GhResult(ok=False, error=error)
        return GhResult(ok=True, stdout=f'{{"visibility": "{visibility}"}}')
    return fake


@pytest.mark.covers("FR-01.18/AC08")
def test_default_is_local_only():
    p = resolve_network_policy(
        allow_network=False, allow_private=False, remote_url=_REMOTE, gh=_gh())
    assert p.enabled is False
    assert p.requested is False
    assert "local-only" in p.note


@pytest.mark.covers("FR-01.18/AC08")
def test_public_repo_enriches_when_requested():
    p = resolve_network_policy(
        allow_network=True, allow_private=False, remote_url=_REMOTE, gh=_gh("PUBLIC"))
    assert p.enabled is True
    assert (p.owner, p.repo) == ("octocat", "Hello-World")
    assert p.visibility == "public"


@pytest.mark.covers("FR-01.18/AC08")
def test_private_repo_auto_disabled():
    p = resolve_network_policy(
        allow_network=True, allow_private=False, remote_url=_REMOTE, gh=_gh("PRIVATE"))
    assert p.enabled is False
    assert "auto-disabled" in p.note
    assert "--allow-network-private" in p.note


@pytest.mark.covers("FR-01.18/AC08")
def test_private_repo_override_enables():
    p = resolve_network_policy(
        allow_network=True, allow_private=True, remote_url=_REMOTE, gh=_gh("PRIVATE"))
    assert p.enabled is True
    assert p.visibility == "private"


def test_unverifiable_visibility_is_conservative():
    # gh failed (rate-limited) → visibility unknown → auto-disabled unless override.
    p = resolve_network_policy(
        allow_network=True, allow_private=False, remote_url=_REMOTE,
        gh=_gh(error="rate_limited"))
    assert p.enabled is False
    assert "unverifiable" in p.note


def test_unverifiable_with_private_override_enables():
    p = resolve_network_policy(
        allow_network=True, allow_private=True, remote_url=_REMOTE,
        gh=_gh(error="rate_limited"))
    assert p.enabled is True


def test_gh_missing_is_local_only():
    p = resolve_network_policy(
        allow_network=True, allow_private=False, remote_url=_REMOTE,
        gh=_gh(error="not_found"))
    assert p.enabled is False
    assert "gh CLI is not available" in p.note


@pytest.mark.covers("FR-01.18/AC08")
def test_no_github_remote_is_local_only():
    p = resolve_network_policy(
        allow_network=True, allow_private=False,
        remote_url="https://gitlab.com/o/r.git", gh=_gh())
    assert p.enabled is False
    assert "no github.com remote" in p.note


@pytest.mark.covers("FR-01.18/AC08")
def test_record_dedupes_enrichments():
    p = resolve_network_policy(
        allow_network=True, allow_private=False, remote_url=_REMOTE, gh=_gh())
    asked = list(p.enrichments)  # the visibility question is already listed
    assert asked == ["visibility question (octocat/Hello-World)"]
    p.record("code-scanning SARIF")
    p.record("code-scanning SARIF")
    p.record("CI JUnit")
    assert p.enrichments == [*asked, "code-scanning SARIF", "CI JUnit"]


@pytest.mark.covers("FR-01.18/AC08")
@pytest.mark.parametrize("visibility, error", [("PRIVATE", ""), ("INTERNAL", ""), ("", "rate_limited")])
def test_the_one_exception_is_a_single_visibility_question_after_the_first_consent(visibility, error):
    asked = []
    answer = _gh(visibility, error=error)

    def recording(args, *, timeout=30):
        asked.append(list(args))
        return answer(args, timeout=timeout)

    p = resolve_network_policy(
        allow_network=True, allow_private=False, remote_url=_REMOTE, gh=recording)
    assert asked == [["repo", "view", "octocat/Hello-World", "--json", "visibility"]]
    assert p.enabled is False


@pytest.mark.covers("FR-01.18/AC08")
@pytest.mark.parametrize("remote_url", [
    "https://github.mycorp.com/acme/app.git",
    "git@github.mycorp.com:acme/app.git",
    "ssh://git@github.mycorp.com:2222/acme/app.git",
    "https://code.example.invalid/github-team/acme/app",
    "https://code.example.invalid/github/acme/app",
    "/srv/mirrors/github/acme/app",
    "C:\\mirrors\\github/acme/app",
    "github.com/acme/app",  # no scheme and no colon: git reads this as a folder
    "https://github.com.example.invalid/acme/app",
    "https://github.com:token@code.example.invalid/acme/app",
    "https://code.example.invalid#@github.com/acme/app",
])
def test_a_remote_that_is_not_on_github_com_is_never_asked_about(remote_url):
    asked = []

    def recording(args, *, timeout=30):
        asked.append(list(args))
        return GhResult(ok=True, stdout='{"visibility": "PUBLIC"}')

    p = resolve_network_policy(
        allow_network=True, allow_private=True, remote_url=remote_url, gh=recording)
    assert asked == []
    assert p.enabled is False
    assert (p.owner, p.repo) == (None, None)
    assert "no github.com remote" in p.note
