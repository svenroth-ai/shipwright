"""The drift sweep tool (intent pyramid U6c): read-only, advisory, one JSON answer.

Run as a subprocess, the way ``release.py prepare`` runs it: the tool puts the compliance plugin on its own ``sys.path``, which
must not leak into (or collide with) this test root's imports.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.covers("FR-01.10/AC21")

TOOL = Path(__file__).resolve().parents[1] / "scripts" / "tools" / "intent_drift_sweep.py"
CATALOG = Path(__file__).resolve().parents[1] / "scripts" / "tests" / "fixtures" / "ac_drift" / "shipwright_catalog.md"


def _run(tool: Path, root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(tool), "--project-root", str(root)], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=300)


def _tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def _project(root: Path) -> None:
    spec = root / ".shipwright" / "planning" / "01-adopted" / "spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text(CATALOG.read_text(encoding="utf-8"), encoding="utf-8")


def test_a_drifting_requirement_is_routed_and_nothing_is_written(tmp_path):
    _project(tmp_path)
    before = _tree(tmp_path)
    done = _run(TOOL, tmp_path)
    out = json.loads(done.stdout)
    assert done.returncode == 0
    assert (out["sweep_version"], out["status"], out["routed"], out["intent"]) == (1, "ok", ["FR-01.01"], "none")
    assert "1 FR(s) routed" in out["detail"] and "CAP and non-goal fit not applicable: no .shipwright/planning/intent.md" in out["detail"]
    assert _tree(tmp_path) == before  # read-only: no report, no audit record, no scratch file


def test_a_declared_intent_is_reported_as_declared(tmp_path):
    _project(tmp_path)
    (tmp_path / ".shipwright" / "planning" / "intent.md").write_text("---\nintent_version: 1\nproduct: demo\n---\n", encoding="utf-8")
    assert json.loads(_run(TOOL, tmp_path).stdout)["intent"] == "declared"


def test_a_project_without_requirements_is_skipped_with_the_reason_never_clean(tmp_path):
    out = json.loads(_run(TOOL, tmp_path).stdout)
    assert (out["status"], out["routed"]) == ("skipped", [])
    assert "nothing was examined" in out["detail"] or "could not read" in out["detail"]


def test_a_tool_without_its_sibling_plugin_says_unavailable_and_exits_zero(tmp_path):
    lone = tmp_path / "shared" / "scripts" / "tools"
    lone.mkdir(parents=True)
    copy = lone / TOOL.name
    shutil.copy2(TOOL, copy)
    project = tmp_path / "project"
    project.mkdir()
    done = _run(copy, project)
    out = json.loads(done.stdout)
    assert done.returncode == 0 and out["status"] == "unavailable" and out["routed"] == []
    assert "could not run" in out["detail"]


def _load_tool():
    import importlib.util

    spec = importlib.util.spec_from_file_location("intent_drift_sweep_under_test", TOOL)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # register before exec (the loader rule)
    spec.loader.exec_module(module)
    return module


def test_a_fault_inside_the_check_is_unavailable_never_a_silent_skip():
    tool = _load_tool()
    assert tool.classify("pass", "advisory - 0 FR(s) routed") == "ok"
    assert tool.classify("skip", "could not read: no spec.md at all") == "skipped"
    assert tool.classify("skip", "I11 broken (cannot load its modules): ImportError: x") == "unavailable"
    assert tool.classify("skip", "I11 broken (internal error): KeyError: 'acs'") == "unavailable"


def test_the_output_is_ascii_so_no_code_page_can_mangle_it(tmp_path):
    _project(tmp_path)
    done = subprocess.run([sys.executable, str(TOOL), "--project-root", str(tmp_path)], capture_output=True, timeout=300)
    done.stdout.decode("ascii")  # the audit's sentence carries an em dash: it travels as a JSON escape
    assert json.loads(done.stdout)["status"] == "ok"


def test_a_directory_named_intent_md_is_not_a_declared_intent(tmp_path):
    (tmp_path / ".shipwright" / "planning" / "intent.md").mkdir(parents=True)
    assert _load_tool()._declared(tmp_path) is False


def test_a_self_referencing_intent_symlink_never_crashes_the_tool(tmp_path):
    link = tmp_path / ".shipwright" / "planning" / "intent.md"
    link.parent.mkdir(parents=True)
    try:
        link.symlink_to(link)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks are not available here")  # test-hygiene: allow-silent-skip - creating a symlink needs a privilege on Windows (an upstream-state gate), the same rule runs on POSIX CI
    assert _load_tool()._declared(tmp_path) is False


@pytest.mark.parametrize("layout", ["plugins", "origin", "cache"])
def test_the_compliance_plugin_is_found_in_every_layout_the_release_ships_in(tmp_path, layout):
    tool = _load_tool()
    where = {"plugins": "plugins/shipwright-compliance", "origin": "origin/shipwright-compliance",
             "cache": "shipwright-compliance/0.2.2"}[layout]
    plugin = tmp_path / where
    (plugin / "scripts" / "audit").mkdir(parents=True)
    (plugin / "scripts" / "audit" / "group_i_drift.py").write_text("", encoding="utf-8")
    if layout == "cache":  # an older version and an orphaned newer one must lose
        for name, orphan in (("0.1.9", False), ("0.3.0", True)):
            other = tmp_path / "shipwright-compliance" / name
            (other / "scripts" / "audit").mkdir(parents=True)
            (other / "scripts" / "audit" / "group_i_drift.py").write_text("", encoding="utf-8")
            if orphan:
                (other / ".orphaned_at").write_text("", encoding="utf-8")
    assert tool.compliance_plugin(tmp_path) == plugin


def test_a_cold_run_leaves_no_bytecode_beside_the_modules_it_imports(tmp_path):
    repo = Path(__file__).resolve().parents[2]
    layout = tmp_path / "layout"
    tools = layout / "shared" / "scripts" / "tools"
    tools.mkdir(parents=True)
    shutil.copy2(TOOL, tools / TOOL.name)
    shutil.copytree(repo / "plugins" / "shipwright-compliance" / "scripts", layout / "plugins" / "shipwright-compliance" / "scripts",
                    ignore=shutil.ignore_patterns("__pycache__", "tests"))
    shutil.copytree(repo / "shared" / "scripts" / "lib", layout / "shared" / "scripts" / "lib", ignore=shutil.ignore_patterns("__pycache__"))
    project = tmp_path / "project"
    _project(project)
    done = _run(tools / TOOL.name, project)
    assert json.loads(done.stdout)["status"] in ("ok", "unavailable"), done.stdout  # the answer is not the point: the layout may lack a sibling
    assert not list(layout.rglob("__pycache__")), [str(p) for p in layout.rglob("__pycache__")]


def test_a_missing_project_root_is_a_usage_error(tmp_path):
    done = _run(TOOL, tmp_path / "nope")
    assert done.returncode == 2 and "no such project root" in done.stderr and not done.stdout.strip()
