"""``release.py prepare`` runs the read-only drift sweep and reports it as information (intent pyramid U6c, FR-01.10/AC21).

L1 with the injected runner (no process): what prepare asks of the sweep, what it puts into the JSON and the notices, and that
nothing the sweep says or fails to say ever stops a release or moves its version or entries.
"""

from __future__ import annotations

import json

import pytest

from lib import release_drift_sweep, release_runstate

from .test_release_cli import ok_runner, run_prepare

pytestmark = pytest.mark.covers("FR-01.10/AC21")

ROUTED = {"sweep_version": 1, "status": "ok", "routed": ["FR-01.01", "FR-01.07"], "detail": "advisory - 2 FR(s) routed", "intent": "none"}


def _sweep(**answer):
    return {"drift-sweep": {"stdout": json.dumps(answer)} if answer else {"stdout": ""}}


def test_prepare_asks_the_sweep_late_with_the_project_root_and_a_bounded_time(tmp_path, plugin_root):
    fake = ok_runner(**_sweep(**ROUTED))
    code, out = run_prepare(tmp_path, plugin_root, fake)
    assert code == 0 and out["status"] == "ok"
    argv = fake.argv("drift-sweep")
    assert argv[:2] == ["uv", "run"] and argv[2].replace("\\", "/").endswith("shared/scripts/tools/intent_drift_sweep.py")
    assert argv[3:] == ["--project-root", str(tmp_path)]
    assert fake.opts["drift-sweep"] == {"timeout": release_drift_sweep.TIMEOUT}
    assert fake.keys().index("drift-sweep") > fake.keys().index("tag-check")  # after everything that can stop the release


def test_routed_requirements_become_a_notice_and_a_json_field_and_change_nothing_else(tmp_path, plugin_root):
    quiet_code, quiet = run_prepare(tmp_path / "a", plugin_root, ok_runner(**_sweep(**{**ROUTED, "routed": []})))
    code, out = run_prepare(tmp_path / "b", plugin_root, ok_runner(**_sweep(**ROUTED)))
    assert (code, out["status"]) == (0, "ok") == (quiet_code, quiet["status"])
    assert out["drift_sweep"] == {"status": "ok", "routed": ["FR-01.01", "FR-01.07"], "detail": "advisory - 2 FR(s) routed", "intent": "none"}
    note = [n for n in out["notices"] if n.startswith("Notice: drift sweep")]
    assert len(note) == 1 and "2 requirement(s)" in note[0] and "FR-01.01, FR-01.07" in note[0] and "never a gate" in note[0]
    assert (out["version"], out["commits"], out["gates"]) == (quiet["version"], quiet["commits"], quiet["gates"])
    assert not [n for n in quiet["notices"] if "drift sweep" in n]  # nothing routed: nothing to say


def test_a_long_list_is_cut_to_eight_ids_with_the_rest_counted(tmp_path, plugin_root):
    many = [f"FR-01.{n:02d}" for n in range(1, 13)]
    _, out = run_prepare(tmp_path, plugin_root, ok_runner(**_sweep(**{**ROUTED, "routed": many})))
    note = next(n for n in out["notices"] if n.startswith("Notice: drift sweep"))
    assert "12 requirement(s)" in note and "FR-01.08" in note and "FR-01.09" not in note and "and 4 more" in note


