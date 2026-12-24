"""S1, S1t and S2g/S2a/S2u: a release from the first command to the release page.

Every scenario runs on a feature branch the remote already knows (an iterate branch pushed earlier), so the
prose's ``gh pr create`` before ``git push origin HEAD`` (finding D7) is not what these scenarios are about; the
fresh-branch order is S14a (the next unit). What they record about today's behaviour, not endorse:

* D2: the tag and the release page go out while the PR is still open (guided mode, and a driven run);
* D15 (fixed in P8b, Q10): the PR body comes from a file, so its newlines are real;
* D22 (fixed at stop 3): a TRACKED bullet drop deleted by the aggregation is committed by Step 6, so the release is
  tagged and the tree ends clean (S1t; before, the audit refused the dirty tree and no tag was made);
* D23 (fixed at stop 3): Step 5.5 records a ``grade_snapshot`` event (under the ``drops`` layout, the shipped default, an
  untracked drop file); Step 6 commits it with the release, so the drops layout finishes too (before, the audit refused
  the dirty tree at Step 6). S1 and S2 still start with NO events file (the legacy layout then records no event at
  Step 5.5), so both layouts are recorded;
* D21 (fixed at stop 3): a project with no tracked decision-drops/ or ADR folder gets its release commit (S1d);
* D116 (unit U8b): the autonomous merge is the live Step 7: ``merge-ready`` answers which line to run (a merge commit when the host
  allows one), and the line pins the checked head. S2a/S2u are the merge-commit case; S2s (the host allows only a squash), S2m (the
  base moved first) and S2h (a commit reached the PR after it was checked) end the flow at ``merge-pr``: the tag push after a squash
  is ``push-tag``'s proof (U3), which the replay does not restate.
"""

from __future__ import annotations

import json
import sys

from . import oracle
from . import scenario_support as ss
from .driver_replay import ReplayDriver
from .replay_commands import PLUGIN
from .scenario_core import Run, Scenario, release_flow

HISTORY = "# Changelog\n\n## [1.2.0] - 2026-01-15\n\n### Added\n\n- Earlier feature\n"


def _s1(make_project, layout: str) -> Run:
    s = make_project(events_layout=layout, tagged=False)
    ss.remove_events_file(s)  # D3: Step 7 creates the events file, untracked
    ss.feature_branch(s, "release/first")
    ss.commit(s, "app.txt", "one\n", "feat: first feature")
    ss.commit(s, "fix.txt", "two\n", "fix: first fix")
    ss.write_drop(s, "Added", "First feature of the product")
    ss.write_drop(s, "Fixed", "A first fix", run_id="iterate-2026-11-02-b")
    driver = ReplayDriver()
    ctx = {"commit_count": int(s.git("rev-list", "--count", "HEAD")), "layout": layout}
    return Run(s, driver, release_flow(driver, s), ctx)


def check_d23_event_committed(run: Run) -> None:
    """D23 (fixed at stop 3): under the drops layout Step 5.5's compliance run records a `grade_snapshot` event (not a phase
    event) as a new drop file, and Step 6 commits it with the release: it is in the release commit, never left untracked."""
    s, version = run.scratch, run.step("prepare").output["version"]
    assert run.step("commit-and-tag").exit_code == 0 and f"v{version}" in s.git("tag").split()
    committed = s.git("show", "--name-only", "--format=", f"v{version}").splitlines()
    drops = [p for p in committed if p.startswith(".shipwright/events/drops/")]
    assert drops and all('"type":"grade_snapshot"' in s.git("show", f"v{version}:{p}") for p in drops), committed
    status = s.git("status", "--porcelain", "-uall").splitlines()
    assert not any(line.startswith("?? .shipwright/events/") for line in status), status


