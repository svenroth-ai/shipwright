"""The chain from capability to test: what blocks gate 1 and what is only information (campaign dfp-binding, G11)."""

from __future__ import annotations

import contextlib
import io
import json
import sys

import pytest

from shared.tests.conversion_binding_helpers import COVER_AC1, COVER_AC2, DEFINITION, INTENT, INTENT_PATH, PLANNING, SPEC, analyse, build, pytest_file

pytestmark = pytest.mark.covers("FR-01.11/AC108")
BOTH = {"test_a.py": pytest_file(COVER_AC1 + "def test_one():\n    pass\n"), "test_b.py": pytest_file(COVER_AC2 + "def test_two():\n    pass\n")}


def _blocks(tmp_path, tests=BOTH, **kw) -> list[str]:
    build(tmp_path, tests, **kw)
    return analyse(tmp_path)["blocking"]


def test_a_complete_chain_blocks_nothing_and_names_the_capability(tmp_path):
    build(tmp_path, BOTH)
    data = analyse(tmp_path)
    assert data["blocking"] == [] and data["chain"]["frs"] == {"FR-09.01": {"capability": "CAP-01"}} and data["chain"]["intent"] == "ok"


def test_without_an_intent_the_capability_link_is_not_applicable(tmp_path):
    build(tmp_path, BOTH, intent=False)
    data = analyse(tmp_path)
    assert data["blocking"] == [] and data["chain"]["intent"] == "none" and data["chain"]["frs"]["FR-09.01"]["capability"] is None


def test_a_requirement_with_no_capability_blocks(tmp_path):
    spec = SPEC.replace("| CAP-01 |", "|  |")
    out = _blocks(tmp_path, extra={PLANNING: spec})
    assert any("FR-09.01 names no capability" in b for b in out)


def test_an_intent_without_the_capability_column_blocks(tmp_path):
    spec = SPEC.replace("| ID | Area | Capability | Name |", "| ID | Area | Name |").replace("| Adopted |", "| Adopted |").replace("| FR-09.01 | Acme | CAP-01 |", "| FR-09.01 | Acme |")
    assert any("no Capability column" in b for b in _blocks(tmp_path, extra={PLANNING: spec}))


def test_an_intent_that_does_not_parse_blocks(tmp_path):
    out = _blocks(tmp_path, extra={INTENT_PATH: "this is not an intent file\n"})
    assert any("does not parse" in b for b in out)


def test_an_intent_without_capabilities_blocks(tmp_path):
    intent = INTENT.replace("- CAP-01 Do: Acme does a thing. [confirmed]\n", "")
    assert any("no capabilities" in b for b in _blocks(tmp_path, extra={INTENT_PATH: intent}))


def test_a_criterion_without_a_test_blocks(tmp_path):
    out = _blocks(tmp_path, {"test_a.py": BOTH["test_a.py"]})
    assert out == ["FR-09.01/AC02 has no test that is not statically skipped (no test)"]


def test_a_criterion_with_only_a_statically_skipped_test_blocks_but_a_conditional_one_counts(tmp_path):
    skipped = {**BOTH, "test_b.py": pytest_file(COVER_AC2 + "@pytest.mark.skip\ndef test_two():\n    pass\n")}
    assert any("FR-09.01/AC02" in b and "statically skipped tests (1)" in b for b in _blocks(tmp_path, skipped))
    cond = {**BOTH, "test_b.py": pytest_file(COVER_AC2 + "@pytest.mark.skipif(sys.platform == 'x', reason='y')\ndef test_two():\n    pass\n", "import sys\nimport pytest\n")}
    assert _blocks(tmp_path / "c", cond) == []


def test_an_fr_level_marker_and_another_frs_marker_cover_no_criterion(tmp_path):
    tests = {"test_a.py": pytest_file(COVER_AC1 + "def test_one():\n    pass\n"),
             "test_b.py": pytest_file('@pytest.mark.covers("FR-09.01")\ndef test_fr():\n    pass\n\n@pytest.mark.covers("FR-77.01/AC02")\ndef test_other():\n    pass\n')}
    assert _blocks(tmp_path, tests) == ["FR-09.01/AC02 has no test that is not statically skipped (no test)"]


def test_the_dotted_marker_form_covers_a_criterion(tmp_path):
    tests = {"test_a.py": pytest_file('@pytest.mark.covers("FR-09.01.AC01", "FR-09.01.AC02")\ndef test_one():\n    pass\n')}
    assert _blocks(tmp_path, tests) == []


def test_scenario_reach_is_per_criterion_and_information_only(tmp_path):
    tests = {"test_a.py": pytest_file('@pytest.mark.scenario("SCN-01")\n' + COVER_AC1 + "def test_one():\n    pass\n"),
             "test_b.py": pytest_file(COVER_AC2 + '@pytest.mark.scenario("SCN-99")\ndef test_two():\n    pass\n')}
    build(tmp_path, tests)
    ch = analyse(tmp_path)["chain"]
    assert ch["acs_without_scenario"] == ["FR-09.01/AC02"] and ch["frs_on_a_scenario_path"] == ["FR-09.01"]   # SCN-99 is no scenario of the intent


def test_definition_scenarios_are_not_read_as_key_scenarios(tmp_path):
    build(tmp_path, {"test_a.py": pytest_file('"""S1 is a definition scenario."""\n' + COVER_AC1 + COVER_AC2.replace("AC02", "AC02") + "def test_one():\n    pass\n")})
    assert analyse(tmp_path)["chain"]["acs_without_scenario"] == ["FR-09.01/AC01", "FR-09.01/AC02"]


def test_the_binding_command_exits_0_with_a_gap_and_1_with_check(tmp_path):
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "scripts" / "tools"))
    import conversion_tools
    build(tmp_path, {"test_a.py": BOTH["test_a.py"]})
    (tmp_path / "def.json").write_text(json.dumps(DEFINITION), encoding="utf-8")

    def run(*extra):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            rc = conversion_tools.main(["binding", "--definition", str(tmp_path / "def.json"), "--repo-root", str(tmp_path), *extra])
        return rc, out.getvalue()

    rc, text = run("--json")
    assert rc == 0 and json.loads(text)["blocking"]
    rc, text = run("--check")
    assert rc == 1 and "BLOCKS: FR-09.01/AC02" in text
    (tmp_path / "plugins/acme/tests/test_b.py").write_text(BOTH["test_b.py"], encoding="utf-8")
    assert run("--check")[0] == 0
