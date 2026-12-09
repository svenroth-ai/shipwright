"""FR-01.18/AC08, finding F-16: which outgoing calls each consent case makes, as a matrix.

The behaviour table of the conversion has no consent axis, so these promise tests carry the
consent cases. Run through the launcher like the other promise tests, judged from every call the
run made (``gh``, networked ``git``, any other program, any socket).

Cases (target x consent flags x visibility of the repository):
no consent; a typed github.com address (the first consent, F-03); the private flag alone on a web
address (F-03); a private repository with both consents; a company GitHub server (never asked, F-01).
"""

from __future__ import annotations

import pytest

from golden.promise_support import PRIVATE_URL, PUBLIC_URL, Bench

pytestmark = pytest.mark.covers("FR-01.18/AC08")

COMPANY_URL = "https://github.example.invalid/acme/app"
FLAGS = {
    "none": (),
    "net": ("--allow-network",),
    "private-alone": ("--allow-network-private",),
    "both": ("--allow-network", "--allow-network-private"),
}


def _calls(result):
    return [call["argv"] for call in result.output["calls"]]


def _names(argv, repository):
    """The call is about the repository: its owner/name, or its owner= and repo= fields."""
    joined = " ".join(argv)
    return any(name in joined or (f"owner={name.split('/')[0]}" in argv and f"repo={name.split('/')[-1]}" in argv)
               for name in repository if "/" in name and not name.startswith("github.com"))

def _shape(result, address, repository):
    """(clones made, visibility questions asked, whether anything else was sent: any call beyond those two counts as GitHub data).

    Every call must have gone through the launcher's seam and been answered (exit 0), be a ``gh``
    or ``git`` call, and name the typed address or the repository it is about."""
    records = result.output["calls"]
    assert all(call["exit"] == 0 for call in records), records
    argvs = [call["argv"] for call in records]
    clones = [a for a in argvs if a[0] == "git" and "clone" in a]
    asks = [a for a in argvs if a[:3] == ["gh", "repo", "view"] and a[4:] == ["--json", "visibility"]]
    beyond = [a for a in argvs if a not in clones and a not in asks]
    assert all(address in a for a in clones), clones
    assert all(a[3] in repository for a in asks), asks
    assert all(a[0] == "gh" for a in beyond), beyond
    # data was sent: at least one gh api call (beyond may also hold gh repo view for the default branch)
    assert not beyond or any(a[:2] == ["gh", "api"] for a in beyond), beyond
    assert all(_names(a, repository) for a in beyond), beyond
    return len(clones), len(asks), bool(beyond)


def _run(bench, target, flags, visibility, clone):
    result = bench.grade(target, "--format", "json", *FLAGS[flags], gh=visibility,
                         clones=(clone,) if clone else ())
    assert result.exit_code == 0, result.output["stderr"]
    return result


@pytest.mark.parametrize("visibility", ["public", "private"])
@pytest.mark.parametrize("flags", list(FLAGS))
def test_local_folder_matrix(flags, visibility, tmp_path):
    bench = Bench(tmp_path / "world", PRIVATE_URL + ".git")
    result = _run(bench, "sample", flags, visibility, None)
    private = visibility == "private"
    expected = {
        "none": (0, 0, False),
        "private-alone": (0, 0, False),
        "net": (0, 1, not private),
        "both": (0, 1, True),
    }[flags]
    assert _shape(result, "", ("example/secret", "github.com/example/secret")) == expected, (flags, visibility, _calls(result))
    assert result.output["report"]["network_enabled"] == expected[2]


@pytest.mark.parametrize("visibility", ["public", "private"])
@pytest.mark.parametrize("flags", list(FLAGS))
@pytest.mark.parametrize("url", [PUBLIC_URL, PRIVATE_URL], ids=["public-address", "private-address"])
def test_github_web_address_matrix(url, flags, visibility, tmp_path):
    """The typed address is the first consent (F-03): the clone and the visibility question happen
    with no flag; a private repository gets nothing more without the private flag."""
    bench = Bench(tmp_path / "world", PRIVATE_URL + ".git")
    result = _run(bench, url, flags, visibility, url)
    private = visibility == "private"
    private_consent = flags in ("private-alone", "both")
    expected = (1, 1, (not private) or private_consent)
    name = url.removeprefix("https://github.com/")
    assert _shape(result, url, (name, url)) == expected, (url, flags, visibility, _calls(result))
    assert result.output["report"]["network_enabled"] == expected[2]


@pytest.mark.parametrize("visibility", ["public", "private"])
@pytest.mark.parametrize("flags", list(FLAGS))
def test_company_github_server_gets_no_github_data(flags, visibility, tmp_path):
    bench = Bench(tmp_path / "world", PRIVATE_URL + ".git")
    result = _run(bench, COMPANY_URL, flags, visibility, COMPANY_URL)
    assert _shape(result, COMPANY_URL, ()) == (1, 0, False), (flags, visibility, _calls(result))
    assert not result.output["report"]["network_enabled"]