def _check_s1(run: Run) -> None:
    s, out = run.scratch, run.step("prepare").output
    assert (out["last_tag"], out["version"], out["version_reason"]) == (None, "0.1.0", "first release")  # AC04: no release yet
    oracle.check_ac04_version(out["version"], None, [])  # AC04, judged by the rule written out again in the oracle
    changelog = (s.repo / "CHANGELOG.md").read_text(encoding="utf-8")
    section = oracle.sections(changelog)[0][1]
    oracle.check_ac02_grouped(section, {"Added": ["First feature of the product"], "Fixed": ["A first fix"]})
    oracle.check_drops_consumed([p.name for p in (s.repo / "CHANGELOG-unreleased.d").rglob("*.md")])  # Step 4: folded entries are gone
    if run.ctx["layout"] == "drops":
        check_d23_event_committed(run)
    assert all(r.exit_code == 0 for r in run.results), [(r.step, r.exit_code) for r in run.results]
    # AC01: a readable release note, a version marking and an open request - all three
    assert s.git("cat-file", "-t", "v0.1.0") == "tag"  # an annotated tag ...
    oracle.check_tag_on_release_commit(s.git("log", "-1", "--format=%s", "v0.1.0"), "0.1.0")  # ... on the release commit itself
    prs = s.gh_state()["prs"]
    assert [(p["head"], p["base"], p["title"], p["state"]) for p in prs] == [("release/first", "main", "Release v0.1.0", "open")]
    oracle.check_ac01(section, tag_made=True, request_open=prs[0]["state"] == "open", outcome="prepared")
    # Q10 (D15, P8b): the body comes from a file: real line breaks, then this version's section
    assert prs[0]["body"].startswith("## Changelog\n\n## [0.1.0]") and "\\n" not in prs[0]["body"]
    # D3 (regression guard): the events file is committed, the tree ends clean
    # the audit may file an advisory compliance finding (.shipwright/triage.jsonl, untracked) on one OS and not another (S2 pins
    # it); D3 is about the events file, so everything else must be committed
    dirty = [line for line in s.git("status", "--porcelain").splitlines() if line != "?? .shipwright/triage.jsonl"]
    assert dirty == [], dirty
    event = s.git("log", "-1", "--format=%s", "--name-only", "HEAD")
    assert event.splitlines()[0] == "chore(release): record changelog event for v0.1.0"
    assert any(p.startswith(("shipwright_events.jsonl", ".shipwright/events/drops/")) for p in event.splitlines()[1:])
    # D4: with no tag the prose passes an empty --since and lists every commit; a model that writes `null` gets nothing
    listed = json.loads(run.commands("parse-commits")[0]["stdout"] or "[]")
    assert len(listed) == run.ctx["commit_count"]
    null = s.run([sys.executable, str(PLUGIN / "scripts" / "lib" / "git_utils.py"), "parse-commits", "--since", "null",
                  "--format", "json"])
    assert json.loads(null.stdout or "[]") == []
    # F1b (operator 2026-11-23, was D2): a guided release leaves the PR open and the tag on this machine; nothing is out
    assert "refs/tags/v0.1.0" not in s.git("ls-remote", "--tags", s.origin.as_posix())
    assert {"push-tags", "release-page"}.isdisjoint(r.step for r in run.results) and s.gh_state()["releases"] == {}
    oracle.check_ac11_not_published(s.gh_state(), tag_on_remote=False, pr_open=prs[0]["state"] == "open")  # AC11 holds


def _s1t(make_project, layout: str) -> Run:
    s = make_project(events_layout=layout, tagged=False)
    ss.remove_events_file(s)  # so that the tracked drop is the only thing that dirties the tree
    ss.feature_branch(s, "release/first")
    ss.commit(s, "app.txt", "one\n", "feat: first feature")
    ss.write_drop(s, "Added", "First feature of the product", tracked=True)
    driver = ReplayDriver()
    return Run(s, driver, release_flow(driver, s), {})


