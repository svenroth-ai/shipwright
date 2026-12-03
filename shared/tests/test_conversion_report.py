"""The gate-1 document and the decisions file (campaign dfp-generator, G7): every section, the weight list, the plain-language check."""

from __future__ import annotations

import contextlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

import conversion_report as report  # noqa: E402
from lib import conversion_coverage, conversion_decisions, conversion_inventory  # noqa: E402
from lib.conversion_gate1_text import GLOSSARY_HEADING, plain_language_problems  # noqa: E402
from lib.conversion_repo_view import open_view  # noqa: E402
from lib.conversion_weight import weight_inventory  # noqa: E402
from lib.findings_disposition import titles  # noqa: E402
from shared.tests.conversion_tools_helpers import DEFINITION, build_repo  # noqa: E402

CLI = ROOT / "shared" / "scripts" / "tools" / "conversion_report.py"
T0 = ".shipwright/planning/campaigns/dfp-acme-t0"
FINDINGS = (
    "# Findings\n\n| Id | Finding | Severity |\n|---|---|---|\n| F-01 | The skill asks twice | gap |\n| F-02 | The docs name a removed flag | docs |\n\n"
    "```\n| F-99 | an example inside a code block is not a finding |\n```\n\n- **F-03: A promise has no test**\n"
)
HOOKS_WITH_SILENT = {"hooks": {"Stop": [{"hooks": [
    {"type": "command", "command": 'uv run "${CLAUDE_PLUGIN_ROOT}/scripts/promised.py"'},
    {"type": "command", "command": 'uv run "${CLAUDE_PLUGIN_ROOT}/scripts/silent.py"'},
    {"type": "command", "command": 'uv run "${CLAUDE_PLUGIN_ROOT}/../../shared/scripts/hooks/common.py"'}]}]}}


