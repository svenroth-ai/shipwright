"""What finalizing may really do beside a test removal (campaign dfp-binding, G13): retention deletes only the oldest entries beyond the cap, shared records
only gain lines, and the merge-time check takes the orchestrator's run id."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from conversion_removal_helpers import A, DEF_FILE, T, T0, Camp, git  # noqa: E402
import append_iterate_entry  # noqa: E402  (shared/scripts/tools, on the path through the helpers)
from lib.conversion_removal_basis import edit_problems  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.27/AC121")
FILE = f"{T}/test_cand_a.py"
HIST = ".shipwright/agent_docs/iterates"
BLOAT = ".shipwright/config/shipwright_bloat_baseline.json"


def _entry(day: str, name: str) -> tuple[str, str]:
    run = f"iterate-{day}-{name}"
    return f"{HIST}/{run}.json", json.dumps({"run_id": run, "date": f"{day}T00:00:00Z"})


OLD, OLD_TEXT = _entry("2026-01-01", "old")
MID, MID_TEXT = _entry("2026-02-01", "mid")
NEW, NEW_TEXT = _entry("2026-03-01", "new")
EVIDENCE = OLD.replace(".json", ".test-results.json")
HISTORY = {OLD: OLD_TEXT, EVIDENCE: "{}\n", MID: MID_TEXT, NEW: NEW_TEXT, f"{HIST}/_quarantine/invalid-legacy-1.json": "{}\n",
           f"{HIST}/backfill-manifest.json": "{}\n"}


def _history(tmp_path, monkeypatch, cap: int = 2, more: dict | None = None) -> Camp:
    monkeypatch.setattr(append_iterate_entry, "ITERATE_RETENTION", cap)
    camp = Camp(tmp_path)
    camp.on_main({**HISTORY, **(more or {})})
    return camp


def _check(camp: Camp, files: dict):
    return camp.check(camp.branch(A, {FILE: None, **files}))


def test_retention_may_drop_the_oldest_entry_with_its_evidence(tmp_path, monkeypatch):
    code, out = _check(_history(tmp_path, monkeypatch), {OLD: None, EVIDENCE: None})
    assert code == 0, out


@pytest.mark.parametrize("gone", [[NEW], [MID], [EVIDENCE], [f"{HIST}/_quarantine/invalid-legacy-1.json"], [f"{HIST}/backfill-manifest.json"]])
def test_no_other_deletion_in_the_history_passes(tmp_path, monkeypatch, gone):
    code, out = _check(_history(tmp_path, monkeypatch), dict.fromkeys(gone))
    assert code == 1 and any(gone[0] in r and "retention" in r for r in out["refusals"]), out


def test_a_file_in_a_history_folder_is_not_the_runs_own_entry(tmp_path):
    camp = Camp(tmp_path)
    path = f"{HIST}/_quarantine/iterate-2026-12-07-run-{camp.rows[A]}.json"
    code, out = _check(camp, {path: "{}\n"})
    assert code == 1 and any(path in r for r in out["refusals"]), out


def test_nothing_is_dropped_while_fewer_entries_than_the_cap_are_left(tmp_path, monkeypatch):
    code, out = _check(_history(tmp_path, monkeypatch, cap=3), {OLD: None})
    assert code == 1 and any(OLD in r for r in out["refusals"]), out


def test_a_protected_or_pinned_entry_is_never_dropped(tmp_path, monkeypatch):
    camp = _history(tmp_path, monkeypatch, more={"plugins/acme/tests/golden/golden.lock.json": json.dumps({"files": {OLD: "x"}})})
    code, out = _check(camp, {OLD: None})
    assert code == 1 and any(OLD in r for r in out["refusals"]), out
    pins = json.dumps({"iterate_retention_pins": [json.loads(OLD_TEXT)["run_id"]]})
    camp = _history(tmp_path / "pinned", monkeypatch, more={"shipwright_run_config.json": pins})
    code, out = _check(camp, {OLD: None})
    assert code == 1 and any(OLD in r for r in out["refusals"]), out


CONV = ".shipwright/agent_docs/conventions.md"
RULES = "<!-- shipwright:architecture-rules:begin v=1 -->\n- no cycles\n<!-- shipwright:architecture-rules:end -->\n"
CONV_TEXT = "# Conventions\n\n" + RULES + "\n## Learnings\n- first\n"
ARCH = ".shipwright/agent_docs/architecture.md"
INDEX = ".shipwright/planning/adr/INDEX.md"
TRIAGE = ".shipwright/triage.jsonl"
EVENTS = "shipwright_events.jsonl"
DOC = "docs/hooks-and-pipeline.md"
SHARED = {CONV: CONV_TEXT, ARCH: "# Architecture\n- a\n- b\n", INDEX: "# INDEX\n- one\n", TRIAGE: '{"a":1}\n', EVENTS: '{"e":1}\n', DOC: "The 12 tests run.\n",
          BLOAT: json.dumps({"limit": 300, "entries": []})}


def _shared(tmp_path) -> Camp:
    camp = Camp(tmp_path)
    camp.on_main(SHARED)
    return camp


def test_lines_that_finalizing_adds_and_a_changed_test_count_pass(tmp_path):
    code, out = _check(_shared(tmp_path), {CONV: CONV_TEXT + "- second\n", ARCH: "# Architecture\n- new\n- a\n- b\n", INDEX: "# INDEX\n- one\n- two\n",
                                           TRIAGE: '{"a":1}\n{"a":2}\n', EVENTS: '{"e":1}\n{"e":2}\n', DOC: "The 11 tests run.\n"})
    assert code == 0, out


@pytest.mark.parametrize("path, text, why", [
    (CONV, CONV_TEXT.replace("- first", "- rewritten"), "removed or changed"),
    (CONV, CONV_TEXT.replace("- no cycles\n", "- no cycles\n- anything goes\n"), "architecture-rules block"),
    (ARCH, "# Architecture\n- a\n", "removed or changed"),
    (INDEX, "# INDEX\n", "removed or changed"),
    (TRIAGE, '{"a":2}\n', "removed or changed"),
    (EVENTS, '{"e":9}\n', "removed or changed"),
    (DOC, "No tests run.\n", "numbers of existing lines"),
    (DOC, "The 12 tests run.\nMore prose.\n", "numbers of existing lines"),
    (CONV, None, "may not delete"),
    (BLOAT, json.dumps({"limit": 900, "entries": []}), "bloat entry"),
    (".shipwright/config/shipwright_test_results.json", "{}\n", "may not change"),
])
def test_a_shared_record_is_not_rewritten_beside_a_removal(tmp_path, path, text, why):
    code, out = _check(_shared(tmp_path), {path: text})
    assert code == 1 and any(path in r and why in r for r in out["refusals"]), out


def test_a_project_import_only_the_removed_test_used_stays_and_may_carry_a_noqa():
    before = "import projmod\n\n\ndef test_x():\n    projmod.go()\n\n\ndef test_y():\n    pass\n"
    assert edit_problems(before, "import projmod  # noqa: F401\n\n\ndef test_y():\n    pass\n", "t.py::test_x") == []
    assert edit_problems(before, "def test_y():\n    pass\n", "t.py::test_x")


def _merge_check(camp: Camp, uid: str, *extra: str, definition: bool = True):
    git(camp.root, "switch", "-q", f"wt-{uid[3:]}")
    args = ["check", "--unit", uid, "--merge-tree", git(camp.root, "rev-parse", "HEAD"), *extra]
    if definition:
        return camp.wave(*args)
    import conversion_wave
    return conversion_wave.main([*args, "--repo-root", str(camp.root), "--campaign-dir", str(camp.campaign), "--campaign-slug", "dfp-acme",
                                 "--t0-dir", T0, "--state", str(camp.root / ".shipwright/loop_state.json")])


def test_the_merge_check_takes_the_orchestrators_run_id_and_the_recorded_definition(tmp_path, capsys):
    camp = Camp(tmp_path)
    uid = camp.branch(A, {FILE: None})
    run = f"iterate-2026-12-07-run-{uid[3:]}"
    assert _merge_check(camp, uid).returncode == 2   # the commit trailer alone is not enough
    assert _merge_check(camp, uid, "--run-id", "iterate-2026-12-07-run-other").returncode == 2   # the trailer cross-checks it
    resolved = camp.campaign / "decisions.resolved.json"
    resolved.write_text(json.dumps({**json.loads(resolved.read_text(encoding="utf-8")), "definition": DEF_FILE}), encoding="utf-8")
    assert _merge_check(camp, uid, "--run-id", run, definition=False) == 0, capsys.readouterr()


@pytest.mark.parametrize("footer", [
    "Run-ID: iterate-2026-12-07-run-foreign\n\nCo-Authored-By: A <a@example.test>",
    "Run-ID: iterate-2026-12-07-run-foreign\nCo-Authored-By: A <a@example.test>",
    "Run-ID:\n\nCo-Authored-By: A <a@example.test>",
    "Run-ID: {run} extra words\n\nCo-Authored-By: A <a@example.test>",
    "Run-ID: {run}\n extra words\nCo-Authored-By: A <a@example.test>",
    "Run-ID: {run}\n extra words\n\nCo-Authored-By: A <a@example.test>",
    "Run-ID: iterate-2026-12-07-run-foreign\n\nCo-Authored-By: A <a@example.test>\nSigned-off-by: B <b@example.test>",
])
def test_the_merge_check_refuses_a_contradictory_footer_even_with_an_own_commit(tmp_path, footer):
    """FR-01.27/AC121: an own commit does not clear a stacked commit's contradictory footer."""
    camp = Camp(tmp_path)
    uid = camp.branch(A, {FILE: None})
    run = f"iterate-2026-12-07-run-{uid[3:]}"
    git(camp.root, "commit", "-q", "--allow-empty", "-m", "stacked commit", "-m", footer.format(run=run))
    done = _merge_check(camp, uid, "--run-id", run)
    assert done.returncode == 2 and "Run-ID" in done.stderr, done
    assert git(camp.root, "rev-parse", "--short=12", "HEAD") in done.stderr


