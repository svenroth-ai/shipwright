"""Shared fixtures of the conversion-definition tests (campaign dfp-generator, G4)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "shared" / "tests" / "fixtures" / "conversion_definitions"
CHANGELOG_P0 = "92dfee9011ad7950f300b7add3cd38c4f3b2bccb"

GOOD = {
    "version": 2, "plugin": "acme", "plugin_root": "tools/acme", "group": "acme-tests", "scope_frs": ["FR-01.01"],
    "skill_path": "tools/acme/skill/SKILL.md", "prose_inputs": ["tools/acme/skill"], "runtime_inputs": ["tools/acme/run.py"], "test_roots": ["tools/acme/tests"],
    "enforcement_sources": [{"kind": "hooks", "path": "tools/acme/hooks.json", "match": "guard"}],
    "outward_commands": ["git push"], "other_plugin_callers": ["tools/other/call.py"],
    "truth_table_axes": {"autonomy": ["guided", "unattended"]},
    "scenarios": [{"id": "S1", "title": "first", "axes": {"autonomy": "guided"}}],
    "unit_profile": "full", "model_for_real_runs": "opus", "findings_file": "docs/acme-FINDINGS.md",
}
FILES = {"tools/acme/skill/SKILL.md": "x", "tools/acme/run.py": "x", "tools/acme/tests/test_a.py": "x",
         "tools/acme/hooks.json": '{"guard": 1}', "tools/other/call.py": "x"}
SPEC = "| ID | Area |\n|---|---|\n| FR-01.01 | x |\n\n### FR-01.02 - y\n"
CFG = {"suite": {"ci_groups": {"groups": {"acme-tests": {"roots": ["tools/acme/tests", "shared/tests"]},
                                          "other": {"roots": ["more/tests"]}}}}}


def _repo(tmp_path: Path, extra: dict[str, str] | None = None) -> Path:
    for rel, text in {**FILES, **(extra or {})}.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return tmp_path


def _monorepo(tmp_path: Path, cfg=CFG, registry=None) -> Path:
    extra = {".shipwright/planning/01-adopted/spec.md": SPEC, "shipwright_test_config.json": json.dumps(cfg)}
    if registry is not None:
        extra["shared/config/plugin_conversion.json"] = json.dumps(registry)
    return _repo(tmp_path, extra)


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                           "-c", "core.hooksPath=", *args],
                          capture_output=True, text=True, check=True)
    return done.stdout.strip()


def _messages(problems) -> str:
    return "\n".join(str(p) for p in problems)
