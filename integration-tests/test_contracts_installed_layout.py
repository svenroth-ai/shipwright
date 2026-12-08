"""`shared.contracts.*` must resolve their plugins from an INSTALLED plugin cache.

The cache puts a plugin at ``<cache>/shipwright/<plugin>/<version>/`` next to
``<cache>/shipwright/shared/``; there is no ``plugins/`` level. Each test builds
that layout from the real files and runs it from a separate target project.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
_SKIP = shutil.ignore_patterns("__pycache__", "tests", ".venv", ".pytest_cache")


def _install(cache: Path, plugin: str, version: str = "9.9.9") -> Path:
    root = cache / plugin / version
    for part in (".claude-plugin", "scripts"):
        shutil.copytree(REPO_ROOT / "plugins" / plugin / part, root / part, ignore=_SKIP)
    return root


def _cache(tmp_path: Path, *plugins: str) -> Path:
    cache = tmp_path / "cache" / "shipwright"
    for part in ("contracts", "scripts"):
        shutil.copytree(REPO_ROOT / "shared" / part, cache / "shared" / part, ignore=_SKIP)
    for plugin in plugins:
        _install(cache, plugin)
    return cache


def _stale_mirror(cache: Path, plugin: str) -> None:
    """An outdated ``plugins/<plugin>`` mirror (``ensure_shared_cache.py`` copies, no marker)."""
    root = cache / "plugins" / plugin
    for relative in ("scripts/lib", "scripts/tools", ".claude-plugin"):
        (root / relative).mkdir(parents=True, exist_ok=True)
    (root / ".claude-plugin" / "plugin.json").write_text("{}", encoding="utf-8")
    for module in ("classify_complexity", "data_collector"):
        (root / "scripts" / "lib" / f"{module}.py").write_text(
            "raise ImportError('stale mirror')\n", encoding="utf-8")


def _target(tmp_path: Path) -> Path:
    target = tmp_path / "target"
    specs = target / ".shipwright" / "planning" / "iterate"
    specs.mkdir(parents=True)
    (specs / "declared-boundary-spec.md").write_text(
        "## Affected Boundaries\n\n| Producer | Consumer | Format |\n|---|---|---|\n"
        "| `writer.py` | `reader.py` | json |\n", encoding="utf-8")
    (specs / "missed-declaration-spec.md").write_text("# no boundaries\n", encoding="utf-8")
    (target / "shipwright_events.jsonl").write_text(json.dumps({
        "description": "missed-declaration-spec", "commit": "abc1234",
        "changed_files": ["settings.json"]}) + "\n", encoding="utf-8")
    return target


def _run_report(cache: Path, target: Path) -> subprocess.CompletedProcess[str]:
    script = cache / "shipwright-test" / "9.9.9" / "scripts" / "tools" / "boundary_coverage_report.py"
    # -I -S: no PYTHONPATH and no site-packages, so nothing from this checkout can help.
    return subprocess.run(
        [sys.executable, "-I", "-S", str(script), "--project-root", str(target), "--print-json"],
        cwd=target, capture_output=True, text=True, timeout=120, check=False)


@pytest.mark.covers("FR-01.06/AC15", "FR-01.06/AC16")
def test_boundary_report_runs_from_an_installed_plugin(tmp_path: Path) -> None:
    cache = _cache(tmp_path, "shipwright-test", "shipwright-iterate")
    _stale_mirror(cache, "shipwright-iterate")
    proc = _run_report(cache, _target(tmp_path))
    assert proc.returncode == 0, proc.stderr
    summary = json.loads(proc.stdout)["summary"]
    assert (summary["total_boundaries"], summary["drift_signals"]) == (1, 1)


@pytest.mark.covers("FR-01.06/AC15")
def test_boundary_report_names_the_missing_plugin(tmp_path: Path) -> None:
    cache = _cache(tmp_path, "shipwright-test")
    proc = _run_report(cache, _target(tmp_path))
    assert proc.returncode != 0
    assert "shipwright-iterate is not installed" in proc.stderr


def _import_compliance(cache: Path) -> subprocess.CompletedProcess[str]:
    code = (
        "import sys; sys.path.append(sys.argv[1]); "
        "import shared.contracts.compliance as c; "
        "print(sys.modules[c.collect_all.__module__].__file__)"
    )
    # No -S here: the compliance collector may use packages its environment declares.
    return subprocess.run(
        [sys.executable, "-I", "-c", code, str(cache)],
        cwd=cache.parent, capture_output=True, text=True, timeout=120, check=False)


@pytest.mark.covers("FR-01.13/AC01")
def test_compliance_contract_loads_the_installed_version(tmp_path: Path) -> None:
    cache = _cache(tmp_path, "shipwright-compliance")
    _stale_mirror(cache, "shipwright-compliance")
    proc = _import_compliance(cache)
    assert proc.returncode == 0, proc.stderr
    assert cache / "shipwright-compliance" / "9.9.9" in Path(proc.stdout.strip()).parents


@pytest.mark.covers("FR-01.13/AC01")
def test_compliance_contract_names_the_missing_plugin(tmp_path: Path) -> None:
    proc = _import_compliance(_cache(tmp_path))
    assert proc.returncode != 0
    assert "shipwright-compliance is not installed" in proc.stderr
