"""FR-01.18/AC01, finding F-15: an input shaped ``name/name`` is never fetched from GitHub.

Run through the launcher like the promise tests, judged from every call the run made (``gh``,
networked ``git``, any other program, any socket). A clone of the matching GitHub address is
offered to the run, so a run that tried to fetch would succeed and show in the record.
"""

from __future__ import annotations

import pytest

from golden import world
from golden.promise_support import PUBLIC_URL, Bench

pytestmark = pytest.mark.covers("FR-01.18/AC01")


def _sent(result):
    return [call["argv"] for call in result.output["calls"]]


def test_a_name_slash_name_that_is_no_folder_here_stops_and_nothing_is_sent(tmp_path):
    bench = Bench(tmp_path / "world")
    assert not (bench.path("sample") / "work" / "myapp").exists()
    for flags in ((), ("--allow-network",), ("--allow-network", "--allow-network-private")):
        result = bench.grade("work/myapp", "--format", "json", *flags, clones=("https://github.com/work/myapp",))
        assert result.exit_code == 2, flags
        assert _sent(result) == [], (flags, _sent(result))
        assert "does not exist where the command runs" in result.output["stderr"], flags
        assert "web address must be written in full" in result.output["stderr"], flags
        assert "report" not in result.output and result.output["stdout"] == "", flags


def test_a_relative_folder_that_exists_is_graded_locally_and_nothing_is_sent(tmp_path):
    bench = Bench(tmp_path / "world")
    nested = bench.path("sample") / "work" / "myapp"
    nested.parent.mkdir()
    world._git(bench.world.env, nested.parent, "clone", "-q", str(bench.path("sample")), str(nested))
    result = bench.grade("work/myapp", "--format", "json", clones=("https://github.com/work/myapp",))
    assert result.exit_code == 0, result.output["stderr"]
    assert result.output["report"]["target_display"] == "myapp"
    assert _sent(result) == []


def test_a_full_address_is_still_fetched(tmp_path):
    bench = Bench(tmp_path / "world")
    result = bench.grade(PUBLIC_URL, "--format", "json", clones=(PUBLIC_URL,))
    assert result.exit_code == 0, result.output["stderr"]
    sent = _sent(result)
    assert sent and sent[0][0] == "git" and "clone" in sent[0] and PUBLIC_URL in sent[0], sent