@pytest.fixture
def repo(tmp_path):
    build_repo(tmp_path, {
        "plugins/acme/hooks/hooks.json": json.dumps(HOOKS_WITH_SILENT), "plugins/acme/scripts/silent.py": "# nothing\n",
        "plugins/acme/verifiers/own_checks.py": 'def check_alpha():\n    pass\n\ndef check_beta():\n    """FR-09.01/AC02."""\n',
        "plugins/acme/verifiers/more_checks.py": "def check_gamma():\n    pass\n"})
    d = {**DEFINITION, "enforcement_sources": [*DEFINITION["enforcement_sources"], {"kind": "verifier_registry", "path": "plugins/acme/verifiers"}],
"findings_file": ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md",
         "truth_table_axes": {"autonomy": ["guided", "unattended"]}}
    (tmp_path / d["findings_file"]).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / d["findings_file"]).write_text(FINDINGS, encoding="utf-8")
    view = open_view(tmp_path)
    inv = conversion_inventory.refresh({}, d, view)
    for s in inv["sections"]:
        s["class"] = "judgement"
    inv["truth_table"] = {"questions": ["Ask the operator?"], "cells": [
        {"axes": {"autonomy": "guided"}, "question": "Ask the operator?", "behaviour": "asks", "source": [{"file": DEFINITION["skill_path"], "heading": "Step 1"}]},
        {"axes": {"autonomy": "unattended"}, "question": "Ask the operator?", "behaviour": "auto-accepts", "source": [{"file": DEFINITION["skill_path"], "heading": "Step 1"}]}]}
    out = tmp_path / T0
    out.mkdir(parents=True)
    for name, data in {"inventory": inv, "coverage": conversion_coverage.coverage(d, view), "weight": weight_inventory(d, view),
                       "pins": {"pinned_files": {"plugins/acme/tests/test_a.py": ["test_a", "test_b"]}, "files": 1, "tests": 2}}.items():
        (out / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    (tmp_path / "def.json").write_text(json.dumps(d), encoding="utf-8")
    return tmp_path


def run(repo, *args):
    """The CLI in this process (so coverage sees it): (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = report.main([*args, "--definition", str(repo / "def.json"), "--repo-root", str(repo)])
    return rc, out.getvalue(), err.getvalue()


def _rows(repo):
    return conversion_decisions.weight_rows(json.loads((repo / T0 / "weight.json").read_text(encoding="utf-8")))


def _fp(repo):
    outputs = {k: json.loads((repo / T0 / f"{k}.json").read_text(encoding="utf-8")) for k in ("inventory", "coverage", "pins", "weight")}
    return conversion_decisions.fingerprint({**outputs, "findings": FINDINGS})


def _answers(repo):
    """A complete, valid decisions file for the fixture."""
    rows = _rows(repo)
    data = conversion_decisions.template("acme", ["F-01", "F-02", "F-03"], rows, _fp(repo))
    data["approvals"] = dict.fromkeys(conversion_decisions.APPROVALS, "yes")
    data["findings"] = {"F-01": "take along", "F-02": "later", "F-03": "no"}
    for r in rows:
        data["weight"][r["id"]].update(action="keep", intent="later")
    return data


@pytest.mark.covers("FR-01.11/AC83")
def test_gate1_renders_every_section_with_the_weight_list_and_conditional_rows(repo):
    rc, out, err = run(repo, "gate1")
    assert rc == 0, err
    for head in ("## 1. What the plugin does today", "## 2. The promise list", "## 3. What the plugin does for each question and setting",
                 "## 4. Tests that read the instruction text", "## 5. Questions for you", "## 6. Findings so far",
                 "## 7. Weight without a promise: gates and hooks that do not say what they protect", "## 8. Model runs and the canary", "## 9. How to answer", GLOSSARY_HEADING):
        assert head in out
    assert "| FR-09.01/AC01 | one |" in out   # the criterion in its own words, with its test count
    assert "**1 of 2** promises have a test today (50 %)" in out
    assert "asks you" in out and "accepts its own default" in out   # the table says it in words, not as stored
    assert "| F-01 | The skill asks twice |" in out and "F-03 | A promise has no test" in out and "F-99" not in out
    rows = _rows(repo)
    assert [r["id"] for r in rows] == [f"W-{i:02d}" for i in range(1, len(rows) + 1)] and len(rows) >= 3
    for r in rows:
        line = next(x for x in out.splitlines() if x.startswith(f"| {r['id']} |"))
        assert ("remove conditional on a promise test" in line) == r["removable"]   # offered on every removable row
        assert ("keep only" in line) == (not r["removable"])
    assert any(r["kind"] == "hook" and not r["removable"] and not r["shared"] for r in rows) and any(r["removable"] for r in rows)
    assert "remove, conditional on a promise test" in out and "falls back" not in out and "becomes **later**" in out
    shared = [r for r in rows if r["shared"]]
    assert len(shared) == 3 and all(not r["removable"] and f"| {r['id']} |" in out for r in shared)   # shared gates get a row too, keep-only
    assert "an example inside" not in out


@pytest.mark.covers("FR-01.11/AC83")
def test_gate1_states_fewer_than_half_and_no_model_runs(repo):
    cov = json.loads((repo / T0 / "coverage.json").read_text(encoding="utf-8"))
    cov["acs"] = {k: [] for k in cov["acs"]}
    (repo / T0 / "coverage.json").write_text(json.dumps(cov), encoding="utf-8")
    out = run(repo, "gate1")[1]
    assert "**0 of 2** promises" in out and "**Fewer than half**" in out
    assert "no model runs are planned" in out


@pytest.mark.covers("FR-01.11/AC83")
def test_gate1_budget_follows_the_definition_model_and_scenarios(repo):
    d = json.loads((repo / "def.json").read_text(encoding="utf-8"))
    d["model_for_real_runs"] = "opus"
    (repo / "def.json").write_text(json.dumps(d), encoding="utf-8")
    out = run(repo, "gate1")[1]
    assert "Model: **opus**" in out and "At least 3 runs per scenario (2 scenario(s), so at least 6 runs)" in out
    assert "private throwaway repository with a private remote" in out


@pytest.mark.covers("FR-01.11/AC83")
def test_the_document_is_plain_language(repo):
    out = run(repo, "gate1")[1]
    assert plain_language_problems(out) == []
    body, _, gloss = out.partition(GLOSSARY_HEADING)
    for term in ("gate", "hook", "weight without a promise", "pin", "canary", "fix wave", "promise test"):
        assert f"- **{term}**:" in gloss   # each is used in the body and explained below it
    assert plain_language_problems(body) != []   # without the closing section it is not readable
    assert plain_language_problems(out.replace("- **hook**:", "- **hooks**:")) == ["term 'hook' is used in the body but not explained"]
    assert plain_language_problems(out.replace("# Gate 1", "# Gate 1 (T0 and P19, see L3)")) != []
    assert not re.search(r"\b(T0|Tp|Tz|L[123]|P\d+)\b", body)


@pytest.mark.covers("FR-01.11/AC83")
def test_the_template_is_written_once_and_never_overwritten(repo):
    t = repo / "answers.json"
    assert run(repo, "gate1", "--template", str(t))[0] == 0
    first = json.loads(t.read_text(encoding="utf-8"))
    assert set(first["findings"]) == {"F-01", "F-02", "F-03"} and set(first["weight"]) == {r["id"] for r in _rows(repo)}
    t.write_text("mine", encoding="utf-8")
    rc, out, err = run(repo, "gate1", "--template", str(t))
    assert rc == 0 and "already exists and is kept" in err and t.read_text(encoding="utf-8") == "mine"   # a resumed gate still gets its document
    assert out.startswith("# Gate 1")


@pytest.mark.covers("FR-01.11/AC83")
def test_gate1_needs_the_t0_outputs(repo):
    (repo / T0 / "pins.json").unlink()
    rc, _, err = run(repo, "gate1")
    assert rc == 2 and "pins.json" in err


@pytest.mark.covers("FR-01.11/AC84")
def test_a_complete_decisions_file_validates(repo):
    (repo / T0 / "decisions.json").write_text(json.dumps(_answers(repo)), encoding="utf-8")
    rc, out, err = run(repo, "decisions")
    assert rc == 0, out + err
    summary = json.loads(run(repo, "decisions", "--json")[1])
    assert summary["valid"] and summary["all_approved"] and summary["problems"] == []
    assert set(summary["resolved"]["weight"]) == {r["id"] for r in _rows(repo)} and set(summary["resolved"]["findings"]) == {"F-01", "F-02", "F-03"}
    assert summary["resolved"]["findings"] == {"F-01": "fix", "F-02": "later", "F-03": "nothing"}


@pytest.mark.covers("FR-01.11/AC84")
def test_the_empty_template_does_not_validate_and_names_every_gap(repo):
    rows = _rows(repo)
    (repo / T0 / "decisions.json").write_text(json.dumps(conversion_decisions.template("acme", ["F-01", "F-02", "F-03"], rows, _fp(repo))), encoding="utf-8")
    rc, out, _ = run(repo, "decisions")
    assert rc == 1
    assert all(f"approval {k}" in out for k in conversion_decisions.APPROVALS) and "finding F-02: answer must be one of" in out
    assert all(f"weight {r['id']}: action must be" in out for r in rows)


def _problems(repo, mutate):
    data = _answers(repo)
    mutate(data)
    return conversion_decisions.validate(data, "acme", ["F-01", "F-02", "F-03"], _rows(repo), _fp(repo))


@pytest.mark.covers("FR-01.11/AC84")
def test_a_no_approval_is_valid_but_reported(repo):
    data = _answers(repo)
    data["approvals"]["canary"] = "no"
    (repo / T0 / "decisions.json").write_text(json.dumps(data), encoding="utf-8")
    rc, out, _ = run(repo, "decisions")
    assert rc == 0 and "extend decides" in out and json.loads(run(repo, "decisions", "--json")[1])["all_approved"] is False


@pytest.mark.covers("FR-01.11/AC83")
def test_finding_titles_read_rows_and_bullets_outside_code_blocks():
    assert titles(FINDINGS) == {"F-01": "The skill asks twice", "F-02": "The docs name a removed flag", "F-03": "A promise has no test"}


@pytest.mark.covers("FR-01.11/AC84")
def test_answers_written_against_other_t0_outputs_are_refused(repo):
    (repo / T0 / "decisions.json").write_text(json.dumps(_answers(repo)), encoding="utf-8")
    assert run(repo, "decisions")[0] == 0
    pins = json.loads((repo / T0 / "pins.json").read_text(encoding="utf-8"))
    pins["tests"] = 99   # T0 was produced again while the gate was open
    (repo / T0 / "pins.json").write_text(json.dumps(pins), encoding="utf-8")
    rc, out, _ = run(repo, "decisions")
    assert rc == 1 and "t0_fingerprint does not match" in out


@pytest.mark.covers("FR-01.11/AC83")
def test_exactly_half_tested_is_not_a_warning(repo):
    out = run(repo, "gate1")[1]
    assert "**1 of 2** promises" in out and "Fewer than half" not in out


@pytest.mark.covers("FR-01.11/AC83")
def test_a_missing_findings_file_is_unusable_not_empty(repo):
    (repo / ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md").unlink()
    rc, _, err = run(repo, "gate1")
    assert rc == 2 and "does not exist" in err


@pytest.mark.covers("FR-01.11/AC83")
def test_the_template_defaults_to_the_decisions_path_and_out_cannot_clobber_it(repo):
    assert run(repo, "gate1", "--template")[0] == 0 and (repo / T0 / "decisions.json").is_file()
    rc, _, err = run(repo, "gate1", "--out", str(repo / T0 / "decisions.json"))
    assert rc == 2 and "must not be the answers file" in err


@pytest.mark.covers("FR-01.11/AC83")
def test_the_command_line_entry_point_runs(repo):
    p = subprocess.run([sys.executable, str(CLI), "gate1", "--definition", str(repo / "def.json"), "--repo-root", str(repo)], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0 and p.stdout.startswith("# Gate 1 for acme")


@pytest.mark.covers("FR-01.11/AC83")
def test_findings_the_reader_would_skip_make_the_input_unusable(repo):
    f = repo / ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md"
    f.write_text(FINDINGS + "\n```\n- **F-04: after a fence that never closes**\n", encoding="utf-8")
    rc, _, err = run(repo, "gate1")
    assert rc == 2 and "cannot be read in full" in err


@pytest.mark.covers("FR-01.11/AC83")
def test_shorthand_from_the_plugin_data_is_warned_about_not_silently_shown(repo):
    f = repo / ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md"
    f.write_text(FINDINGS.replace("The skill asks twice", "T0 and P11 disagree"), encoding="utf-8")
    rc, out, err = run(repo, "gate1")
    assert rc == 0 and "plain-language warning" in err and "T0" in err and "T0 and P11 disagree" in out


@pytest.mark.covers("FR-01.11/AC84")
def test_answers_written_against_an_edited_findings_body_are_refused(repo):
    (repo / T0 / "decisions.json").write_text(json.dumps(_answers(repo)), encoding="utf-8")
    f = repo / ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md"
    f.write_text(FINDINGS.replace("| gap |", "| ac-violation |"), encoding="utf-8")   # same ids and titles, other body
    rc, out, _ = run(repo, "decisions")
    assert rc == 1 and "t0_fingerprint does not match" in out


@pytest.mark.covers("FR-01.11/AC84")
def test_a_null_weight_answer_is_named_not_resolved(repo):
    data = _answers(repo)
    data["weight"][_rows(repo)[0]["id"]] = None
    (repo / T0 / "decisions.json").write_text(json.dumps(data), encoding="utf-8")
    rc, out, _ = run(repo, "decisions")
    assert rc == 1 and "must be an object" in out


@pytest.mark.covers("FR-01.11/AC83")
def test_an_id_that_heads_two_findings_makes_the_input_unusable(repo):
    f = repo / ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md"
    f.write_text(FINDINGS + "\n- **F-01: a second finding with the same id**\n", encoding="utf-8")
    rc, _, err = run(repo, "gate1")
    assert rc == 2 and "heads two findings: F-01" in err


@pytest.mark.covers("FR-01.11/AC83")
def test_an_unwritable_out_leaves_no_template_behind(repo):
    t = repo / "answers.json"
    rc, _, err = run(repo, "gate1", "--out", str(repo / "missing-folder" / "doc.md"), "--template", str(t))
    assert rc == 2 and "cannot write" in err and not t.exists()