def test_the_merge_check_reads_a_split_own_footer_and_ignores_an_unstamped_commit(tmp_path):
    camp = Camp(tmp_path)
    uid = camp.branch(A, {FILE: None})
    run = f"iterate-2026-12-07-run-{uid[3:]}"
    git(camp.root, "commit", "--amend", "-q", "-m", "remove the test", "-m", f"Run-ID: {run}",
        "-m", "Co-Authored-By: A <a@example.test>")
    git(camp.root, "commit", "-q", "--allow-empty", "-m", "bookkeeping without a run id")
    assert _merge_check(camp, uid, "--run-id", run).returncode == 0
    done = _merge_check(camp, uid, "--run-id", "iterate-2026-12-07-wrong-run")
    assert done.returncode == 2 and run in done.stderr, done


def test_the_merge_check_ignores_an_id_quoted_in_a_cherry_picked_body(tmp_path):
    camp = Camp(tmp_path)
    uid = camp.branch(A, {FILE: None})
    run = f"iterate-2026-12-07-run-{uid[3:]}"
    git(camp.root, "switch", "-q", "-c", "notes", "main")
    git(camp.root, "commit", "-q", "--allow-empty", "-m", "Record a quote from an older commit",
        "-m", "Run-ID: iterate-2026-12-07-older", "-m", "End of quoted message.")
    note = git(camp.root, "rev-parse", "HEAD")
    git(camp.root, "switch", "-q", f"wt-{uid[3:]}")
    git(camp.root, "cherry-pick", "--allow-empty", "-x", note)
    assert _merge_check(camp, uid, "--run-id", run).returncode == 0


@pytest.mark.parametrize("unit", ["Ww-W-01", "Wf-F-01"])
def test_only_a_removal_unit_is_judged_on_a_merge_tree(tmp_path, unit):
    done = Camp(tmp_path).wave("check", "--unit", unit, "--merge-tree", "0" * 40)
    assert done.returncode == 2 and "Wt-T-nn" in done.stderr, done.stderr
