"""More gate-1 command behaviour (campaign dfp-generator, G7): refusals that protect files and answers, and tables that survive odd data."""

from __future__ import annotations

import json

import pytest

from shared.tests.test_conversion_report import FINDINGS, T0, _answers, make_repo, run


@pytest.fixture
def repo(tmp_path):
    return make_repo(tmp_path)

@pytest.mark.covers("FR-01.27/AC83")
def test_an_id_that_heads_two_findings_makes_the_input_unusable(repo):
    f = repo / ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md"
    f.write_text(FINDINGS + "\n- **F-01: a second finding with the same id**\n", encoding="utf-8")
    rc, _, err = run(repo, "gate1")
    assert rc == 2 and "heads two findings: F-01" in err

@pytest.mark.covers("FR-01.27/AC83")
def test_an_unwritable_out_leaves_no_template_behind(repo):
    t = repo / "answers.json"
    rc, _, err = run(repo, "gate1", "--out", str(repo / "missing-folder" / "doc.md"), "--template", str(t))
    assert rc == 2 and "cannot write" in err and not t.exists()

@pytest.mark.covers("FR-01.27/AC84")
def test_answers_for_another_budget_or_canary_are_refused(repo):
    (repo / T0 / "decisions.json").write_text(json.dumps(_answers(repo)), encoding="utf-8")
    assert run(repo, "decisions")[0] == 0
    d = json.loads((repo / "def.json").read_text(encoding="utf-8"))
    d["model_for_real_runs"] = "opus"   # the approved budget changed after the answers were written
    (repo / "def.json").write_text(json.dumps(d), encoding="utf-8")
    rc, out, _ = run(repo, "decisions")
    assert rc == 1 and "t0_fingerprint does not match" in out and "rename this answers file" in out

@pytest.mark.covers("FR-01.27/AC83")
def test_the_document_cannot_be_written_over_a_t0_output_or_the_findings_file(repo):
    for target in (repo / T0 / "weight.json", repo / ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md"):
        before = target.read_text(encoding="utf-8")
        rc, _, err = run(repo, "gate1", "--out", str(target))
        assert rc == 2 and "must not be the answers file" in err and target.read_text(encoding="utf-8") == before

@pytest.mark.covers("FR-01.27/AC83")
def test_pipes_in_plugin_data_do_not_break_the_tables(repo):
    pins = json.loads((repo / T0 / "pins.json").read_text(encoding="utf-8"))
    pins["pinned_files"] = {"plugins/acme/tests/test_a.py": ["test_x[a|b]"]}
    (repo / T0 / "pins.json").write_text(json.dumps(pins), encoding="utf-8")
    assert "| plugins/acme/tests/test_a.py | test_x[a/b] |" in run(repo, "gate1")[1]


@pytest.mark.covers("FR-01.27/AC84")
def test_the_document_and_the_answers_carry_the_same_check_code_and_a_stale_one_is_refused(repo):
    doc = run(repo, "gate1", "--template")[1]
    code = json.loads((repo / T0 / "decisions.json").read_text(encoding="utf-8"))["t0_fingerprint"]
    assert f"`{code}`" in doc and "must be the same" in doc
    pins = json.loads((repo / T0 / "pins.json").read_text(encoding="utf-8"))   # T0 is run again while the gate is held
    pins["tests"] = pins.get("tests", 0) + 1
    (repo / T0 / "pins.json").write_text(json.dumps(pins), encoding="utf-8")
    new_doc = run(repo, "gate1", "--template", str(repo / "fresh.json"))[1]
    fresh = json.loads((repo / "fresh.json").read_text(encoding="utf-8"))
    assert fresh["t0_fingerprint"] != code and f"`{fresh['t0_fingerprint']}`" in new_doc
    (repo / "old-doc-answers.json").write_text(json.dumps({**_answers(repo), "t0_fingerprint": code}), encoding="utf-8")
    rc, out, _ = run(repo, "decisions", "--file", str(repo / "old-doc-answers.json"))
    assert rc == 1 and "check code" in out and "t0_fingerprint does not match" in out
    (repo / "new-doc-answers.json").write_text(json.dumps(_answers(repo)), encoding="utf-8")
    assert run(repo, "decisions", "--file", str(repo / "new-doc-answers.json"))[0] == 0


@pytest.mark.covers("FR-01.27/AC83")
def test_a_findings_file_with_weight_rows_is_refused(repo):
    f = repo / ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md"
    f.write_text(FINDINGS + "\n- **W-02: a gate without a promise**\n", encoding="utf-8")
    rc, _, err = run(repo, "gate1")
    assert rc == 2 and "W-02" in err and "Rename these rows" in err


@pytest.mark.covers("FR-01.27/AC83")
def test_the_document_cannot_be_written_over_the_definition_or_an_upper_case_json_output(repo):
    for target in (repo / "def.json", repo / T0 / "NOTES.JSON"):
        target.write_text(target.read_text(encoding="utf-8") if target.exists() else "{}", encoding="utf-8")
        before = target.read_text(encoding="utf-8")
        rc, _, err = run(repo, "gate1", "--out", str(target))
        assert rc == 2 and "must not be" in err and target.read_text(encoding="utf-8") == before


@pytest.mark.covers("FR-01.27/AC84")
def test_an_answers_file_with_a_repeated_key_is_refused(repo):
    f = repo / T0 / "decisions.json"
    f.write_text('{"version": 1, "approvals": {"pins": "yes", "pins": "no"}}', encoding="utf-8")
    rc, _, err = run(repo, "decisions")
    assert rc == 2 and "pins" in err and "appears twice" in err


@pytest.mark.covers("FR-01.27/AC83")
def test_a_t0_output_of_the_wrong_shape_is_unusable_input_not_a_traceback(repo):
    (repo / T0 / "weight.json").write_text(json.dumps({"entries": [{"kind": "hook"}]}), encoding="utf-8")
    rc, _, err = run(repo, "gate1")
    assert rc == 2 and "unexpected shape" in err


@pytest.mark.covers("FR-01.27/AC83")
def test_axis_names_and_question_text_with_pipes_do_not_break_the_truth_table(repo):
    inv = json.loads((repo / T0 / "inventory.json").read_text(encoding="utf-8"))
    inv["truth_table"]["questions"] = [inv["truth_table"]["questions"][0] + " a|b"] + inv["truth_table"]["questions"][1:]
    (repo / T0 / "inventory.json").write_text(json.dumps(inv), encoding="utf-8")
    assert "a/b" in run(repo, "gate1")[1]
