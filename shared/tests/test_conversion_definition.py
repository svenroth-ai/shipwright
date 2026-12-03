"""Plugin conversion definition (campaign dfp-generator, G4): schema, validator, loader, the two pinned fixtures."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "shared" / "scripts"))

from lib.conversion_definition import DefinitionError, default_path, load_definition, validate  # noqa: E402
from lib.conversion_repo_view import CommitView, ViewError  # noqa: E402

pytestmark = pytest.mark.covers("FR-01.11/AC77")

FIXTURES = ROOT / "shared" / "tests" / "fixtures" / "conversion_definitions"
CHANGELOG_P0 = "92dfee9011ad7950f300b7add3cd38c4f3b2bccb"

GOOD = {
    "version": 1, "plugin": "acme", "plugin_root": "tools/acme", "group": "acme-tests", "scope_frs": ["FR-01.01"],
    "skill_path": "tools/acme/skill/SKILL.md", "runtime_inputs": ["tools/acme/run.py"], "test_roots": ["tools/acme/tests"],
    "enforcement_sources": [{"kind": "hooks", "path": "tools/acme/hooks.json", "match": "guard"}],
    "outward_commands": ["git push"], "other_plugin_callers": ["tools/other/call.py"],
    "truth_table_axes": {"autonomy": ["guided", "unattended"]},
    "scenarios": [{"id": "S1", "title": "first", "axes": {"autonomy": "guided"}}],
    "unit_profile": "full", "model_for_real_runs": "opus", "findings_file": "docs/acme-FINDINGS.md",
}
FILES = {"tools/acme/skill/SKILL.md": "x", "tools/acme/run.py": "x", "tools/acme/tests/test_a.py": "x",
         "tools/acme/hooks.json": '{"guard": 1}', "tools/other/call.py": "x"}


def _repo(tmp_path: Path, extra: dict[str, str] | None = None) -> Path:
    for rel, text in {**FILES, **(extra or {})}.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return tmp_path


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                          capture_output=True, text=True, check=True)
    return done.stdout.strip()


def _messages(problems) -> str:
    return "\n".join(str(p) for p in problems)


def test_a_valid_definition_in_a_customer_repo_validates_without_monorepo_sources(tmp_path):
    assert validate(GOOD, _repo(tmp_path)) == []   # no spec, no suite.ci_groups, no registry: those checks are skipped


@pytest.mark.parametrize("field", sorted(set(GOOD)))
def test_each_missing_required_field_is_named(tmp_path, field):
    d = {k: v for k, v in GOOD.items() if k != field}
    assert f"'{field}' is a required property" in _messages(validate(d, _repo(tmp_path)))


@pytest.mark.parametrize("field,value", [
    ("version", 2), ("plugin", "Bad Name"), ("plugin_root", "/abs"), ("plugin_root", "a/../b"), ("plugin_root", "a/b/"),
    ("plugin_root", "C:/x"), ("plugin_root", "a\\b"), ("group", ""), ("scope_frs", []), ("scope_frs", ["FR-1"]),
    ("scope_frs", ["FR-01.01", "FR-01.01"]), ("skill_path", ""), ("runtime_inputs", "tools/acme/run.py"),
    ("test_roots", []), ("enforcement_sources", [{"kind": "hooks"}]),
    ("enforcement_sources", [{"kind": "nope", "path": "a"}]), ("outward_commands", [""]),
    ("other_plugin_callers", ["*.py"]), ("truth_table_axes", {"a": []}), ("truth_table_axes", []),
    ("scenarios", [{"id": "1x", "title": "t"}]), ("scenarios", [{"id": "S1"}]), ("unit_profile", "medium"),
    ("model_for_real_runs", "gpt"), ("findings_file", "docs/x.txt"), ("base_commit", "abc123"), ("extra", 1),
])
def test_each_wrong_field_is_refused(tmp_path, field, value):
    d = {**GOOD, field: value}
    problems = validate(d, _repo(tmp_path))
    assert problems, f"{field}={value!r} was accepted"
    assert all(p.pointer.startswith("/" + field) or p.pointer == "" for p in problems), _messages(problems)


@pytest.mark.parametrize("ptr,mutate", [
    ("/plugin_root", lambda d: d.update(plugin_root="tools/none", skill_path="tools/none/SKILL.md")),
    ("/skill_path", lambda d: d.update(skill_path="tools/acme/skill/MISSING.md")),
    ("/runtime_inputs/0", lambda d: d.update(runtime_inputs=["tools/acme/gone.py"])),
    ("/test_roots/0", lambda d: d.update(test_roots=["tools/acme/no-tests"])),
    ("/enforcement_sources/0/path", lambda d: d.update(enforcement_sources=[{"kind": "hooks", "path": "tools/acme/x.json"}])),
    ("/other_plugin_callers/0", lambda d: d.update(other_plugin_callers=["tools/other/missing.py"])),
])
def test_each_missing_path_is_named_with_its_pointer(tmp_path, ptr, mutate):
    d = copy.deepcopy(GOOD)
    mutate(d)
    problems = validate(d, _repo(tmp_path))
    assert any(p.pointer == ptr and "does not exist" in p.message for p in problems), _messages(problems)


def test_findings_file_is_an_output_and_need_not_exist(tmp_path):
    assert not (tmp_path / GOOD["findings_file"]).exists()
    assert validate(GOOD, _repo(tmp_path)) == []


def test_skill_outside_plugin_root_and_a_file_as_test_root_are_refused(tmp_path):
    d = {**GOOD, "skill_path": "tools/other/call.py", "test_roots": ["tools/acme/run.py"]}
    msg = _messages(validate(d, _repo(tmp_path)))
    assert "must lie under plugin_root" in msg and "is not a directory" in msg


def test_scenarios_must_use_declared_axes_and_unique_ids(tmp_path):
    d = {**GOOD, "scenarios": [{"id": "S1", "title": "a", "axes": {"autonomy": "wild"}},
                               {"id": "S1", "title": "b", "axes": {"mode": "x"}}]}
    msg = _messages(validate(d, _repo(tmp_path)))
    assert "is not a value of axis" in msg and "is not in truth_table_axes" in msg and "duplicate scenario id" in msg


def test_a_match_pattern_must_be_found_and_compile(tmp_path):
    repo = _repo(tmp_path)
    miss = {**GOOD, "enforcement_sources": [{"kind": "hooks", "path": "tools/acme/hooks.json", "match": "absent"}]}
    bad = {**GOOD, "enforcement_sources": [{"kind": "hooks", "path": "tools/acme/hooks.json", "match": "("}]}
    assert "does not contain" in _messages(validate(miss, repo))
    assert "not a valid regular expression" in _messages(validate(bad, repo))


SPEC = "| ID | Area |\n|---|---|\n| FR-01.01 | x |\n\n### FR-01.02 - y\n"
CFG = {"suite": {"ci_groups": {"groups": {"acme-tests": {"roots": ["tools/acme/tests", "shared/tests"]},
                                          "other": {"roots": ["more/tests"]}}}}}


def _monorepo(tmp_path: Path, cfg=CFG, registry=None) -> Path:
    extra = {".shipwright/planning/01-adopted/spec.md": SPEC, "shipwright_test_config.json": json.dumps(cfg)}
    if registry is not None:
        extra["shared/config/plugin_conversion.json"] = json.dumps(registry)
    return _repo(tmp_path, extra)


def test_monorepo_checks_pass_when_facts_hold(tmp_path):
    assert validate({**GOOD, "scope_frs": ["FR-01.01", "FR-01.02"]}, _monorepo(tmp_path)) == []


def test_an_unknown_fr_is_refused_only_when_a_spec_is_present(tmp_path):
    d = {**GOOD, "scope_frs": ["FR-09.99"]}
    assert "FR-09.99 is not a requirement" in _messages(validate(d, _monorepo(tmp_path)))
    assert validate(d, _repo(tmp_path / "customer")) == []


def test_test_roots_and_group_must_be_registered_when_ci_groups_exist(tmp_path):
    repo = _monorepo(tmp_path)
    assert "is not in suite.ci_groups.groups" in _messages(validate({**GOOD, "group": "ghost"}, repo))
    unregistered = {**GOOD, "test_roots": ["tools/acme/tests", "tools/acme/skill"]}
    assert "not registered in suite.ci_groups" in _messages(validate(unregistered, repo))
    other_group = {**GOOD, "group": "other"}
    assert "own test root" in _messages(validate(other_group, repo))


def test_an_unreadable_test_config_is_a_problem_not_a_skip(tmp_path):
    repo = _repo(tmp_path, {"shipwright_test_config.json": "{nope"})
    assert "is not valid JSON" in _messages(validate(GOOD, repo))


def test_the_registry_entry_is_linked_never_copied(tmp_path):
    clash = _monorepo(tmp_path / "a", registry={"plugins": [{"plugin": "acme", "skill": "tools/acme/other/SKILL.md"}]})
    assert "one of them is wrong" in _messages(validate(GOOD, clash))
    same = _monorepo(tmp_path / "b", registry={"plugins": [{"plugin": "acme", "skill": GOOD["skill_path"]}]})
    assert validate(GOOD, same) == []
    absent = _monorepo(tmp_path / "c", registry={"plugins": [{"plugin": "someone-else", "skill": "x"}]})
    assert validate(GOOD, absent) == []
    assert "a_items" not in json.loads((ROOT / "shared/schemas/conversion_definition.schema.json").read_text(encoding="utf-8"))["properties"]


def test_a_pinned_definition_is_checked_against_its_commit_not_the_working_tree(tmp_path):
    repo = _repo(tmp_path)
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "one")
    sha = _git(repo, "rev-parse", "HEAD")
    (repo / "tools/acme/run.py").unlink()
    pinned = {**GOOD, "base_commit": sha}
    assert validate(pinned, repo, use_pin=True) == []          # run.py still exists at the pinned commit
    assert "does not exist" in _messages(validate(pinned, repo))   # the default reads the working tree


def test_an_unavailable_commit_is_a_problem(tmp_path):
    repo = _repo(tmp_path)
    _git(repo, "init", "-q")
    problems = validate({**GOOD, "base_commit": "0" * 40}, repo, use_pin=True)
    assert problems and problems[0].pointer == "/base_commit"
    with pytest.raises(ViewError):
        CommitView(repo, "not-a-sha")


def test_load_definition_returns_the_data_or_raises_every_problem(tmp_path):
    repo = _repo(tmp_path)
    good = repo / "conversion_definition.json"
    good.write_text(json.dumps(GOOD), encoding="utf-8")
    assert load_definition(good, repo) == GOOD
    bad = repo / "bad.json"
    bad.write_text(json.dumps({**GOOD, "unit_profile": "x", "runtime_inputs": ["tools/acme/gone.py"]}), encoding="utf-8")
    with pytest.raises(DefinitionError) as info:
        load_definition(bad, repo)
    assert "unit_profile" in str(info.value)            # the shape problem stops the fact tier
    broken = repo / "broken.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(DefinitionError, match="could not be read as JSON"):
        load_definition(broken, repo)
    assert "a JSON object" in _messages(validate([], repo))


def test_default_path_follows_the_in_plugin_layout(tmp_path):
    assert default_path("shipwright-grade", tmp_path) == tmp_path / "plugins" / "shipwright-grade" / "conversion_definition.json"


def _has_commit(sha: str) -> bool:
    return subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{sha}^{{commit}}"], capture_output=True).returncode == 0


@pytest.mark.parametrize("name", ["grade", "changelog_p0"])
def test_the_worked_fixtures_validate_against_their_pinned_commit(name):
    d = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    if not _has_commit(d["base_commit"]):
        pytest.skip("pinned commit not in this clone (shallow)")
    assert load_definition(FIXTURES / f"{name}.json", ROOT, use_pin=True) == d


def test_the_changelog_fixture_is_pinned_to_the_pilots_p0_base_commit():
    d = json.loads((FIXTURES / "changelog_p0.json").read_text(encoding="utf-8"))
    assert d["base_commit"] == CHANGELOG_P0 and d["plugin"] == "shipwright-changelog"
    assert len(d["test_roots"]) == 5                    # the five roots P0 ran one at a time
    grade = json.loads((FIXTURES / "grade.json").read_text(encoding="utf-8"))
    assert grade["plugin"] == "shipwright-grade" and grade["unit_profile"] == "thin" and grade["model_for_real_runs"] == "none"


def test_a_path_must_match_in_exact_case(tmp_path):
    repo = _repo(tmp_path)
    d = {**GOOD, "runtime_inputs": ["tools/acme/RUN.py"]}      # a case-insensitive disk would accept this
    assert any("does not exist" in p.message for p in validate(d, repo))


def test_a_link_out_of_the_repository_is_not_evidence(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.py").write_text("x", encoding="utf-8")
    repo = _repo(tmp_path / "repo")
    try:
        (repo / "tools/acme/link.py").symlink_to(outside / "secret.py")
    except OSError:
        pytest.skip("symlinks are not available here")
    d = {**GOOD, "runtime_inputs": ["tools/acme/link.py"]}
    assert any("does not exist" in p.message for p in validate(d, repo))


def test_a_pinned_result_does_not_move_with_the_working_tree_metadata(tmp_path):
    repo = _monorepo(tmp_path)
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "one")
    pinned = {**GOOD, "base_commit": _git(repo, "rev-parse", "HEAD")}
    assert validate(pinned, repo, use_pin=True) == []
    (repo / "shipwright_test_config.json").write_text(json.dumps({"suite": {"ci_groups": {"groups": {}}}}), encoding="utf-8")
    (repo / ".shipwright/planning/01-adopted/spec.md").write_text("| FR-77.77 | z |\n", encoding="utf-8")
    assert validate(pinned, repo, use_pin=True) == []     # FR ids, groups and the registry come from the pinned tree too
    assert validate(pinned, repo) != []                   # the same facts, unpinned, do read the working tree


def test_the_grade_fixture_also_matches_the_live_plugin():
    """Until the real definition moves into the plugin (G6), the fixture doubles as a drift detector."""
    assert load_definition(FIXTURES / "grade.json", ROOT)["plugin"] == "shipwright-grade"


def test_a_spec_with_text_but_no_readable_requirement_is_a_problem_not_a_skip(tmp_path):
    repo = _repo(tmp_path, {".shipwright/planning/01-adopted/spec.md": "prose only, no requirement rows\n"})
    assert "no requirement id could be read" in _messages(validate(GOOD, repo))


def test_a_view_that_fails_mid_check_becomes_a_problem(tmp_path, monkeypatch):
    import lib.conversion_definition as mod

    def boom(*_a, **_k):
        raise ViewError("git went away")
    monkeypatch.setattr(mod, "_fr_problems", boom)
    assert "git went away" in _messages(validate(GOOD, _repo(tmp_path)))


def test_a_match_pattern_is_length_capped(tmp_path):
    d = {**GOOD, "enforcement_sources": [{"kind": "hooks", "path": "tools/acme/hooks.json", "match": "a" * 201}]}
    assert validate(d, _repo(tmp_path))
