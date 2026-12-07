"""The distillation tool of this repo's agent docs (agent-docs B2): code decides what it can, and
no bullet leaves the doc without exactly one recorded disposition."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(_REPO / "scripts"))
sys.path.insert(0, str(_REPO / "shared" / "scripts"))

import distil_agent_doc  # noqa: E402
from distil_bullets import (  # noqa: E402
    RepoIndex, is_record, check_ledger, merge_verdicts, parse_history, prepass, references, strip_history,
)
from lib.architecture_doc import missing_entries, read_target_texts, scan_drops  # noqa: E402
from lib.doc_bullets import noted_runs  # noqa: E402
from lib.doc_inbox import route  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11")

DOC = """# Architecture Updates

- `iterate-2026-01-01-preamble`: a stray list at the top.

# Architecture

## Data Flow

Prose that stays.

- **iterate-2026-01-02-stray** (2026-01-02): Component — a bullet between current sections.
- **`events.jsonl`** — a current-state list item that stays.

## Architecture Updates

> One line per change.

- **iterate-2026-01-03-kept** (2026-01-03): Component — `lib/kept.py` does a thing that matters here.
- **iterate-2026-01-04-gone** (2026-01-04): Component — `lib/removed.py` and `vanished_function()`.
- **iterate-2026-01-05-copy** (2026-01-05): Component — `lib/kept.py` does a thing that matters here.
- **iterate-2026-01-06-retired** (2026-01-06): Component — `lib/kept.py` finished work.
- **ADR-007** (2026-01-07): the same change as the kept one
- **iterate-2026-01-08-wrapped** (2026-01-08): Data-flow — a
  `kept_function()` entry over two lines.

## See also

- [`README.md`](README.md)
"""

LOG = """### ADR-007: kept
- **Run-ID:** iterate-2026-01-03-kept

