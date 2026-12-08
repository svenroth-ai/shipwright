"""The conversion check on shipwright-grade (dfp-grade Tz): a single command below ``scripts/tools/``.

The changelog cases are in ``test_check_plugin_conversion.py``. This file holds what grade adds: the real
tree and its bundle pass, a mechanic that returns to the prose is caught, and the bundle check follows a
nested CLI and a ``${CLAUDE_PLUGIN_ROOT}`` citation.
This root is coupled to the grade plugin: F0's diff selection does not run it for a grade-only change, CI does.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # shared/scripts/tools: imported by bare name

import check_plugin_conversion as cpc  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.18")

REPO = Path(__file__).resolve().parents[4]
CLI = "origin/shipwright-grade/scripts/tools/grade.py"
OK = lambda *a, **k: SimpleNamespace(returncode=0, stderr="")  # noqa: E731
OFFENDERS = {
    "G1": "3. **Route** authoritative-vs-heuristic",
    "G2": 'uv run --project "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/tools/grade.py" .   # a local repo',
    "G3": "git clone --depth 500 <url>",
}


def entry() -> dict:
    return cpc.load_entry("shipwright-grade")


def test_the_real_grade_tree_is_converted():
    ent = entry()
    assert cpc.check_prose(REPO, ent) + cpc.check_code(REPO, ent) + cpc.check_export(REPO, ent) == []


def test_the_codex_bundle_resolves_the_nested_cli():
    assert cpc.check_bundle(REPO, entry()) == []  # the real build, and the CLI really starts from the bundle copy


def _copy_prose(root: Path) -> dict:
    ent = entry()
    shutil.copytree(REPO / Path(ent["skill"]).parent, root / Path(ent["skill"]).parent)
    return ent


@pytest.mark.parametrize("item_id", sorted(OFFENDERS))
@pytest.mark.parametrize("where", ["skill", "reference"])
def test_a_mechanic_that_returns_to_the_prose_is_caught(tmp_path, item_id, where):
    ent = _copy_prose(tmp_path)
    target = tmp_path / (ent["skill"] if where == "skill" else ent["references"] + "/safety.md")
    assert cpc.check_prose(tmp_path, ent) == []
    target.write_text(target.read_text(encoding="utf-8") + "\n" + OFFENDERS[item_id] + "\n", encoding="utf-8")
    assert [p for p in cpc.check_prose(tmp_path, ent) if p.startswith(item_id + ":")]


def _fake_build(skip: str | None = None, extra: tuple[str, ...] = ()):
    def build(project_root, out_dir):
        for rel in ({CLI, "skills/grade/SKILL.md"} - {skip}) | set(extra):
            (out_dir / rel).parent.mkdir(parents=True, exist_ok=True)
            (out_dir / rel).write_text("x", encoding="utf-8")
    return build


def test_a_bundle_without_the_nested_cli_is_caught():
    assert cpc.check_bundle(REPO, entry(), build=_fake_build(), run=OK) == []
    found = cpc.check_bundle(REPO, entry(), build=_fake_build(CLI), run=OK)
    assert "bundle: origin/shipwright-grade/scripts/tools/grade.py is missing" in found
    assert any("cites {CLAUDE_PLUGIN_ROOT}/scripts/tools/grade.py" in p for p in found)


def test_a_same_named_command_at_another_path_does_not_count():
    moved = _fake_build(CLI, extra=("origin/shipwright-grade/scripts/grade.py",))
    assert "bundle: origin/shipwright-grade/scripts/tools/grade.py is missing" in cpc.check_bundle(
        REPO, entry(), build=moved, run=OK)


@pytest.mark.parametrize("outcome, word", [("", None), ("<skipped/>", "skipped"), ("<failure/>", "failed")])
def test_a_required_trace_comparison_must_have_run_and_passed(tmp_path, outcome, word):
    ent = entry()
    wanted = ent["required"][0]
    assert wanted.endswith("test_scenarios.py::test_replay_equals_the_committed_trace")
    report = tmp_path / "r.xml"
    report.write_text(f'<testsuite><testcase classname="tests.golden.test_scenarios" '
                      f'name="test_replay_equals_the_committed_trace[S1]">{outcome}</testcase></testsuite>',
                      encoding="utf-8")
    found = [p for p in cpc.check_report(REPO, ent, report) if p.startswith(f"required test: {wanted}")]
    if word is None:
        assert found == []  # the control: the report is read, and a pass is a pass
    else:
        assert len(found) == 1 and word in found[0]


def test_every_test_the_registry_names_exists():
    ent = entry()
    for node in ent["required"] + ent["seeded"]:
        file, name = node.split("::")
        assert f"def {name}(" in (REPO / file).read_text(encoding="utf-8"), node
