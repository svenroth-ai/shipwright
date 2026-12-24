"""Promise tests for the whole release: AC01, AC04, AC12-AC16.

Each test drives a scratch project through the per-step driver interface (``ReplayDriver`` and ``release_flow``, the
prose order of the steps) and judges the outcome through ``oracle``. Green against the unchanged skill. Where a test
leans on the stub's argv log or state for a fact only the replay can see (the open request, the absence of an old
page), ``promise_list.json`` marks that part ``oracle: trace``. The helpers and constants a test uses are in THIS file,
because the promise lock hashes them with the test.
"""

from __future__ import annotations

import json

import pytest

from . import oracle
from . import scenario_support
from .driver_replay import ReplayDriver
from .scenario_core import release_flow

SLUG = "acme-fixture/widgets"
VERSION = "1.3.0"


def _flow(s, **kwargs):
    driver = ReplayDriver()
    return driver, release_flow(driver, s, **kwargs)


def _tag_made(s, version=VERSION):
    return f"v{version}" in s.git("tag").split()


def _messages_since(s, tag):
    raw = s.git("log", f"{tag}..HEAD", "--format=%B%x00")
    return [m.strip() for m in raw.split("\x00") if m.strip()]


@pytest.mark.covers("FR-01.09/AC01")
def test_ac01_a_release_run_leaves_a_readable_note_a_version_tag_and_an_open_request(make_project):
    s = scenario_support.ready_release(make_project)
    _, results = _flow(s)
    assert all(r.exit_code == 0 for r in results), [(r.step, r.exit_code) for r in results]
    open_requests = [p for p in s.gh_state()["prs"] if p["state"] == "open"]  # the stub's state: the replay is the oracle here
    oracle.check_ac01(scenario_support.notes_of(s), _tag_made(s), bool(open_requests), outcome="prepared")
    oracle.check_tag_on_release_commit(s.git("log", "-1", "--format=%s", f"v{VERSION}"), VERSION)


CASES = [
    (None, [("app.txt", "feat: first feature")], "0.1.0"),
    ("v1.2.0", [("a.txt", "feat: a new capability"), ("b.txt", "fix: a defect")], "1.3.0"),
    ("v1.2.0", [("a.txt", "fix: a defect")], "1.2.1"),
    ("v1.2.0", [("a.txt", "feat(api)!: drop the v1 endpoints")], "2.0.0"),
    ("v0.3.0", [("a.txt", "feat!: rename the public option")], "0.4.0"),
    ("v1.2.0", [("a.txt", "feat: a new capability\n\nBREAKING CHANGE: the old option is gone")], "2.0.0"),  # a break written as a footer
    ("v1.2.0", [("a.txt", "fix: a defect\n\nBREAKING-CHANGE: the old option is gone")], "2.0.0"),
    ("v0.3.0", [("a.txt", "fix: a defect\n\nBREAKING CHANGE: the old option is gone")], "0.4.0"),
    ("v1.2.0", [("a.txt", "chore: tidy up the build")], "1.2.1"),  # chore-only: the unchanged skill still proposes a patch (anything that is not a break or a feature)
]


@pytest.mark.parametrize(("tag", "commits", "want"), CASES)
@pytest.mark.covers("FR-01.09/AC04")
def test_ac04_the_proposed_version_follows_the_break_feature_fix_rule(make_project, tag, commits, want):
    s = make_project(tagged=tag is not None)
    if tag:
        scenario_support.tag(s, tag)
    scenario_support.feature_branch(s, "work/next")
    for index, (path, message) in enumerate(commits):
        scenario_support.commit(s, path, f"{index}\n", message)
    out = ReplayDriver().run_step("prepare", s).output
    assert out["status"] == "ok" and out["version"] == want
    oracle.check_ac04_version(out["version"], tag, _messages_since(s, tag) if tag else [])


def _manifests(s, old="1.2.0"):
    """A plain package.json and a catalog that names its version once and again per entry, both declared."""
    files = {
        "pkg/package.json": json.dumps({"name": "widgets", "version": old}, indent=2) + "\n",
        ".claude-plugin/marketplace.json": json.dumps({"name": "shop", "version": old, "plugins": [
            {"name": "one", "version": old}, {"name": "two", "version": old}]}, indent=2) + "\n",
    }
    for path, text in files.items():
        scenario_support.commit(s, path, text, f"chore: manifest {path}")
    declared = {"published_manifests": [{"path": "pkg/package.json", "format": "package_json"},
                                        {"path": ".claude-plugin/marketplace.json", "format": "marketplace_json"}]}
    scenario_support.commit(s, "shipwright_changelog_config.json", json.dumps(declared, indent=2) + "\n", "chore: declare manifests")
    return files