### ADR-008: retired
- **Status:** deprecated
- **Run-ID:** iterate-2026-01-06-retired
"""


def _index(tmp_path: Path) -> RepoIndex:
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "kept.py").write_text("def kept_function(): pass\n", encoding="utf-8")
    return RepoIndex.build(tmp_path, ["lib/kept.py"])


def _rows(tmp_path: Path) -> dict[str, dict]:
    return {r["anchor"]: r for r in prepass(parse_history(DOC), _index(tmp_path), LOG)}


def test_every_history_bullet_is_found_and_current_lists_are_not():
    anchors = [b.anchor for b in parse_history(DOC)]
    assert anchors == [
        "iterate-2026-01-01-preamble", "iterate-2026-01-02-stray", "iterate-2026-01-03-kept",
        "iterate-2026-01-04-gone", "iterate-2026-01-05-copy", "iterate-2026-01-06-retired", "ADR-007",
        "iterate-2026-01-08-wrapped",
    ]
    assert parse_history(DOC)[-1].text.endswith("two lines.")


@pytest.mark.parametrize("anchor,reason", [
    ("iterate-2026-01-04-gone", "every file and symbol it names is gone"),
    ("iterate-2026-01-05-copy", "duplicate body of"),
    ("iterate-2026-01-06-retired", "its ADR is retired"),
    ("ADR-007", "same change as"),
])
def test_prepass_decides_what_code_can_decide(tmp_path, anchor, reason):
    row = _rows(tmp_path)[anchor]
    assert (row["disposition"], row["by"]) == ("delete", "prepass")
    assert row["reason"].startswith(reason)


def test_prepass_leaves_a_live_change_to_the_model(tmp_path):
    rows = _rows(tmp_path)
    assert rows["iterate-2026-01-03-kept"]["disposition"] == ""
    assert rows["iterate-2026-01-03-kept"]["adr"] == ["ADR-007"]
    assert rows["iterate-2026-01-08-wrapped"]["disposition"] == ""


def test_artifacts_templates_and_git_refs_are_not_treated_as_missing():
    assert references("`.shipwright/x.json` `findings.json` `origin/HEAD` `a/{run_id}/b.py`") == ([], [])
    assert references("`lib/module.some_function`") == ([], ["module.some_function"])


def test_a_qualified_path_is_not_kept_alive_by_a_same_named_file_elsewhere(tmp_path):
    index = _index(tmp_path)
    assert index.has_path("kept.py") and index.has_path("lib/kept.py")
    assert not index.has_path("lib/removed/kept.py")
    assert not RepoIndex.build(tmp_path, [".shipwright/planning/gone_function.md"]).has_symbol("gone_function")


def test_records_are_no_proof_of_life_but_project_settings_are():
    assert is_record(".shipwright/planning/x.md") and is_record(".shipwright/runs/y")
    assert not is_record(".shipwright/config/shipwright_sync_config.json") and not is_record("shared/x.py")


def _judged(tmp_path: Path) -> list[dict]:
    rows = prepass(parse_history(DOC), _index(tmp_path), LOG)
    verdicts = [{"id": r["id"], "disposition": "delete", "reason": "history"} for r in rows if not r["disposition"]]
    verdicts[0].update(disposition="rule", rule_text="Do the thing through one module.")
    assert merge_verdicts(rows, verdicts) == []
    return rows


def test_check_passes_only_with_exactly_one_disposition_per_bullet(tmp_path):
    bullets = parse_history(DOC)
    rows = _judged(tmp_path)
    assert check_ledger(bullets, rows) == []
    assert any("0 ledger rows" in p for p in check_ledger(bullets, rows[1:]))
    assert any("2 ledger rows" in p for p in check_ledger(bullets, rows + rows[:1]))
    assert any("without a bullet" in p for p in check_ledger(bullets[1:], rows))
    assert any("no disposition" in p for p in check_ledger(bullets, [{**rows[0], "disposition": ""}, *rows[1:]]))
    rule = next(i for i, r in enumerate(rows) if r["disposition"] == "rule")
    broken = [*rows]
    broken[rule] = {**rows[rule], "rule_text": ""}
    assert any("without rule_text" in p for p in check_ledger(bullets, broken))


def test_verdicts_are_all_or_nothing(tmp_path):
    rows = prepass(parse_history(DOC), _index(tmp_path), LOG)
    open_row = next(r for r in rows if not r["disposition"])
    decided = next(r for r in rows if r["by"] == "prepass")
    good = {"id": open_row["id"], "disposition": "delete", "reason": "history"}
    for bad in ({"id": "nope", "disposition": "delete", "reason": "x"},
                {"id": decided["id"], "disposition": "delete", "reason": "x"},
                {"id": open_row["id"], "disposition": "keep", "reason": "x"}, dict(good)):
        assert merge_verdicts(rows, [good, bad])
        assert open_row["disposition"] == ""


def test_strip_keeps_current_text_and_drops_every_history_line():
    out = strip_history(DOC)
    assert parse_history(out) == []
    assert "Updates" not in out and "One line per change" not in out
    for kept in ("Prose that stays.", "a current-state list item that stays.", "- [`README.md`](README.md)"):
        assert kept in out


def _project(tmp_path: Path) -> Path:
    docs = tmp_path / ".shipwright" / "agent_docs"
    (docs / "decision-drops").mkdir(parents=True)
    (docs / "architecture.md").write_text(DOC, encoding="utf-8")
    (docs / "decision_log.md").write_text(LOG, encoding="utf-8")
    for run in ("iterate-2026-01-04-gone", "iterate-2026-09-09-never-noted"):
        (docs / "decision-drops" / f"{run}_001.json").write_text(
            json.dumps({"run_id": run, "architecture_impact": "component"}), encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)
    return tmp_path


def test_strip_refuses_an_unjudged_ledger_and_keeps_pending_drops_documented(tmp_path):
    root = _project(tmp_path)
    ledger = tmp_path / "ledger.jsonl"
    args = ["--project-root", str(root), "--ledger", str(ledger)]
    doc = root / ".shipwright" / "agent_docs" / "architecture.md"
    assert distil_agent_doc.main(["prepass", *args]) == 0
    assert distil_agent_doc.main(["strip", *args]) == 1
    assert doc.read_text(encoding="utf-8") == DOC

    rows = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines()]
    verdicts = tmp_path / "v.json"
    verdicts.write_text(json.dumps([{"id": r["id"], "disposition": "delete", "reason": "history"}
                                    for r in rows if not r["disposition"]]), encoding="utf-8")
    assert distil_agent_doc.main(["verdicts", *args, "--file", str(verdicts)]) == 0
    # a failure while writing the records leaves the doc untouched, so the same call can run again
    blocker = doc.parent / "decision-drops" / "routing"
    blocker.write_text("not a folder", encoding="utf-8")
    with pytest.raises(OSError):
        distil_agent_doc.main(["strip", *args])
    assert doc.read_text(encoding="utf-8") == DOC
    blocker.unlink()
    assert distil_agent_doc.main(["strip", *args]) == 0

    agent_docs = doc.parent
    records, _ = scan_drops(agent_docs / "decision-drops")
    # the drop whose only trace was a removed bullet stays documented; one that never was stays reported
    assert [r.run_id for r in missing_entries(records, read_target_texts(agent_docs))] == [
        "iterate-2026-09-09-never-noted"]
    # a release's routing keeps that record while the drop waits, and removes it once the drop is gone
    route(root)
    assert "iterate-2026-01-04-gone" in noted_runs(root, "architecture")
    (agent_docs / "decision-drops" / "iterate-2026-01-04-gone_001.json").unlink()
    route(root)
    assert noted_runs(root, "architecture") == set()


def test_check_against_the_old_doc_demands_the_rules_in_the_new_one(tmp_path, capsys):
    root = _project(tmp_path)
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "commit", "-q", "-m", "base"], check=True)
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text("".join(json.dumps(r) + "\n" for r in _judged_for(root)), encoding="utf-8")
    args = ["check", "--project-root", str(root), "--ledger", str(ledger), "--base", "HEAD"]
    doc = root / ".shipwright" / "agent_docs" / "architecture.md"
    assert distil_agent_doc.main(args) == 1
    assert "history bullet still in" in capsys.readouterr().out
    doc.write_text(strip_history(DOC), encoding="utf-8")
    assert distil_agent_doc.main(args) == 1
    assert "rule missing" in capsys.readouterr().out
    doc.write_text(strip_history(DOC) + "\n## Rules\n\n- Do the thing through one module.\n", encoding="utf-8")
    assert distil_agent_doc.main(args) == 0


def _judged_for(root: Path) -> list[dict]:
    rows = prepass(parse_history(DOC), RepoIndex(), LOG)
    verdicts = [{"id": r["id"], "disposition": "delete", "reason": "history"} for r in rows if not r["disposition"]]
    if verdicts:
        verdicts[0].update(disposition="rule", rule_text="Do the thing through one module.")
    else:
        rows[0].update(disposition="rule", rule_text="Do the thing through one module.")
    assert merge_verdicts(rows, verdicts) == []
    return rows


def test_a_pointer_to_a_stubbed_or_unknown_decision_is_reported(tmp_path):
    root = _project(tmp_path)
    problems = distil_agent_doc.dead_adr_pointers(root, "see ADR-007, ADR-008 and ADR-999")
    assert problems == ["ADR-008 leads nowhere useful (deprecated)", "ADR-999 leads nowhere useful (unknown)"]


@pytest.mark.parametrize("disposition,line,present", [
    ("rule", "- Use one module.", True),
    ("rule", "- Use one module. (pending check: card trg-1)", False),
    ("check", "- Use one module. (pending check: card trg-1)", True),
    ("constitution", "- Use one module. (pending constitution change: card trg-1)", True),
    ("check", "- Use one module. And something else.", False),
])
def test_a_kept_rule_is_recognised_in_the_form_the_release_writes(disposition, line, present):
    row = {"disposition": disposition, "rule_text": "Use one module."}
    assert distil_agent_doc.rule_line_present(row, [line]) is present


def test_stripping_one_doc_never_records_a_drop_that_belongs_to_the_other(tmp_path):
    root = _project(tmp_path)
    drop = root / ".shipwright" / "agent_docs" / "decision-drops" / "iterate-2026-01-03-kept_001.json"
    drop.write_text(json.dumps({"run_id": "iterate-2026-01-03-kept", "architecture_impact": "convention"}),
                    encoding="utf-8")
    rows = [{"id": b.id, "disposition": "delete"} for b in parse_history(DOC)]
    kept = distil_agent_doc.keep_drops_documented(root, "architecture.md", rows, DOC, strip_history(DOC))
    assert kept == ["iterate-2026-01-04-gone"]  # the architecture drop only, never the convention one


def test_this_repos_architecture_doc_holds_no_history_bullet():
    doc = (_REPO / ".shipwright" / "agent_docs" / "architecture.md").read_text(encoding="utf-8")
    assert [(b.line, b.anchor) for b in parse_history(doc)] == []
    assert len(doc.encode("utf-8")) <= 80_000
    assert distil_agent_doc.dead_adr_pointers(_REPO, doc) == []
