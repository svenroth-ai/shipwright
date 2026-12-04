"""``dry`` replays a built run without a model, through the generic loader, and reproduces the committed replay trace (G10b)."""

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


def _build(tmp_path, home, monkeypatch, scenario: str, layout: str | None = None) -> Path:
    monkeypatch.setattr(fullrun_tree, "WORK_ROOT", home)
    out = tmp_path / "run"
    argv = ["build", scenario, "--out", str(out), "--repo", str(_REPO)] + (["--layout", layout] if layout else [])
    runscenario.main(argv)
    return out


# The scenarios that run the whole release flow with the default answers and no injected fault: the dry run can reproduce them.
# (A scenario with a fault hook, such as S11b or S12c, differs from its trace by design: a model run gets the fault through
# the environment, the replay driver gets it between steps.)
@pytest.mark.covers("FR-01.11/AC98")
@pytest.mark.parametrize("scenario, layout", [("S1", "legacy"), ("S1", "drops"), ("S12a", None), ("S14a", None)])
def test_dry_reproduces_the_committed_replay_trace_step_by_step(tmp_path, home, monkeypatch, capsys, isolated_imports, scenario, layout):
    out = _build(tmp_path, home, monkeypatch, scenario, layout)
    runscenario.main(["dry", "--out", str(out)])
    steps = json.loads((out / "dry_steps.json").read_text(encoding="utf-8"))
    assert steps and all(s["exit_code"] == 0 for s in steps)
    assert (out / "dry_commands.json").is_file()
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
@pytest.mark.parametrize("scenario", ["S10", "S3"])  # S10 is captured at a later step, S3 at the first: neither calls a release flow
def test_dry_refuses_a_run_that_was_captured_at_a_step(tmp_path, home, monkeypatch, isolated_imports, scenario):
    out = _build(tmp_path, home, monkeypatch, scenario)
    assert json.loads((out / "run.json").read_text(encoding="utf-8"))["kind"] == "step"
    with pytest.raises(SystemExit) as stopped:
        runscenario.main(["dry", "--out", str(out)])
    assert "dry replays a whole release flow" in str(stopped.value)
    assert not (out / "dry_steps.json").exists()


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
    out = _build(tmp_path, home, monkeypatch, "S1", "legacy")
    (out / "final.txt").write_text("RUN-END\n", encoding="utf-8")
    with pytest.raises(SystemExit) as stopped:
        runscenario.main(["dry", "--out", str(out)])
    assert "final.txt" in str(stopped.value) and not (out / "dry_steps.json").exists()
    (out / "dry_steps.json").write_text("[]", encoding="utf-8")
    with pytest.raises(SystemExit) as mixed:
        runscenario.main(["collect", "--out", str(out)])
    assert "dry replay and model evidence" in str(mixed.value)
