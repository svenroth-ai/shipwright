"""Gate 1 and the binding data: the chain section, the refusal, and a campaign from before the check (campaign dfp-binding, G11)."""

from __future__ import annotations

import json

import pytest

from lib import conversion_binding
from lib.conversion_gate1_text import plain_language_problems
from lib.conversion_repo_view import open_view
from shared.tests.test_conversion_report import DEFINITION, T0, make_repo, report, run

pytestmark = pytest.mark.covers("FR-01.11/AC109")
MARKER = ".shipwright/planning/iterate/campaigns/dfp-acme/binding_version.json"
COVER = '@pytest.mark.covers("FR-09.01/AC0{n}")\n'


@pytest.fixture
def repo(tmp_path):
    root = make_repo(tmp_path)
    for n in (1, 2):   # the fixture's one test covers AC01; the second criterion needs its own
        (root / f"plugins/acme/tests/test_c{n}.py").write_text("import pytest\n\n" + COVER.format(n=n) + f"def test_c{n}():\n    pass\n", encoding="utf-8")
    return root


def _binding(repo) -> dict:
    d = json.loads((repo / "def.json").read_text(encoding="utf-8"))
    return conversion_binding.analyse(d, open_view(repo))


def _stamp(repo, with_data: bool = True) -> None:
    (repo / MARKER).parent.mkdir(parents=True, exist_ok=True)
    (repo / MARKER).write_text('{"binding_version": 1}\n', encoding="utf-8")
    if with_data:
        (repo / T0 / "binding.json").write_text(json.dumps(_binding(repo)), encoding="utf-8")


def _code(text: str) -> str:
    return text.split("Check code of this document: `")[1].split("`")[0]


def test_the_marker_name_is_the_one_init_writes():
    assert report.BINDING_MARKER == "binding_version.json" and "binding" in report.T0_FILES


def test_a_campaign_from_before_the_check_renders_unchanged_and_says_the_check_did_not_run(repo):
    rc, text, err = run(repo, "gate1")
    assert rc == 0, err
    assert "## 2a. From capability to test" in text and "binding check was not run" in text
    assert plain_language_problems(text) == []


def test_a_legacy_campaign_renders_the_same_document_twice(repo):
    assert _code(run(repo, "gate1")[1]) == _code(run(repo, "gate1")[1])


def test_a_binding_json_without_the_stamp_is_refused_in_another_checkout_not_read_as_an_older_loop(repo):
    (repo / "plugins/acme/tests/test_c2.py").unlink()   # a gap: the stamp is missing (gitignored, so absent in another checkout), the data is there
    (repo / T0 / "binding.json").write_text(json.dumps(_binding(repo)), encoding="utf-8")
    for command in ("gate1", "decisions"):
        rc, text, err = run(repo, command)
        assert rc == 2 and text == "" and "campaign worktree" in err and "binding_version.json" in err


def _tamper(repo, edit) -> None:
    data = _binding(repo)
    edit(data)
    (repo / T0 / "binding.json").write_text(json.dumps(data), encoding="utf-8")


def test_gate1_recomputes_the_gaps_from_the_chain_and_ignores_the_stored_blocking_list(repo):
    (repo / "plugins/acme/tests/test_c2.py").unlink()   # a real gap: AC02 has no test any more
    _stamp(repo)
    _tamper(repo, lambda d: d.update(blocking=[]))   # the stored list says "none", the chain has a gap
    rc, text, err = run(repo, "gate1")
    assert rc == 1 and text == "" and "FR-09.01/AC02 has no test" in err


def test_a_chain_that_does_not_follow_from_its_own_test_rows_or_the_present_intent_is_unusable(repo):
    _stamp(repo)
    for edit in (lambda d: d["chain"]["acs"]["FR-09.01/AC02"].update(tests=["x"]),   # a hand-edited test list
                 lambda d: d["chain"].update(intent="ok"),   # an intent state the present repository does not have
                 lambda d: d.update(tests=[t for t in d["tests"] if "test_c2" not in t["id"]]),   # a covering test deleted from the rows, the chain still names it
                 lambda d: [t.update(skip="static") for t in d["tests"] if "test_c2" in t["id"]]):   # a covering test newly skipped in the rows
        _tamper(repo, edit)
        rc, text, err = run(repo, "gate1")
        assert rc == 2 and text == "" and "produce it again" in err
        _stamp(repo)   # the honest data again


