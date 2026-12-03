"""More gate-1 command behaviour (campaign dfp-generator, G7): refusals that protect files and answers, and tables that survive odd data."""

from __future__ import annotations

import json

import pytest

from shared.tests.test_conversion_report import FINDINGS, T0, _answers, make_repo, run


@pytest.fixture
def repo(tmp_path):
    return make_repo(tmp_path)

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

@pytest.mark.covers("FR-01.11/AC84")
def test_answers_for_another_budget_or_canary_are_refused(repo):
    (repo / T0 / "decisions.json").write_text(json.dumps(_answers(repo)), encoding="utf-8")
    assert run(repo, "decisions")[0] == 0
    d = json.loads((repo / "def.json").read_text(encoding="utf-8"))
    d["model_for_real_runs"] = "opus"   # the approved budget changed after the answers were written
    (repo / "def.json").write_text(json.dumps(d), encoding="utf-8")
    rc, out, _ = run(repo, "decisions")
    assert rc == 1 and "t0_fingerprint does not match" in out and "rename this answers file" in out

@pytest.mark.covers("FR-01.11/AC83")
def test_the_document_cannot_be_written_over_a_t0_output_or_the_findings_file(repo):
    for target in (repo / T0 / "weight.json", repo / ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md"):
        before = target.read_text(encoding="utf-8")
        rc, _, err = run(repo, "gate1", "--out", str(target))
        assert rc == 2 and "must not be the answers file" in err and target.read_text(encoding="utf-8") == before

@pytest.mark.covers("FR-01.11/AC83")
def test_pipes_in_plugin_data_do_not_break_the_tables(repo):
    pins = json.loads((repo / T0 / "pins.json").read_text(encoding="utf-8"))
    pins["pinned_files"] = {"plugins/acme/tests/test_a.py": ["test_x[a|b]"]}
    (repo / T0 / "pins.json").write_text(json.dumps(pins), encoding="utf-8")
    assert "| plugins/acme/tests/test_a.py | test_x[a/b] |" in run(repo, "gate1")[1]
