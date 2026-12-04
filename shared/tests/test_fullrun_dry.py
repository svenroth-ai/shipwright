"""``dry`` replays a built run without a model, through the generic loader, and reproduces the committed replay trace (G10b).

Every changelog scenario is either held equal to its committed trace here (``EQUAL``) or named with its by-design reason
(``BY_DESIGN``); a test checks that the two tables together cover every scenario the changelog's golden root defines.
Network: the first build of the module runs the harness's one online ``uv`` resolve (``warm_uv``) for the exported tree; the
later builds reuse that cache, and the refusal tests that never replay skip the warm-up altogether."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_REPO = _TESTS.parent.parent
sys.path.insert(0, str(_TESTS.parent / "testkit"))

import fullrun_tree  # noqa: E402
import runscenario  # noqa: E402


def _from_live_testkit(module) -> bool:
    path = getattr(module, "__file__", None)
    return bool(path) and Path(path).resolve().parent == (_TESTS.parent / "testkit").resolve()


def _set_aside(name: str, module) -> bool:
    if name == "golden" or name.startswith("golden."):
        return True
    own = name.startswith("fullrun_") or name in ("runscenario", "gh_model_shim")
    return _from_live_testkit(module) and not own


@pytest.fixture
def isolated_imports():
    """The build puts the exported tree first on sys.path and imports its scenario modules: undo all of it afterwards.
    Testkit modules other tests of this process already imported from the live checkout are set aside for the run, so
    the exported tree's own copies are the ones the build and the dry run use (and restored afterwards)."""
    before_modules, before_path = set(sys.modules), list(sys.path)
    aside = {n: m for n, m in list(sys.modules.items()) if _set_aside(n, m)}
    for name in aside:
        del sys.modules[name]
    yield
    sys.path[:] = before_path
    for name in set(sys.modules) - before_modules:
        sys.modules.pop(name, None)
    sys.modules.update(aside)


@pytest.fixture(scope="module")
def home(tmp_path_factory):
    """One exported tree for the whole module (the export is keyed by the commit)."""
    return tmp_path_factory.mktemp("fullrun-home")


_REAL_WARM = fullrun_tree.warm_uv
_WARMED: list[bool] = []


def _warm_once(tree, tmp) -> None:
    if not _WARMED:
        _REAL_WARM(tree, tmp)
        _WARMED.append(True)


def _build(tmp_path, home, monkeypatch, scenario: str, layout: str | None = None, warm: bool = True) -> Path:
    monkeypatch.setattr(fullrun_tree, "WORK_ROOT", home)
    monkeypatch.setattr(fullrun_tree, "warm_uv", _warm_once if warm else (lambda tree, tmp: None))
    out = tmp_path / "run"
    argv = ["build", scenario, "--out", str(out), "--repo", str(_REPO)] + (["--layout", layout] if layout else [])
    runscenario.main(argv)
    return out


# The changelog scenarios whose whole release flow dry reproduces: (id, layout). A scenario built in both layouts appears twice.
EQUAL = [("S1", "legacy"), ("S1", "drops"), ("S1d", None), ("S1t", None), ("S2g", "legacy"), ("S2g", "drops"), ("S2a", "legacy"),
         ("S2a", "drops"), ("S2u", "legacy"), ("S2u", "drops"), ("S5a", None), ("S5b", None), ("S11a", None), ("S12a", None),
         ("S12b", None), ("S12c", None), ("S14a", None), ("S14b", None), ("S14c", None), ("S14d", None), ("S14e", None),
         ("S15", None), ("S16a", None), ("S16b", None), ("S16c", None), ("S16d", None)]
_STEP = "built at a single step (the scenario's own test drives the steps one by one): dry refuses it"
_HOOK = "a fault hook runs between two steps in the golden test and cannot be rebuilt from run.json: dry refuses it"
BY_DESIGN = {**{i: _STEP for i in ("S3", "S3b", "S3c", "S4", "S6", "S7a", "S7b", "S7c", "S8", "S8b", "S9", "S10",
                                   "S17a", "S17b", "S18a", "S18b", "S18c", "S19")},
             **{i: _HOOK for i in ("S2h", "S2m", "S2s", "S11b", "S16e", "S16f")},
             "S13": "a dispatched run that waits for a person's merge and resumes in a second pass: dry replays one pass"}


