"""F0 diff-gated markers (iterate-2026-11-29-f0-changelog-slow-git, FR-01.11/AC57).

A marker named in ``suite.diff_gated_markers`` is deselected in local F0 only when the
merge-base diff touches none of its trigger paths; an unknown diff runs everything; the
decision is said, recorded, baked into the unit (so retries, resume and the repro command
see it) and the runner-loaded pytest plugin marks the listed files.
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent))

import scripts.tools.suite_gating as mod  # noqa: E402
from scripts.tools.suite_units import SuiteConfigError, Unit, load_suite_config  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC57")

UNITS = ("shipwright-alpha", "shared/tests")


@pytest.fixture(autouse=True)
def _no_ambient_addopts(monkeypatch):
    """A developer or CI shell's PYTEST_ADDOPTS must not change what these tests decide."""
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)


def _entry(**over):
    base = {"units": ["shipwright-alpha"], "trigger_paths": ["plugins/shipwright-alpha/**"]}
    base.update(over)
    return base


# --------------------------------------------------------------------------- config
def test_parse_accepts_a_valid_entry_and_ignores_comment():
    gates = mod.parse_gates({"_comment": "x", "slow_git": _entry(mark_files=["a/test_*.py"])},
                            UNITS)
    assert gates == (mod.Gate("slow_git", ("shipwright-alpha",),
                              ("plugins/shipwright-alpha/**",) + mod._config_triggers(),
                              ("a/test_*.py",)),)


def test_absent_block_means_no_gates():
    assert mod.parse_gates(None, UNITS) == ()


@pytest.mark.parametrize("raw, needle", [
    ({"slow_git": _entry(units=["shipwright-typo"])}, "unknown unit"),
    ({"slow_git": _entry(extra=1)}, "unknown key"),
    ({"slow_git": _entry(trigger_paths=[])}, "trigger_paths"),
    ({"slow git": _entry()}, "identifier"),
    ({"slow_git": _entry(trigger_paths=["/abs/x"])}, "repo-relative"),
    ({"slow_git": _entry(trigger_paths=["C:/x"])}, "repo-relative"),
    ({"slow_git": _entry(mark_files=["../x.py"])}, "repo-relative"),
    ({"slow_git": _entry(mark_files=[3])}, "mark_files"),
    ({"slow_git\n": _entry()}, "identifier"),
    ({"and": _entry()}, "keyword"),
    ({"slow_git": []}, "JSON object"),
    (["slow_git"], "JSON object"),
])
def test_parse_refuses_a_malformed_entry(raw, needle):
    with pytest.raises(SuiteConfigError, match=needle):
        mod.parse_gates(raw, UNITS)


def test_load_suite_config_carries_the_gates(tmp_path):
    (tmp_path / "shipwright_test_config.json").write_text(json.dumps(
        {"suite": {"diff_gated_markers": {"slow_git": _entry()}}}), encoding="utf-8")
    assert load_suite_config(tmp_path, UNITS).gates[0].marker == "slow_git"


def test_load_suite_config_refuses_a_bad_gate_before_any_subprocess(tmp_path):
    (tmp_path / "shipwright_test_config.json").write_text(json.dumps(
        {"suite": {"diff_gated_markers": {"slow_git": _entry(units=["nope"])}}}),
        encoding="utf-8")
    with pytest.raises(SuiteConfigError, match="unknown unit"):
        load_suite_config(tmp_path, UNITS)


# --------------------------------------------------------------------------- matching
@pytest.mark.parametrize("pattern, path, hit", [
    ("plugins/a/**", "plugins/a/b/c.py", True),
    ("plugins/a/**", "plugins/ab/c.py", False),
    ("shared/*.py", "shared/x.py", True),
    ("shared/*.py", "shared/sub/x.py", False),
    ("**/conftest.py", "conftest.py", True),
    ("**/conftest.py", "a/b/conftest.py", True),
    ("conftest.py", "a/conftest.py", False),
    ("t/test_?.py", "t/test_a.py", True),
])
def test_glob_semantics(pattern, path, hit):
    assert bool(mod.glob_regex(pattern).match(path)) is hit


