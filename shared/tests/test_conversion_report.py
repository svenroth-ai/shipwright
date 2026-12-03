"""The gate-1 document and the decisions file (campaign dfp-generator, G7): every section, the weight list, the plain-language check."""

from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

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
    p = subprocess.run([sys.executable, str(CLI), *args, "--definition", str(repo / "def.json"), "--repo-root", str(repo)], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout, p.stderr


def _rows(repo):
    return conversion_decisions.weight_rows(json.loads((repo / T0 / "weight.json").read_text(encoding="utf-8")))


def _fp(repo):
    outputs = {k: json.loads((repo / T0 / f"{k}.json").read_text(encoding="utf-8")) for k in ("inventory", "coverage", "pins", "weight")}
    return conversion_decisions.fingerprint({**outputs, "findings": titles(FINDINGS)})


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
    rc, _, err = run(repo, "gate1", "--template", str(t))
    assert rc == 2 and "cannot create" in err and t.read_text(encoding="utf-8") == "mine"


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
def test_each_wrong_answer_is_named(repo):
    rows = _rows(repo)
    hook = next(r for r in rows if r["kind"] == "hook")
    gate = next(r for r in rows if r["removable"])
    assert _problems(repo, lambda d: None) == []
    assert any("not a finding of the findings file" in p for p in _problems(repo, lambda d: d["findings"].update({"F-77": "no"})))
    assert any("F-03: no answer" in p for p in _problems(repo, lambda d: d["findings"].pop("F-03")))
    assert any("got 'maybe'" in p for p in _problems(repo, lambda d: d["findings"].update({"F-01": "maybe"})))
    assert any("approval canary" in p for p in _problems(repo, lambda d: d["approvals"].update({"canary": "perhaps"})))
    assert any(f"weight {hook['id']}" in p and "can only be kept" in p for p in _problems(repo, lambda d: d["weight"][hook["id"]].update(action="remove")))
    assert any("names the promise test" in p for p in _problems(repo, lambda d: d["weight"][gate["id"]].update(action="remove_conditional")))
    assert _problems(repo, lambda d: d["weight"][gate["id"]].update(action="remove_conditional", tp_test="tests/test_x.py::test_proves_it")) == []
    assert any("tp_test belongs" in p for p in _problems(repo, lambda d: d["weight"][gate["id"]].update(tp_test="x")))
    assert any("entry is 'other'" in p for p in _problems(repo, lambda d: d["weight"][gate["id"]].update(entry="other")))
    assert any("W-99: not a row" in p for p in _problems(repo, lambda d: d["weight"].update({"W-99": {}})))
    assert any(f"{gate['id']}: no answer" in p for p in _problems(repo, lambda d: d["weight"].pop(gate["id"])))
    assert any("plugin is" in p for p in conversion_decisions.validate({**_answers(repo), "plugin": "x"}, "acme", ["F-01", "F-02", "F-03"], rows))
    assert conversion_decisions.validate([], "acme", [], []) == ["the decisions file must be a JSON object"]


@pytest.mark.covers("FR-01.11/AC84")
def test_a_changed_weight_list_is_caught_by_the_entry_each_answer_repeats(repo):
    data = _answers(repo)
    w = json.loads((repo / T0 / "weight.json").read_text(encoding="utf-8"))
    extra = copy.deepcopy(w["entries"][0])
    extra.update(id="aaa-first", weight_without_promise=True, shared=False, removable=True, kind="verifier")
    w["entries"].append(extra)   # a new weight entry sorts first and renumbers the others
    rows = conversion_decisions.weight_rows(w)
    problems = conversion_decisions.validate(data, "acme", ["F-01", "F-02", "F-03"], rows)
    assert any("the list changed" in p for p in problems)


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


@pytest.mark.covers("FR-01.11/AC84")
def test_only_gates_hooks_and_checks_can_become_weight_rows():
    entry = {"id": "t", "kind": "test", "name": "n", "source": "s", "weight_without_promise": True, "shared": False, "removable": True}
    gate = {**entry, "id": "g", "kind": "verifier"}
    assert [r["entry"] for r in conversion_decisions.weight_rows({"entries": [entry, gate]})] == ["g"]   # an ordinary test never gets a row (P18)
    with pytest.raises(ValueError, match="knows only"):
        conversion_decisions.weight_rows({"entries": [{**entry, "kind": "mystery"}]})


@pytest.mark.covers("FR-01.11/AC83")
def test_exactly_half_tested_is_not_a_warning(repo):
    out = run(repo, "gate1")[1]
    assert "**1 of 2** promises" in out and "Fewer than half" not in out


@pytest.mark.covers("FR-01.11/AC84")
def test_ids_found_after_the_gate_never_renumber_the_answered_ones(repo):
    w = json.loads((repo / T0 / "weight.json").read_text(encoding="utf-8"))
    rows = conversion_decisions.weight_rows(w)
    known = {r["id"]: r["entry"] for r in rows}
    late = {**w["entries"][0], "id": "aaa-found-later", "kind": "verifier", "weight_without_promise": True, "shared": False}
    again = conversion_decisions.weight_rows({"entries": [late, *w["entries"]]}, known)
    assert {r["id"]: r["entry"] for r in again if r["entry"] != "aaa-found-later"} == known
    assert [r["id"] for r in again if r["entry"] == "aaa-found-later"] == [f"W-{len(rows) + 1:02d}"]


@pytest.mark.covers("FR-01.11/AC84")
def test_every_answer_pair_resolves_to_one_outcome(repo):
    data = _answers(repo)
    gate = next(r for r in _rows(repo) if r["removable"])
    for action in conversion_decisions.ACTIONS:
        for intent in conversion_decisions.INTENTS:
            data["weight"][gate["id"]].update(action=action, intent=intent, **({"tp_test": "t.py::test_x"} if action == "remove_conditional" else {}))
            if action != "remove_conditional":
                data["weight"][gate["id"]].pop("tp_test", None)
            assert conversion_decisions.resolve(data)["weight"][gate["id"]]["do"] in {"write_promise", "remove", "remove_if_tp_test", "later", "nothing"}
    data["weight"][gate["id"]].update(action="remove_conditional", intent="take along", tp_test="t.py::test_x")
    assert conversion_decisions.resolve(data)["weight"][gate["id"]] == {"entry": gate["entry"], "do": "remove_if_tp_test", "tp_test": "t.py::test_x"}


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