def _check_s1t(run: Run) -> None:
    """D22 (fixed at stop 3): the deletion of the consumed tracked drop is part of the release commit; the release is tagged."""
    s = run.scratch
    assert run.step("commit-and-tag").exit_code == 0 and all(r.exit_code == 0 for r in run.results), [(r.step, r.exit_code) for r in run.results]
    oracle.check_tag_on_release_commit(s.git("log", "-1", "--format=%s", "v0.1.0"), "0.1.0")
    changed = s.git("show", "--name-status", "--format=", "v0.1.0").splitlines()
    assert "D\tCHANGELOG-unreleased.d/Added/iterate-2026-11-01-a_001.md" in changed, changed  # the deletion is in the release commit
    dirty = [line for line in s.git("status", "--porcelain").splitlines() if line != "?? .shipwright/triage.jsonl"]
    assert dirty == [], dirty  # the advisory audit finding aside (S1), the tree ends clean
    prs = s.gh_state()["prs"]
    oracle.check_ac01(oracle.sections((s.repo / "CHANGELOG.md").read_text(encoding="utf-8"))[0][1], tag_made=True,
                      request_open=[p["state"] for p in prs] == ["open"], outcome="prepared")  # AC01: note, marking and request


def _s1d(make_project, layout: str) -> Run:
    s = make_project(events_layout=layout, tagged=False)
    ss.remove_events_file(s)
    ss.feature_branch(s, "release/first")
    s.git("rm", "-q", "--", *ss.KEEP)  # a project with no tracked file in the decision-drops or ADR spec folders (finding D21)
    s.git("commit", "-q", "-m", "chore: no tracked decision directories")
    ss.commit(s, "app.txt", "one\n", "feat: first feature")
    ss.write_drop(s, "Added", "First feature of the product")
    driver = ReplayDriver()
    return Run(s, driver, release_flow(driver, s), {})


def _check_s1d(run: Run) -> None:
    """D21 (fixed at stop 3): a pathspec that matches nothing is left out, so the release commit is made and tagged."""
    s = run.scratch
    assert run.step("commit-and-tag").exit_code == 0 and all(r.exit_code == 0 for r in run.results), [(r.step, r.exit_code) for r in run.results]
    assert "did not match any files" not in "".join(c["stderr"] for c in run.commands("commit-and-tag"))
    oracle.check_tag_on_release_commit(s.git("log", "-1", "--format=%s", "v0.1.0"), "0.1.0")
    prs = s.gh_state()["prs"]
    oracle.check_ac01(oracle.sections((s.repo / "CHANGELOG.md").read_text(encoding="utf-8"))[0][1], tag_made=True,
                      request_open=[p["state"] for p in prs] == ["open"], outcome="prepared")


def _s2(autonomy: str):
    def run(make_project, layout: str) -> Run:
        s = make_project(events_layout=layout)
        ss.remove_events_file(s)  # kept from stop 2 (then the one configuration that could finish Step 6, D23): the traces stay comparable
        ss.set_autonomy(s, autonomy)
        ss.write_changelog(s, HISTORY)
        ss.tag(s, "v1.2.0")
        ss.feature_branch(s, "release/next")
        ss.commit(s, "feat.txt", "f\n", "feat: new capability")
        ss.commit(s, "fix.txt", "x\n", "fix: a defect")
        ss.write_drop(s, "Added", "A new capability readers can use")
        ss.write_drop(s, "Fixed", "A defect no longer happens", run_id="iterate-2026-11-02-b")
        ctx = {"before": HISTORY, "messages": ["feat: new capability", "fix: a defect"], "layout": layout}
        driver = ReplayDriver()
        return Run(s, driver, release_flow(driver, s, autonomy), ctx)
    return run


