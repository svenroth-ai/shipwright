"""R1d-2: the moving root files stay trackable in ``.shipwright/config/`` (BRIEF 4.1 / 11.7.4).

Every answer here comes from ``git check-ignore --no-index``, never from reading the rules: git's
last-match-wins and parent-directory semantics are the thing under test. Covers the canonical template
in a temp repo (fresh and merged into a pre-R1d-2 block), THIS repo's own ``.gitignore``, a consumer
rule before and after the block, the self-heal end to end, the setup warning, and the inline-suppression
baseline as a sensitive path.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))  # shared/tests (helper)
sys.path.insert(0, str(REPO_ROOT / "shared" / "scripts"))

import _reconcile_helpers as h  # noqa: E402
from lib import config_gitignore as cg  # noqa: E402
from lib import gitignore_selfheal as gs  # noqa: E402
from lib import shipwright_paths as sp  # noqa: E402
from lib import worktree_setup_sweeps as sweeps  # noqa: E402
from lib.churn_merge import EVENTS_LOG  # noqa: E402
from lib.gitignore_canon import plan_merge  # noqa: E402

TEMPLATE = REPO_ROOT / "shared" / "templates" / "shipwright-gitignore.template"
RUN = sp.new_rel("run_config")
HIDDEN = (".shipwright/config/shipwright_run_config.json.lock", ".shipwright/config/shipwright_x.json.ab12.tmp",
          ".shipwright/config/shipwright_run_config.json.orig", ".shipwright/config/shipwright_x.json~",
          ".shipwright/config/notes.txt", ".shipwright/runtime/shipwright_dev_server.json")


def _ignored(repo: Path, rels) -> set[str]:
    res = subprocess.run(["git", "-C", str(repo), "check-ignore", "--no-index", "--stdin", "-z"],
                         input="\0".join(rels).encode() + b"\0", capture_output=True, timeout=30)
    assert res.returncode in (0, 1), res.stderr
    return {p for p in res.stdout.decode().split("\0") if p}


def _repo(tmp_path: Path, gitignore: str) -> Path:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=30)
    (tmp_path / ".gitignore").write_text(gitignore, encoding="utf-8")
    return tmp_path


def _template() -> str:
    return TEMPLATE.read_text(encoding="utf-8")


def _load(rel: str, name: str):
    s = importlib.util.spec_from_file_location(name, REPO_ROOT / rel)
    mod = importlib.util.module_from_spec(s)
    sys.modules[name] = mod
    s.loader.exec_module(mod)
    return mod


@pytest.mark.covers("FR-01.11")
def test_every_moving_config_path_is_known_and_includes_the_derived_snapshot():
    rels = cg.config_rels()
    assert RUN in rels and sp.new_rel("accepted_risks") in rels
    assert sp.new_rel("audit_config") in rels                      # not shipwright_-prefixed
    assert sp.new_rel("test_results") in rels                      # stays tracked (BRIEF 11.7.6)
    assert sp.new_rel("dev_server") not in rels                    # runtime state, stays ignored


@pytest.mark.parametrize("prefix", ["", "shipwright_*_config.json\n*.json\n*.yaml\n*.orig\n*~\n"])
@pytest.mark.covers("FR-01.11")
def test_the_canonical_template_keeps_every_moved_file_trackable(tmp_path, prefix):
    """A consumer basename rule BEFORE the block (leadwright, this repo's line 79) is beaten by the block;
    stray files in the folder (merge .orig, editor backups, notes) stay ignored."""
    repo = _repo(tmp_path, prefix + _template())
    assert _ignored(repo, cg.config_rels()) == set()
    assert _ignored(repo, HIDDEN) == set(HIDDEN)
    assert cg.ignored_by(repo.joinpath(".gitignore").read_text(encoding="utf-8")) == {}


@pytest.mark.covers("FR-01.11")
def test_a_pre_r1d2_block_merged_by_the_canon_works_too(tmp_path):
    """An adopted project's older block gets the missing lines before END, in template order."""
    old = subprocess.run(["git", "-C", str(REPO_ROOT), "show", "293dfd400:shared/templates/shipwright-gitignore.template"],
                         capture_output=True, timeout=30).stdout.decode("utf-8")
    assert old and "/.shipwright/config/" not in old
    merged, changed, added, _ = plan_merge("*.json\n" + old)
    assert changed and "!/.shipwright/config/shipwright_*.json" in added
    repo = _repo(tmp_path, merged)
    assert _ignored(repo, cg.config_rels()) == set()
    assert _ignored(repo, HIDDEN) == set(HIDDEN)


@pytest.mark.covers("FR-01.11")
def test_this_repos_gitignore_keeps_every_moved_file_trackable():
    assert _ignored(REPO_ROOT, cg.config_rels()) == set()
    assert _ignored(REPO_ROOT, HIDDEN) == set(HIDDEN)
    assert _ignored(REPO_ROOT, ["tests/fixtures/p/shipwright_run_config.json"])   # nested copies stay ignored


@pytest.mark.covers("FR-01.11")
def test_a_wildcard_rule_after_the_block_is_healed_by_exact_name():
    text = _template() + "\n# project's own\n*.json\n"
    hidden = cg.ignored_by(text)
    assert set(hidden) == {r for r in cg.config_rels() if r.endswith(".json")}
    healed, added, kept = cg.apply_config_reinclude(text)
    assert kept == [] and f"!/{RUN}" in added and not any("*" in line for line in added)
    assert cg.ignored_by(healed) == {}
    assert cg.apply_config_reinclude(healed) == (healed, [], [])   # idempotent


@pytest.mark.covers("FR-01.11")
def test_a_rule_naming_the_file_is_the_projects_choice_and_only_reported():
    text = _template() + "\n" + sp.name("model_config") + "\n"
    healed, added, kept = cg.apply_config_reinclude(text)
    assert (healed, added) == (text, []) and kept == [sp.new_rel("model_config")]


@pytest.mark.covers("FR-01.11")
def test_an_ignored_shipwright_folder_is_reported_never_patched_with_dead_lines():
    text = _template() + "\n.shipwright/\n"
    healed, added, kept = cg.apply_config_reinclude(text)
    assert healed == text and added == []
    assert set(kept) == set(cg.config_rels())


@pytest.mark.covers("FR-01.11")
def test_a_nested_ignore_file_counts(tmp_path):
    (tmp_path / ".shipwright" / "config").mkdir(parents=True)
    (tmp_path / ".shipwright" / "config" / ".gitignore").write_text("shipwright_*.yaml\n", encoding="utf-8")
    assert set(cg.ignored_by(_template(), repo_root=tmp_path)) == {sp.new_rel("accepted_risks")}
    assert cg.ignored_by(_template()) == {}


@pytest.mark.covers("FR-01.11")
def test_git_unavailable_changes_nothing(monkeypatch):
    def boom(*a, **k):
        raise OSError("no git")
    monkeypatch.setattr(cg.subprocess, "run", boom)
    assert cg.ignored_by("*.json\n") is None
    assert cg.apply_config_reinclude("*.json\n") == ("*.json\n", [], [])


@pytest.mark.covers("FR-01.11")
def test_the_probe_ignores_an_inherited_git_dir(monkeypatch):
    monkeypatch.setenv("GIT_DIR", str(REPO_ROOT / ".git-does-not-exist"))
    assert set(cg.ignored_by(_template() + "\n*.json\n")) == {r for r in cg.config_rels() if r.endswith(".json")}


def _seed(work: Path, gitignore: str, *, migrated: bool) -> None:
    h.set_identity(work)
    (work / EVENTS_LOG).write_text('{"type":"adopted"}\n', encoding="utf-8")
    (work / ".gitignore").write_text(gitignore, encoding="utf-8")
    if migrated:
        (work / RUN).parent.mkdir(parents=True)
        (work / RUN).write_text("{}\n", encoding="utf-8")
    h.git(work, "add", "-A")
    h.git(work, "commit", "-m", "seed")


@pytest.mark.covers("FR-01.11")
def test_the_self_heal_waits_for_the_migrated_layout(git_origin_repo):
    work, _ = git_origin_repo
    _seed(work, _template() + "\n*.json\n", migrated=False)
    assert gs.self_heal_gitignore(work, allow_ci=True).status == "no_change"   # nothing to protect yet


@pytest.mark.covers("FR-01.11")
def test_the_self_heal_appends_the_reinclude_and_reports_what_it_cannot_fix(git_origin_repo):
    work, _ = git_origin_repo
    _seed(work, _template() + "\n*.json\n", migrated=True)
    res = gs.self_heal_gitignore(work, allow_ci=True)
    assert res.status == "committed", res
    assert f"!/{RUN}" in res.added and res.config_hidden == []
    assert h.git(work, "check-ignore", "--no-index", "-q", RUN, check=False).returncode == 1
    assert gs.self_heal_gitignore(work, allow_ci=True).status == "no_change"

    (work / ".gitignore").write_text((work / ".gitignore").read_text(encoding="utf-8") + ".shipwright/\n",
                                     encoding="utf-8")
    h.git(work, "commit", "-qam", "hide the folder")
    res = gs.self_heal_gitignore(work, allow_ci=True)
    assert res.status == "no_change" and RUN in res.config_hidden


@pytest.mark.covers("FR-01.11")
def test_setup_warns_with_the_hidden_paths(monkeypatch, tmp_path):
    monkeypatch.setattr(sweeps, "self_heal_gitattributes", lambda p: gs.HealResult("no_change"))
    monkeypatch.setattr(sweeps, "self_heal_gitignore", lambda p: gs.HealResult("no_change", config_hidden=[RUN]))
    monkeypatch.setattr(sweeps, "sweep_outbox_to_branch", lambda *a, **k: None)
    monkeypatch.setattr(sweeps, "sweep_warnings", lambda s: [])
    warnings = sweeps.run_canon_and_outbox_sweeps(tmp_path, tmp_path, "main", note=lambda s: None)
    assert any(RUN in w and "check by hand" in w for w in warnings)


@pytest.mark.covers("FR-01.11")
def test_the_inline_suppression_baseline_is_a_sensitive_path_in_both_places():
    tier = _load("plugins/shipwright-security/scripts/tools/review_record_tier.py", "review_record_tier_r1d2")
    for where in sp.known_rels("inline_suppressions"):
        assert tier.SENSITIVE_PATH_RE.match(where), where
    assert not tier.SENSITIVE_PATH_RE.match("docs/" + sp.name("inline_suppressions"))


@pytest.mark.covers("FR-01.11")
def test_the_operators_global_excludes_do_not_decide(monkeypatch, tmp_path):
    (tmp_path / "global-ignore").write_text("*.json\n.shipwright/\n", encoding="utf-8")
    (tmp_path / "gitconfig").write_text(f"[core]\n\texcludesFile = {(tmp_path / 'global-ignore').as_posix()}\n",
                                        encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    assert cg.ignored_by(_template()) == {}
