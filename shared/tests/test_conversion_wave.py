"""The fix-wave checker (campaign dfp-generator, G9): ties to gate-approved ids, the enforcement baseline and its probe, the bloat rules."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib import conversion_baseline as bl  # noqa: E402
from lib import conversion_wave as wave  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC95")

TEST_ID = "plugins/acme/tests/test_promise_x.py::test_gate_condition"
ENTRIES = {
    "e-fix": {"id": "e-fix", "kind": "verifier", "source": "shared/verifiers/acme_checks.py", "name": "check_two", "shared": False, "anchors": [], "weight_without_promise": True},
    "e-ci": {"id": "e-ci", "kind": "ci_job", "source": ".github/workflows/ci.yml", "name": "acme-tests", "shared": False, "anchors": [], "weight_without_promise": True},
    "e-guard": {"id": "e-guard", "kind": "guard", "source": "scripts/verify_local.py", "name": "acme-guard", "shared": False, "anchors": [], "weight_without_promise": True},
    "e-hook": {"id": "e-hook", "kind": "hook", "source": "plugins/acme/hooks/hooks.json", "name": "Stop: idle.py", "shared": False, "anchors": [], "weight_without_promise": True},
    "e-shared": {"id": "e-shared", "kind": "ci_job", "source": ".github/workflows/ci.yml", "name": "lint", "shared": True, "anchors": [], "weight_without_promise": True},
    "e-anchored": {"id": "e-anchored", "kind": "verifier", "source": "x.py", "name": "n", "shared": False, "anchors": ["fr:FR-09.01/AC02"], "weight_without_promise": False},
    "e-const": {"id": "e-const", "kind": "verifier", "source": "shared/verifiers/rule_gate.py", "name": "rule_gate", "shared": False, "anchors": [], "weight_without_promise": True},
    "e-owner": {"id": "e-owner", "kind": "verifier", "source": "plugins/acme/scripts/protected.py", "name": "prot", "shared": False, "anchors": [], "weight_without_promise": True},
}
RESOLVED = {"findings": {"F-01": "fix", "F-02": "later"},
            "weight": {"W-01": {"entry": "e-fix", "do": "remove"}, "W-02": {"entry": "e-ci", "do": "remove"}, "W-03": {"entry": "e-guard", "do": "remove_if_tp_test", "tp_test": TEST_ID},
                       "W-04": {"entry": "e-hook", "do": "remove"}, "W-05": {"entry": "e-shared", "do": "remove"}, "W-06": {"entry": "e-anchored", "do": "remove"},
                       "W-07": {"entry": "e-fix", "do": "write_promise"}, "W-08": {"entry": "e-fix", "do": "later"}, "W-09": {"entry": "e-const", "do": "remove"},
                       "W-10": {"entry": "e-owner", "do": "remove"}}}
PROBE = {"version": 1, "records": [{"test_id": TEST_ID, "row": w, "broken_condition": "the CI job is deleted", "red_run_id": "f0-run-17"} for w in ("W-01", "W-02", "W-03", "W-09", "W-10")]}
BASELINE = {"required_checks": {"acme-tests"}, "constitution": {"shared/verifiers/rule_gate.py": ["no-secrets"]}, "codeowners": ["plugins/acme/scripts/protected.py @me\n"],
            "required": {"shared/testkit/golden_trace.py"}, "plugin_root": "plugins/acme"}


def ctx(**kw):
    base = {"resolved": RESOLVED, "entries": ENTRIES, "baseline": BASELINE, "probes": PROBE, "lock_tests": {TEST_ID}, "tz_merged": True, "closure_ok": True}
    return {**base, **kw}


def change(unit="Wf-F-01", **kw):
    base = {"unit": unit, "moves": [], "deltas": [], "ac_items": [{"kind": "change", "ac": "FR-09.01/AC01"}], "removals": [],
            "bloat": {"before": [], "after": []}, "file_lines": {}, "docs_updated": False}
    return {**base, **kw}


def removal(unit, row, files=("plugins/acme/scripts/gone.py",), **kw):
    return change(unit, removals=[{"row": row, "files": list(files), **kw}], docs_updated=True)


def refused(chg, c=None, text=""):
    out = wave.check(chg, c or ctx())
    assert not out["ok"], out
    assert any(text in r for r in out["refusals"]), out["refusals"]
    return out


def test_a_lock_or_required_change_with_a_cited_approved_id_passes_and_without_one_is_refused():
    delta = {"scenario": "plugins/acme/tests/golden/S1.trace.json", "field": "sha256", "before": "a", "after": "b", "approver": "op", "date": "d", "cites": ["F-01"]}
    move = {"scenario": delta["scenario"], "field": "sha256"}
    assert wave.check(change(moves=[move], deltas=[delta]), ctx())["ok"]
    refused(change(moves=[move]), text="moved with no approved delta citing F-01")   # a moved trace field without a delta
    refused(change(moves=[move], deltas=[{**delta, "cites": []}]), text="does not cite F-01")
    lock = {"scenario": "plugins/acme/tests/golden/test_promise_a.py::test_x", "field": None}   # a lock entry
    assert wave.check(change(moves=[lock], deltas=[{**lock, "cites": ["F-01"]}]), ctx())["ok"]
    refused(change(moves=[lock]), text="no approved delta citing F-01")
    req = {"scenario": "shared/testkit/golden_trace.py", "field": "sha256"}   # a REQUIRED file
    assert wave.check(change(moves=[req], deltas=[{**req, "cites": ["F-01"]}]), ctx())["ok"]
    refused(change(moves=[req], deltas=[{**req, "cites": ["F-02"]}]), text="does not cite F-01")   # a cited id that is not this unit's


def test_a_frozen_files_delta_must_name_the_same_before_and_after_hash_as_the_move():
    move = {"scenario": "t/S1.trace.json", "field": "sha256", "before": "b0", "after": "a1"}
    delta = {"scenario": "t/S1.trace.json", "field": "sha256", "before": "b0", "after": "a1", "cites": ["F-01"]}
    assert wave.check(change(moves=[move], deltas=[delta]), ctx())["ok"]
    refused(change(moves=[move], deltas=[{**delta, "after": "other"}]), text="before and after hash")   # one delta cannot cover a file that also holds another edit
    refused(change(moves=[move], deltas=[{**delta, "before": "x"}]), text="before and after hash")


def test_a_delta_citing_another_units_approved_id_is_refused():
    chg = change("Ww-W-07", deltas=[{"scenario": "a", "field": "f", "cites": ["F-01"]}])
    refused(chg, text="does not cite W-07")


def test_a_wave_unit_needs_its_own_ac_at_start_item_and_the_answer_must_be_take_along():
    refused(change(ac_items=[]), text="ac-at-start")
    refused(change(ac_items=[{"kind": "add", "ac": "x"}]), text="ac-at-start")
    refused(change("Wf-F-02"), text="not approved for the wave")   # answered later
    refused(change("Wf-F-77"), text="not approved for the wave")   # a finding found after gate 1 defaults to later
    refused(change("Ww-W-08"), text="not approved for the wave")
    refused(change("Ww-W-99"), text="not approved for the wave")
    refused(change("T2"), text="not a wave unit id")
    refused(change("Wf-W-01"), text="not a wave unit id")


def test_the_wave_starts_only_after_tz_is_merged_and_the_closure_check_passed():
    refused(change(), ctx(tz_merged=False), "Tz is not")
    refused(change(), ctx(closure_ok=False), "closure check")
    assert wave.check(change(), ctx())["ok"]


def test_removing_an_enforcement_baseline_gate_without_a_failing_probe_is_refused():
    # W-02 is the required CI job `acme-tests`: a promise test must replace it and a probe record must show that test red
    refused(removal("Ww-W-02", "W-02"), text="names no promise test")
    refused(removal("Ww-W-02", "W-02", promise_test=TEST_ID), ctx(probes=None), "no complete probe record")
    other = {"version": 1, "records": [{**PROBE["records"][0], "test_id": "other::test"}]}
    refused(removal("Ww-W-02", "W-02", promise_test=TEST_ID), ctx(probes=other), "no complete probe record")
    refused(removal("Ww-W-02", "W-02", promise_test=TEST_ID), ctx(probes={"version": 1, "records": [{"test_id": TEST_ID, "broken_condition": "", "red_run_id": "r"}]}), "broken_condition")
    assert wave.check(removal("Ww-W-02", "W-02", promise_test=TEST_ID), ctx())["ok"]   # with the probe it passes


def test_every_enforcement_baseline_member_needs_the_probe_and_only_ci_jobs_and_guards_can_be_replaced():
    for w in ("W-09", "W-10"):   # a constitution gate and a CODEOWNERS path: a verifier runs at F11, where no promise test runs
        out = refused(removal(f"Ww-{w}", w, promise_test=TEST_ID), text="runs where no promise test runs")
        assert out["fallback_later"] is False
    guard = {**ENTRIES["e-guard"], "name": "g"}
    res = {**RESOLVED, "weight": {"W-03": {"entry": "e-guard", "do": "remove"}}}
    c = ctx(resolved=res, entries={**ENTRIES, "e-guard": guard})
    refused(removal("Ww-W-03", "W-03"), c, "names no promise test")   # a verify_local guard is baseline
    assert wave.check(removal("Ww-W-03", "W-03", promise_test=TEST_ID), c)["ok"]


def test_a_gate_outside_the_baseline_needs_only_the_gate_one_approval():
    assert wave.check(removal("Ww-W-01", "W-01"), ctx())["ok"]


def test_a_gate_edited_out_of_its_file_is_a_removal_with_every_removal_rule():
    # W-02 (the required CI job) vanished from ci.yml: no file was deleted, so the unit names no removal, yet the rules apply
    gone = change("Ww-W-02", gone=["e-ci"], docs_updated=True)
    refused(gone, text="names no promise test")
    assert wave.check({**gone, "removals": [{"row": "W-02", "files": [], "promise_test": TEST_ID}]}, ctx())["ok"]
    refused(change("Ww-W-01", gone=["e-ci"], docs_updated=True), text="not this unit's own row")   # another gate vanished under W-01's unit
    refused(change("Wf-F-01", gone=["e-ci"]), text="a finding fix removes nothing")
    hook_gone = change("Ww-W-04", gone=["e-hook"], docs_updated=True)
    refused(hook_gone, text="keep-only")


def test_a_deleted_file_that_belongs_to_the_baseline_is_not_covered_by_an_unrelated_row():
    refused(removal("Ww-W-01", "W-01", files=("shared/verifiers/acme_checks.py", "scripts/verify_local.py")), text="deletes scripts/verify_local.py")
    refused(removal("Ww-W-01", "W-01", files=("plugins/acme/scripts/protected.py",)), text="enforcement baseline (codeowners")
    assert wave.check(removal("Ww-W-01", "W-01", files=("shared/verifiers/acme_checks.py", "plugins/acme/tests/test_old.py")), ctx())["ok"]   # its own file and a test


def test_an_earlier_approved_delta_may_not_be_changed_or_removed():
    refused(change(deltas_dropped=[{"scenario": "s", "field": "f"}]), text="append-only")


def test_a_wave_unit_never_touches_the_decisions_file_and_a_baseline_test_must_be_promise_locked():
    refused(change(touched=["plugins/x/a.py", ".shipwright/planning/campaigns/dfp-x-t0/decisions.json"]), text="decisions file")
    assert wave.check(change(touched=["plugins/x/a.py"]), ctx())["ok"]
    out = refused(removal("Ww-W-02", "W-02", promise_test=TEST_ID), ctx(lock_tests=set()), "is not promise-locked")
    assert out["fallback_later"] is False   # a plain removal is refused, not demoted


def test_a_hook_a_shared_gate_an_anchored_gate_and_a_keep_row_are_never_removed():
    refused(removal("Ww-W-04", "W-04"), text="keep-only")
    refused(removal("Ww-W-04", "W-04", promise_test=TEST_ID), text="keep-only")   # a probe record does not make a hook removable
    refused(removal("Ww-W-05", "W-05"), text="serves other plugins")
    refused(removal("Ww-W-06", "W-06"), text="has an anchor")
    refused(removal("Ww-W-07", "W-07"), text="keep + write the promise")
    refused(removal("Ww-W-01", "W-02"), text="only its own row")
    refused(change("Wf-F-01", removals=[{"row": "W-01", "files": ["a.py"]}], docs_updated=True), text="a finding fix removes nothing")


def test_a_conditional_removal_needs_its_test_promise_locked_and_probed_else_it_falls_back_to_later():
    assert wave.check(removal("Ww-W-03", "W-03"), ctx())["ok"]
    out = refused(removal("Ww-W-03", "W-03"), ctx(lock_tests=set()), "falls back to later")
    assert out["fallback_later"] is True
    out = refused(removal("Ww-W-03", "W-03"), ctx(probes=None), "no complete probe record")
    assert out["fallback_later"] is True
    refused(removal("Ww-W-03", "W-03", promise_test="another::test"), text="gate 1 named")


def test_the_stale_bloat_entry_is_dropped_in_the_same_diff_lowering_is_allowed_raising_never():
    entry = {"path": "plugins/acme/scripts/gone.py", "limit": 300, "current": 320}
    before = [entry, {"path": "a.py", "limit": 300, "current": 330}]
    kept = change("Ww-W-01", removals=[{"row": "W-01", "files": [entry["path"]]}], docs_updated=True, bloat={"before": before, "after": before})
    refused(kept, text="its bloat-baseline entry stays")
    dropped = copy.deepcopy(kept)
    dropped["bloat"]["after"] = [{"path": "a.py", "limit": 300, "current": 310}]   # entry dropped, another one lowered
    assert wave.check(dropped, ctx())["ok"]
    raised = copy.deepcopy(dropped)
    raised["bloat"]["after"] = [{"path": "a.py", "limit": 300, "current": 331}]
    refused(raised, text="bloat baseline is raised")
    new = copy.deepcopy(dropped)
    new["bloat"]["after"].append({"path": "b.py", "limit": 300, "current": 301})
    refused(new, text="new bloat-baseline entry")


def test_the_300_line_cap_is_unchanged_and_a_baselined_file_may_not_grow():
    entry = {"path": "big.py", "limit": 300, "current": 400}
    refused(change(file_lines={"new.py": 301}), text="over 300")
    assert wave.check(change(file_lines={"new.py": 300}), ctx())["ok"]
    refused(change(file_lines={"big.py": 401}, bloat={"before": [entry], "after": [entry]}), text="over 400")
    assert wave.check(change(file_lines={"big.py": 390}, bloat={"before": [entry], "after": [{**entry, "current": 390}]}), ctx())["ok"]


def test_a_removed_gate_needs_the_pipeline_docs_updated_in_the_same_diff():
    chg = removal("Ww-W-01", "W-01")
    chg["docs_updated"] = False
    refused(chg, text="hooks-and-pipeline.md")


def test_the_freeze_tests_required_set_is_read_from_the_real_freeze_test():
    text = (ROOT / "plugins" / "shipwright-changelog" / "tests" / "golden" / "test_trace_freeze.py").read_text(encoding="utf-8")
    required = bl.required_paths(text)
    assert "shared/testkit/golden_trace.py" in required and "plugins/shipwright-changelog/tests/golden/oracle.py" in required and len(required) > 10
    assert bl.required_paths(None) == set()


def test_baseline_hits_name_each_part_of_the_baseline_and_a_free_gate_has_none():
    free = bl.baseline_hits(ENTRIES["e-fix"], BASELINE)
    assert free == []
    assert bl.baseline_hits(ENTRIES["e-ci"], BASELINE) == ["required_check:acme-tests"]
    other = {**ENTRIES["e-ci"], "name": "other-job"}
    assert bl.baseline_hits(other, BASELINE) == [] and bl.baseline_hits(other, {**BASELINE, "required_checks": None}) == ["required_check:other-job"]   # unnamed: every job counts
    assert bl.baseline_hits(ENTRIES["e-hook"], BASELINE) == ["hook:hooks.json"]
    assert bl.baseline_hits(ENTRIES["e-guard"], BASELINE) == ["verify_local_guard"]
    assert bl.baseline_hits(ENTRIES["e-const"], BASELINE) == ["constitution:no-secrets"]
    assert bl.baseline_hits(ENTRIES["e-owner"], BASELINE)[0].startswith("codeowners:")
    assert bl.baseline_hits({"kind": "verifier", "source": "shared/testkit/golden_trace.py", "name": "x"}, BASELINE) == ["freeze_required"]


def test_probe_records_are_complete_and_name_the_test_and_the_row():
    assert bl.probe_for(TEST_ID, PROBE, "W-02")["red_run_id"] == "f0-run-17"
    assert bl.probe_for(TEST_ID, None) is None and bl.probe_for(None, PROBE) is None
    named = {"version": 1, "records": [{**PROBE["records"][0], "row": "W-05"}]}
    assert bl.probe_for(TEST_ID, named, "W-02") is None and bl.probe_for(TEST_ID, named, "W-05") is not None
    assert bl.probe_problems({"version": 2}) and bl.probe_problems({"version": 1, "records": [{"test_id": "t"}]}) and bl.probe_problems(None) == []


def test_approved_ids_are_the_take_along_answers_only():
    assert wave.approved_ids(RESOLVED) == ["F-01", "W-01", "W-02", "W-03", "W-04", "W-05", "W-06", "W-07", "W-09", "W-10"]
    assert wave.unit_target("Ww-W-02") == ("Ww", "W-02") and wave.unit_target("Ww-F-02") is None


def test_a_unit_may_not_edit_t0s_weight_list_or_orphan_list_but_may_write_its_own_evidence():
    t0 = ".shipwright/planning/campaigns/dfp-acme-t0"
    c = ctx(t0_rel=t0)
    refused(change("Ww-W-01", touched=[f"{t0}/weight.json"]), c, "never edits T0's own result")
    refused(change("Ww-W-01", touched=[f"{t0}/orphans.json"]), c, "never edits T0's own result")
    assert wave.check(change("Ww-W-01", touched=[f"{t0}/probe_records.json", f"{t0}/savings.json"]), c)["ok"]


def test_a_deletion_that_another_gate_runs_is_refused_and_so_is_replacing_a_gate_that_is_also_constitution_or_codeowners_protected():
    other = ctx(base_entries=list(ENTRIES.values()))
    refused(removal("Ww-W-01", "W-01", files=("shared/verifiers/acme_checks.py", "plugins/acme/scripts/protected.py")), other, "belongs to the enforcement baseline (codeowners")
    shared_script = {**ENTRIES["e-guard"], "id": "e-other", "script": "plugins/acme/scripts/shared_helper.py"}
    refused(removal("Ww-W-01", "W-01", files=("plugins/acme/scripts/shared_helper.py",)), ctx(base_entries=[shared_script]), "another gate (e-other) runs")
    both = {**ENTRIES["e-ci"], "source": "scripts/verify_local.py", "kind": "guard", "name": "acme-tests"}   # a guard that is also a required check name AND frozen
    c = ctx(entries={**ENTRIES, "e-ci": both}, baseline={**BASELINE, "constitution": {"scripts/verify_local.py": ["no-secrets"]}})
    refused(removal("Ww-W-02", "W-02", promise_test=TEST_ID), c, "only a required CI job or a verify_local guard can be replaced")


def test_a_conditional_row_without_a_named_test_falls_back_to_later():
    res = {**RESOLVED, "weight": {**RESOLVED["weight"], "W-03": {"entry": "e-fix", "do": "remove_if_tp_test"}}}
    out = refused(removal("Ww-W-03", "W-03"), ctx(resolved=res), "names no promise test")
    assert out["fallback_later"] is True


def test_a_unit_may_not_edit_the_definition_shrink_required_or_delete_a_file_a_workflow_still_names():
    refused(change("Wf-F-01", touched=["plugins/acme/conversion_definition.json"]), ctx(definition_rel="plugins/acme/conversion_definition.json"), "never edits the conversion definition")
    refused(change("Wf-F-01", required_dropped=["shared/testkit/golden_trace.py"]), ctx(), "never shrink it")
    c = ctx(head_refs=["steps:\n  - run: python scripts/check_ci_gate.py\n"])
    refused(removal("Ww-W-01", "W-01", files=("scripts/check_ci_gate.py",)), c, "still names")
    assert wave.check(removal("Ww-W-01", "W-01", files=("plugins/acme/scripts/gone.py",)), c)["ok"]
    assert wave.check(removal("Ww-W-01", "W-01", files=("scripts/ci_gate.py", "check_ci_gate.pyc")), c)["ok"]   # a name that only occurs inside a longer one is not named


def test_a_finding_fix_may_delete_its_own_dead_files_but_not_a_gates_and_required_is_read_like_the_runtime():
    dead = change("Wf-F-01", removals=[{"row": None, "files": ["plugins/acme/scripts/dead_helper.py"]}])
    assert wave.check(dead, ctx())["ok"]
    c = ctx(head_refs=["run: python scripts/check_ci_gate.py\n"])
    refused(change("Wf-F-01", removals=[{"row": None, "files": ["scripts/check_ci_gate.py"]}]), c, "still names")
    keep = change("Ww-W-07", removals=[{"row": None, "files": ["plugins/acme/scripts/split_me.py"]}])
    assert wave.check(keep, ctx())["ok"]   # a keep + write-the-promise unit may split a file
    assert bl.required_paths('A = "a.py"\nREQUIRED = (A, "b.py")\n') == {"a.py", "b.py"}
    with pytest.raises(ValueError, match="more than once"):
        bl.required_paths('REQUIRED = ("a.py", "b.py")\nREQUIRED = ("a.py",)\n')
    with pytest.raises(ValueError, match="does not parse"):
        bl.required_paths("REQUIRED = (")


def test_a_probe_record_counts_only_for_the_row_it_names():
    other_gate = {"version": 1, "records": [{"test_id": TEST_ID, "row": "W-09", "broken_condition": "x", "red_run_id": "r"}]}
    refused(removal("Ww-W-02", "W-02", promise_test=TEST_ID), ctx(probes=other_gate), "no complete probe record")   # a probe for another gate's row proves nothing here
    no_row = {"version": 1, "records": [{"test_id": TEST_ID, "broken_condition": "x", "red_run_id": "r"}]}
    refused(removal("Ww-W-02", "W-02", promise_test=TEST_ID), ctx(probes=no_row), "no complete probe record")