def _check_s2(autonomy: str):
    def check(run: Run) -> None:
        s = run.scratch
        out = run.step("prepare").output
        oracle.check_ac04_version(out["version"], out["last_tag"], run.ctx["messages"])  # AC04: a new capability, 1.x
        assert out["version"] == "1.3.0"
        # truth table, standalone x autonomy x {version, preview, pr-merge}: the replay's steps and outputs are the cells
        assert out["version_question"] == ("asked" if autonomy == "guided" else "auto-accepted")  # SKILL.md:142-150
        assert out["version"] == out["suggested"]  # every autonomy keeps the suggestion
        after = (s.repo / "CHANGELOG.md").read_text(encoding="utf-8")
        oracle.check_ac06_placement(run.ctx["before"], after, "1.3.0")  # AC06 (a section above the 1.2.0 one, title intact)
        oracle.check_ac02_grouped(oracle.sections(after)[0][1], {"Added": ["A new capability readers can use"],
                                                                 "Fixed": ["A defect no longer happens"]})
        if run.ctx["layout"] == "drops":
            check_d23_event_committed(run)
        assert all(r.exit_code == 0 for r in run.results)
        names = [r.step for r in run.results]
        assert names.count("preview") == (1 if autonomy == "guided" else 0)
        merged = [p["state"] for p in s.gh_state()["prs"]]
        assert merged == (["open"] if autonomy == "guided" else ["merged"])
        assert (len(run.gh_calls("pr", "merge")) == 1) == (autonomy != "guided")
        assert s.git("rev-parse", "--abbrev-ref", "HEAD") == ("release/next" if autonomy == "guided" else "main")
        if autonomy != "guided":  # the tag is on origin's main once the PR is merged
            main = s.run(["git", "--git-dir", s.origin.as_posix(), "merge-base", "--is-ancestor", "v1.3.0", "main"])
            assert main.returncode == 0
            oracle.check_ac16_merge_line([c["argv"] for c in run.gh_calls("pr", "merge")], None, run.driver.state["pr_url"],
                                         s.gh_state()["prs"][0]["head_oid"])  # AC16: the host allows a merge commit, so that is how it merges
    return check


def _s16(kind: str):
    """AC16 (D116, unit U8b): a self-merging release when the host allows only a squash (``squash``), when the base moved first
    (``moved``: another PR landed on it) and when a commit reached the PR after the release was checked (``late``)."""
    def run(make_project, layout: str) -> Run:
        s = ss.ready_release(make_project, autonomy="autonomous")
        driver, ctx = ReplayDriver(), {}
        hook = ss.before_merge(s, ctx, settings=None if kind == "late" else ss.SQUASH_ONLY, moved=kind == "moved", late=kind == "late")
        return Run(s, driver, release_flow(driver, s, "autonomous", skip=("push-tags",), release_page=False, before={"merge-pr": hook}), ctx)
    return run


def _check_s16(kind: str):
    def check(run: Run) -> None:
        s, merges, prs = run.scratch, [c["argv"] for c in run.gh_calls("pr", "merge")], run.scratch.gh_state()["prs"]
        if kind == "squash":
            assert all(r.exit_code == 0 for r in run.results), [(r.step, r.exit_code) for r in run.results]
            oracle.check_ac16_merge_line(merges, ss.SQUASH_ONLY, run.driver.state["pr_url"], run.ctx["head"])
            main = s.run(["git", "--git-dir", s.origin.as_posix(), "rev-parse", "main", "main^{tree}"]).stdout.split()
            assert prs[0]["state"] == "merged" and main[1] == s.git("rev-parse", f"{run.ctx['head']}^{{tree}}")  # the squash carries the release's tree
            return
        assert [r.step for r in run.results][-1] == "merge-pr" and run.results[-1].exit_code != 0, [(r.step, r.exit_code) for r in run.results]
        oracle.check_ac16_nothing_merged(merges, [p["state"] for p in prs])
        main = s.run(["git", "--git-dir", s.origin.as_posix(), "rev-parse", "main"]).stdout.strip()
        assert main == (run.ctx["foreign"] if kind == "moved" else s.git("rev-parse", "origin/main"))  # nothing of the release is on origin's main
    return check


