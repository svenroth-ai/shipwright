"""Promise tests of FR-01.18/AC08: nothing about a non-public repository leaves without two consents.

Judged from the calls a run made (the launcher records every ``gh`` call, every networked ``git``
command, every other program and every socket), not from the resulting setting.

One question is allowed after the first consent, the visibility of the repository: the criterion
names it as its one exception (finding F-01, operator decision at gate 1). Unproven here, by
finding: a repository on another GitHub server is asked about on github.com once enrichment is
requested (F-02), and an ``owner/name`` input that is no folder is fetched from github.com without
any flag (F-15). Typing a full github.com address
counts as the first consent for fetching it (F-03, operator decision at gate 1): the web-address
test allows that one fetch without a flag. Questions beyond the fetch are asked for with a flag or
not at all.
"""

from __future__ import annotations

import pytest

from .promise_support import PRIVATE_URL, Bench, records_commits

_NOT_PUBLIC = ("private", "internal", "unverifiable", "absent")
_BOTH = ("--allow-network", "--allow-network-private")


def _sent(result):
    return [call["argv"] for call in result.output["calls"]]


def _is_visibility_question(argv):
    """It names the repository, on github.com and no other server, and asks for its visibility only."""
    repository = ("example/secret", "github.com/example/secret", PRIVATE_URL)
    return (len(argv) == 6 and argv[:3] == ["gh", "repo", "view"] and argv[3] in repository
            and argv[4:] == ["--json", "visibility"])


def _only_the_visibility_question(argvs):
    return len(argvs) <= 1 and all(_is_visibility_question(argv) for argv in argvs)


def _graded(bench, target, *flags, **params):
    result = bench.grade(target, "--format", "json", *flags, **params)
    assert result.exit_code == 0, result.output["stderr"]
    return result


@pytest.mark.covers("FR-01.18/AC08")
@pytest.mark.parametrize("visibility", _NOT_PUBLIC)
def test_ac08_without_both_consents_nothing_about_a_non_public_repository_leaves(visibility, tmp_path):
    bench = Bench(tmp_path / "world", PRIVATE_URL + ".git")
    bench.add_repo("records", records_commits(), PRIVATE_URL + ".git")
    for target in ("sample", "records"):
        for flags in ((), ("--allow-network-private",)):
            assert _sent(_graded(bench, target, *flags, gh=visibility)) == [], (target, flags)
        asked = _graded(bench, target, "--allow-network", gh=visibility)
        assert _only_the_visibility_question(_sent(asked)), (target, _sent(asked))
        assert not asked.output["report"]["network_enabled"], target


@pytest.mark.covers("FR-01.18/AC08")
def test_ac08_with_both_consents_or_for_a_public_repository_the_calls_are_made(tmp_path):
    """The other side of the promise, so that an empty record above cannot mean a deaf recorder."""
    bench = Bench(tmp_path / "world", PRIVATE_URL + ".git")
    for flags, visibility in ((_BOTH, "private"), (("--allow-network",), "public")):
        result = _graded(bench, "sample", *flags, gh=visibility)
        assert result.output["report"]["network_enabled"], visibility
        beyond = [argv for argv in _sent(result) if not _is_visibility_question(argv)]
        assert any(argv[:2] == ["gh", "api"] for argv in beyond), (visibility, _sent(result))


@pytest.mark.covers("FR-01.18/AC08")
@pytest.mark.parametrize("visibility", _NOT_PUBLIC)
def test_ac08_a_private_web_address_is_fetched_and_nothing_more_without_the_private_consent(visibility, tmp_path):
    bench = Bench(tmp_path / "world", PRIVATE_URL + ".git")
    for flags in ((), ("--allow-network",)):
        result = _graded(bench, PRIVATE_URL, *flags, gh=visibility, clones=(PRIVATE_URL,))
        sent = _sent(result)
        assert sent[0][0] == "git" and "clone" in sent[0] and PRIVATE_URL in sent[0], sent
        assert _only_the_visibility_question(sent[1:]), (flags, sent)
        assert not result.output["report"]["network_enabled"], flags
    allowed = _graded(bench, PRIVATE_URL, *_BOTH, gh="private", clones=(PRIVATE_URL,))
    assert allowed.output["report"]["network_enabled"]


@pytest.mark.covers("FR-01.18/AC08")
@pytest.mark.parametrize("visibility", ("private", "internal", "unverifiable"))
def test_ac08_the_one_exception_is_a_single_visibility_question_after_the_first_consent(visibility, tmp_path):
    """Exactly one, not merely at most one, on both grading paths and behind the fetch of a web address."""
    bench = Bench(tmp_path / "world", PRIVATE_URL + ".git")
    bench.add_repo("records", records_commits(), PRIVATE_URL + ".git")
    for target in ("sample", "records"):
        sent = _sent(_graded(bench, target, "--allow-network", gh=visibility))
        assert len(sent) == 1 and _is_visibility_question(sent[0]), (target, sent)
    sent = _sent(_graded(bench, PRIVATE_URL, "--allow-network", gh=visibility, clones=(PRIVATE_URL,)))
    assert len(sent) == 2 and "clone" in sent[0] and _is_visibility_question(sent[1]), sent
