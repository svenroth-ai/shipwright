"""The plugin conversion rules live in exactly two documents and no rule can vanish from them."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.covers("FR-01.27/AC71")

ROOT = Path(__file__).resolve().parents[2]
GENERAL = ROOT / "shared" / "prompts" / "plugin-conversion-rules.md"
MONOREPO = ROOT / "docs" / "plugin-conversion-rules.md"
ALL_IDS = {f"P{n}" for n in range(1, 25)} | {"P7a", "P17a"}
MONOREPO_IDS = {"P12", "P14", "P15", "P16", "P21", "P22", "P23", "P24"}
_RULE = re.compile(r"^\*\*(P\d+a?)[ .]", re.MULTILINE)


def _ids(path: Path) -> list[str]:
    return _RULE.findall(path.read_text(encoding="utf-8"))


def test_the_id_set_is_26_rules_and_each_appears_exactly_once_overall():
    found = _ids(GENERAL) + _ids(MONOREPO)
    assert len(ALL_IDS) == 26
    assert sorted(found) == sorted(ALL_IDS), "a rule vanished, doubled or was invented"


def test_the_split_is_the_declared_one_and_the_files_do_not_overlap():
    assert set(_ids(MONOREPO)) == MONOREPO_IDS
    assert set(_ids(GENERAL)) == ALL_IDS - MONOREPO_IDS


def _listed(path: Path, lead: str) -> set[str]:
    line = next((ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.startswith(lead)), None)
    assert line is not None, f"missing '{lead}' line in {path.name}"
    return set(re.findall(r"P\d+a?", line.rsplit(":", 1)[1]))


def test_the_hand_written_id_lists_and_the_count_match_the_headings():
    assert _listed(GENERAL, "Rules the sibling file carries") == MONOREPO_IDS
    assert _listed(MONOREPO, "Rules in the general file") == ALL_IDS - MONOREPO_IDS
    assert f"({len(ALL_IDS - MONOREPO_IDS)} rules)" in GENERAL.read_text(encoding="utf-8")


def test_each_rule_has_a_body_not_just_a_heading():
    for path in (GENERAL, MONOREPO):
        for block in re.split(r"(?m)^(?=\*\*P\d|## )", path.read_text(encoding="utf-8")):
            if not block.startswith("**P"):
                continue
            assert len(block.split("**", 2)[2].strip()) > 80, block[:40]


def test_the_general_file_cites_no_monorepo_only_machinery():
    # CODEOWNERS stays allowed: it is a general GitHub file, named only in the weight-list definition.
    text = GENERAL.read_text(encoding="utf-8")
    for needle in ("ci.yml", "verify_local", "events_layout", "FR-0", "e2e-webui", "hooks-and-pipeline", "fork_run", "check_prompt_mechanics", "merge is blocked"):
        assert needle not in text


def test_the_documents_are_linked_and_claude_md_stays_within_its_cap():
    claude = (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    guide = (ROOT / "docs" / "building-skills-plugins-agents.md").read_text(encoding="utf-8")
    brief = (ROOT / ".shipwright" / "planning" / "campaigns"
             / "2026-10-25-deterministic-first-programme-BRIEF.md").read_text(encoding="utf-8")
    for text in (claude, guide, brief):
        assert "plugin-conversion-rules.md" in text
    assert "docs/plugin-conversion-rules.md" in guide
    assert "shared/prompts/plugin-conversion-rules.md" in guide
    assert len(claude.splitlines()) <= 200


def test_both_documents_stay_under_the_line_cap():
    for path in (GENERAL, MONOREPO):
        assert len(path.read_text(encoding="utf-8").splitlines()) <= 300
