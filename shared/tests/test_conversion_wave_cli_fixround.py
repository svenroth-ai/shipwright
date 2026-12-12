"""Fix round of the wave command (campaign dfp-generator, G9): files outside the diffed repo, commit-based reading, flags that must not weaken the verdict."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

import conversion_wave as cli  # noqa: E402
from lib import conversion_wave_collect as collect  # noqa: E402
from shared.tests.test_conversion_wave_cli import CAMPAIGN, T0, commit, git, make_repo, run  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.27/AC94", "FR-01.27/AC95", "FR-01.27/AC96")

CHANGE = {"unit": "Wf-F-01", "ac_items": [{"kind": "change", "ac": "x"}]}


def move_out(repo: Path, outside: Path) -> tuple[Path, Path]:
    """The campaign folder and the loop state are gitignored: they live in the campaign worktree, not in the unit's own."""
    campaign = outside / "campaign"
    shutil.move(str(repo / CAMPAIGN), str(campaign))
    state = outside / "loop_state.json"
    shutil.move(str(repo / ".shipwright" / "loop_state.json"), str(state))
    return campaign, state


# --- C1: answers and loop state come from the campaign worktree --------------------------------------------------------------------------------

def test_answers_and_loop_state_outside_the_diffed_repo_are_read_through_the_flags(tmp_path):
    repo = make_repo(tmp_path / "unit")
    campaign, state = move_out(repo, tmp_path / "campaign-worktree")
    given = ("--campaign-dir", str(campaign), "--state", str(state))
    rc, out, err = run(repo, "closure", *given)
    assert rc == 0 and json.loads(out)["ok"] is True, err
    rc, out, err = run(repo, "final", *given)
    assert rc == 0 and "# Final report: conversion of acme" in out, err
    (repo / "change.json").write_text(json.dumps(CHANGE), encoding="utf-8")
    rc, out, err = run(repo, "check", "--unit", "Wf-F-01", "--change", str(repo / "change.json"), *given)
    verdict = json.loads(out)
    assert rc == 0 and verdict["inputs"]["campaign_dir"] == str(campaign.resolve()) and verdict["inputs"]["state"] == str(state), err


def test_without_the_flags_the_missing_state_is_named_and_the_command_does_not_guess(tmp_path):
    repo = make_repo(tmp_path / "unit")
    campaign, _state = move_out(repo, tmp_path / "campaign-worktree")
    (repo / "change.json").write_text(json.dumps(CHANGE), encoding="utf-8")
    rc, _out, err = run(repo, "check", "--unit", "Wf-F-01", "--change", str(repo / "change.json"), "--campaign-dir", str(campaign))
    assert rc == 2 and "pass --state FILE" in err
    rc, _out, err = run(repo, "closure")
    assert rc == 2 and "decisions.recorded.json" in err


# --- S2: the orphan list, at the command ------------------------------------------------------------------------------------------------------

def test_final_reports_a_missing_orphans_file_as_open_and_prints_the_orphans_it_has(tmp_path):
    repo = make_repo(tmp_path)
    orphans = repo / T0 / "orphans.json"
    orphans.unlink()
    rc, out, _err = run(repo, "final")
    assert rc == 1 and "orphans.json is missing" in out and "Nothing. There are no orphans" not in out
    orphans.write_text(json.dumps({"orphans": ["tests/test_old.py::test_a"]}), encoding="utf-8")
    rc, out, _err = run(repo, "final")
    assert rc == 0 and "tests/test_old.py::test_a" in out
    orphans.write_text(json.dumps({"orphans": "tests/test_old.py::test_a"}), encoding="utf-8")   # not a list of names
    rc, _out, err = run(repo, "final")
    assert rc == 2 and "orphans.json must be" in err
    orphans.write_text(json.dumps(["tests/test_old.py::test_a"]), encoding="utf-8")   # a bare list is not the documented shape
    rc, _out, err = run(repo, "final")
    assert rc == 2, err


# --- C5 / C11 / C12 ---------------------------------------------------------------------------------------------------------------------------

def test_a_merged_commit_that_is_not_hex_never_reaches_git(tmp_path, monkeypatch):
    calls = []

    def forbidden(*args, **kwargs):
        calls.append(args)
        raise AssertionError("git must not run")
    monkeypatch.setattr(cli.subprocess, "run", forbidden)
    got = cli._pr_of(tmp_path, "--output=/tmp/x")
    assert got is None
    got = cli._pr_of(tmp_path, "main; rm")
    assert got is None
    assert calls == []


def test_the_report_is_written_atomically_and_the_branch_point_is_read_as_utf8(tmp_path, monkeypatch):
    repo = make_repo(tmp_path)
    written = []
    monkeypatch.setattr(cli, "durable_atomic_write", lambda path, data: written.append((Path(path), data)))
    rc, _out, err = run(repo, "final", "--out", str(repo / "report.md"))
    assert rc == 0 and len(written) == 1 and written[0][0] == repo / "report.md" and "What was built" in written[0][1], err
    assert not (repo / "report.md").exists()   # only the atomic writer wrote it
    seen = {}

    def fake(cmd, **kw):
        seen.update(kw)
        return subprocess.CompletedProcess(cmd, 0, stdout="a" * 40 + "\n", stderr="")
    monkeypatch.setattr(cli.subprocess, "run", fake)
    got = cli._merge_base(repo, "origin/main")
    assert got == "a" * 40
    assert seen["encoding"] == "utf-8" and seen["errors"] == "replace"


# --- D2: the change is the commit, never the working tree ----------------------------------------------------------------------------------------

