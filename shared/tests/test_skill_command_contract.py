"""Skill text is runtime code: every ``uv run`` line of the iterate skill is checked against its script.

A session copies the command lines it reads. A wrong location, a missing required flag or a sub-command the
script lacks surfaces only as an error the session then guesses a correction for. ``lib/skill_command_contract``
reads the lines and the scripts' argparse declarations statically; this file holds the text to it and keeps the item field names and the script-location table in line with the
tools. The checker's own rules are pinned on synthetic scripts in ``test_skill_command_contract_checker``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from lib import skill_command_contract as scc

pytestmark = pytest.mark.covers("FR-01.11/AC166")

REPO = Path(__file__).resolve().parents[2]
ITERATE = REPO / "plugins" / "shipwright-iterate"
SKILL_REFS = ITERATE / "skills" / "iterate" / "references"
ROOTS = {
    "{shared_root}": REPO / "shared",
    "{plugin_root}": ITERATE,
    "{maintainer_checkout}": REPO,
    "{test_plugin_root}": REPO / "plugins" / "shipwright-test",
}


def _text_files() -> list[Path]:
    return sorted((ITERATE / "skills").rglob("*.md")) + sorted((ITERATE / "agents").glob("*.md"))


def test_every_command_line_in_the_iterate_text_matches_its_script():
    problems = scc.check_files(_text_files(), ROOTS, REPO)
    assert not problems, "\n" + "\n".join(str(p) for p in problems)


def test_the_check_reads_a_real_number_of_commands():
    n = sum(len(scc.extract_commands(f, f.name)) for f in _text_files())
    assert n > 100, f"only {n} command lines found - the extractor stopped reading the text"


# --- item field names and the location table ----------------------------------------------------------------

def test_ac_item_fields_in_the_skill_are_the_ones_the_tool_documents():
    doc = (REPO / "shared" / "scripts" / "tools" / "ac_decision.py").read_text(encoding="utf-8")
    block = doc[doc.index('{"items"'):doc.index("With ``--run-id``")]
    fields = set(re.findall(r'"([a-z_]+)":', block))
    assert {"new_text", "old_text", "owner_fr", "restores_ac", "files"} <= fields, fields
    skill = (SKILL_REFS / "path-a-feature.md").read_text(encoding="utf-8")
    missing = sorted(f for f in fields if f"`{f}`" not in skill and f'"{f}"' not in skill)
    assert not missing, f"path-a-feature.md does not name the item field(s) {missing} the ac_decision.py docstring documents"


def _table_rows() -> list[tuple[str, str]]:
    text = (SKILL_REFS / "script-locations.md").read_text(encoding="utf-8")
    return re.findall(r"^\| `([a-z_]+\.py)` \| `(\{[a-z_]+\}/[^`]+)` \|", text, flags=re.MULTILINE)


def test_location_table_paths_exist_and_match_the_command_lines():
    rows = _table_rows()
    assert len(rows) >= 9
    used: dict[str, set[str]] = {}
    for f in _text_files():
        for c in scc.extract_commands(f, f.name):
            used.setdefault(Path(c.script).name, set()).add(c.script)
    for name, written in rows:
        root, rel = written.split("/", 1)
        assert (ROOTS[root] / rel).is_file(), f"{written} does not exist"
        assert Path(written).name == name
        assert used.get(name), f"{name} is in the table but no command line in the skill runs it"
        assert used[name] == {written}, f"{name}: commands write {used[name]}, table says {written}"
    text = (SKILL_REFS / "script-locations.md").read_text(encoding="utf-8")
    assert "`ac_catalog.py`" in text and "library with no command line" in text
    assert (REPO / "shared" / "scripts" / "lib" / "ac_catalog.py").is_file()