def test_expand_lists_repo_relative_files_below_the_literal_prefix(tmp_path):
    for rel in ("p/tests/test_a.py", "p/tests/golden/test_b.py", "p/tests/helper.py",
                "q/tests/test_c.py"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("", encoding="utf-8")
    assert mod.expand(tmp_path, "p/tests/**/test_*.py") == [
        "p/tests/golden/test_b.py", "p/tests/test_a.py"]
    assert mod.expand(tmp_path, "missing/**") == []


# --------------------------------------------------------------------------- changed files
def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True).stdout


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    _git(r, "config", "user.email", "t@t")
    _git(r, "config", "user.name", "t")
    for rel in ("keep.txt", "gated/old.py", "gone.txt", "staged.txt", "dirty.txt"):
        (r / rel).parent.mkdir(parents=True, exist_ok=True)
        (r / rel).write_text("x\n", encoding="utf-8")
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "base")
    _git(r, "update-ref", "refs/remotes/origin/main", "HEAD")
    return r


def test_changed_paths_sees_committed_staged_unstaged_untracked_deleted_and_both_rename_sides(repo):
    _git(repo, "mv", "gated/old.py", "moved.py")
    _git(repo, "commit", "-q", "-m", "move out of the gated dir")
    (repo / "staged.txt").write_text("y\n", encoding="utf-8")
    _git(repo, "add", "staged.txt")
    (repo / "dirty.txt").write_text("y\n", encoding="utf-8")
    (repo / "gone.txt").unlink()
    (repo / "new.txt").write_text("n\n", encoding="utf-8")
    changed, why, base = mod.changed_paths(repo)
    assert why == "" and base
    assert changed == {"gated/old.py", "moved.py", "staged.txt", "dirty.txt", "gone.txt",
                       "new.txt"}


def test_changed_paths_is_none_without_origin_main(repo):
    _git(repo, "update-ref", "-d", "refs/remotes/origin/main")
    changed, why, base = mod.changed_paths(repo)
    assert changed is None and "origin/main" in why and base is None


def test_changed_paths_reads_non_ascii_paths_as_utf8(repo):
    (repo / "plugins").mkdir()
    (repo / "plugins" / "caf\u00e9.py").write_text("x\n", encoding="utf-8")
    _git(repo, "-c", "core.quotepath=off", "add", "-A")
    changed, why, _ = mod.changed_paths(repo)
    assert why == "" and "plugins/caf\u00e9.py" in changed
    assert mod.first_match(changed, ["plugins/caf\u00e9.py"])


def test_changed_paths_fails_safe_on_an_unreadable_path(tmp_path):
    def fake(argv, **kw):
        out = (f"{tmp_path}\n" if "--show-toplevel" in argv else
               "abc\n" if "merge-base" in argv else "ok.py\0bad\ufffd.py\0")
        return subprocess.CompletedProcess(argv, 0, out, "")
    changed, why, _ = mod.changed_paths(tmp_path, runner=fake)
    assert changed is None and "UTF-8" in why


def test_changed_paths_fails_safe_below_the_top_level(repo):
    """git prints untracked paths relative to the cwd but diffs relative to the top: a
    sub-directory root would compare mismatched paths, so it runs everything."""
    sub = repo / "plugins"
    sub.mkdir()
    changed, why, _ = mod.changed_paths(sub)
    assert changed is None and "top level" in why


def test_changed_paths_is_none_when_git_cannot_run(tmp_path):
    def boom(*a, **k):
        raise OSError("no git")
    assert mod.changed_paths(tmp_path, runner=boom)[0] is None


# --------------------------------------------------------------------------- decisions
GATE = mod.Gate("slow_git", ("shipwright-alpha",), ("plugins/shipwright-alpha/**",))


def test_untouched_trigger_paths_skip_and_say_ci_still_runs():
    (d,) = mod.decide([GATE], frozenset({"docs/x.md"}), base="abc123")
    assert d.skipped and "CI still runs" in d.line() and "SKIPPED" in d.line()
    assert d.as_dict()["merge_base"] == "abc123"


def test_a_touched_trigger_path_runs_and_names_the_file():
    (d,) = mod.decide([GATE], frozenset({"docs/x.md", "plugins/shipwright-alpha/s.py"}))
    assert not d.skipped and "plugins/shipwright-alpha/s.py" in d.reason


def test_an_unknown_diff_runs_everything():
    (d,) = mod.decide([GATE], None, "no merge base with origin/main")
    assert not d.skipped and "fail safe" in d.reason


# --------------------------------------------------------------------------- applying
def test_compose_never_replaces_an_existing_expression():
    assert mod.compose_markers((), "slow_git") == ("-m", "not slow_git")
    assert mod.compose_markers(("-m", "not slow"), "slow_git") == (
        "-m", "(not slow) and not slow_git")
    # pytest honours the LAST -m, so that is the one composed
    assert mod.compose_markers(("-m", "a", "-m", "b"), "slow_git") == (
        "-m", "a", "-m", "(b) and not slow_git")
    with pytest.raises(SuiteConfigError, match="no expression"):
        mod.compose_markers(("-m",), "slow_git")