def _versions_at(s, rev):
    out = {}
    for path in ("pkg/package.json", ".claude-plugin/marketplace.json"):
        shown = s.run(["git", "show", f"{rev}:{path}"])
        out[path] = json.loads(shown.stdout).get("version") if shown.returncode == 0 else None
    return out


@pytest.mark.parametrize("left_stale", [False, True])
@pytest.mark.covers("FR-01.09/AC12")
def test_ac12_every_declared_manifest_carries_the_version_in_the_release_commit_before_the_tag(make_project, left_stale):
    s = scenario_support.ready_release(make_project)
    files = _manifests(s)

    def put_the_old_version_back():
        (s.repo / "pkg/package.json").write_text(files["pkg/package.json"], encoding="utf-8", newline="\n")

    hooks = {"commit-and-tag": put_the_old_version_back} if left_stale else None
    driver, results = _flow(s, before=hooks)
    assert (results[-1].step == "commit-and-tag" and results[-1].exit_code != 0) == left_stale
    rev = "HEAD" if left_stale else f"v{VERSION}"
    committed = _versions_at(s, rev)
    stale = "1.2.0"  # what the first manifest still says in the refused run: the earlier version, put back after the sync
    assert committed == {"pkg/package.json": stale if left_stale else VERSION, ".claude-plugin/marketplace.json": VERSION}  # the exact map, not "no None"
    assert s.git("log", "-1", "--format=%s", rev) == f"chore(release): v{VERSION}"  # the release commit exists (and, stale, was refused)
    oracle.check_ac12_manifests(committed, VERSION, _tag_made(s))
    if left_stale:
        refusal = [c for c in driver.log if c["key"] == "commit-and-tag"][0]
        assert "verify_mismatch" in refusal["stdout"] + refusal["stderr"]  # refused for the stale manifest, not for some other reason
        assert s.gh_state()["prs"] == []  # the person stops here: nothing was requested either
    else:
        assert all(r.exit_code == 0 for r in results) and _tag_made(s) and set(committed.values()) == {VERSION}


@pytest.mark.covers("FR-01.09/AC13")
def test_ac13_a_version_written_in_several_places_of_one_manifest_is_written_in_all_together(make_project):
    s = scenario_support.ready_release(make_project)
    _manifests(s)
    synced = ReplayDriver().run_step("sync", s, version=VERSION)
    assert synced.exit_code == 0 and synced.output["status"] == "ok"
    manifests = {path: json.loads((s.repo / path).read_text(encoding="utf-8")) for path in ("pkg/package.json", ".claude-plugin/marketplace.json")}
    oracle.check_ac13_manifests(manifests, VERSION)  # every declared manifest: the plain package.json and the catalog with its entries


def _page_flow(make_project, mode="ok", skip=()):
    s = scenario_support.ready_release(make_project, autonomy="autonomous")  # F1b: a guided release pushes the tag only after the merge, so it makes no page yet
    s.env["SHIPWRIGHT_TEST_CONDENSE_FIXTURE_MODEL"] = mode
    driver, results = _flow(s, autonomy="autonomous", skip=skip)
    return s, driver, results


@pytest.mark.covers("FR-01.09/AC14")
def test_ac14_the_release_page_has_a_checked_summary_and_title_and_link_built_from_facts(make_project):
    s, _, results = _page_flow(make_project)
    page = [r for r in results if r.step == "release-page"][0]
    assert page.output["status"] == "ok"
    oracle.check_ac14_page(s.gh_state()["releases"], VERSION, SLUG)


@pytest.mark.covers("FR-01.09/AC14")
def test_ac14_a_summary_that_fails_the_shape_check_is_never_published(make_project):
    s, driver, results = _page_flow(make_project, "bad-shape")
    page = [r for r in results if r.step == "release-page"][0]
    assert page.output["status"] == "skipped"
    oracle.check_ac14_unchecked_not_published(s.gh_state()["releases"], VERSION, page.output["reason"])
    assert [c for c in driver.log if c["key"] == "release-page"] and not s.gh_state()["releases"]


@pytest.mark.covers("FR-01.09/AC15")
def test_ac15_a_release_page_that_cannot_be_created_does_not_undo_the_release_and_is_reported(make_project):
    s, driver, results = _page_flow(make_project, skip=("push-tags",))  # the tag is not on the remote: the host refuses the page
    page = results[-1]
    assert page.step == "release-page" and page.exit_code == 0  # best effort: never a stop
    assert page.output["status"] == "failed"  # it tried and the host refused (not "skipped": that is the shape check)
    attempt = [c for c in driver.log if c["key"] == "release-page"][0]
    assert "not found on the remote" in attempt["stdout"] + attempt["stderr"]
    oracle.check_ac15_page_failed(s.gh_state()["releases"], VERSION, _tag_made(s), page.output["status"])
    assert s.git("log", "-1", "--format=%s", f"v{VERSION}") == f"chore(release): v{VERSION}"


