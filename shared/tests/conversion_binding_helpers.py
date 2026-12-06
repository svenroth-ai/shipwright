"""A tiny plugin repository for the binding-analysis tests (campaign dfp-binding, G11): one plugin, its tests, an optional intent and spec."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib import conversion_binding  # noqa: E402
from lib.conversion_repo_view import open_view  # noqa: E402

T = "plugins/acme/tests"
DEFINITION = {
    "version": 2, "plugin": "acme", "plugin_root": "plugins/acme", "group": "acme", "scope_frs": ["FR-09.01"],
    "skill_path": "plugins/acme/skills/acme/SKILL.md", "prose_inputs": ["plugins/acme/skills/acme/SKILL.md"],
    "runtime_inputs": ["plugins/acme/scripts/tools/acme.py"], "test_roots": [T],
    "enforcement_sources": [{"kind": "hooks", "path": "plugins/acme/hooks/hooks.json"}],
    "outward_commands": [], "other_plugin_callers": [], "truth_table_axes": {"a": ["x", "y"]}, "scenarios": [{"id": "S1", "title": "one"}],
    "unit_profile": "full", "model_for_real_runs": "none", "findings_file": "docs/acme-FINDINGS.md",
}
HOOKS = '{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "uv run \\"${CLAUDE_PLUGIN_ROOT}/scripts/promised.py\\""}]}]}}'
CONFTEST = ('import sys\nfrom pathlib import Path\n\n_ROOT = Path(__file__).resolve().parent.parent\n'
            'for _p in (_ROOT / "scripts" / "lib", _ROOT / "scripts" / "tools", _ROOT / "scripts"):\n    sys.path.insert(0, str(_p))\n')
PLUGIN = {
    "plugins/acme/skills/acme/SKILL.md": "# acme\n",
    "plugins/acme/hooks/hooks.json": HOOKS,
    "plugins/acme/scripts/promised.py": "def gate():\n    return 1\n",
    "plugins/acme/scripts/lib/__init__.py": "",
    "plugins/acme/scripts/lib/core.py": "def core():\n    return 1\n",
    "plugins/acme/scripts/lib/helper.py": "from lib import core\n\n\ndef helper():\n    return core.core()\n",
    "plugins/acme/scripts/lib/lonely.py": "def lonely():\n    return 2\n",
    "plugins/acme/scripts/tools/acme.py": "print('acme')\n",
    f"{T}/conftest.py": CONFTEST,
}
SPEC = ("## Functional Requirements\n\n| ID | Area | Capability | Name | Priority | Description | Basis | Layers |\n|---|---|---|---|---|---|---|---|\n"
        "| FR-09.01 | Acme | CAP-01 | Acme | Must | does a thing | code | unit |\n\n## Scenario paths\n\n| SCN | FRs it passes |\n|---|---|\n| SCN-01 | FR-09.01 |\n\n"
        "### FR-09.01 - Acme\n\n- (E) [AC01] Given a, when b, then c.\n- (E) [AC02] Given d, when e, then f.\n")
INTENT = ("---\nintent_version: 1\nproduct: Acme\n---\n\n## Intent\n\n- INT-01: Acme does things. [confirmed]\n\n## Non-goals\n\n- NG-01: Not a toy. [confirmed]\n\n"
          "## Capabilities\n\n- CAP-01 Do: Acme does a thing. [confirmed]\n\n## Key scenarios\n\n- SCN-01: You run acme. [confirmed]\n")
PLANNING = ".shipwright/planning/01-adopted/spec.md"
INTENT_PATH = ".shipwright/planning/intent.md"
COVER_AC1, COVER_AC2 = '@pytest.mark.covers("FR-09.01/AC01")\n', '@pytest.mark.covers("FR-09.01/AC02")\n'


def build(root: Path, tests: dict[str, str], extra: dict[str, str | None] | None = None, *, spec: bool = True, intent: bool = True) -> Path:
    files = {**PLUGIN, **({PLANNING: SPEC} if spec else {}), **({INTENT_PATH: INTENT} if intent else {}),
             **{f"{T}/{name}": text for name, text in tests.items()}, **(extra or {})}
    for rel, text in files.items():
        if text is None:
            continue
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root


def analyse(root: Path, **kw) -> dict:
    return conversion_binding.analyse(DEFINITION, open_view(root), **kw)


def by_test(data: dict) -> dict[str, dict]:
    """``{"test_x.py::name": row}`` (the test root prefix dropped)."""
    return {t["id"].removeprefix(f"{T}/"): t for t in data["tests"]}


def classes(data: dict) -> dict[str, str]:
    return {k: v["class"] for k, v in by_test(data).items()}


def pytest_file(body: str, header: str = "import pytest\n") -> str:
    return header + "\n" + body
