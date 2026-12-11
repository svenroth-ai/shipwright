"""``conversion_campaign.py check``: the start conditions of programme section 2 (G6)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "tools"))

import conversion_campaign as cc  # noqa: E402
import conversion_campaign_check as ck  # noqa: E402
from _conversion_campaign_helpers import git, make_repo  # noqa: E402



def _report(root, definition, **kw):
    kw.setdefault("build_report", lambda r: [{"fr": "FR-01.18", "verdict": "no", "ac_count": 8, "reason": "whole"}])
    kw.setdefault("run", ck.run_cmd)
    return ck.run_check(definition, str(root), own_slug="dfp-grade", skip=kw.pop("skip", ()), **kw)


def _blocking(report):
    return sorted({p["check"] for p in report["problems"] if p["severity"] == "blocking"})


@pytest.mark.covers("FR-01.27/AC80")
def test_clean_repo_passes_and_reports_the_cluster_row(tmp_path):
    d = make_repo(tmp_path / "r")
    rep = _report(tmp_path / "r", d)
    assert rep["ok"] and _blocking(rep) == []
    assert rep["cluster"] == [{"fr": "FR-01.18", "verdict": "no", "ac_count": 8, "reason": "whole"}]
    assert rep["overlap"] == [] and rep["touch_set"][0] == "plugins/shipwright-grade"
    assert any(p["check"] == "cache-sync" and p["severity"] == "advisory" for p in rep["problems"])  # no script in the fixture repo


@pytest.mark.covers("FR-01.27/AC80")
def test_missing_q1_artifact_blocks(tmp_path):
    d = make_repo(tmp_path / "r", q1=False)
    rep = _report(tmp_path / "r", d)
    assert _blocking(rep) == ["q1"] and "ac_decision.py" in rep["problems"][0]["message"]


@pytest.mark.covers("FR-01.27/AC80")
def test_cache_out_of_step_blocks_and_in_step_passes(tmp_path):
    root = tmp_path / "r"
    d = make_repo(root)
    (root / "scripts").mkdir(exist_ok=True)
    (root / "scripts" / "check_plugin_cache_sync.py").write_text("#\n", encoding="utf-8")
    bad = _report(root, d, run=lambda argv, cwd: (1, "drift\nplugin x is stale") if "check_plugin_cache_sync.py" in argv[1] else ck.run_cmd(argv, cwd))
    assert _blocking(bad) == ["cache-sync"] and "plugin x is stale" in bad["problems"][-1]["message"]
    good = _report(root, d, run=lambda argv, cwd: (0, "ok") if "check_plugin_cache_sync.py" in argv[1] else ck.run_cmd(argv, cwd))
    assert good["ok"]


@pytest.mark.covers("FR-01.27/AC80")
def test_a_splittable_requirement_blocks_and_thin_evidence_does_not(tmp_path):
    d = make_repo(tmp_path / "r")
    split = _report(tmp_path / "r", d, build_report=lambda r: [{"fr": "FR-01.18", "verdict": "yes", "ac_count": 8, "reason": "two groups"}])
    assert _blocking(split) == ["cluster"]
    thin = _report(tmp_path / "r", d, build_report=lambda r: [{"fr": "FR-01.18", "verdict": "no evidence", "ac_count": 8, "reason": ""}])
    assert thin["ok"] and any("too little test evidence" in p["message"] for p in thin["problems"])
    boom = _report(tmp_path / "r", d, build_report=lambda r: 1 / 0)
    assert not boom["ok"] and "could not be built" in boom["problems"][-1]["message"]
    assert _report(tmp_path / "r", d, build_report=lambda r: 1 / 0, skip=("cluster",))["ok"]


@pytest.mark.covers("FR-01.27/AC80")
def test_overlap_comes_from_real_branch_and_worktree_diffs(tmp_path):
    root = tmp_path / "r"
    d = make_repo(root)
    git(root, "checkout", "-q", "-b", "feature/touches-grade")
    (root / "plugins/shipwright-grade/scripts/lib/new.py").write_text("y\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "grade change")
    git(root, "checkout", "-q", "-b", "feature/elsewhere", "main")
    (root / "docs.md").write_text("z\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "docs")
    git(root, "checkout", "-q", "main")
    rep = _report(root, d)
    assert [r["source"] for r in rep["overlap"]] == ["branch:feature/touches-grade"] and _blocking(rep) == ["overlap"]
    # a campaign's own branches never count as overlap
    git(root, "branch", "-m", "feature/touches-grade", "iterate/campaign-dfp-grade--T0")
    assert _report(root, d)["overlap"] == []
    # an open working copy counts
    other = tmp_path / "wt"
    git(root, "worktree", "add", "-q", "-b", "wip", str(other), "main")
    (other / "plugins/shipwright-grade/tests/keep.txt").write_text("edited\n", encoding="utf-8")
    assert [r["source"].split(":")[0] for r in _report(root, d)["overlap"]] == ["worktree"]


@pytest.mark.covers("FR-01.27/AC80")
def test_a_squash_merged_branch_is_not_an_overlap(tmp_path):
    root = tmp_path / "r"
    d = make_repo(root)
    git(root, "checkout", "-q", "-b", "feature/squashed")
    (root / "plugins/shipwright-grade/scripts/lib/new.py").write_text("y\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "change")
    git(root, "checkout", "-q", "main")
    (root / "plugins/shipwright-grade/scripts/lib/new.py").write_text("y\n", encoding="utf-8")   # the squash: same content, other history
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "squashed change")
    assert _report(root, d)["overlap"] == []


@pytest.mark.covers("FR-01.27/AC80")
def test_skip_is_named_and_cli_exit_codes(tmp_path, capsys):
    root = tmp_path / "r"
    make_repo(root, q1=False)
    base = ["check", "grade", "--repo-root", str(root), "--skip", "cache-sync", "--skip", "cluster", "--json"]
    assert cc.main(base) == 1
    rep = json.loads(capsys.readouterr().out)
    assert rep["skipped"] == ["cache-sync", "cluster"] and not rep["ok"]
    assert cc.main(base + ["--skip", "q1"]) == 0
    assert cc.main(["check", "nosuchplugin", "--repo-root", str(root)]) == 2   # no definition: unusable input
    assert "definition is unusable" in capsys.readouterr().err


@pytest.mark.covers("FR-01.27/AC80")
def test_own_campaign_match_is_exact_and_an_ignored_ref_is_named(tmp_path):
    root = tmp_path / "r"
    d = make_repo(root)
    for name in ("iterate/campaign-dfp-grade-v2", "iterate/campaign-dfp-grade--T0"):
        git(root, "checkout", "-q", "-b", name, "main")
        (root / f"plugins/shipwright-grade/scripts/lib/{name[-2:]}.py").write_text("y\n", encoding="utf-8")
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", name)
    git(root, "checkout", "-q", "main")
    rep = _report(root, d)
    assert [r["source"] for r in rep["overlap"]] == ["branch:iterate/campaign-dfp-grade-v2"]   # only the exact own name is skipped
    ign = ck.run_check(d, str(root), own_slug="dfp-grade", build_report=lambda r: [], ignore_refs=("iterate/campaign-dfp-grade-v2",))
    assert ign["overlap"] == [] and ign["ignored_refs"] == ["iterate/campaign-dfp-grade-v2"]


def _failing(match):
    def run(argv, cwd):
        return (128, "fatal: boom") if match(argv) else ck.run_cmd(argv, cwd)
    return run


@pytest.mark.covers("FR-01.27/AC80")
def test_a_git_read_that_fails_is_a_blocking_problem_not_a_clear_start(tmp_path):
    root = tmp_path / "r"
    d = make_repo(root)
    git(root, "checkout", "-q", "-b", "feature/x")
    (root / "docs.md").write_text("z\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "x")
    git(root, "checkout", "-q", "main")
    bad_diff = _report(root, d, run=_failing(lambda a: a[:3] == ["git", "diff", "--name-only"]))
    assert _blocking(bad_diff) == ["overlap"] and "branch feature/x" in bad_diff["problems"][-1]["message"]
    assert _report(root, d, run=_failing(lambda a: a[:3] == ["git", "worktree", "list"]))["ok"] is False
    git(root, "worktree", "add", "-q", "-b", "wip", str(tmp_path / "wt"), "main")
    assert not _report(root, d, run=_failing(lambda a: "status" in a))["ok"]
    ignored = ck.run_check(d, str(root), own_slug="dfp-grade", build_report=lambda r: [], ignore_refs=("feature/x", "wip", (tmp_path / "wt").as_posix()),
                           run=_failing(lambda a: a[:3] == ["git", "diff", "--name-only"] and "feature/x" in a[-1]))
    assert ignored["ok"]


@pytest.mark.covers("FR-01.27/AC80")
def test_a_rename_out_of_the_plugin_and_an_untracked_new_file_both_count(tmp_path):
    root = tmp_path / "r"
    d = make_repo(root)
    other = tmp_path / "wt"
    git(root, "worktree", "add", "-q", "-b", "wip", str(other), "main")
    git(other, "mv", "plugins/shipwright-grade/tests/keep.txt", "docs-keep.txt")
    rep = _report(root, d)
    assert [r["files"] for r in rep["overlap"]] == [["plugins/shipwright-grade/tests/keep.txt"]]   # the old path leaves the plugin
    git(other, "reset", "-q", "--hard")
    (other / "plugins/shipwright-grade/scripts/lib/brand new.py").write_text("n\n", encoding="utf-8")
    assert _report(root, d)["overlap"][0]["files"] == ["plugins/shipwright-grade/scripts/lib/brand new.py"]


@pytest.mark.covers("FR-01.27/AC80")
def test_a_local_and_a_remote_ref_of_one_name_are_both_read(tmp_path):
    root = tmp_path / "r"
    d = make_repo(root, with_remote=True)
    git(root, "checkout", "-q", "-b", "feature/x")
    (root / "plugins/shipwright-grade/scripts/lib/new.py").write_text("y\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "plugin change")
    git(root, "push", "-q", "origin", "feature/x")
    git(root, "fetch", "-q", "origin")
    git(root, "checkout", "-q", "main")
    git(root, "branch", "-q", "-f", "feature/x", "main")   # the local ref is behind: it holds nothing, the remote one does
    assert [r["source"] for r in _report(root, d)["overlap"]] == ["branch:feature/x"]


@pytest.mark.covers("FR-01.27/AC80")
def test_a_committed_rename_out_of_the_plugin_on_a_branch_blocks_and_a_one_letter_file_counts(tmp_path):
    root = tmp_path / "r"
    d = make_repo(root)
    git(root, "checkout", "-q", "-b", "feature/mv")
    git(root, "mv", "plugins/shipwright-grade/tests/keep.txt", "docs-keep.txt")
    git(root, "commit", "-q", "-m", "move out")
    git(root, "checkout", "-q", "main")
    assert [r["files"] for r in _report(root, d)["overlap"]] == [["plugins/shipwright-grade/tests/keep.txt"]]
    assert ck._status_paths("?? a\0 M plugins/x/b.py\0R  new.py\0old.py\0") == ["a", "plugins/x/b.py", "new.py", "old.py"]
