"""``# @covers`` in Bash test scripts counts for requirements, when the project opts in (#1342)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "shared" / "scripts" / "lib"))

from fr_tag_grammar_shell import parse_shell  # noqa: E402

SUITE = """#!/usr/bin/env bash
# @covers FR-01.01
# a second comment line is fine
check 'a staged secret blocks the commit' test -n x
# @covers FR-01.01/AC01
check "a clean commit passes" test -n x
check 'untagged' true
"""


@pytest.mark.covers("FR-01.10/AC32")
def test_comment_binds_the_check_below_it():
    result = parse_shell(SUITE, "tests/suite.sh")
    assert [(h.fr_id, h.ac_id, h.test) for h in result.hits] == [
        ("FR-01.01", None, "tests/suite.sh::a staged secret blocks the commit"),
        ("FR-01.01", "AC01", "tests/suite.sh::a clean commit passes"),
    ]
    assert result.invalid == ()


@pytest.mark.covers("FR-01.10/AC32")
@pytest.mark.parametrize("below", ['check "labelled $name" true', "", "if true; then", "check $label true",
                                   """check 'mode '"$m" true""", 'check "case"$n true', "echo 'Section 1'",
                                   'source "lib.sh"'])
def test_a_tag_without_a_literal_label_is_reported_not_bound(below):
    result = parse_shell(f"# @covers FR-01.01\n{below}\ncheck 'later' true\n", "s.sh")
    assert result.hits == ()
    assert [(i.reason, i.test) for i in result.invalid] == [("no_literal_check_label", "s.sh::line 2")]


@pytest.mark.covers("FR-01.10/AC32")
def test_malformed_id_is_reported():
    result = parse_shell("# @covers FR-1.3\ncheck 'x' true\n", "s.sh")
    assert result.hits == () and result.invalid[0].raw == "FR-1.3"


def _project(tmp_path: Path, config: dict | None) -> Path:
    spec = tmp_path / ".shipwright" / "planning" / "01-a" / "spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("# Spec\n\n## Functional Requirements\n\n| ID | Priority | Requirement | Description |\n"
                    "|---|---|---|---|\n| FR-01.01 | Must | Guard | Block secrets |\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "suite.sh").write_text(SUITE, encoding="utf-8")
    if config is not None:
        target = tmp_path / ".shipwright" / "config" / "shipwright_compliance_config.json"
        target.parent.mkdir(parents=True)
        target.write_text(json.dumps(config), encoding="utf-8")
    return tmp_path


def _manifest(project: Path, evidence: str, forced: bool = False) -> dict:
    code = ("import json,sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]);"
            "from lib.collectors.test_links import build_manifest;"
            "from lib.collectors._evidence_readers import read_junit;"
            "ev = read_junit(sys.argv[3], Path(sys.argv[2]));"
            "kw = {'shell_tests': True, 'include_bare_bindings': True} if sys.argv[4:] else {};"
            "print(json.dumps(build_manifest(Path(sys.argv[2]), evidence=ev, **kw)))")
    done = subprocess.run(
        [sys.executable, "-c", code, str(_REPO / "plugins" / "shipwright-compliance" / "scripts"),
         str(project), evidence, *(["gate"] if forced else [])], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


JUNIT = ('<testsuite><testcase file="tests/suite.sh" name="a staged secret blocks the commit"/>'
         '</testsuite>')


@pytest.mark.covers("FR-01.10/AC32")
def test_the_gate_can_force_shell_scanning_and_lists_untagged_checks(tmp_path):
    project = _project(tmp_path, {"traceability": {"shell_tests": False}})
    manifest = _manifest(project, JUNIT, forced=True)
    assert "tests/suite.sh::a clean commit passes" in json.dumps(manifest["requirements"])
    assert manifest["shell_checks"] == ["tests/suite.sh::untagged"]


@pytest.mark.covers("FR-01.10/AC32")
def test_opted_in_project_links_the_check_to_its_junit_result(tmp_path):
    project = _project(tmp_path, {"traceability": {"shell_tests": True}})
    requirement = next(iter(_manifest(project, JUNIT)["requirements"].values()))
    status = {link["path"]: link.get("executed") for links in requirement["tests"].values() for link in links}
    assert status == {"tests/suite.sh::a staged secret blocks the commit": "pass",
                      "tests/suite.sh::a clean commit passes": "not_run"}


@pytest.mark.covers("FR-01.10/AC32")
@pytest.mark.parametrize("config", [None, {"traceability": {"shell_tests": "yes"}}])
def test_without_opting_in_scripts_are_not_read(tmp_path, config):
    manifest = _manifest(_project(tmp_path, config), JUNIT)
    assert "suite.sh" not in json.dumps(manifest)