@pytest.mark.covers("FR-01.09/AC15")
def test_ac15_an_earlier_version_gets_no_page_retroactively(make_project):
    s, _, results = _page_flow(make_project)
    assert all(r.exit_code == 0 for r in results)
    created = [e["argv"] for e in s.gh_argv_log() if e["argv"][:2] == ["release", "create"]]  # the stub's log: the replay is the oracle
    assert [argv[2] for argv in created] == [f"v{VERSION}"]
    oracle.check_ac15_no_backfill(s.gh_state()["releases"], created, ["v0.1.0", "v1.2.0"])


def _merging_release(make_project, *, squash_only=False, moved=False, late=False):
    """D116 (unit U8b): a self-merging release stopped at its merge (the tag push after a squash is ``push-tag``'s proof, unit U3, which
    the replay does not restate): the project, the driver's results, the head the release was checked at and the stub's merge calls."""
    s = scenario_support.ready_release(make_project, autonomy="autonomous")
    ctx = {}
    hook = scenario_support.before_merge(s, ctx, settings=scenario_support.SQUASH_ONLY if squash_only else None, moved=moved, late=late)
    driver, results = _flow(s, autonomy="autonomous", skip=("push-tags",), release_page=False, before={"merge-pr": hook})
    return s, driver, results, ctx["head"], [e["argv"] for e in s.gh_argv_log() if e["argv"][:2] == ["pr", "merge"]]


@pytest.mark.covers("FR-01.09/AC16")
@pytest.mark.parametrize("squash_only", [False, True])
def test_ac16_a_release_that_merges_itself_follows_the_hosts_settings_and_merges_only_the_checked_head(make_project, squash_only):
    s, driver, results, head, merges = _merging_release(make_project, squash_only=squash_only)
    assert all(r.exit_code == 0 for r in results) and [p["state"] for p in s.gh_state()["prs"]] == ["merged"]
    oracle.check_ac16_merge_line(merges, scenario_support.SQUASH_ONLY if squash_only else None, driver.state["pr_url"], head)


@pytest.mark.covers("FR-01.09/AC16")
@pytest.mark.parametrize(("moved", "late"), [(True, False), (False, True)])
def test_ac16_when_the_main_line_moved_or_the_request_changed_after_the_check_nothing_is_merged(make_project, moved, late):
    s, _, results, _, merges = _merging_release(make_project, squash_only=moved, moved=moved, late=late)
    assert results[-1].step == "merge-pr" and results[-1].exit_code != 0  # the flow ends at the merge: no tag, no page
    oracle.check_ac16_nothing_merged(merges, [p["state"] for p in s.gh_state()["prs"]])


@pytest.mark.covers("FR-01.09/AC17")
def test_ac17_a_far_smaller_evidence_document_the_operator_approved_is_released_and_named(make_project):
    s = scenario_support.ready_release(make_project)
    document = ".shipwright/compliance/change-history.md"
    scenario_support.commit(s, document, "# Change history\n\n" + "| old | row |\n" * 4000, "chore: a long committed history")
    driver = ReplayDriver()
    version = driver.run_step("prepare", s).output["version"]
    driver.run_step("aggregate", s, version=version)
    driver.run_step("fold-events", s)
    driver.run_step("sync", s, version=version)
    refused = driver.run_step("evidence", s, version=version).output
    approved = driver.run_step("evidence", s, version=version, allow_shrink=(document,)).output
    driver.run_step("commit-and-tag", s, version=version)
    oracle.check_ac17_approved_shrink(document, refused, approved, _tag_made(s, version))


@pytest.mark.covers("FR-01.09/AC18")
def test_ac18_the_releases_own_empty_lock_files_do_not_stop_it(make_project):
    s = scenario_support.ready_release(make_project)
    ignored = [line for line in (s.repo / ".gitignore").read_text(encoding="utf-8").splitlines() if line not in scenario_support.ROOT_LOCKS]
    scenario_support.commit(s, ".gitignore", "\n".join(ignored) + "\n", "chore: lock files are not ignored here")
    _, results = _flow(s, close=True)
    seen = [line[3:] for line in s.git("status", "--porcelain", "-uall").splitlines() if line.startswith("?? ") and line.endswith(".lock")]
    oracle.check_ac18_own_locks({name: (s.repo / name).read_text(encoding="utf-8") for name in seen},
                                [(r.step, r.exit_code) for r in results], _tag_made(s))
