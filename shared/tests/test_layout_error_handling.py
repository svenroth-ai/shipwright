"""R1e-2 (BRIEF 12.c, 12.e): a shared module meets two copies of a moving file and answers by its role.

Every case builds the state R3 can leave behind most easily (``both_copies``: the root file AND its migrated
copy) and drives the real module. A GATE refuses with the fix text and an infra exit, never a bare traceback
(Python's exit 1 aliases "blocked"); a fail-open HOOK or reader goes on with its safe value and says why on
stderr; a baseline never widens what it excuses. The per-module table is in the iterate spec.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "shared" / "scripts"))
sys.path.insert(0, str(REPO / "shared" / "testkit"))

import layout_states as ls  # noqa: E402
from lib import brief_dir_intake, events_layout, events_sentinel, iterate_test_results, iterate_tests_block  # noqa: E402
from lib import shipwright_paths as sp  # noqa: E402
from lib.phase_quality import _run_id_resolve  # noqa: E402
from tools import check_ac_coverage_ratchet, check_ac_ratchet_f0, compliance_input_state, fr_split, update_build_dashboard  # noqa: E402
from tools.verifiers import _iterate_run_id  # noqa: E402

import known_failures  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")


def _two(root: Path, key: str) -> Path:
    ls.both_copies(root, key)
    ls.assert_two_copies(root, key)
    return root


def _env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if not k.startswith(("SHIPWRIGHT_", "CLAUDE_", "GIT_"))}


def _hook(script: str, cwd: Path, payload: dict) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(REPO / "shared" / "scripts" / "hooks" / script)], input=json.dumps(payload),
                          capture_output=True, text=True, cwd=str(cwd), env=_env(), timeout=60)


def test_the_exception_says_itself_on_stderr(capsys):
    exc = ls.LayoutError("both_copies", "run_config", Path("new"), Path("old"))
    exc.say("probe")
    assert capsys.readouterr().err.startswith("[shipwright:probe] Shipwright file 'run_config' (both_copies)")


def test_the_ac_ratchet_f0_gate_refuses_with_the_fix_text_and_the_infra_exit(tmp_path, capsys):
    (tmp_path / "plugins" / "shipwright-compliance").mkdir(parents=True)
    _two(tmp_path, "ac_coverage_baseline")
    assert check_ac_ratchet_f0.run(tmp_path, "r1") == check_ac_ratchet_f0.EXIT_INFRA
    assert "both_copies" in capsys.readouterr().err


def test_the_ac_coverage_ratchet_resolves_its_baseline_inside_its_boundary(tmp_path, capsys):
    _two(tmp_path, "ac_coverage_baseline")
    assert check_ac_coverage_ratchet.main(["--project-root", str(tmp_path)]) == check_ac_coverage_ratchet.EXIT_INFRA
    assert "both_copies" in capsys.readouterr().out


def test_an_unplaceable_known_failures_file_never_widens_what_is_excused(tmp_path):
    _two(tmp_path, "known_failures")
    baseline = known_failures.load_accepted_baseline(tmp_path)
    assert baseline.present and baseline.malformed and not baseline.entries


def test_the_evidence_reader_raises_its_declared_error(tmp_path):
    _two(tmp_path, "test_results")
    with pytest.raises(iterate_test_results.EvidenceError, match="both_copies"):
        iterate_test_results.read_current_evidence(tmp_path, "r1")


def test_the_tests_block_fold_leaves_the_event_alone_and_says_why(tmp_path, capsys):
    _two(tmp_path, "test_results")
    event = {"type": "x"}
    assert iterate_tests_block.fold_into_event(dict(event), tmp_path, "r1") == event
    assert "both_copies" in capsys.readouterr().err


def test_events_go_on_with_the_default_layout_and_the_fault_is_said(tmp_path, capsys):
    _two(tmp_path, "sync_config")
    assert events_layout.events_layout(tmp_path) == "legacy"
    assert "both_copies" in capsys.readouterr().err
    assert events_sentinel.declared_layout(tmp_path) is None and events_sentinel.unsupported_layout(tmp_path) is None
    assert events_sentinel.ensure_layout_key(tmp_path) is False  # writes nothing
    with pytest.raises(events_sentinel.UnsupportedEventsLayout, match="both_copies"):  # an append is refused, never guessed
        events_sentinel.require_writable_layout(tmp_path, "legacy")
    first = capsys.readouterr().err
    assert first.count("both_copies") == 1  # said once per process, not once per call
    assert events_sentinel.declared_layout(tmp_path) is None and "both_copies" not in capsys.readouterr().err
    for rel in (sp.legacy_rel("sync_config"), sp.new_rel("sync_config")):
        assert (tmp_path / rel).read_text() == "{}"  # neither copy was written to


def test_the_dashboard_renders_without_the_table_and_says_why(tmp_path, capsys):
    _two(tmp_path, "test_results")
    assert update_build_dashboard._generate_test_results(tmp_path) == []
    assert update_build_dashboard._read_iterate_test_results(tmp_path) is None
    assert "both_copies" in capsys.readouterr().err


def test_producer_inputs_keep_both_places_when_the_config_cannot_be_placed(tmp_path):
    _two(tmp_path, "compliance_config")
    inputs = compliance_input_state.producer_inputs(tmp_path)
    assert set(sp.known_rels("compliance_config")) <= set(inputs)


def test_the_run_id_resolver_falls_through_to_its_next_source(tmp_path):
    _two(tmp_path, "run_config")
    assert _run_id_resolve.resolve_run_id(tmp_path, "sess-1")  # an answer (the session id), not a LayoutError


def test_check_file_size_uses_the_default_limit_and_says_why(tmp_path):
    _two(tmp_path, "build_config")
    big = tmp_path / "src" / "mod.py"
    big.parent.mkdir(parents=True)
    big.write_text("x = 1\n" * 5, encoding="utf-8")
    done = _hook("check_file_size.py", tmp_path, {"tool_name": "Write", "tool_input": {"file_path": str(big), "content": "x = 1\n" * 5},
                                                  "cwd": str(tmp_path)})
    assert done.returncode == 0 and "Traceback" not in done.stderr
    assert "both_copies" in done.stderr


def test_suggest_iterate_lets_the_prompt_through_and_says_why(tmp_path):
    _two(tmp_path, "run_config")
    done = _hook("suggest_iterate.py", tmp_path, {"prompt": "fix the login bug please", "cwd": str(tmp_path)})
    assert done.returncode == 0 and "Traceback" not in done.stderr and "both_copies" in done.stderr


def test_session_start_treats_two_copies_as_a_project_and_tells_the_model(tmp_path):
    _two(tmp_path, "run_config")
    done = _hook("session_start_using_shipwright.py", tmp_path, {"session_id": "s1", "cwd": str(tmp_path)})
    assert done.returncode == 0 and "both_copies" in done.stderr
    assert "[Shipwright layout fault]" in done.stdout and "both_copies" in done.stdout  # the one surface the model always sees


def test_suggest_iterate_classifies_without_the_sync_config_when_it_is_in_two_places(tmp_path):
    (tmp_path / sp.legacy_rel("run_config")).write_text(json.dumps({"status": "complete"}), encoding="utf-8")
    _two(tmp_path, "sync_config")
    done = _hook("suggest_iterate.py", tmp_path, {"prompt": "fix the login bug please", "cwd": str(tmp_path)})
    assert done.returncode == 0 and "Traceback" not in done.stderr and "both_copies" in done.stderr


def test_an_unfinished_move_is_answered_like_two_copies_by_a_hook(tmp_path):
    ls.unfinished_move(tmp_path)
    done = _hook("suggest_iterate.py", tmp_path, {"prompt": "fix the login bug please", "cwd": str(tmp_path)})
    assert done.returncode == 0 and "Traceback" not in done.stderr and "incomplete_migration" in done.stderr


def test_the_brief_intake_refuses_with_a_layout_code_not_a_traceback(tmp_path, capsys):
    _two(tmp_path, "run_config")
    assert brief_dir_intake.main(["verify", "--project-root", str(tmp_path)]) == 3
    out = json.loads(capsys.readouterr().out)
    assert out["refused"] and out["code"] == "layout_error" and "both_copies" in out["message"]


def test_fr_split_exits_2_with_the_fix_text_on_two_copies_of_its_baseline(tmp_path, capsys):
    sys.path.append(str(REPO / "shared" / "tests"))  # appended, never inserted: it holds a ``tools`` package of its own
    from fr_split_fixtures import _project
    root, cut = _project(tmp_path)
    _two(root, "ac_coverage_baseline")
    assert fr_split.main(["--project-root", str(root), "--grouping", str(cut)]) == 2
    assert "both_copies" in capsys.readouterr().err


def test_the_handoff_is_written_without_the_unusable_file_and_names_the_fault(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".shipwright" / "agent_docs").mkdir(parents=True)
    _two(tmp_path, "build_config")
    done = _hook("generate_handoff_on_stop.py", tmp_path, {"session_id": "s1", "cwd": str(tmp_path)})
    handoff = tmp_path / ".shipwright" / "agent_docs" / "runtime" / "session_handoff.md"
    assert done.returncode == 0 and "both_copies" in done.stderr
    assert handoff.is_file() and "both_copies" in handoff.read_text(encoding="utf-8")


def test_the_required_checks_throttle_falls_back_and_says_why(tmp_path, capsys):
    sys.path.append(str(REPO / "shared" / "scripts" / "hooks"))
    import required_checks_state
    _two(tmp_path, "run_config")
    assert required_checks_state.throttle_hours(tmp_path) > 0
    assert "both_copies" in capsys.readouterr().err


def test_a_corrupt_entry_check_already_fails_closed_on_two_copies(tmp_path):
    """Classified in R1e-2: ambiguity favours "corrupt" (BRIEF 12.c); pinned so a later narrowing cannot open it."""
    _two(tmp_path, "run_config")
    assert _iterate_run_id.own_entry_file_is_corrupt(tmp_path, "iterate-2026-12-02-x") is True


def test_release_evidence_is_refused_while_the_sync_config_is_in_two_places(tmp_path):
    _two(tmp_path, "sync_config")
    refusal = events_sentinel.evidence_refusal(tmp_path, "producer")
    assert refusal and refusal["status"] == "refused_layout_error" and "both_copies" in refusal["error"]


def test_the_public_append_path_refuses_and_leaves_the_event_stores_alone(tmp_path):
    _two(tmp_path, "sync_config")
    with pytest.raises(events_sentinel.UnsupportedEventsLayout, match="both_copies"):
        events_layout.resolve_events_write_path(tmp_path)
    assert not (tmp_path / "shipwright_events.jsonl").exists() and not (tmp_path / ".shipwright" / "events").exists()


def test_drops_only_tools_do_not_take_two_sync_configs_for_a_legacy_log(tmp_path, monkeypatch):
    from tools import stage_event_drops, fold_events_for_release, convert_configs_to_events  # noqa: PLC0415
    _two(tmp_path, "sync_config")
    out, code = stage_event_drops.stage(tmp_path, "r1")
    assert code == 1 and "both_copies" in out["problems"][0]
    folded = fold_events_for_release._fold(str(tmp_path), None, 30, True)
    assert folded["status"] == "skipped" and "both_copies" in folded["reason"]
    monkeypatch.setattr(sys, "argv", ["convert", "--project-root", str(tmp_path)])
    assert convert_configs_to_events.main() == 1
    assert not (tmp_path / "shipwright_events.jsonl").exists()


def test_session_start_names_a_fault_in_any_moved_file_not_just_the_run_config(tmp_path):
    (tmp_path / sp.legacy_rel("run_config")).write_text("{}", encoding="utf-8")
    _two(tmp_path, "audit_config")
    done = _hook("session_start_using_shipwright.py", tmp_path, {"session_id": "s2", "cwd": str(tmp_path)})
    assert done.returncode == 0 and "[Shipwright layout fault]" in done.stdout and "audit_config" in done.stdout


def test_absorb_and_seal_say_two_sync_configs_instead_of_treating_them_as_legacy(tmp_path, capsys):
    from lib import events_stage  # noqa: PLC0415
    from tools import commit_event_followup  # noqa: PLC0415
    _two(tmp_path, "sync_config")
    assert events_stage.absorb_wt_drops(tmp_path) is None
    assert "both_copies" in capsys.readouterr().err
    sealed = commit_event_followup._seal_drops(tmp_path, "r1", None, None, True)
    assert sealed["status"] == "skipped" and "layout_fault" in sealed["reason"]
    assert "both_copies" in capsys.readouterr().err


def test_session_start_tells_the_model_a_fault_even_without_a_run_config(tmp_path):
    _two(tmp_path, "audit_config")
    done = _hook("session_start_using_shipwright.py", tmp_path, {"session_id": "s3", "cwd": str(tmp_path)})
    assert done.returncode == 0 and "audit_config" in done.stdout