def test_an_uncommitted_edit_or_untracked_file_is_not_part_of_the_change(tmp_path):
    g = "plugins/acme/tests/golden"
    (tmp_path / g).mkdir(parents=True)
    (tmp_path / g / "S1.trace.json").write_text("x\n", encoding="utf-8")
    (tmp_path / g / "golden.lock.json").write_text(json.dumps({"version": 1, "files": {f"{g}/S1.trace.json": "aaa"}}), encoding="utf-8")
    git(tmp_path, "init", "-q")
    base = commit(tmp_path, "base")
    (tmp_path / g / "S1.trace.json").write_text("edited, not committed\n", encoding="utf-8")
    (tmp_path / "untracked.py").write_text("a = 1\n" * 400, encoding="utf-8")
    head = collect.head_commit(tmp_path)
    c = collect.collect(tmp_path, base, head, "Wf-F-01", g)
    assert c["moves"] == [] and c["touched"] == [] and c["file_lines"] == {}
    committed = collect.collect(tmp_path, base, commit(tmp_path), "Wf-F-01", g)
    assert [m["scenario"] for m in committed["moves"]] == [f"{g}/S1.trace.json"] and committed["file_lines"] == {"untracked.py": 400}


# --- D3: a flag that weakens the verdict is echoed, an unknown required check is refused ----------------------------------------------------------

def test_a_required_check_that_matches_no_job_is_refused_and_a_known_one_is_echoed(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "change.json").write_text(json.dumps(CHANGE), encoding="utf-8")
    args = ("check", "--unit", "Wf-F-01", "--change", str(repo / "change.json"))
    rc, _out, err = run(repo, *args, "--required-check", "no-such-job")
    assert rc == 2 and "matches no ci.yml job" in err
    rc, out, err = run(repo, *args, "--required-check", "acme-tests", "--run-id", "r1")
    echoed = json.loads(out)["inputs"]
    assert rc == 0 and echoed["required_check"] == ["acme-tests"] and echoed["run_id"] == "r1" and echoed["use_pin"] is False, err
    for key in ("definition", "t0_dir", "state", "campaign_dir", "removals", "head", "merge_base", "base"):
        assert key in echoed, key


# --- C4: --use-pin reads the commit under review and the current tree, not the pin ----------------------------------------------------------------

def test_use_pin_still_reads_the_references_at_head_and_the_required_set_in_the_current_tree(tmp_path):
    repo = make_repo(tmp_path)
    g = "plugins/acme/tests/golden"
    (repo / g).mkdir(parents=True, exist_ok=True)
    (repo / g / "test_trace_freeze.py").write_text('REQUIRED = ("a.py",)\n', encoding="utf-8")
    (repo / "old.py").write_text("x = 1\n", encoding="utf-8")
    git(repo, "init", "-q")
    pin = commit(repo, "pin")
    definition = json.loads((repo / "def.json").read_text(encoding="utf-8"))
    (repo / "def.json").write_text(json.dumps({**definition, "base_commit": pin}), encoding="utf-8")
    ci = repo / ".github/workflows/ci.yml"
    ci.write_text(ci.read_text(encoding="utf-8") + "    steps:\n      - run: python old.py\n", encoding="utf-8")
    (repo / g / "test_trace_freeze.py").write_text('REQUIRED = ("a.py", "b.py")\n', encoding="utf-8")
    base = commit(repo, "workflow names old.py, b.py joins REQUIRED")
    (repo / "old.py").unlink()
    commit(repo, "delete old.py")
    rc, out, err = run(repo, "check", "--unit", "Wf-F-01", "--base", base, "--use-pin")
    assert rc == 1 and any("old.py" in r and "still names" in r for r in json.loads(out)["refusals"]), err
    obs = repo / "obs.json"
    obs.write_text(json.dumps({**{k: [] for k in ("replay_vs_model", "trace_moves", "approved_deltas", "units", "p17a", "listed_exempt", "ac_records")}, "unit": "Wf-F-01",
                               "lock_trips": [{"path": "b.py", "cites": ["F-01"]}]}), encoding="utf-8")
    rc, out, err = run(repo, "stop", "--observation", str(obs), "--use-pin")
    assert rc == 0, (out, err)   # b.py is in the current REQUIRED and the unit cites its approved id: exempt (the pin does not list it)


# --- the verdict reads what HEAD carries: definition, findings, T0's lists ---------------------------------------------------------------------

@pytest.mark.parametrize("target", ["def.json", ".shipwright/planning/campaigns/dfp-acme-FINDINGS.md", f"{T0}/weight.json"])
def test_an_uncommitted_edit_of_an_input_of_the_verdict_is_refused(tmp_path, target):
    repo = make_repo(tmp_path)
    git(repo, "init", "-q")
    base = commit(repo, "base")
    rc, _out, err = run(repo, "check", "--unit", "Wf-F-01", "--base", base)
    assert rc == 0, err   # clean: the ordinary verdict (nothing changed, no item needed), not an unusable input
    path = repo / target
    path.write_text(path.read_text(encoding="utf-8") + (" " if target.endswith(".json") else "\nextra\n"), encoding="utf-8")
    rc, _out, err = run(repo, "check", "--unit", "Wf-F-01", "--base", base)
    assert rc == 2 and "differs from its committed version" in err


def test_a_narrowed_definition_that_is_not_committed_is_refused(tmp_path):
    repo = make_repo(tmp_path)
    git(repo, "init", "-q")
    base = commit(repo, "base")
    definition = json.loads((repo / "def.json").read_text(encoding="utf-8"))
    definition["enforcement_sources"] = definition["enforcement_sources"][:1]
    (repo / "def.json").write_text(json.dumps(definition), encoding="utf-8")
    rc, _out, err = run(repo, "check", "--unit", "Wf-F-01", "--base", base)
    assert rc == 2 and "the definition def.json differs" in err
