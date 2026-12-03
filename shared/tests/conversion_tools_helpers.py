"""A tiny plugin repository the conversion-tool tests run against (campaign dfp-generator, G5)."""

from __future__ import annotations

import json
from pathlib import Path

SKILL = "plugins/acme/skills/acme/SKILL.md"
DEFINITION = {
    "version": 2, "plugin": "acme", "plugin_root": "plugins/acme", "group": "acme", "scope_frs": ["FR-09.01"],
    "skill_path": SKILL, "prose_inputs": [SKILL, "plugins/acme/skills/acme/references"],
    "prose_exclude": ["plugins/acme/skills/acme/references/keep.md"], "runtime_inputs": ["plugins/acme/scripts/run.py"],
    "test_roots": ["plugins/acme/tests", "shared/tests"],
    "enforcement_sources": [
        {"kind": "hooks", "path": "plugins/acme/hooks/hooks.json"},
        {"kind": "verifier_registry", "path": "shared/verifiers", "match": "^acme"},
        {"kind": "ci_workflow", "path": ".github/workflows/ci.yml", "match": "acme"},
        {"kind": "codeowners", "path": ".github/CODEOWNERS"},
    ],
    "outward_commands": [], "other_plugin_callers": [], "truth_table_axes": {"autonomy": ["guided", "unattended"]},
    "scenarios": [{"id": "S1", "title": "one"}, {"id": "S2", "title": "two"}],
    "unit_profile": "full", "model_for_real_runs": "none", "findings_file": "docs/acme-FINDINGS.md",
}
HOOKS = {"hooks": {"Stop": [{"hooks": [
    {"type": "command", "command": 'uv run "${CLAUDE_PLUGIN_ROOT}/scripts/promised.py"'},
    {"type": "command", "command": 'uv run "${CLAUDE_PLUGIN_ROOT}/scripts/idle.py"'},
    {"type": "command", "command": 'uv run "${CLAUDE_PLUGIN_ROOT}/../../shared/scripts/hooks/common.py"'}]}]}}
CI = ("name: ci\njobs:\n  acme-tests:\n    runs-on: x\n    steps:\n      - run: pytest plugins/acme\n"
      "  other-tests:\n    runs-on: x\n    steps:\n      - run: pytest other\n  lint:\n    runs-on: x\n")
OWNERS = "*  @me\nshared/  @me\nplugins/acme/scripts/protected.py  @me\n"
CONVENTIONS = {"sections": {"constitution": {"rules": [
    {"id": "no-secrets", "mechanism": ["plugins/acme/scripts/idle.py"]}, {"id": "judgement-rule", "mechanism": []}]}}}
FILES = {
    SKILL: "intro\n\n# Step 1\ndo it\n\n## Ask\nask the operator\n",
    "plugins/acme/skills/acme/references/a.md": "# A\ntext\n",
    "plugins/acme/skills/acme/references/keep.md": "# Keep\nstays\n",
    "plugins/acme/scripts/run.py": "x = 1\n",
    "plugins/acme/scripts/promised.py": '"""Gate for FR-09.01/AC01."""\n',
    "plugins/acme/scripts/idle.py": "# no promise\n",
    "plugins/acme/scripts/protected.py": "# owned\n",
    "plugins/acme/hooks/hooks.json": json.dumps(HOOKS),
    "shared/scripts/hooks/common.py": "# serves everyone\n",
    "shared/verifiers/acme_checks.py": 'def check_one():\n    """FR-09.01/AC02."""\n\ndef check_two():\n    pass\n\ndef helper():\n    pass\n',
    "shared/verifiers/other_checks.py": "def check_other():\n    pass\n",
    ".github/workflows/ci.yml": CI, ".github/CODEOWNERS": OWNERS,
    "shared/config/conventions.json": json.dumps(CONVENTIONS),
    "plugins/acme/tests/test_a.py": 'import pytest\n\n@pytest.mark.covers("FR-09.01/AC01")\ndef test_a():\n    scenario = "S1"   # reads SKILL.md\n    pass\n',
    "shared/tests/test_b.py": "def test_b():\n    pass\n",
    ".shipwright/planning/01-adopted/spec.md":
        "### FR-09.01 - Acme\n\n- (E) [AC01] one\n- (E) [AC02] two\n\n### FR-09.02 - Other\n\n- (E) [AC01] x\n",
}


def build_repo(root: Path, extra: dict[str, str] | None = None) -> Path:
    for rel, text in {**FILES, **(extra or {})}.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return root
