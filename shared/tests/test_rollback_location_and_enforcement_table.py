"""What the shipped migration rules and the constitution's hook table tell a project."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "shared" / "templates" / "rules" / "migrations.md.template"
CONSTITUTION = ROOT / "shared" / "constitution.md"
ROLLBACK_DIR = "supabase/migrations/_rollback/"


@pytest.mark.covers("FR-01.05/AC16")
def test_the_migration_rules_put_every_rollback_file_in_the_rollback_folder() -> None:
    text = TEMPLATE.read_text(encoding="utf-8")
    paths = re.findall(r"supabase/migrations/\S*_down\.sql", text)
    assert paths, "the rules must show a rollback file"
    assert [p for p in paths if not p.startswith(ROLLBACK_DIR)] == []
    rules = text.split("## Migration Rules", 1)[1].split("\n## ", 1)[0]
    assert ROLLBACK_DIR in rules


@pytest.mark.covers("FR-01.05/AC11")
def test_the_constitution_hook_table_names_the_git_blocks() -> None:
    text = CONSTITUTION.read_text(encoding="utf-8")
    table = text.split("## Programmatic Enforcement", 1)[1]
    (row,) = [line for line in table.splitlines() if line.startswith("| `validate_command.sh`")]
    assert "git reset --hard" in row
    assert "--no-verify" in row
