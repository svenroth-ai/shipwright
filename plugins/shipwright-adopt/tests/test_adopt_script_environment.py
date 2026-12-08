"""Adopt runs inside the TARGET repository, so its scripts must say which env to use.

Reported from a real onboarding: the documented commands were plain
``uv run <script>``, which resolves the environment from the current directory
(the target repo). ``yaml`` and ``jsonschema`` were declared by the plugin but
missing at runtime, and the compliance seeder still exited 0.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

_PLUGIN = Path(__file__).resolve().parents[1]
_SEED = _PLUGIN / "scripts" / "tools" / "seed_adopt_compliance.py"
_DOCS = sorted((_PLUGIN / "skills").rglob("*.md"))
_PROJECT_FLAG = '--project "${CLAUDE_PLUGIN_ROOT}"'
# dev_server.py starts the target's own server: it must keep the target's env.
_TARGET_ENV_SCRIPTS = ("dev_server.py",)
_PYTHON_CALL = re.compile(r"uv run\b(?P<rest>[^`\n]*?(?:\.py\b|\bpython\b)[^`\n]*)")


def _python_calls() -> list[tuple[str, str]]:
    # Shell continuations are joined first, so a script named on the next line counts.
    return [
        (f"{doc.name}: {match.group(0)[:100]}", match.group("rest"))
        for doc in _DOCS
        for match in _PYTHON_CALL.finditer(
            re.sub(r"\\\n\s*", " ", doc.read_text(encoding="utf-8"))
        )
    ]


@pytest.mark.covers("FR-01.13/AC01")
def test_every_documented_python_call_uses_the_plugin_environment():
    calls = _python_calls()
    assert any("generate_adoption_artifacts.py" in rest for _, rest in calls)
    assert any("seed_adopt_compliance.py" in rest for _, rest in calls)
    wrong = [
        where for where, rest in calls
        if not any(name in rest for name in _TARGET_ENV_SCRIPTS)
        and not rest.lstrip().startswith(_PROJECT_FLAG)
    ]
    assert not wrong, f"`uv run` without {_PROJECT_FLAG}: {wrong}"


@pytest.mark.covers("FR-01.13/AC01")
def test_dev_server_keeps_the_target_environment():
    calls = [(w, r) for w, r in _python_calls() if "dev_server.py" in r]
    assert calls
    assert not [w for w, r in calls if _PROJECT_FLAG in r]


def _seed(project: Path, *extra: str, block: str | None = None) -> subprocess.CompletedProcess:
    argv = [str(_SEED), "--project-root", str(project), *extra]
    if block is None:
        command = [sys.executable, *argv]
    else:
        # A `None` entry in sys.modules makes the import raise, as when the
        # package is absent from the environment.
        code = (
            "import runpy, sys; sys.modules[sys.argv[1]] = None; sys.argv = sys.argv[2:];"
            " runpy.run_path(sys.argv[0], run_name='__main__')"
        )
        command = [sys.executable, "-c", code, block, *argv]
    return subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)


@pytest.mark.covers("FR-01.13/AC10")
def test_seeding_exits_zero_when_all_evidence_is_produced(tmp_path):
    proc = _seed(tmp_path)
    assert proc.returncode == 0, proc.stderr[-800:]
    assert json.loads(proc.stdout)["primary"]["failed"] == []
    for name in ("sbom", "change-history", "traceability-matrix", "test-evidence", "dashboard"):
        assert (tmp_path / ".shipwright" / "compliance" / f"{name}.md").is_file(), name


@pytest.mark.covers("FR-01.13/AC10")
def test_seeding_fails_loudly_when_a_dependency_is_missing(tmp_path):
    proc = _seed(tmp_path, block="jsonschema")
    assert proc.returncode == 3, proc.stdout[-800:]
    assert json.loads(proc.stdout)["primary"]["failed"]
    assert "test_links" in proc.stderr and "jsonschema" in proc.stderr


@pytest.mark.covers("FR-01.13/AC10")
def test_seeding_fails_for_a_phase_it_cannot_run(tmp_path):
    proc = _seed(tmp_path, "--phases", "no-such-phase")
    assert proc.returncode == 3, proc.stdout[-800:]
    assert "no-such-phase" in proc.stderr


@pytest.mark.covers("FR-01.13/AC10")
def test_seeding_fails_when_only_the_second_pass_misses_a_report(tmp_path):
    proc = _seed(tmp_path, "--phases", block="jsonschema")
    assert proc.returncode == 3, proc.stdout[-800:]
    assert json.loads(proc.stdout)["primary"]["failed"] == []
    assert "test_links" in proc.stderr
