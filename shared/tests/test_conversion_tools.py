"""The restored conversion tools and the weight inventory (campaign dfp-generator, G5): inventory, coverage, pins, weight."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib import conversion_coverage, conversion_inventory, conversion_pins  # noqa: E402
from lib.conversion_definition import validate  # noqa: E402
from lib.conversion_definition_prose import prose_files  # noqa: E402
from lib.conversion_repo_view import open_view  # noqa: E402
from lib.conversion_sections import parse_sections  # noqa: E402
from lib.conversion_weight import codeowners_anchor, weight_inventory  # noqa: E402
from shared.tests.conversion_definition_helpers import _git  # noqa: E402
from shared.tests.conversion_tools_helpers import DEFINITION, SKILL, build_repo  # noqa: E402

CLI = ROOT / "shared" / "scripts" / "tools" / "conversion_tools.py"
pytestmark = pytest.mark.covers("FR-01.11/AC78")


@pytest.fixture
def repo(tmp_path):
    return build_repo(tmp_path)


def _view(repo):
    return open_view(repo)


def test_the_test_definition_is_itself_valid(repo):
    assert validate(DEFINITION, repo) == []


def test_prose_files_expand_directories_and_drop_the_excluded(repo):
    assert prose_files(DEFINITION, _view(repo)) == [SKILL, "plugins/acme/skills/acme/references/a.md"]


def test_sections_are_anchored_by_heading_path_and_hash_not_by_line(repo):
    secs = parse_sections((repo / SKILL).read_text(encoding="utf-8"))
    assert [s["path"] for s in secs] == ["(preamble)", "Step 1", "Step 1 > Ask"]
    moved = parse_sections("intro\n\n\n\n# Step 1\ndo it\n\n## Ask\nask the operator\n")
    assert [s["hash"] for s in moved] == [s["hash"] for s in secs]   # a pure line shift changes nothing


def _inventory(repo):
    inv = conversion_inventory.refresh({}, DEFINITION, _view(repo))
    for e in inv["sections"]:
        e.update({"class": "judgement", "target": "keep"})
    cells = [{"axes": {"autonomy": a}, "question": "q", "behaviour": "asks", "source": [{"file": SKILL, "heading": "Step 1"}]}
             for a in ("guided", "unattended")]
    return {**inv, "truth_table": {"questions": ["q"], "cells": cells},
            "subprocess_map": [{"id": "m1", "file": SKILL, "needle": "do it", "plan": "seam"}]}


def test_a_consistent_inventory_reports_nothing(repo):
    assert conversion_inventory.check(_inventory(repo), DEFINITION, _view(repo)) == []


def test_refresh_adds_new_sections_unclassified_and_repins_edited_hashes(repo):
    inv = _inventory(repo)
    (repo / SKILL).write_text("intro\n\n# Step 1\nchanged\n\n## Ask\nask the operator\n\n# New\nx\n", encoding="utf-8")
    problems = conversion_inventory.check(inv, DEFINITION, _view(repo))
    assert any("stale hash" in p for p in problems) and any("not inventoried" in p and "New" in p for p in problems)
    fresh = conversion_inventory.refresh(inv, DEFINITION, _view(repo))
    after = conversion_inventory.check(fresh, DEFINITION, _view(repo))
    assert after == [f"inventory: unclassified {SKILL} :: New"] + [p for p in after if "needle" in p]


@pytest.mark.parametrize("mutate,needle", [
    (lambda i: i["sections"].pop(), "not inventoried"),
    (lambda i: i["sections"].append({"file": SKILL, "path": "Gone", "hash": "x", "class": "ask", "target": "keep"}), "orphan"),
    (lambda i: i["sections"][0].update({"class": "mechanic", "target": "delete"}), "a mechanic cannot be"),
    (lambda i: i["truth_table"]["cells"].pop(), "missing cell"),
    (lambda i: i["truth_table"]["cells"][0]["source"][0].update({"heading": "Nowhere"}), "no section"),
    (lambda i: i["truth_table"]["cells"][0].update({"behaviour": "dances"}), "unknown behaviour"),
    (lambda i: i["subprocess_map"][0].update({"needle": "absent"}), "needle"),
    (lambda i: i["subprocess_map"][0].update({"plan": "wish"}), "unknown plan"),
])
def test_each_broken_inventory_fact_is_named(repo, mutate, needle):
    inv = _inventory(repo)
    mutate(inv)
    assert any(needle in p for p in conversion_inventory.check(inv, DEFINITION, _view(repo)))


def test_coverage_counts_the_marker_not_a_mention_and_names_a_scope_fr_without_acs(repo):
    (repo / "plugins/acme/tests/test_c.py").write_text("# TODO FR-09.01/AC02 is not covered yet\n", encoding="utf-8")
    rep = conversion_coverage.coverage(DEFINITION, _view(repo))
    assert "FR-09.01/AC02" in rep["uncovered_acs"]                                  # a comment is no assertion
    ghost = {**DEFINITION, "scope_frs": ["FR-09.01", "FR-77.01"]}
    assert conversion_coverage.coverage(ghost, _view(repo))["no_acs_found"] == ["FR-77.01"]   # a typo is not "fully covered"
    assert rep["no_acs_found"] == []


def test_coverage_names_the_uncovered_acs_and_scenarios(repo):
    rep = conversion_coverage.coverage(DEFINITION, _view(repo))
    assert rep["uncovered_acs"] == ["FR-09.01/AC02"] and rep["acs"]["FR-09.01/AC01"] == ["plugins/acme/tests/test_a.py"]
    assert rep["uncovered_scenarios"] == ["S2"] and "FR-09.02/AC01" not in rep["acs"]   # only the definition's scope_frs


def test_the_pin_seed_is_the_test_files_that_name_a_prose_file(repo):
    assert conversion_pins.seed(DEFINITION, _view(repo)) == ["plugins/acme/tests/test_a.py"]


def test_junit_failures_become_a_pin_list_grouped_by_file():
    xml = ('<testsuite><testcase classname="c" name="t1" file="a/test_x.py"><failure/></testcase>'
           '<testcase classname="c" name="t2" file="a/test_x.py"><error/></testcase>'
           '<testcase classname="c" name="ok" file="a/test_x.py"/></testsuite>')
    rep = conversion_pins.report(conversion_pins.failures_from_junit(xml, "a"))
    assert rep == {"pinned_files": {"a/test_x.py": ["c::t1", "c::t2"]}, "files": 1, "tests": 2}


def test_pinned_files_run_under_the_longest_root_and_a_stray_file_is_refused():
    plan = conversion_pins.group_files_by_root(["a/t/x.py", "a/t/sub/y.py", "b/z.py"], ["a/t", "a/t/sub", "b"])
    assert plan == {"a/t": ["a/t/x.py"], "a/t/sub": ["a/t/sub/y.py"], "b": ["b/z.py"]}
    with pytest.raises(ValueError, match="none of the test roots"):
        conversion_pins.group_files_by_root(["c/x.py"], ["a"])


def test_breaking_the_prose_happens_in_a_throwaway_worktree_one_root_at_a_time(repo, monkeypatch):
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    seen = []

    def fake_run(worktree, root, files, timeout):
        seen.append((root, files, (worktree / SKILL).read_text(encoding="utf-8"),
                     (worktree / "plugins/acme/skills/acme/references/keep.md").read_text(encoding="utf-8")))
        return ([("plugins/acme/tests/test_a.py", "test_a")] if root == "plugins/acme/tests" else []), "done"

    monkeypatch.setattr(conversion_pins, "_run_root", fake_run)
    rep = conversion_pins.break_and_run(DEFINITION, repo)
    assert [s[0] for s in seen] == DEFINITION["test_roots"]                      # one root per process, in order
    assert all(s[2] == "PLACEHOLDER\n" for s in seen) and all("stays" in s[3] for s in seen)   # prose broken, excluded kept
    assert (rep["files"], rep["tests"], rep["prose_files"]) == (1, 1, 2)
    assert "intro" in (repo / SKILL).read_text(encoding="utf-8")                  # the live tree is untouched
    assert "break-prose" not in _git(repo, "worktree", "list")                   # and the throwaway worktree is gone


def test_pinned_mode_runs_only_the_known_files(repo, monkeypatch):
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")
    seen = []
    monkeypatch.setattr(conversion_pins, "_run_root", lambda wt, root, files, timeout: (seen.append((root, files)) or [], "ok"))
    conversion_pins.break_and_run(DEFINITION, repo, only_files=["shared/tests/test_b.py"])
    assert seen == [("shared/tests", ["shared/tests/test_b.py"])]


def _by_name(rep):
    return {e["name"]: e for e in rep["entries"]}


@pytest.mark.covers("FR-01.11/AC79")
def test_every_gate_names_an_anchor_or_is_weight_without_a_promise(repo):
    rep = weight_inventory(DEFINITION, _view(repo), required_checks={"acme-tests"})
    by = _by_name(rep)
    assert by["Stop: plugins/acme/scripts/promised.py"]["anchors"] == ["fr:FR-09.01/AC01"]
    assert by["Stop: plugins/acme/scripts/idle.py"]["anchors"] == ["constitution:no-secrets"]   # a rule is never weight (P22)
    assert by["check_one"]["anchors"] == ["fr:FR-09.01/AC02"]
    assert by["acme-tests"]["anchors"] == ["required_check:acme-tests"]
    assert by["check_two"]["weight_without_promise"] and by["check_two"]["shared"]
    assert "helper" not in by and "check_other" not in by and "other-tests" not in by and "lint" not in by   # narrowed by match


@pytest.mark.covers("FR-01.11/AC79")
def test_a_shared_gate_is_listed_but_never_removable_from_one_plugin(repo):
    rep = weight_inventory(DEFINITION, _view(repo))
    common = _by_name(rep)["Stop: shared/scripts/hooks/common.py"]
    assert common["weight_without_promise"] and common["shared"] and not common["removable"]   # blanket "shared/" anchors nothing
    assert rep["counts"]["removable"] == 0
    d = copy.deepcopy(DEFINITION)
    d["enforcement_sources"].append({"kind": "guard", "path": "plugins/acme/scripts/idle.py"})
    d["enforcement_sources"].append({"kind": "guard", "path": "plugins/acme/scripts/run.py"})
    (repo / "shared/config/conventions.json").unlink()
    by = _by_name(weight_inventory(d, _view(repo)))
    hook = by["Stop: plugins/acme/scripts/idle.py"]
    assert hook["weight_without_promise"] and not hook["removable"]   # a hook is keep-only
    assert by["idle.py"]["weight_without_promise"] and not by["idle.py"]["removable"]   # the guard that is also a hook script stays keep-only
    own = by["run.py"]
    assert own["weight_without_promise"] and not own["shared"] and own["removable"]   # the plugin's own unanchored guard


@pytest.mark.covers("FR-01.11/AC79")
def test_a_codeowners_anchor_must_name_a_specific_path():
    text = "*  @a\nshared/  @a\nplugins/*/hooks/  @a\nplugins/acme/scripts/protected.py  @a\nplugins/acme/  @a\n"
    assert codeowners_anchor(text, "shared/x.py") is None and codeowners_anchor(text, "plugins/z/hooks/h.json") is None
    assert codeowners_anchor(text, "plugins/acme/scripts/protected.py") == "plugins/acme/"   # the last matching rule wins
    assert codeowners_anchor("plugins/acme/scripts/protected.py @a\n", "plugins/acme/scripts/protected.py") == "plugins/acme/scripts/protected.py"
    # the plugin's own root (or a parent of it) is a blanket over the whole plugin, not a promise
    assert codeowners_anchor("plugins/acme/  @a\n", "plugins/acme/scripts/x.py", "plugins/acme") is None
    assert codeowners_anchor("plugins/acme/scripts/  @a\n", "plugins/acme/scripts/x.py", "plugins/acme") == "plugins/acme/scripts/"


def _cli(repo, *args):
    (repo / "definition.json").write_text(json.dumps(DEFINITION), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), *args, "--definition", str(repo / "definition.json"), "--repo-root", str(repo)],
                          capture_output=True, text=True, encoding="utf-8")


def test_cli_weight_coverage_and_inventory_exit_codes(repo):
    assert _cli(repo, "weight", "--json").returncode == 0
    cov = _cli(repo, "coverage")
    assert cov.returncode == 1 and "uncovered AC: FR-09.01/AC02" in cov.stdout
    data = repo / "inv.json"
    data.write_text("{}", encoding="utf-8")
    assert _cli(repo, "inventory", "--data", str(data)).returncode == 1
    assert _cli(repo, "inventory", "--data", str(data), "--refresh").returncode == 1   # new sections are unclassified, still red
    assert json.loads(data.read_text(encoding="utf-8"))["sections"][0]["class"] == "unclassified"
    assert _cli(repo, "inventory", "--data", str(repo / "missing.json")).returncode == 2
    assert _cli(repo, "pins", "seed").stdout.strip() == "plugins/acme/tests/test_a.py"


def test_cli_refuses_an_invalid_definition(repo):
    (repo / "plugins/acme/scripts/run.py").unlink()
    done = _cli(repo, "weight")
    assert done.returncode == 2 and "does not exist" in done.stderr


def _committed(repo):
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "base")


def test_baseline_failures_are_not_pins(repo, monkeypatch):
    _committed(repo)

    def fake_run(worktree, root, files, timeout):
        broken = (worktree / SKILL).read_text(encoding="utf-8") == "PLACEHOLDER\n"
        both = [("shared/tests/test_b.py", "already_red")]
        return (both + ([("shared/tests/test_b.py", "pin")] if broken else []) if root == "shared/tests" else []), "ok"

    monkeypatch.setattr(conversion_pins, "_run_root", fake_run)
    rep = conversion_pins.break_and_run(DEFINITION, repo, baseline=True)
    assert rep["pinned_files"] == {"shared/tests/test_b.py": ["pin"]} and rep["baseline_failures"] == 1
    assert conversion_pins.break_and_run(DEFINITION, repo)["tests"] == 2            # without a baseline both count


def test_a_pytest_run_that_does_not_finish_is_an_error_not_a_pin_list(repo, monkeypatch):
    _committed(repo)

    class Done:
        returncode, stdout, stderr = 2, "Interrupted: 1 error during collection", ""

    monkeypatch.setattr(conversion_pins, "_run_tree", lambda cmd, cwd, timeout: Done())
    with pytest.raises(RuntimeError, match="did not finish"):
        conversion_pins.break_and_run(DEFINITION, repo)


@pytest.mark.covers("FR-01.11/AC79")
def test_a_specific_codeowners_path_anchors_a_hook_and_a_blanket_rule_does_not(repo):
    hooks = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": 'uv run "${CLAUDE_PLUGIN_ROOT}/scripts/protected.py"'}]}]}}
    (repo / "plugins/acme/hooks/hooks.json").write_text(json.dumps(hooks), encoding="utf-8")
    (repo / ".github/CODEOWNERS").write_text("*  @me\nplugins/acme/scripts/  @me\nplugins/acme/scripts/protected.py  @me\n", encoding="utf-8")
    entry = _by_name(weight_inventory(DEFINITION, _view(repo)))["Stop: plugins/acme/scripts/protected.py"]
    assert entry["anchors"] == ["codeowners:plugins/acme/scripts/protected.py"] and not entry["weight_without_promise"]
