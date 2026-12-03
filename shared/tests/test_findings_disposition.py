"""Findings disposition (campaign dfp-generator, G3): the reader, the CLI, the advisory verifier, the pilot file."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib.findings_disposition import analyse, valid_value  # noqa: E402
from tools.verifiers.findings_closed_check import check_findings_closed  # noqa: E402

CLI = ROOT / "shared" / "scripts" / "checks" / "check_findings_closed.py"
PILOT = ROOT / ".shipwright" / "planning" / "campaigns" / "2026-10-25-dfp-pilot-changelog-FINDINGS.md"

SAMPLE = """# Findings

| # | Severity | Today |
|---|---|---|
| D1 | gap | a |
| D2 | gap | b |

Disposition: D1: PR #12 (the fix)

- **D3: a bullet finding.** text
  Disposition: D3: accepted
- **D4 (X): another.** text
- **F-01** no answer
- **W-02** weight row
  Disposition: W-02: operator decision: keep it; later
"""


@pytest.mark.covers("FR-01.11/AC76")
def test_open_findings_are_named_and_closed_ones_are_not():
    rep = analyse(SAMPLE)
    assert rep.findings == ["D1", "D2", "D3", "D4", "F-01", "W-02"]
    assert rep.closed == ["D1", "D3", "W-02"]
    assert rep.open == ["D2", "D4", "F-01"]


@pytest.mark.covers("FR-01.11/AC76")
@pytest.mark.parametrize("value", [
    "unit dfp-changelog-followups/U3", "unit G3 (this one)", "PR #1109", "PR #1109, #1110 (P8a)", "accepted",
    "operator decision: kept as built", "card trg-abc123", "later", "later (not decided)",
])
def test_every_allowed_value_shape_is_accepted(value):
    assert valid_value(value)


@pytest.mark.covers("FR-01.11/AC76")
@pytest.mark.parametrize("value", ["", "done", "fixed", "PR 12", "PR #", "unit", "card", "operator decision:", "accepted yes", "PRs #12"])
def test_other_values_are_refused(value):
    assert not valid_value(value)


@pytest.mark.covers("FR-01.11/AC76")
def test_a_malformed_value_keeps_the_finding_open_and_is_reported():
    rep = analyse("| D1 | x |\nDisposition: D1: fixed\n| D2 | x |\nDisposition: D2: PR #1; wat\n")
    assert rep.open == ["D1", "D2"] and rep.malformed == {"D1": ["fixed"], "D2": ["wat"]}


@pytest.mark.covers("FR-01.11/AC76")
def test_a_line_naming_no_finding_is_an_orphan_and_closes_nothing():
    rep = analyse("| D1 | x |\nDisposition: D9: accepted\n")
    assert rep.open == ["D1"] and rep.orphans == ["D9"]


@pytest.mark.covers("FR-01.11/AC76")
def test_lines_in_a_code_fence_count_for_nothing():
    rep = analyse("| D1 | x |\n```\nDisposition: D1: accepted\n| D7 | y |\n```\n")
    assert rep.findings == ["D1"] and rep.open == ["D1"] and rep.orphans == []


@pytest.mark.covers("FR-01.11/AC76")
def test_a_note_with_nested_parentheses_is_one_note():
    assert valid_value("PR #7 (P8a (round 2))")


def _run(*args):
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True, text=True, encoding="utf-8")


@pytest.mark.covers("FR-01.11/AC76")
def test_cli_exit_codes_and_advisory(tmp_path):
    f = tmp_path / "x-FINDINGS.md"
    f.write_text(SAMPLE, encoding="utf-8")
    r = _run("--file", str(f))
    assert r.returncode == 1 and "open: D2, D4, F-01" in r.stdout
    assert _run("--file", str(f), "--advisory").returncode == 0
    data = json.loads(_run("--file", str(f), "--json").stdout)
    assert next(iter(data.values()))["open"] == ["D2", "D4", "F-01"]
    f.write_text("| D1 | x |\nDisposition: D1: later\n", encoding="utf-8")
    assert _run("--file", str(f)).returncode == 0
    assert _run("--file", str(tmp_path / "missing.md")).returncode == 2
    assert _run().returncode == 2


@pytest.mark.covers("FR-01.11/AC76")
def test_cli_project_root_reads_the_campaigns_folder(tmp_path):
    d = tmp_path / ".shipwright" / "planning" / "campaigns"
    d.mkdir(parents=True)
    (d / "a-FINDINGS.md").write_text("| D1 | x |\n", encoding="utf-8")
    r = _run("--project-root", str(tmp_path))
    assert r.returncode == 1 and "0 of 1" in r.stdout


@pytest.mark.covers("FR-01.11/AC76")
def test_the_pilot_file_reports_exactly_its_open_rows():
    """The expectation is computed on its own (ids with no answer line), not copied from the reader."""
    text = PILOT.read_text(encoding="utf-8")
    ids = list(dict.fromkeys(re.findall(r"^(?:\| |- \*\*)(D\d+)\b", text, re.M)))
    answered = set(re.findall(r"^\s*Disposition:\s*(D\d+):", text, re.M))
    assert len(ids) >= 181
    assert len(answered) >= 130                           # the migration's answers only grow as findings are decided
    rep = analyse(text)
    assert rep.findings == ids
    assert rep.open == [i for i in ids if i not in answered]
    assert rep.malformed == {} and rep.orphans == [] and rep.errors == [] and rep.duplicates == []
    out = json.loads(_run("--file", str(PILOT), "--json").stdout)[PILOT.as_posix()]
    assert out["open"] == rep.open and out["total"] == len(ids)


def _git(cwd, *a):
    subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True)


def _head(cwd):
    return subprocess.run(["git", "-C", str(cwd), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def _repo(tmp_path, body):
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    _git(tmp_path, "add", "."), _git(tmp_path, "commit", "-q", "-m", "base")
    _git(tmp_path, "checkout", "-q", "-b", "feature")
    d = tmp_path / ".shipwright" / "planning" / "campaigns"
    d.mkdir(parents=True)
    (d / "c-FINDINGS.md").write_text(body, encoding="utf-8")
    (tmp_path / "b.txt").write_text("b", encoding="utf-8")
    _git(tmp_path, "add", "."), _git(tmp_path, "commit", "-q", "-m", "work")
    return _head(tmp_path)


@pytest.mark.covers("FR-01.11/AC76")
def test_the_verifier_warns_only_when_a_findings_file_is_changed_and_open(tmp_path):
    res = check_findings_closed(tmp_path, "r", _repo(tmp_path, "| D1 | x |\n"))
    assert res.ok is False and res.severity == "warning" and res.strict_exempt and "D1" in res.detail


@pytest.mark.covers("FR-01.11/AC76")
def test_the_verifier_passes_when_every_finding_is_closed(tmp_path):
    head = _repo(tmp_path, "| D1 | x |\nDisposition: D1: accepted\n")
    assert check_findings_closed(tmp_path, "r", head).ok is True


@pytest.mark.covers("FR-01.11/AC76")
def test_the_verifier_skips_without_a_commit_or_a_findings_file(tmp_path):
    assert check_findings_closed(tmp_path, "r", "").is_skipped
    _repo(tmp_path, "x")
    _git(tmp_path, "checkout", "-q", "main")
    _git(tmp_path, "checkout", "-q", "-b", "other")
    (tmp_path / "c.txt").write_text("c", encoding="utf-8")
    _git(tmp_path, "add", "."), _git(tmp_path, "commit", "-q", "-m", "other work")
    assert check_findings_closed(tmp_path, "r", _head(tmp_path)).is_skipped


@pytest.mark.covers("FR-01.11/AC76")
def test_two_lines_for_one_finding_leave_it_open_and_later_is_listed_apart():
    rep = analyse("| D1 | x |\nDisposition: D1: accepted\nDisposition: D1: later\n| D2 | x |\nDisposition: D2: later (soon)\n")
    assert rep.open == ["D1"] and rep.duplicates == ["D1"]
    assert rep.closed == ["D2"] and rep.deferred == ["D2"]


@pytest.mark.covers("FR-01.11/AC76")
def test_a_fence_that_never_closes_is_an_error_and_a_tilde_fence_counts():
    rep = analyse("| D1 | x |\n~~~\n| D2 | y |\n")
    assert rep.errors and rep.findings == ["D1"]
    assert not analyse("| D1 | x |\n~~~\nexample\n~~~\n").errors


@pytest.mark.covers("FR-01.11/AC76")
def test_units_cards_and_operator_decisions_are_listed_apart(tmp_path):
    rep = analyse("| D1 | x |\nDisposition: D1: unit G3\n| D2 | x |\nDisposition: D2: card trg-1\n"
                  "| D3 | x |\nDisposition: D3: operator decision: yes (record)\n| D4 | x |\nDisposition: D4: later(n)\n")
    assert rep.assigned == ["D1", "D2"] and rep.operator_decisions == ["D3"] and rep.deferred == ["D4"]
    f = tmp_path / "x-FINDINGS.md"
    f.write_text("| D1 | x |\n```\n", encoding="utf-8")
    assert _run("--file", str(f)).returncode == 2


@pytest.mark.covers("FR-01.11/AC76")
def test_a_longer_fence_is_not_closed_by_a_shorter_one():
    text = "| D1 | x |\n````\n```\nDisposition: D1: accepted\n````\n"
    rep = analyse(text)
    assert rep.open == ["D1"] and rep.errors == [] and rep.orphans == []
    assert analyse("| D1 | x |\n```text\n```\n").errors == [] and analyse("| D1 | x |\n```\n~~~\n").errors


@pytest.mark.covers("FR-01.11/AC76")
def test_an_unreadable_file_does_not_hide_the_others(tmp_path):
    good = tmp_path / "a-FINDINGS.md"
    good.write_text("| D1 | x |\n", encoding="utf-8")
    r = _run("--file", str(good), "--file", str(tmp_path / "gone.md"), "--json")
    assert r.returncode == 2 and good.as_posix() in json.loads(r.stdout)


@pytest.mark.covers("FR-01.11/AC76")
def test_an_id_that_heads_two_findings_stays_open_even_with_an_answer():
    rep = analyse("| D1 | x |\n- **D1: again** y\nDisposition: D1: accepted\n")
    assert rep.open == ["D1"] and rep.repeated_ids == ["D1"]


@pytest.mark.covers("FR-01.11/AC76")
def test_the_verifier_names_a_fence_that_never_closes(tmp_path):
    res = check_findings_closed(tmp_path, "r", _repo(tmp_path, "| D1 | x |\nDisposition: D1: accepted\n```\n"))
    assert res.ok is False and "never closed" in res.detail
