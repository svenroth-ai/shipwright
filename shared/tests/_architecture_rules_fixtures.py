"""Shared fixtures for the ``render_architecture_rules.py`` tests (split for bloat hygiene).

The rule set every test renders, the conventions.md scaffold project step 7 leaves
behind, and a runner that captures the tool's exit code and output. Used by
``test_render_architecture_rules.py`` and ``test_render_architecture_rules_names.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "scripts" / "tools"))
import render_architecture_rules as rar  # noqa: E402

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "agent-docs" / "conventions.md.template"
RULES = [
    {"id": "lint-rule", "text": "No raw client outside lib.", "why": "One place to change it.",
     "enforcement": "validator",
     "lint": {"tool": "eslint", "target": "eslint.config.mjs", "block": {"rules": {"no-restricted-imports": "error"}}}},
    {"id": "judge", "text": "Keep routes thin.", "why": "Logic belongs in lib.", "enforcement": "prompt-only (judgement)"},
    {"id": "legacy-note", "text": "Needs a human.", "why": "Not mechanical.",
     "enforcement": "prompt-only (mechanisable)", "note": "No linter rule yet."},
]


def _scaffold(project: Path) -> Path:
    """What project step 7 leaves behind: the template with everything but the rules placeholder filled."""
    text = TEMPLATE.read_text(encoding="utf-8").replace("{PROJECT_NAME}", "demo").replace("{PROFILE_NAME}", "demo-stack")
    text = text.replace("{FOLDER_STRUCTURE}", "src/")
    path = project / ".shipwright" / "agent_docs" / "conventions.md"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    return path


def _run(project, capsys, *extra):
    code = rar._main(["--project-root", str(project), *extra])
    out, err = capsys.readouterr()
    return code, out, err