def _plugin_project(tmp_path, addopts="-v"):
    p = tmp_path / "plugins" / "shipwright-alpha"
    (p / "tests").mkdir(parents=True)
    (p / "pyproject.toml").write_text(
        f'[tool.pytest.ini_options]\naddopts = "{addopts}"\n', encoding="utf-8")
    (p / "tests" / "test_slow.py").write_text("", encoding="utf-8")
    return tmp_path


def test_apply_bakes_markers_and_the_expanded_file_map_into_the_unit(tmp_path):
    root = _plugin_project(tmp_path)
    unit = Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests")
    gate = replace(GATE, mark_files=("plugins/shipwright-alpha/tests/test_*.py",))
    (gated,) = mod.apply_gates([unit], [gate], mod.decide([gate], frozenset()), root)
    assert gated.markers == ("-m", "not slow_git")
    assert json.loads(gated.gate_payload) == {
        "slow_git": ["plugins/shipwright-alpha/tests/test_slow.py"]}
    assert mod.plugin_args(gated) == ["-p", "shipwright_f0_marks"]


def test_apply_leaves_a_unit_alone_when_the_marker_runs(tmp_path):
    unit = Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests")
    (same,) = mod.apply_gates([unit], [GATE], mod.decide([GATE], None, "x"), tmp_path)
    assert same is unit and mod.plugin_args(same) == []


def test_apply_refuses_to_override_an_addopts_marker_expression(tmp_path):
    root = _plugin_project(tmp_path, addopts="-m 'not slow'")
    unit = Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests")
    with pytest.raises(SuiteConfigError, match="addopts"):
        mod.apply_gates([unit], [GATE], mod.decide([GATE], frozenset()), root)


@pytest.mark.parametrize("name, body", [
    ("pytest.ini", "[pytest]\naddopts = -m smoke\n"),
    ("tox.ini", "[pytest]\naddopts = -msmoke\n"),
    ("setup.cfg", "[tool:pytest]\naddopts = -q -m smoke\n"),
])
def test_apply_refuses_an_ini_marker_expression_too(tmp_path, name, body):
    root = _plugin_project(tmp_path)
    (root / "plugins" / "shipwright-alpha" / name).write_text(body, encoding="utf-8")
    unit = Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests")
    with pytest.raises(SuiteConfigError, match="addopts"):
        mod.apply_gates([unit], [GATE], mod.decide([GATE], frozenset()), root)


def test_apply_refuses_a_marker_expression_from_the_environment(tmp_path, monkeypatch):
    root = _plugin_project(tmp_path)
    monkeypatch.setenv("PYTEST_ADDOPTS", "-m smoke")
    unit = Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests")
    with pytest.raises(SuiteConfigError, match="addopts"):
        mod.apply_gates([unit], [GATE], mod.decide([GATE], frozenset()), root)


def test_apply_allows_addopts_without_a_marker_expression(tmp_path):
    root = _plugin_project(tmp_path, addopts="-v --tb=short --maxfail=3")
    unit = Unit(id="shipwright-alpha", cwd="plugins/shipwright-alpha", target="tests")
    (gated,) = mod.apply_gates([unit], [GATE], mod.decide([GATE], frozenset()), root)
    assert gated.markers == ("-m", "not slow_git") and gated.gate_payload == ""


def test_resolve_without_gates_or_selection_makes_no_git_call(tmp_path, monkeypatch):
    # F0's ONE resolve (suite_selection) feeds both the gates and the unit selection
    from scripts.tools import suite_selection as sel
    from scripts.tools.suite_units import SuiteConfig
    monkeypatch.delenv(sel.ENV_FULL, raising=False)

    def boom(*a, **k):
        raise AssertionError("git must not run")
    units = [Unit(id="a", cwd=".", target="a")]
    run, decisions, selection = sel.resolve(units, SuiteConfig(), tmp_path, runner=boom)
    assert run == units and decisions == [] and selection.full


def test_resolve_announces_each_decision(repo, monkeypatch):
    from scripts.tools import suite_selection as sel
    from scripts.tools.suite_units import SuiteConfig
    monkeypatch.delenv(sel.ENV_FULL, raising=False)
    said = []
    units = [Unit(id="shipwright-alpha", cwd=".", target="t")]
    _, decisions, _ = sel.resolve(units, SuiteConfig(gates=(GATE,)), repo, say=said.append)
    assert decisions[0].skipped and said[0] == decisions[0].line()
    assert mod.manifest_extra(decisions)["diff_gated_markers"][0]["skipped"] is True
    assert mod.manifest_extra([]) == {}
