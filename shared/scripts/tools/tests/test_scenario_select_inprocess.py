"""The two CLIs driven in-process, so their lines count for diff coverage (a subprocess run is invisible to it).
Same throw-away repo as test_scenario_select_cli.py (intent-pyramid U8a: FR-01.31/AC103 to AC105)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from scripts.tools import measure_scenario_selection as meas  # noqa: E402
from scripts.tools import select_scenarios as cli  # noqa: E402

from .test_scenario_select_cli import CONFIG, _write, make_repo  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.31/AC103")


@pytest.fixture
def repo(tmp_path):
    return make_repo(tmp_path)


def _main(module, monkeypatch, repo_dir, *argv: str) -> int:
    monkeypatch.setattr(sys, "argv", [module.__name__, "--project-root", str(repo_dir),
                                      "--config", str(repo_dir / "cfg.json"), *argv])
    return module.main()


def test_check_prints_a_clean_verdict_and_a_json_verdict(repo, monkeypatch, capsys):
    assert _main(cli, monkeypatch, repo, "--check") == cli.EXIT_OK
    assert "consistent" in capsys.readouterr().out
    assert _main(cli, monkeypatch, repo, "--check", "--json") == cli.EXIT_OK
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_check_fails_with_exit_5_on_a_problem(repo, monkeypatch, capsys):
    _write(repo, "cfg.json", json.dumps({**CONFIG, "unbound": {"SCN-14": "hard to test"}}))
    assert _main(cli, monkeypatch, repo, "--check") == cli.EXIT_CHECK
    assert "SCN-04" in capsys.readouterr().out


def test_a_broken_config_is_a_usage_error(repo, monkeypatch, capsys):
    _write(repo, "cfg.json", "{not json")
    assert _main(cli, monkeypatch, repo) == cli.EXIT_USAGE
    assert "select_scenarios:" in capsys.readouterr().err


def test_selection_text_and_json_for_a_changed_file(repo, monkeypatch, capsys):
    _write(repo, "plugins/shipwright-x/scripts/rel.py", "VALUE = 2\n")
    assert _main(cli, monkeypatch, repo, "--frs", "FR-01.11, bogus") == cli.EXIT_OK
    assert "selected SCN-03" in capsys.readouterr().out
    assert _main(cli, monkeypatch, repo, "--json") == cli.EXIT_OK
    out = json.loads(capsys.readouterr().out)
    assert [s["scenario"] for s in out["selected"]] == ["SCN-03"] and "merge_base" in out


def test_text_output_names_a_dropped_scenario(repo, monkeypatch, capsys):
    _write(repo, "cfg.json", json.dumps({**CONFIG, "budget_minutes": 0.5}))
    _write(repo, "plugins/shipwright-x/scripts/rel.py", "VALUE = 2\n")
    assert _main(cli, monkeypatch, repo) == cli.EXIT_OK
    assert "dropped SCN-03" in capsys.readouterr().out


@pytest.mark.covers("FR-01.31/AC105")
def test_history_main_prints_the_table_and_the_json(repo, monkeypatch, capsys):
    # The production helper passes no identity; a CI runner has no global git identity either.
    for key in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
        monkeypatch.setenv(key, "t")
    for key in ("GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        monkeypatch.setenv(key, "t@t.invalid")
    _write(repo, "plugins/shipwright-x/scripts/rel.py", "VALUE = 2\n")
    meas._git(repo, "add", "-A")
    meas._git(repo, "commit", "-q", "-m", "feat: touch release (#1)")
    assert _main(meas, monkeypatch, repo, "history", "--base-ref", "main") == 0
    assert "| commit |" in capsys.readouterr().out
    assert _main(meas, monkeypatch, repo, "history", "--base-ref", "main", "--json") == 0
    assert json.loads(capsys.readouterr().out)["summary"]["iterates"] == 1


@pytest.mark.covers("FR-01.31/AC105")
def test_history_main_exit_codes_for_a_bad_config_and_a_bad_ref(repo, monkeypatch, capsys):
    assert _main(meas, monkeypatch, repo, "history", "--base-ref", "nope") == 3
    _write(repo, "cfg.json", json.dumps({**CONFIG, "minutes": {}}))
    assert _main(meas, monkeypatch, repo, "history", "--base-ref", "main") == 2
    assert "run 'time' first" in capsys.readouterr().err


@pytest.mark.covers("FR-01.31/AC105")
def test_time_main_prints_the_minutes_of_each_scenario(repo, monkeypatch, capsys):
    assert _main(meas, monkeypatch, repo, "time") == 0
    assert "SCN-03" in json.loads(capsys.readouterr().out)