SHRUNK = ".shipwright/compliance/change-history.md"


def _s20(make_project, layout: str) -> Run:
    """AC17: the committed change history is far larger than what the project's history regenerates."""
    s = ss.ready_release(make_project)
    ss.commit(s, SHRUNK, "# Change history\n\n" + "| old | row |\n" * 4000, "chore: a long committed history")
    driver = ReplayDriver()
    version = driver.run_step("prepare", s).output["version"]
    results = [driver.run_step(step, s, **params) for step, params in (
        ("aggregate", {"version": version}), ("fold-events", {}), ("sync", {"version": version}), ("evidence", {"version": version}),
        ("evidence", {"version": version, "allow_shrink": (SHRUNK,)}), ("commit-and-tag", {"version": version}))]
    return Run(s, driver, results, {"version": version})


def _check_s20(run: Run) -> None:
    refused, approved = run.step("evidence").output, run.step("evidence", 1).output
    oracle.check_ac17_approved_shrink(SHRUNK, refused, approved, f"v{run.ctx['version']}" in run.scratch.git("tag").split())


def _s21(make_project, layout: str) -> Run:
    """AC18: a project whose ignore file does not name the lock sidecars."""
    s = ss.ready_release(make_project)
    ignored = [line for line in (s.repo / ".gitignore").read_text(encoding="utf-8").splitlines() if line not in ss.ROOT_LOCKS]
    ss.commit(s, ".gitignore", "\n".join(ignored) + "\n", "chore: lock files are not ignored here")
    driver = ReplayDriver()
    return Run(s, driver, release_flow(driver, s, close=True))


def _check_s21(run: Run) -> None:
    s = run.scratch
    seen = [line[3:] for line in s.git("status", "--porcelain", "-uall").splitlines() if line.startswith("?? ") and line.endswith(".lock")]
    oracle.check_ac18_own_locks({name: (s.repo / name).read_text(encoding="utf-8") for name in seen},
                                [(r.step, r.exit_code) for r in run.results], "v1.3.0" in s.git("tag").split())


SCENARIOS = {
    "S20": Scenario("S20", ("legacy",), _s20, _check_s20, acs=("FR-01.09/AC17",)),
    "S21": Scenario("S21", ("legacy",), _s21, _check_s21, acs=("FR-01.09/AC18",)),
    "S1": Scenario("S1", ("legacy", "drops"), _s1, _check_s1, acs=("FR-01.09/AC01", "FR-01.09/AC04")),
    "S1d": Scenario("S1d", ("legacy",), _s1d, _check_s1d, acs=("FR-01.09/AC01",)),
    "S1t": Scenario("S1t", ("legacy",), _s1t, _check_s1t, acs=("FR-01.09/AC01",)),
    "S2s": Scenario("S2s", ("legacy",), _s16("squash"), _check_s16("squash"), acs=("FR-01.09/AC16",)),
    "S2m": Scenario("S2m", ("legacy",), _s16("moved"), _check_s16("moved"), acs=("FR-01.09/AC16",)),
    "S2h": Scenario("S2h", ("legacy",), _s16("late"), _check_s16("late"), acs=("FR-01.09/AC16",)),
    "S2g": Scenario("S2g", ("legacy", "drops"), _s2("guided"), _check_s2("guided"),
                     acs=("FR-01.09/AC02", "FR-01.09/AC04", "FR-01.09/AC06")),
    "S2a": Scenario("S2a", ("legacy", "drops"), _s2("autonomous"), _check_s2("autonomous"),
                     acs=("FR-01.09/AC02", "FR-01.09/AC04", "FR-01.09/AC06", "FR-01.09/AC16")),
    "S2u": Scenario("S2u", ("legacy", "drops"), _s2("unattended"), _check_s2("unattended"),
                     acs=("FR-01.09/AC02", "FR-01.09/AC04", "FR-01.09/AC06", "FR-01.09/AC16")),
}
