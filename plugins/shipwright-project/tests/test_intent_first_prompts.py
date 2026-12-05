"""Intent pyramid U4: the project skill asks for the intent before any requirement and ends with the summary and the page link.

The skill is prompt text, so these pin what code can pin: the step order, the commands the steps name (each must exist and take the
subcommand the step uses), the FR-table template's canonical header with the ``Capability`` column, and that Step 4 points at the
page instead of pasting the manifest. What the conversation does with them is covered by the shared and compliance tests that run
the same tools on two briefs.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SKILL_DIR = REPO / "plugins" / "shipwright-project" / "skills" / "project"
REFS = SKILL_DIR / "references"
sys.path.insert(0, str(REPO / "shared" / "scripts" / "lib"))

from fr_table_shape import FR_TABLE_HEADER_WITH_CAPABILITY, columns_of_canonical_header  # noqa: E402

pytestmark = [pytest.mark.covers("FR-01.02/AC16"), pytest.mark.covers("FR-01.02/AC17")]  # intent first; page, dialogs and summary


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def test_the_intent_step_sits_between_the_interview_and_the_split_analysis_and_blocks_what_follows():
    skill = _read(SKILL_DIR / "SKILL.md")
    order = [skill.index(h) for h in ("## Step 1: Interview", "## Step 1b: Intent First", "## Step 2: Split Analysis", "## Step 6: Spec Generation")]
    assert order == sorted(order)
    block = skill[order[1]:order[2]]
    assert "BEFORE the first FR" in block and "Steps 2, 3 and 6 do not start without it" in block
    assert "step-1b-intent.md" in skill and (REFS / "step-1b-intent.md").is_file()


def test_the_elicitation_order_is_intent_non_goals_capabilities_scenarios_then_requirements():
    text = _read(REFS / "step-1b-intent.md")
    steps = [text.index(f"{n}. **{name}") for n, name in ((1, "Intent"), (2, "Non-goals"), (3, "Capabilities"), (4, "Key scenarios"), (5, "Then"))]
    assert steps == sorted(steps)
    assert "intent -> non-goals -> capabilities -> scenarios -> FRs -> ACs" in _read(SKILL_DIR / "SKILL.md")
    assert "never the other way round" in _read(REPO / "shared" / "requirement-elicitation.md")


def test_step_6_needs_the_intent_and_every_fr_names_one_capability():
    step6 = _read(REFS / "step-6-spec-gen.md")
    assert "no FR is written before it exists" in step6 and "`Capability` column" in step6 and "## Scenario paths" in step6


def test_the_fr_table_template_and_example_carry_the_capability_header_and_a_scenario_paths_table():
    text = _read(REFS / "spec-generation.md")
    headers = [ln for ln in text.splitlines() if columns_of_canonical_header(ln) is not None]
    assert len(headers) >= 2 and set(headers) == {FR_TABLE_HEADER_WITH_CAPABILITY}
    assert "## Scenario paths" in text and "| SCN | FRs it passes |" in text


def test_step_4_points_at_the_page_runs_the_two_dialogs_and_lets_code_set_the_status():
    step4 = _read(REFS / "step-4-confirmation.md")
    assert "intent_render.py" in step4 and "--summary" in step4 and "Do not paste the manifest" in step4
    assert "intent_confirm_question.py" in step4 and "UNCHANGED" in step4 and "Dialog 2" in step4
    assert "intent_write.py" in step4 and "confirm" in step4 and "Never edit a status by hand" in step4
    assert "Present the manifest" not in step4
    assert step4.index("## 3. The split structure") < step4.index("## 4. Let code set the status") and "Do NOT run it in this step" in step4
    assert "intent_write.py\" confirm" in _read(REFS / "step-8-completion.md")      # confirm last: a confirmed draft is frozen
    assert "continue at Step 1b" in _read(REFS / "step-1-interview.md") and "no `intent.md`" in _read(REFS / "step-6-spec-gen.md")
    assert "Step 4" in _read(SKILL_DIR / "SKILL.md") and "not\nthe manifest text" in _read(SKILL_DIR / "SKILL.md")


def test_step_8_prints_the_capability_summary_and_the_page_link_and_checks_intent_first():
    step8 = _read(REFS / "step-8-completion.md")
    assert step8.count("intent_render.py") >= 1 and "--summary" in step8 and "check_intent_first" in step8
    banner = step8[step8.index("## Print Summary"):]
    assert "intent_render.py --summary" in banner and "page link" in banner


def test_every_command_the_steps_name_exists_and_takes_the_subcommand_they_use():
    named = set()
    for ref in ("step-1b-intent.md", "step-4-confirmation.md", "step-8-completion.md"):
        named |= set(re.findall(r"\{shared_root\}/scripts/tools/(\w+\.py)", _read(REFS / ref)))
    assert {"intent_write.py", "intent_render.py", "intent_confirm_question.py"} <= named
    for tool in named:
        assert (REPO / "shared" / "scripts" / "tools" / tool).is_file(), tool
    for argv in (["intent_write.py", "draft", "--help"], ["intent_write.py", "confirm", "--help"], ["intent_render.py", "--summary", "--help"]):
        done = subprocess.run([sys.executable, str(REPO / "shared" / "scripts" / "tools" / argv[0]), *argv[1:]], capture_output=True, text=True, check=False)
        assert done.returncode == 0, done.stderr