def test_binding_data_for_other_criteria_than_the_spec_holds_now_is_unusable(repo):
    _stamp(repo)
    _tamper(repo, lambda d: d["chain"]["acs"].pop("FR-09.01/AC02"))   # a criterion dropped from the data
    rc, text, err = run(repo, "gate1")
    assert rc == 2 and text == "" and "produce it again" in err
    _tamper(repo, lambda d: d["chain"]["acs"].update({"FR-09.01/AC09": {"tests": ["t"], "skipped": [], "conditional": [], "scenarios": []}}))   # a criterion the spec does not have
    assert run(repo, "gate1")[0] == 2
    _tamper(repo, lambda d: d["chain"]["frs"].clear())
    assert run(repo, "gate1")[0] == 2


def test_decisions_is_closed_by_the_same_gap_so_extend_cannot_be_answered_around_the_gate(repo):
    _stamp(repo)
    template = repo / "template.json"
    assert run(repo, "gate1", "--template", str(template))[0] == 0   # a complete chain: the document and the empty answers file exist
    (repo / "plugins/acme/tests/test_c2.py").unlink()   # a real gap appears after the document was made
    _stamp(repo)
    rc, out, err = run(repo, "decisions", "--file", str(template), "--json")
    assert rc == 1 and out == "" and "FR-09.01/AC02 has no test" in err


def test_one_slug_names_the_t0_folder_and_the_stamp(repo):
    d = json.loads((repo / "def.json").read_text(encoding="utf-8"))
    assert report._campaign_slug(d) == "dfp-acme" and report.t0_dir_for(d, repo, None).name == "dfp-acme-t0"


def test_binding_data_of_another_plugin_or_scope_is_refused(repo):
    _stamp(repo, with_data=False)
    (repo / T0 / "binding.json").write_text(json.dumps({**_binding(repo), "plugin": "other"}), encoding="utf-8")
    assert run(repo, "gate1")[0] == 2


def test_a_stamped_campaign_refuses_binding_data_that_is_empty_or_of_another_version_and_a_stamp_it_does_not_know(repo):
    _stamp(repo, with_data=False)
    for body in ("{}", json.dumps({**_binding(repo), "version": 99})):
        (repo / T0 / "binding.json").write_text(body, encoding="utf-8")
        rc, text, err = run(repo, "gate1")
        assert rc == 2 and text == "" and "binding" in err
    (repo / T0 / "binding.json").write_text(json.dumps(_binding(repo)), encoding="utf-8")
    (repo / MARKER).write_text('{"binding_version": 7}\n', encoding="utf-8")
    assert run(repo, "gate1")[0] == 2


def test_a_stamped_campaign_renders_the_chain_section_in_plain_words(repo):
    _stamp(repo)
    rc, text, err = run(repo, "gate1")
    assert rc == 0, err
    assert "## 2a. From capability to test" in text and "test files with" in text and "criteria are reached by a test that belongs to a key scenario" in text
    assert plain_language_problems(text) == []


def test_a_stamped_campaign_without_binding_json_is_unusable(repo):
    _stamp(repo, with_data=False)
    rc, _text, err = run(repo, "gate1")
    assert rc == 2 and "binding.json" in err
    assert run(repo, "decisions")[0] == 2


def test_gate1_refuses_to_render_while_the_chain_has_a_gap_and_writes_nothing(repo):
    (repo / "plugins/acme/tests/test_c2.py").unlink()
    _stamp(repo)
    out, tpl = repo / "gate.md", repo / "tpl.json"
    rc, text, err = run(repo, "gate1", "--out", str(out), "--template", str(tpl))
    assert rc == 1 and text == "" and "FR-09.01/AC02 has no test" in err
    assert not out.exists() and not tpl.exists()


def test_the_decisions_check_reads_a_stamped_campaign(repo):
    _stamp(repo)
    template = repo / "template.json"
    assert run(repo, "gate1", "--template", str(template))[0] == 0
    rc, out, _err = run(repo, "decisions", "--file", str(template), "--json")
    assert rc == 1 and "problems" in json.loads(out)   # the empty template is incomplete, but the check reads the stamped T0 folder
    assert DEFINITION["plugin"] == "acme"
