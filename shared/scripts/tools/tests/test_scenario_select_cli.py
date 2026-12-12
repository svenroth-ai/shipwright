"""The scenario selection CLI, its binding check and the history measurement, on a throw-away git repo
(intent-pyramid U8a: FR-01.11/AC103 the selection, AC104 the binding check, AC105 the measurement)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

from scripts.tools import measure_scenario_selection as meas  # noqa: E402
from scripts.tools import select_scenarios as cli  # noqa: E402
from scripts.tools.scenario_index import Binding  # noqa: E402

TOOLS = Path(cli.__file__).resolve().parent
INTENT = ("---\nintent_version: 1\nproduct: Demo\n---\n\n## Key scenarios\n\n"
          "- SCN-03: You cut a release. [confirmed]\n- SCN-04: You adopt a repo. [confirmed]\n"
          "- SCN-14: You run overnight. [confirmed]\n")
CONFIG = {"max_scenarios": 2, "budget_minutes": 5, "max_hops": 3, "default_minutes": 3, "ignore_names": [],
          "minutes": {"SCN-03": 1.0}, "unbound": {"SCN-04": "no test yet", "SCN-14": "hard to test"}}


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t.invalid",
                           "-c", "commit.gpgsign=false", *args], check=True, capture_output=True, text=True).stdout


def _write(root: Path, rel: str, text: str) -> None:
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path)


def make_repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q", "-b", "main")
    _write(tmp_path, ".shipwright/planning/intent.md", INTENT)
    _write(tmp_path, "cfg.json", json.dumps(CONFIG))
    _write(tmp_path, "plugins/shipwright-x/scripts/rel.py", "VALUE = 1\n")
    _write(tmp_path, "plugins/shipwright-x/tests/test_rel.py",
           'import pytest\npytestmark = pytest.mark.scenario("SCN-03")\n\n'
           'def test_rel():\n    assert "rel.py"\n')
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-q", "-m", "init")
    _git(tmp_path, "update-ref", "refs/remotes/origin/main", "HEAD")
    return tmp_path


def _run(repo: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOLS / "select_scenarios.py"), "--project-root", str(repo),
                           "--config", str(repo / "cfg.json"), "--json", *extra],
                          capture_output=True, text=True, encoding="utf-8")


pytestmark = pytest.mark.covers("FR-01.31/AC103")


def test_a_change_reaches_the_bound_scenario_and_the_run_is_ready_to_start(repo):
    _write(repo, "plugins/shipwright-x/scripts/rel.py", "VALUE = 2\n")
    proc = _run(repo)
    out = json.loads(proc.stdout)
    assert proc.returncode == 0
    assert [s["scenario"] for s in out["selected"]] == ["SCN-03"]
    assert out["selected"][0]["runs"] == [{"root": "plugins/shipwright-x/tests",
                                           "args": ["plugins/shipwright-x/tests/test_rel.py"]}]
    assert out["unbound"] == {"SCN-04": "no test yet", "SCN-14": "hard to test"} and out["merge_base"]


def test_a_change_that_reaches_nothing_selects_nothing_and_still_exits_zero(repo):
    _write(repo, "docs/guide.md", "hello\n")
    proc = _run(repo)
    assert proc.returncode == 0 and json.loads(proc.stdout)["selected"] == []


def test_changed_files_that_cannot_be_worked_out_select_nothing_and_say_so(repo):
    _git(repo, "update-ref", "-d", "refs/remotes/origin/main")
    proc = _run(repo)
    out = json.loads(proc.stdout)
    assert proc.returncode == 3 and out["selected"] == [] and "changed files unknown" in out["error"]


def test_an_unreadable_config_is_a_usage_error(repo):
    _write(repo, "cfg.json", "{not json")
    proc = _run(repo)
    assert proc.returncode == 2 and "cannot read" in proc.stderr


@pytest.mark.covers("FR-01.31/AC104")
def test_the_check_is_clean_when_marks_intent_and_config_agree(repo):
    proc = _run(repo, "--check")
    assert proc.returncode == 0 and json.loads(proc.stdout) == {
        "ok": True, "problems": [], "bound": ["SCN-03"], "unbound": ["SCN-04", "SCN-14"]}


@pytest.mark.covers("FR-01.31/AC104")
@pytest.mark.parametrize("edit,expected", [
    (lambda r: _write(r, "cfg.json", json.dumps({**CONFIG, "unbound": {"SCN-04": "x"}})),
     "SCN-14 has no bound test and no reason"),
    (lambda r: _write(r, "cfg.json", json.dumps({**CONFIG, "unbound": {**CONFIG["unbound"], "SCN-03": "x"}})),
     "SCN-03 is bound AND listed as unbound"),
    (lambda r: _write(r, "cfg.json", json.dumps({**CONFIG, "unbound": {**CONFIG["unbound"], "SCN-77": "x"}})),
     "names SCN-77, which is not a scenario"),
    (lambda r: _write(r, "cfg.json", json.dumps({**CONFIG, "minutes": {}})),
     "SCN-03 is bound but the config has no measured"),
    (lambda r: _write(r, "cfg.json", json.dumps({**CONFIG, "minutes": {"SCN-03": 1, "SCN-04": 1}})),
     "'minutes' names SCN-04, which has no bound test"),
    (lambda r: _write(r, "plugins/shipwright-x/tests/test_other.py", 'pytestmark = pytest.mark.scenario("SCN-99")\n'),
     "SCN-99 is bound in a test but is not a scenario of intent.md"),
    (lambda r: _write(r, "plugins/shipwright-x/tests/test_typo.py", 'pytestmark = pytest.mark.scenario("SCN-3")\n'),
     "is not a literal SCN-nn id"),
])
def test_the_check_names_every_disagreement(repo, edit, expected):
    edit(repo)
    proc = _run(repo, "--check")
    assert proc.returncode == 5 and expected in "\n".join(json.loads(proc.stdout)["problems"])


@pytest.mark.covers("FR-01.31/AC104")
def test_a_repo_without_intent_cannot_be_checked(repo):
    (repo / ".shipwright/planning/intent.md").unlink()
    proc = _run(repo, "--check")
    assert proc.returncode == 2 and "no .shipwright/planning/intent.md" in proc.stderr


# ---------------------------------------------------------------------------- the measurement
@pytest.mark.covers("FR-01.31/AC105")
def test_history_replays_the_selection_on_each_squash_merge(repo):
    _write(repo, "plugins/shipwright-x/scripts/rel.py", "VALUE = 2\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "feat: touch release (#1)")
    _write(repo, "docs/guide.md", "hello\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "docs: words (#2)")
    _write(repo, "docs/other.md", "no pull request number\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "chore: direct push")
    rep = meas.replay(repo, "main", 20, repo / "cfg.json")
    rows = {r["subject"]: r for r in rep["iterates"]}
    assert set(rows) == {"feat: touch release (#1)", "docs: words (#2)"}
    first = rows["feat: touch release (#1)"]
    assert first["reached"] == first["selected"] == ["SCN-03"] and first["minutes"] == 1.0 and first["dropped"] == []
    assert rows["docs: words (#2)"]["reached"] == []
    assert rep["summary"] == {"iterates": 2, "target_holds": 2, "dropped_any": 0, "with_blind_files": 0, "none_reached": 1,
                              "reached_more_than_cap": 0, "max_minutes": 1.0, "max_selected": 1}


@pytest.mark.covers("FR-01.31/AC105")
def test_a_change_that_misses_the_target_is_marked_not_smoothed_over(repo):
    _write(repo, "cfg.json", json.dumps({**CONFIG, "budget_minutes": 0.5}))
    _write(repo, "plugins/shipwright-x/scripts/rel.py", "VALUE = 2\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "feat: touch release (#1)")
    rep = meas.replay(repo, "main", 20, repo / "cfg.json")
    row = rep["iterates"][0]
    assert row["selected"] == [] and row["reached"] == ["SCN-03"] and row["dropped_by_budget"] == 1
    assert row["dropped"] == ["SCN-03"]  # reached but too dear for the budget: shown, not hidden
    assert "| SCN-03 | - | SCN-03 |" in meas._table(rep)


@pytest.mark.covers("FR-01.31/AC105")
def test_timing_runs_the_bound_tests_and_refuses_the_time_of_a_red_run(repo):
    root = repo / "plugins/shipwright-x/tests"
    bound = {"SCN-03": [Binding("plugins/shipwright-x/tests/test_rel.py")]}
    assert meas.time_scenarios(repo, bound)["SCN-03"] >= 0
    (root / "test_rel.py").write_text('import pytest\npytestmark = pytest.mark.scenario("SCN-03")\n\n'
                                      "def test_rel():\n    assert False\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="SCN-03"):
        meas.time_scenarios(repo, bound)


@pytest.mark.covers("FR-01.31/AC104")
def test_a_scenario_dearer_than_the_budget_is_reported_as_never_selectable(repo):
    _write(repo, "cfg.json", json.dumps({**CONFIG, "minutes": {"SCN-03": 6.0}}))
    proc = _run(repo, "--check")
    assert proc.returncode == 5 and "can never be selected" in proc.stdout


@pytest.mark.covers("FR-01.31/AC104")
def test_a_measured_time_of_zero_is_a_config_error(repo):
    _write(repo, "cfg.json", json.dumps({**CONFIG, "minutes": {"SCN-03": 0}}))
    assert _run(repo).returncode == 2


@pytest.mark.covers("FR-01.31/AC105")
def test_history_refuses_to_run_on_unmeasured_minutes(repo):
    _write(repo, "cfg.json", json.dumps({**CONFIG, "minutes": {}}))
    with pytest.raises(cli.ConfigError, match="run 'time' first"):
        meas.replay(repo, "main", 20, repo / "cfg.json")