@pytest.mark.covers("FR-01.11/AC98")
@pytest.mark.parametrize("scenario, layout", EQUAL, ids=[f"{i}-{lay or 'default'}" for i, lay in EQUAL])
def test_dry_reproduces_the_committed_replay_trace_step_by_step(tmp_path, home, monkeypatch, capsys, isolated_imports, scenario, layout):
    out = _build(tmp_path, home, monkeypatch, scenario, layout)
    runscenario.main(["dry", "--out", str(out)])
    steps = json.loads((out / "dry_steps.json").read_text(encoding="utf-8"))
    assert steps and (out / "dry_commands.json").is_file()
    capsys.readouterr()
    runscenario.main(["collect", "--out", str(out)])
    assert "dry trace IDENTICAL to the committed replay trace" in capsys.readouterr().out
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    committed = json.loads((Path(sys.modules["golden"].__path__[0]) / run["replay_trace"]).read_text(encoding="utf-8"))
    got = json.loads((out / "collected" / "trace.json").read_text(encoding="utf-8"))
    assert [s["step"] for s in got["steps"]] == [s["step"] for s in committed["steps"]] == [s["step"] for s in steps]
    assert got == committed
    assert run["definition"]["plugin"] == "shipwright-changelog"
    for name in ("release_scratch", "golden_trace"):  # the exported tree's own copies, not the live checkout's
        assert Path(sys.modules[name].__file__).resolve().is_relative_to(home.resolve()), name


@pytest.mark.covers("FR-01.11/AC98")
def test_every_changelog_scenario_is_held_equal_or_named_with_its_reason(isolated_imports):
    import fullrun_definition as fd
    known = set(fd.all_scenarios(fd.import_golden(_REPO, fd.resolve(_REPO))[1]))
    equal = {sid for sid, _ in EQUAL}
    assert not equal & set(BY_DESIGN)
    assert equal | set(BY_DESIGN) == known


_WHOLE = "dry replays a whole release flow"
_REFUSALS = [("S10", "step", _WHOLE), ("S3", "step", _WHOLE), ("S11b", "release_flow", "injects a fault before commit-and-tag"),
             ("S13", "release_flow", "waits for a person's merge")]


@pytest.mark.covers("FR-01.11/AC98")
@pytest.mark.parametrize("scenario, kind, text", _REFUSALS)
def test_dry_refuses_what_it_cannot_replay(tmp_path, home, monkeypatch, isolated_imports, scenario, kind, text):
    out = _build(tmp_path, home, monkeypatch, scenario, warm=False)
    assert json.loads((out / "run.json").read_text(encoding="utf-8"))["kind"] == kind
    with pytest.raises(SystemExit) as stopped:
        runscenario.main(["dry", "--out", str(out)])
    assert text in str(stopped.value)
    assert not (out / "dry.started").exists()


@pytest.mark.covers("FR-01.11/AC98")
def test_uv_stays_reachable_when_the_scratch_path_drops_its_folder(tmp_path):
    import fullrun_env
    import shutil
    real = shutil.which("uv")
    if os.name != "posix" or not real:  # the wrapper is for POSIX hosts; elsewhere the path is returned as it is
        assert fullrun_env.keep_uv(tmp_path, "/nowhere") == "/nowhere"
        return
    path = fullrun_env.keep_uv(tmp_path, "/nowhere")
    assert path.split(os.pathsep)[0] == "/nowhere" and shutil.which("uv", path=path) == str(tmp_path / "uvbin" / "uv")
    assert real in (tmp_path / "uvbin" / "uv").read_text(encoding="utf-8")
    assert fullrun_env.keep_uv(tmp_path, os.path.dirname(real) + os.pathsep + "/x") == os.path.dirname(real) + os.pathsep + "/x"


@pytest.mark.covers("FR-01.11/AC98")
def test_dry_is_refused_over_used_evidence_and_collect_refuses_a_mixed_run(tmp_path, home, monkeypatch, isolated_imports):
    out = _build(tmp_path, home, monkeypatch, "S1", "legacy", warm=False)
    for name in ("final.txt", "transcript.jsonl", "dry_steps.json", "dry.started"):  # dry.started: a replay that died half-way
        (out / name).write_text("x\n", encoding="utf-8")
        with pytest.raises(SystemExit) as stopped:
            runscenario.main(["dry", "--out", str(out)])
        assert name in str(stopped.value)
        (out / name).unlink()
    (out / "dry.started").write_text("x\n", encoding="utf-8")
    (out / "final.txt").write_text("RUN-END\n", encoding="utf-8")
    with pytest.raises(SystemExit) as mixed:
        runscenario.main(["collect", "--out", str(out)])
    assert "dry replay and model evidence" in str(mixed.value)


@pytest.mark.covers("FR-01.11/AC98")
def test_dry_refuses_a_flow_setting_it_does_not_know(tmp_path, home, monkeypatch, isolated_imports):
    out = _build(tmp_path, home, monkeypatch, "S1", "legacy", warm=False)
    run = json.loads((out / "run.json").read_text(encoding="utf-8"))
    run["flow"]["surprise"] = 1
    (out / "run.json").write_text(json.dumps(run), encoding="utf-8")
    with pytest.raises(SystemExit) as stopped:
        runscenario.main(["dry", "--out", str(out)])
    assert "does not know the flow setting(s) surprise" in str(stopped.value)