@pytest.mark.parametrize("answer", [
    {"drift-sweep": {"stdout": ""}},                                                     # the tool printed nothing
    {"drift-sweep": {"stdout": "not json"}},
    {"drift-sweep": {"stdout": json.dumps(["a list"])}},
    {"drift-sweep": {"stdout": json.dumps({**ROUTED, "status": "green"})}},               # a status the tool never says
    {"drift-sweep": {"stdout": json.dumps({**ROUTED, "routed": "FR-01.01"})}},            # routed is not a list
    {"drift-sweep": {"stdout": json.dumps({**ROUTED, "routed": [1]})}},
    {"drift-sweep": {"exit": 3, "stdout": json.dumps(ROUTED)}},                           # a non-zero exit is no answer
    {"drift-sweep": {"exit": 124, "stderr": "timed out after 180 s"}},
    {"drift-sweep": {"exit": 2, "stderr": "no such project root"}},
    {"drift-sweep": {"stdout": "[" * 100000}},                                            # JSON nested past the recursion limit
    {"drift-sweep": {"stdout": json.dumps({**ROUTED, "sweep_version": 2})}},             # a tool of another shape
    {"drift-sweep": {"stdout": json.dumps({k: v for k, v in ROUTED.items() if k != "sweep_version"})}},
    {"drift-sweep": {"stdout": json.dumps({**ROUTED, "intent": "maybe"})}},
    {"drift-sweep": {"stdout": json.dumps({**ROUTED, "sweep_version": True})}},          # true and 1.0 are not the integer 1
    {"drift-sweep": {"stdout": json.dumps({**ROUTED, "sweep_version": 1.0})}},
    {"drift-sweep": {"stdout": json.dumps({**ROUTED, "detail": "x \ud800"})}},            # a lone surrogate cannot be printed as UTF-8
    {"drift-sweep": {"stdout": json.dumps({**ROUTED, "routed": ["FR-01.01", "FR-\udcff"]})}},
])
def test_no_usable_answer_is_unavailable_and_the_release_goes_on(tmp_path, plugin_root, answer):
    code, out = run_prepare(tmp_path, plugin_root, ok_runner(**answer))
    assert (code, out["status"]) == (0, "ok") and out["version"] == "1.3.0"
    assert out["drift_sweep"]["status"] == "unavailable" and out["drift_sweep"]["routed"] == []
    assert any(n.startswith("Notice: the drift sweep could not run") and "the release goes on" in n for n in out["notices"])


@pytest.mark.parametrize("bad", [{"detail": "x \ud800"}, {"routed": ["FR-\udcff"]}])
def test_an_unprintable_answer_never_reaches_the_cli_output_and_the_release_still_prints_its_json(tmp_path, capsys, bad):
    """The CLI's real output path (``release.main``: strict UTF-8, ``json.dumps(ensure_ascii=False)``), not only ``prepare``'s return value."""
    import release
    fake = ok_runner(**{"drift-sweep": {"stdout": json.dumps({**ROUTED, **bad})}})
    code = release.main(["prepare", "--project-root", str(tmp_path)], runner=fake)
    printed = json.loads(capsys.readouterr().out)
    assert code == 0 and printed["status"] == "ok"
    assert printed["drift_sweep"]["status"] == "unavailable" and printed["drift_sweep"]["routed"] == []


def test_the_real_tool_through_the_real_runner_routes_a_drifting_requirement_and_writes_nothing(tmp_path, plugin_root):
    """No fake: the shipped drift fixture, the real process, the real notice (a golden scratch repo only ever reaches ``skipped``)."""
    from lib import release_paths
    from lib.release_runner import Recorder, subprocess_runner

    fixture = plugin_root.parents[1] / "shared" / "scripts" / "tests" / "fixtures" / "ac_drift" / "shipwright_catalog.md"
    spec = tmp_path / ".shipwright" / "planning" / "01-adopted" / "spec.md"
    spec.parent.mkdir(parents=True)
    spec.write_text(fixture.read_text(encoding="utf-8"), encoding="utf-8")
    before = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*"))
    sweep = release_drift_sweep.run(Recorder(subprocess_runner, tmp_path), release_paths.shared_root(plugin_root), tmp_path)
    assert (sweep["status"], sweep["routed"], sweep["intent"]) == ("ok", ["FR-01.01"], "none")
    assert "FR-01.01" in release_drift_sweep.notices(sweep)[0]
    assert sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*")) == before


def test_a_skipped_sweep_says_nothing_but_is_in_the_json(tmp_path, plugin_root):
    skipped = {**ROUTED, "status": "skipped", "routed": [], "detail": "could not read: no spec.md at all"}
    _, out = run_prepare(tmp_path, plugin_root, ok_runner(**_sweep(**skipped)))
    assert out["drift_sweep"]["status"] == "skipped" and not [n for n in out["notices"] if "drift sweep" in n.lower()]


def test_the_sweep_does_not_run_when_prepare_stops_early(tmp_path, plugin_root):
    fake = ok_runner(setup={"stdout": json.dumps({"success": True, "has_unreleased": False, "commits_since_tag": 0})})
    code, out = run_prepare(tmp_path, plugin_root, fake)
    assert out["status"] == "stop" and "drift-sweep" not in fake.keys()
    assert not release_runstate.state_path(tmp_path).exists()


def test_detail_is_capped_so_a_huge_answer_cannot_flood_the_json(tmp_path, plugin_root):
    _, out = run_prepare(tmp_path, plugin_root, ok_runner(**_sweep(**{**ROUTED, "detail": "x" * 5000})))
    assert len(out["drift_sweep"]["detail"]) == release_drift_sweep._DETAIL_CAP
