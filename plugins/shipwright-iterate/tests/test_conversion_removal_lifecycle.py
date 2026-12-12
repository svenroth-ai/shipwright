"""The whole path of a test removal (campaign dfp-binding, G13): ``init``, ``T0``, the panel ``Tq``, gate 1, ``extend``, the wave with its ``Wt-T-nn``
units, the checker on each merge tree and the final report."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "tools"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

import conversion_campaign as cc  # noqa: E402
import conversion_report as rep  # noqa: E402
from _conversion_campaign_helpers import git, make_repo  # noqa: E402
from _conversion_extend_helpers import T0, campaign_dir, merge_t0, state_path, write_answers, write_t0_outputs  # noqa: E402
from lib import conversion_ids, conversion_panel, conversion_panel_auth  # noqa: E402
from lib.conversion_closure import MEASURES  # noqa: E402
from lib.conversion_repo_view import open_view  # noqa: E402
from test_conversion_extend import CONFIRM, _claim, _read  # noqa: E402

PLUGIN = "plugins/shipwright-grade"
TESTS = f"{PLUGIN}/tests"
GOES, CHANGES, SPLIT, PROTECTED = (f"{TESTS}/test_{n}.py::test_{n}" for n in ("goes", "changes", "split", "protected"))
NOW = "2026-12-07T10:00:00+00:00"
FILES = {
    f"{PLUGIN}/scripts/lib/lonely.py": "def lonely():\n    return 2\n",
    f"{PLUGIN}/scripts/lib/core.py": "def core():\n    return 1\n",
    f"{PLUGIN}/scripts/lib/solo.py": "def solo():\n    return 3\n",
    f"{TESTS}/test_protected.py": "def test_protected():\n    import solo\n    assert solo.solo() == 3\n",   # the only test of its module
    f"{TESTS}/conftest.py": "import sys\nfrom pathlib import Path\n\nsys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'scripts' / 'lib'))\n",
    f"{TESTS}/test_core.py": 'import pytest\n\n\n@pytest.mark.covers("FR-01.18/AC01")\ndef test_core():\n    import core\n    assert core.core() == 1\n',
    f"{TESTS}/test_keeper.py": "def test_keeper():\n    import lonely\n    exec(str(lonely.lonely()))\n",   # use unreadable from the code: never a candidate
    **{f"{TESTS}/test_{n}.py": f"def test_{n}():\n    import lonely\n    assert lonely.lonely() == 2\n" for n in ("goes", "changes", "split")},
}
pytestmark = pytest.mark.covers("FR-01.27/AC121")


@pytest.fixture(autouse=True)
def _cluster_report(monkeypatch):
    import tools.fr_cluster_report as fcr
    monkeypatch.setattr(fcr, "build_report", lambda r: [{"fr": "FR-01.18", "verdict": "no", "ac_count": 8, "reason": "whole"}])


def _commit(root: Path, files: dict, message: str) -> str:
    for rel, text in files.items():
        path = root / rel
        if text is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    git(root, "add", "-A", "-f", *files)
    git(root, "commit", "-q", "-m", message)
    return git(root, "rev-parse", "HEAD")


def _panel(root: Path, definition: dict) -> None:
    """The panel as ``Tq`` runs it, with fake voices: all three say remove, except that the internal one keeps ``test_split``."""
    out = root / T0 / "panel.json"
    tree = git(root, "rev-parse", "HEAD")
    out.unlink(missing_ok=True)
    rec, _ = conversion_panel.prepare(definition, open_view(root), out, tree_commit=tree, now=lambda: NOW)
    by = conversion_panel.dossiers(definition, open_view(root), rec)
    answer = {"disposition": "remove", "reason": "nothing else needs it", "needs_promise": False}

    def transport(voice, system, user):
        model = {"gpt": "gpt-6.2-sol", "glm": "z-ai/glm-5.3"}[voice]
        return {"status": "success", "feedback": json.dumps(answer), "route": {"gpt": "codex", "glm": "openrouter"}[voice], "model": model}

    conversion_panel.external(rec, by, ledger=conversion_panel_auth.Ledger(root / T0 / conversion_panel_auth.LEDGER_FILE, 20), transport=transport,
                              authorized={"confirmed_by": "op", "call_budget": 20}, why="", now=lambda: NOW)
    replies = root.parent / "replies"
    replies.mkdir()
    for test, c in rec["candidates"].items():   # an ineligible candidate is never asked: its reply file is simply not read
        said = {**answer, "disposition": "keep"} if test == SPLIT else answer
        (replies / f"{c['id']}.{c['dossier'][:16]}.json").write_text(json.dumps(said), encoding="utf-8")
    conversion_panel.internal(rec, replies, None, lambda: NOW)
    conversion_panel.finish(rec, definition, open_view(root), out, root / definition["findings_file"], now=lambda: NOW)
    git(root, "add", "-f", T0, definition["findings_file"])
    git(root, "commit", "-q", "-m", "Tq: the panel")
    git(root, "push", "-q", "origin", "main")


def _mark(root: Path, ids: list[str], sha: str) -> None:
    st = _read(state_path(root))
    for u in st["units"]:
        if u["id"] in ids:
            u.update(status="merged", merged_commit=sha)
    state_path(root).write_text(json.dumps(st), encoding="utf-8")


def _campaign(tmp_path: Path):
    root = tmp_path / "campaign-dfp-grade"
    d = make_repo(root, with_remote=True)
    d["enforcement_sources"] = [s for s in d["enforcement_sources"] if s["kind"] != "ci_workflow"]   # the plugin environment has no YAML reader
    _commit(root, {f"{PLUGIN}/conversion_definition.json": json.dumps(d, indent=2), **FILES}, "the plugin and its tests")
    _commit(root, {f"{PLUGIN}/scripts/lib/keep.txt": None}, "no placeholder data file next to the modules")   # a test that can reach a data file is never a candidate
    git(root, "push", "-q", "origin", "main")
    assert cc.main(["init", "grade", "--repo-root", str(root), "--json"]) == 0
    write_t0_outputs(root, d)
    _panel(root, d)
    merge_t0(root)
    return root, d, root / PLUGIN / "conversion_definition.json"


def _args(root: Path, definition_file: Path) -> list[str]:
    return ["--definition", str(definition_file), "--repo-root", str(root), "--campaign-dir", str(campaign_dir(root)), "--campaign-slug", "dfp-grade",
            "--t0-dir", T0, "--state", str(state_path(root))]


def _wave(*args: str) -> tuple[int, str]:
    """The command a unit runs, in its own process."""
    done = subprocess.run([sys.executable, str(ROOT / "shared" / "scripts" / "tools" / "conversion_wave.py"), *args], capture_output=True, text=True, encoding="utf-8", timeout=300)
    return done.returncode, done.stdout + done.stderr


def _unit(root: Path, row: str, test: str, files: dict, outcome: str, cause: str | None = None) -> None:
    git(root, "switch", "-q", "-C", f"wt-{row}", "main")
    data = {"row": row, "test": test, "outcome": outcome, "note": "done as the unit text says", **({"cause": cause} if cause else {})}
    record = json.dumps({"seq": 1, "items": [{"ac": "FR-01.18/AC01", "kind": "unchanged"}]}) + "\n"
    _commit(root, {**files, f"{T0}/removed/{row}.json": json.dumps(data), f".shipwright/planning/iterate/iterate-2026-12-07-run-{row}/ac-record.jsonl": record}, f"Wt-{row}")


def _merge(root: Path, row: str) -> None:
    git(root, "switch", "-q", "main")
    git(root, "merge", "-q", "--squash", f"wt-{row}")
    git(root, "commit", "-q", "-m", f"Wt-{row} (#9)")
    git(root, "push", "-q", "origin", "main")
    _mark(root, [f"Wt-{row}"], git(root, "rev-parse", "HEAD"))


def test_from_t0_to_the_final_report_one_test_goes_and_one_is_left_for_later(tmp_path, capsys, monkeypatch):
    root, d, definition = _campaign(tmp_path)
    held = _claim(root)
    assert held.returncode == 7 and _claim(root).returncode == 7   # the gate holds, also for a second session
    write_answers(root, rep, definition)
    capsys.readouterr()

    def broken(*a, **k):
        raise cc.cextend.LockTimeout("another writer")

    with monkeypatch.context() as m:   # an interrupted append leaves the record; the next run builds the same units from it
        m.setattr(cc.cextend, "add_units", broken)
        assert cc.main(["extend", "grade", "--repo-root", str(root), *CONFIRM]) == 1
    assert (campaign_dir(root) / "panel.recorded.json").is_file()
    capsys.readouterr()
    assert cc.main(["extend", "grade", "--repo-root", str(root), *CONFIRM]) == 0
    added = json.loads(capsys.readouterr().out)["added"]
    removal = [u for u in added if u.startswith("Wt-")]
    units = {u["id"]: u for u in _read(state_path(root))["units"]}
    rec = json.loads((root / T0 / "panel.json").read_text(encoding="utf-8"))
    rows = {rec["candidates"][t]["id"]: t for t in (GOES, CHANGES)}
    assert PROTECTED in rec["candidates"] and rec["resolved"][PROTECTED]["outcome"] == "later" and not rec["candidates"][PROTECTED]["eligible"]
    assert sorted(removal) == sorted(f"Wt-{r}" for r in rows) and all(units[u]["depends_on"] == ["Tz"] for u in removal)   # protected, split and bound: no unit
    waves = [conversion_ids.wave_unit(u) for u in added if u.startswith("W")]
    assert {kind for kind, _row in waves} >= {"Wf", "Wt"} and all(conversion_ids.unit_for_row(r) in added for _k, r in waves)
    claimed = [c["id"] for c in json.loads(_claim(root).stdout)["claimed"]]
    assert claimed and not any(c.startswith("Wt-") for c in claimed)   # nothing is removed before Tz

    findings = (root / d["findings_file"]).read_text(encoding="utf-8")
    measured = dict.fromkeys(MEASURES, 1)
    sha = _commit(root, {d["findings_file"]: findings + "\nDisposition: F-01: later\nDisposition: F-02: later\n",
                         f"{T0}/orphans.json": json.dumps({"orphans": []}),
                         f"{T0}/savings.json": json.dumps({"version": 1, "tz": measured, "after_wave": measured}),
                         f"{TESTS}/test_changes.py": "def test_changes():\n    import lonely\n    assert lonely.lonely() > 1\n"}, "the conversion, up to Tz")
    git(root, "push", "-q", "origin", "main")
    _mark(root, [u for u in units if not u.startswith("Wt-") and u not in ("T0", "Tq")], sha)

    by_test = {test: row for row, test in rows.items()}
    goes, changes = by_test[GOES], by_test[CHANGES]
    _unit(root, goes, GOES, {f"{TESTS}/test_goes.py": None}, "removed")
    code, out = _wave("check", "--unit", f"Wt-{goes}", "--run-id", f"iterate-2026-12-07-run-{goes}", *_args(root, definition))
    assert code == 0, out
    git(root, "switch", "-q", "main")   # main moves between the check and the merge: the orchestrator's second check asks for it
    _commit(root, {"docs/other.md": "moved\n"}, "another pull request")
    git(root, "push", "-q", "origin", "main")
    git(root, "switch", "-q", f"wt-{goes}")
    code, out = _wave("check", "--unit", f"Wt-{goes}", "--run-id", f"iterate-2026-12-07-run-{goes}", *_args(root, definition))
    assert code == 1 and "does not contain the current main" in out, out
    git(root, "merge", "-q", "--no-edit", "main")
    code, out = _wave("check", "--unit", f"Wt-{goes}", "--run-id", f"iterate-2026-12-07-run-{goes}", *_args(root, definition))
    assert code == 0, out
    at_merge = _args(root, definition)[2:]   # step 3g names no definition: the one `extend` recorded is read
    code, out = _wave("check", "--unit", f"Wt-{goes}", "--run-id", f"iterate-2026-12-07-run-{goes}", "--merge-tree", git(root, "rev-parse", "HEAD"), *at_merge)
    assert code == 0, out
    _merge(root, goes)
    _unit(root, changes, CHANGES, {f"{TESTS}/test_changes.py": None}, "removed")
    code, out = _wave("check", "--unit", f"Wt-{changes}", "--run-id", f"iterate-2026-12-07-run-{changes}", *_args(root, definition))
    assert code == 1, out
    refused = json.loads(out)
    assert refused["fallback_later"] and any("source changed" in r for r in refused["later_reasons"])
    git(root, "switch", "-q", "main")
    _unit(root, changes, CHANGES, {}, "later", "check_failed")
    code, out = _wave("check", "--unit", f"Wt-{changes}", "--run-id", f"iterate-2026-12-07-run-{changes}", *_args(root, definition))
    assert code == 0, out
    _merge(root, changes)

    assert _wave("closure", *_args(root, definition))[0] == 0
    code, report = _wave("final", *_args(root, definition))
    assert code == 0, report
    assert "Removed: 1. Left for later: 3. Undone after removal: 0." in report and "| tests | 6 | 5 |" in report   # changed, split and protected
    assert f"- `{SPLIT}`: left for later" in report
    assert (root / f"{TESTS}/test_goes.py").exists() is False and (root / f"{TESTS}/test_changes.py").exists()


def test_the_unit_text_gives_the_runner_every_field_the_checker_asks_for():
    goal, criteria = cc.cextend.eunits.removal_unit_text(row="T-01", test=GOES, check="check --run-id <id>", t0=T0)
    for word in ("# noqa: F401", '"outcome": "removed"', '"outcome": "later", "cause": "check_failed"', "runner_gave_up", "fallback_later", "--unit Wt-T-01"):
        assert word in goal, word
    assert criteria and "later" in " ".join(criteria)
