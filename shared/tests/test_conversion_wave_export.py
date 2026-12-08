"""A finding fix may commit the refreshed export of its own plugin's promise list, and nothing else new under T0's folder."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))
sys.path.insert(0, str(ROOT / "shared" / "scripts" / "tools"))

import junit_promises as jp  # noqa: E402
from lib import conversion_wave as wave  # noqa: E402
from shared.tests.conversion_tools_helpers import DEFINITION  # noqa: E402
from shared.tests.test_conversion_wave_cli import T0, commit, git, make_repo, run  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC137")

REGISTRY = "shared/config/plugin_conversion.json"
LIST = "plugins/acme/tests/golden/promise_list.json"
EXPORT = f"{T0}/trace.json"
OTHER = f"{T0}/other-trace.json"


def promises(text: str) -> dict:
    return {"subject": "acme", "schema": 1, "promises": [{"id": "P1", "text": text, "status": "passing"}]}


def put(repo: Path, rel: str, text: str, newline: str = "\n") -> None:
    (repo / rel).parent.mkdir(parents=True, exist_ok=True)
    (repo / rel).write_text(text, encoding="utf-8", newline=newline)


def entry(plugin: str, export: str, promise_list: str = LIST) -> dict:
    return {"plugin": plugin, "skill": DEFINITION["skill_path"], "promise_list": promise_list, "export": export}


@pytest.fixture
def repo(tmp_path):
    """A conversion repository whose branch point registers acme's export (and another plugin's, from the same folder)."""
    make_repo(tmp_path)
    put(tmp_path, REGISTRY, json.dumps({"plugins": [entry("acme", EXPORT), entry("other", OTHER)]}))
    put(tmp_path, LIST, json.dumps(promises("old")))
    put(tmp_path, EXPORT, jp.dump(jp.export_trace(promises("old"))))
    put(tmp_path, OTHER, jp.dump(jp.export_trace(promises("old"))))
    git(tmp_path, "init", "-q")
    commit(tmp_path, "base")
    git(tmp_path, "tag", "start")
    put(tmp_path, LIST, json.dumps(promises("new")))
    return tmp_path


def fresh() -> str:
    return jp.dump(jp.export_trace(promises("new")))


def t0_refusals(repo: Path, unit: str = "Wf-F-01") -> list[str]:
    commit(repo)
    rc, out, err = run(repo, "check", "--unit", unit, "--base", "start")
    assert rc in (0, 1), err
    return [r for r in json.loads(out)["refusals"] if r.startswith(T0 + "/")]


def test_the_refreshed_export_of_the_units_own_plugin_is_accepted(repo):
    put(repo, EXPORT, fresh())
    assert t0_refusals(repo) == []


def test_a_finding_fix_that_refreshes_the_export_passes_the_whole_check(repo):
    put(repo, EXPORT, fresh())
    put(repo, ".shipwright/planning/iterate/r1/ac-record.jsonl", json.dumps({"seq": 1, "items": [{"kind": "change", "ac": "x"}]}) + "\n")
    commit(repo)
    rc, out, err = run(repo, "check", "--unit", "Wf-F-01", "--base", "start", "--run-id", "r1")
    assert (rc, json.loads(out)["refusals"]) == (0, []), err


@pytest.mark.parametrize("promise, accepted", [("new", True), ("old", False)])
def test_windows_line_ends_are_read_like_the_conversion_check_reads_them(repo, promise, accepted):
    git(repo, "config", "core.autocrlf", "false")   # the committed blob really holds CRLF
    put(repo, EXPORT, jp.dump(jp.export_trace(promises(promise))), newline="\r\n")
    assert (t0_refusals(repo) == []) is accepted


def test_a_weight_unit_never_depends_on_the_export_lookup(repo):
    good = (repo / REGISTRY).read_text(encoding="utf-8")
    put(repo, REGISTRY, json.dumps({"plugins": None}))
    commit(repo, "a branch point whose registry the lookup cannot read")
    git(repo, "tag", "-f", "start")
    put(repo, REGISTRY, good)
    commit(repo)
    rc, _out, err = run(repo, "check", "--unit", "Ww-W-01", "--base", "start")
    assert rc == 1, err
    rc, _out, err = run(repo, "check", "--unit", "Wf-F-01", "--base", "start")
    assert rc == 2 and "TypeError" in err


@pytest.mark.parametrize("text", [
    jp.dump(jp.export_trace(promises("old"))) + "\n",   # stale
    jp.dump(jp.export_trace(promises("hand-edited"))),
    jp.dump(jp.export_trace(promises("new"))).rstrip("\n"),
    None,   # deleted
], ids=["stale", "hand-edited", "no-final-newline", "deleted"])
def test_an_export_that_differs_from_the_committed_promise_list_is_refused(repo, text):
    if text is None:
        (repo / EXPORT).unlink()
    else:
        put(repo, EXPORT, text)
    assert [r.split(": ", 1)[0] for r in t0_refusals(repo)] == [EXPORT]


def test_the_promise_list_is_read_from_the_commit_not_from_the_working_tree(repo):
    put(repo, EXPORT, jp.dump(jp.export_trace(promises("uncommitted"))))
    commit(repo)
    put(repo, LIST, json.dumps(promises("uncommitted")))   # not committed
    rc, out, _ = run(repo, "check", "--unit", "Wf-F-01", "--base", "start")
    assert rc == 1 and any(r.startswith(EXPORT) for r in json.loads(out)["refusals"])


@pytest.mark.parametrize("broken", ["not json", json.dumps({"subject": "acme"}), None], ids=["not-json", "no-schema", "missing"])
def test_a_promise_list_that_cannot_be_turned_into_an_export_accepts_nothing(repo, broken):
    put(repo, EXPORT, fresh())
    if broken is None:
        (repo / LIST).unlink()
    else:
        put(repo, LIST, broken)
    assert [r.split(": ", 1)[0] for r in t0_refusals(repo)] == [EXPORT]


@pytest.mark.parametrize("path", [OTHER, f"{T0}/extra.json", f"{T0}/sub/trace.json", f"{T0}/weight.json", f"{T0}/orphans.json"])
def test_another_plugins_export_and_every_other_file_of_the_folder_stay_refused(repo, path):
    put(repo, EXPORT, fresh())
    if path.endswith(("weight.json", "orphans.json")):
        put(repo, path, (repo / path).read_text(encoding="utf-8") + "\n")
    else:
        put(repo, path, fresh())
    assert [r.split(": ", 1)[0] for r in t0_refusals(repo)] == [path]


def test_a_unit_cannot_register_an_export_for_itself_the_registry_is_read_at_the_branch_point(repo):
    put(repo, REGISTRY, json.dumps({"plugins": [entry("acme", f"{T0}/extra.json")]}))
    put(repo, f"{T0}/extra.json", fresh())
    assert [r.split(": ", 1)[0] for r in t0_refusals(repo)] == [f"{T0}/extra.json"]


def test_a_unit_cannot_point_the_export_at_another_promise_list(repo):
    other_list = "plugins/acme/tests/golden/other_list.json"
    put(repo, REGISTRY, json.dumps({"plugins": [entry("acme", EXPORT, other_list)]}))
    put(repo, other_list, json.dumps(promises("elsewhere")))
    put(repo, EXPORT, jp.dump(jp.export_trace(promises("elsewhere"))))
    assert [r.split(": ", 1)[0] for r in t0_refusals(repo)] == [EXPORT]


def test_a_weight_unit_may_not_write_the_export_even_when_it_is_fresh():
    t0 = T0
    change = {"unit": "Ww-W-01", "touched": [EXPORT]}
    ctx = {"resolved": {"findings": {}, "weight": {"W-01": {"do": "write_promise"}}}, "t0_rel": t0, "fresh_export": EXPORT,
           "tz_merged": True, "closure_ok": True, "baseline": {}, "entries": {}}
    assert any(r.startswith(EXPORT) for r in wave.check(change, ctx)["refusals"])
