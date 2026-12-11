"""Fix round of the wave checker, the closure and the final report (campaign dfp-generator, G9): each refusal that a review found missing."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib import conversion_baseline as bl  # noqa: E402
from lib import conversion_closure as cc  # noqa: E402
from lib import conversion_final as cf  # noqa: E402
from lib import conversion_stops as stops  # noqa: E402
from lib import conversion_wave as wave  # noqa: E402
from shared.tests.test_conversion_final import CLOSED, SAVINGS, decisions, weight_report  # noqa: E402
from shared.tests.test_conversion_wave import ENTRIES, RESOLVED, TEST_ID, change, ctx, refused, removal  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.27/AC94", "FR-01.27/AC95", "FR-01.27/AC96")

GONE = "plugins/acme/scripts/gone.py"


def messages(chg, c=None):
    return wave.check(chg, c or ctx())["refusals"]


# --- D1: REQUIRED is read like the runtime, or refused -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("source", [
    'REQUIRED: tuple = ("a.py",)\n',
    'REQUIRED = ("a.py",)\nREQUIRED += ("b.py",)\n',
    'import os\nif os.name:\n    REQUIRED = ("a.py",)\n',
    'REQUIRED = ("a.py",)\ndel REQUIRED\n',
    'REQUIRED = tuple(["a.py"])\n',
    'OTHER = ("b.py",)\nREQUIRED = ("a.py", *OTHER)\n',
    'REQUIRED = ("a.py",)\nfor REQUIRED in ((),):\n    pass\n',
    'REQUIRED = ("a.py",)\ndef f():\n    global REQUIRED\n    REQUIRED = ()\n',
    'REQUIRED = ("a.py",)\n(REQUIRED := ("b.py",))\n',
    'REQUIRED = ("a.py", unknown_name)\n',
])
def test_required_with_any_binding_but_one_literal_is_refused(source):
    with pytest.raises(ValueError):
        bl.required_paths(source)


def test_required_without_a_binding_is_empty_and_a_plain_literal_is_read():
    got = bl.required_paths("x = 1\n")
    assert got == set()
    got = bl.required_paths('H = "h.py"\nREQUIRED = [H, "a.py"]\n')
    assert got == {"h.py", "a.py"}


# --- D3: a required check matches the job key or the name GitHub reports -------------------------------------------------------------------------

def test_a_required_check_matches_the_reported_name_as_well_as_the_job_key():
    entry = {"kind": "ci_job", "name": "acme-tests", "aliases": ["Acme tests"], "source": ".github/workflows/ci.yml", "anchors": []}
    by_alias = bl.baseline_hits(entry, {"required_checks": {"Acme tests"}})
    by_key = bl.baseline_hits(entry, {"required_checks": {"acme-tests"}})
    other = bl.baseline_hits(entry, {"required_checks": {"lint"}})
    assert by_alias == by_key == ["required_check:acme-tests"] and other == []


# --- D5: the repo path is found after ./ and workspace prefixes ----------------------------------------------------------------------------------

@pytest.mark.parametrize("text", [
    "run: python ./plugins/acme/scripts/gone.py",
    "run: python ${{ github.workspace }}/plugins/acme/scripts/gone.py",
    "run: python $GITHUB_WORKSPACE/plugins/acme/scripts/gone.py",
    "run: python plugins/acme/scripts/gone.py",
])
def test_a_deleted_file_named_with_a_workspace_prefix_is_still_named(text):
    chg = change("Wf-F-01", removals=[{"row": None, "files": [GONE]}])
    found = messages(chg, ctx(head_refs=[text]))
    assert any("still names" in m for m in found)


def test_a_longer_name_that_merely_contains_the_path_is_not_a_hit():
    chg = change("Wf-F-01", removals=[{"row": None, "files": [GONE]}])
    found = messages(chg, ctx(head_refs=["run: python xplugins/acme/scripts/gone.py2"]))
    assert not any("still names" in m for m in found)


# --- C7: a conditional removal that cannot be replaced falls back to later -----------------------------------------------------------------------

def test_a_conditional_removal_of_a_gate_that_no_test_can_replace_falls_back_to_later():
    res = {**RESOLVED, "weight": {**RESOLVED["weight"], "W-10": {"entry": "e-owner", "do": "remove_if_tp_test"}}}
    out = wave.check(removal("Ww-W-10", "W-10"), ctx(resolved=res))
    assert not out["ok"] and out["fallback_later"] is True and any("falls back to later" in m for m in out["refusals"])


# --- C8: a delta must name both hashes ----------------------------------------------------------------------------------------------------------

def test_a_delta_that_names_one_hash_covers_neither_a_delete_nor_an_add():
    move = {"scenario": "t/S1.trace.json", "field": "sha256", "before": "aaa", "after": None}
    one_sided = {"scenario": "t/S1.trace.json", "field": "sha256", "cites": ["F-01"], "before": "aaa"}
    both = {**one_sided, "after": None}
    got = messages(change(moves=[move], deltas=[both]))
    assert not got
    got = messages(change(moves=[move], deltas=[one_sided]))
    assert any("moved with no approved delta" in m for m in got)


# --- C9: malformed observations and changes are named refusals ----------------------------------------------------------------------------------

@pytest.mark.parametrize("key", ["moves", "deltas", "ac_items", "removals", "deltas_dropped"])
def test_a_change_with_a_member_that_is_not_an_object_is_refused_by_name(key):
    with pytest.raises(ValueError, match=key):
        wave.check(change(**{key: ["x"]}), ctx())


@pytest.mark.parametrize("key", ["units", "ac_records", "lock_trips", "p17a", "trace_moves", "replay_vs_model", "approved_deltas"])
def test_an_observation_with_a_member_that_is_not_an_object_is_refused_by_name(key):
    obs = {k: [] for k in ("replay_vs_model", "trace_moves", "approved_deltas", "units", "p17a", "listed_exempt", "ac_records", "lock_trips", "scope_frs", "required", "approved_ids")}
    obs.update({"unit": "T2", "golden_dir": "g", key: ["x"]})
    with pytest.raises(ValueError, match=key):
        stops.evaluate(obs)


# --- D10: an existing bloat entry is only lowered or deleted ---------------------------------------------------------------------------------------

def bloat(before, after, lines=None, removed=()):
    chg = change("Ww-W-07", bloat={"before": before, "after": after}, file_lines=lines or {})   # a keep + write-the-promise unit: no removal is required of it
    if removed:
        chg["removals"] = [{"row": None, "files": list(removed)}]
    return messages(chg)


ENTRY = {"path": "big.py", "limit": 300, "current": 340, "state": "grandfathered", "adr": "ADR-001"}


def test_changing_any_other_field_of_a_bloat_entry_is_refused():
    for field, value in (("state", "exception"), ("adr", "ADR-999"), ("plan_ref", "x")):
        found = bloat([ENTRY], [{**ENTRY, field: value}])
        assert any(field in m and "changed" in m for m in found), field
    got = bloat([ENTRY], [{**ENTRY, "current": 330}])
    assert not got


def test_deleting_a_bloat_entry_needs_a_removed_file_or_a_file_under_the_cap():
    got = bloat([ENTRY], [], lines={"big.py": 340})
    assert any("neither removed nor under" in m for m in got)
    got = bloat([ENTRY], [], lines={"big.py": 250})
    assert not any("neither removed nor under" in m for m in got)
    got = bloat([ENTRY], [], removed=["big.py"])
    assert not any("neither removed nor under" in m for m in got)


# --- D8: a finding that appeared after gate 1 defaults to later -----------------------------------------------------------------------------------

def test_a_finding_gate_one_never_listed_defaults_to_later_and_one_it_listed_stays_open():
    text = CLOSED + "| F-03 | Three |\n"
    listed = decisions()
    listed["findings"] = {"F-01": "take along", "F-02": "later", "F-03": "later"}
    out = cc.closure(text, listed, weight_report())
    assert out["ok"] is False and out["open_findings"] == ["F-03"] and out["findings_default_later"] == []
    gate1 = decisions()
    gate1["findings"] = {"F-01": "take along", "F-02": "later"}
    out = cc.closure(text, gate1, weight_report())
    assert out["findings_default_later"] == ["F-03"] and out["open_findings"] == []
    listed_open = cc.closure(text.replace("Disposition: F-02: later\n", ""), gate1, weight_report())
    assert listed_open["ok"] is False and listed_open["open_findings"] == ["F-02"] and listed_open["findings_default_later"] == ["F-03"]


# --- S2 / C2 / C3 / C10: the final report ---------------------------------------------------------------------------------------------------------

def render(units, orphans=(), savings={**SAVINGS, "removed": []}, resolved=None, closure=None):
    rows = [{"id": "W-01", "name": "idle check", "entry": "e"}]
    res = resolved or {"findings": {}, "weight": {}}
    clo = closure or cc.closure(CLOSED, decisions(), weight_report())
    return cf.render(plugin="acme", units=units, prs={}, results={}, findings_text=CLOSED, titles={}, closure=clo, resolved=res, rows=rows,
                     savings=savings, orphans=list(orphans) if isinstance(orphans, tuple) else orphans)


def test_a_missing_orphan_list_is_an_open_point_not_no_orphans():
    doc, problems = render([{"id": "Tz", "status": "merged"}], orphans=None)
    assert any("orphans.json is missing" in p for p in problems) and "Nothing. There are no orphans" not in doc
    _doc, problems = render([{"id": "Tz", "status": "merged"}], orphans=())
    assert not any("orphans" in p for p in problems)
    _doc, problems = render([{"id": "Tz", "status": "merged"}], orphans="malformed")
    assert any("orphans.json must be" in p for p in problems)


def test_a_unit_released_by_the_red_twice_rule_is_reported_and_does_not_block_the_final_report():
    merged = {"id": "Tz", "status": "merged"}
    by_rule = {"id": "T2", "status": "failed", "decided_by": "rule", "failure_reason": "red twice"}
    doc, problems = render([merged, by_rule])
    assert problems == [] and "## Units that were released" in doc and "failed after a retry: treated as released" in doc
    no_marker = {"id": "T3", "status": "held"}
    _doc, problems = render([merged, no_marker])
    assert problems == ["unit T3 is held, not merged"]   # a release nobody recorded as the rule's still blocks
    operator = {"id": "T4", "status": "failed", "decided_by": "operator"}
    got = render([merged, operator])
    assert got[1] == ["unit T4 is failed, not merged"]


def test_a_misshapen_gate_answer_reads_as_no_answer_instead_of_crashing():
    res = {"findings": {}, "weight": {"W-01": "garbage"}}
    doc, problems = render([{"id": "Tz", "status": "merged"}], resolved=res)
    assert "W-01" in doc and problems == []   # the garbage answer reads as later: no crash, no other open point
    got1 = cf._answer({}, "W-01")
    got2 = cf._answer({"weight": None}, "W-01")
    assert got1 == {} and got2 == {}


def test_a_finding_that_defaulted_to_later_is_listed_in_the_report():
    clo = {**cc.closure(CLOSED, decisions(), weight_report()), "findings_default_later": ["F-09"]}
    doc, _problems = render([{"id": "Tz", "status": "merged"}], closure=clo)
    assert "F-09: found after the first approval, left for later" in doc


def test_a_ci_job_is_never_removable_from_one_plugin_because_every_workflow_job_is_shared():
    entry = {**ENTRIES["e-ci"], "shared": True}   # conversion_weight_sources marks every ci_job shared: D6, the stated limit
    out = wave.check(removal("Ww-W-02", "W-02"), ctx(entries={**ENTRIES, "e-ci": entry}))
    assert any("never removable from one plugin's campaign" in m for m in out["refusals"])


def test_a_finding_unit_that_deletes_files_is_told_how_to_name_a_removal():
    found = messages(change("Wf-F-01", removals=[{"row": "W-01", "files": [GONE]}]))
    assert any("pass --removals" in m for m in found)
    found = messages(removal("Ww-W-02", None))
    assert any("pass --removals" in m for m in found)


# --- moved here from test_conversion_wave.py to keep both files under the 300-line cap ---

def test_a_unit_may_not_edit_the_definition_shrink_required_or_delete_a_file_a_workflow_still_names():
    refused(change("Wf-F-01", touched=["plugins/acme/conversion_definition.json"]), ctx(definition_rel="plugins/acme/conversion_definition.json"), "never edits the conversion definition")
    refused(change("Wf-F-01", required_dropped=["shared/testkit/golden_trace.py"]), ctx(), "never shrink it")
    c = ctx(head_refs=["steps:\n  - run: python scripts/check_ci_gate.py\n"])
    refused(removal("Ww-W-01", "W-01", files=("scripts/check_ci_gate.py",)), c, "still names")
    got = wave.check(removal("Ww-W-01", "W-01", files=("plugins/acme/scripts/gone.py",)), c)
    assert got["ok"]
    got = wave.check(removal("Ww-W-01", "W-01", files=("scripts/ci_gate.py", "check_ci_gate.pyc")), c)
    assert got["ok"]   # a name that only occurs inside a longer one is not named


def test_a_finding_fix_may_delete_its_own_dead_files_but_not_a_gates_and_required_is_read_like_the_runtime():
    dead = change("Wf-F-01", removals=[{"row": None, "files": ["plugins/acme/scripts/dead_helper.py"]}])
    got = wave.check(dead, ctx())
    assert got["ok"]
    c = ctx(head_refs=["run: python scripts/check_ci_gate.py\n"])
    refused(change("Wf-F-01", removals=[{"row": None, "files": ["scripts/check_ci_gate.py"]}]), c, "still names")
    keep = change("Ww-W-07", removals=[{"row": None, "files": ["plugins/acme/scripts/split_me.py"]}])
    got = wave.check(keep, ctx())
    assert got["ok"]   # a keep + write-the-promise unit may split a file
    got = bl.required_paths('A = "a.py"\nREQUIRED = (A, "b.py")\n')
    assert got == {"a.py", "b.py"}
    with pytest.raises(ValueError, match="exactly once"):
        bl.required_paths('REQUIRED = ("a.py", "b.py")\nREQUIRED = ("a.py",)\n')
    with pytest.raises(ValueError, match="does not parse"):
        bl.required_paths("REQUIRED = (")


def test_a_probe_record_counts_only_for_the_row_it_names():
    other_gate = {"version": 1, "records": [{"test_id": TEST_ID, "row": "W-09", "broken_condition": "x", "red_run_id": "r"}]}
    refused(removal("Ww-W-02", "W-02", promise_test=TEST_ID), ctx(probes=other_gate), "no complete probe record")   # a probe for another gate's row proves nothing here
    no_row = {"version": 1, "records": [{"test_id": TEST_ID, "broken_condition": "x", "red_run_id": "r"}]}
    refused(removal("Ww-W-02", "W-02", promise_test=TEST_ID), ctx(probes=no_row), "no complete probe record")
