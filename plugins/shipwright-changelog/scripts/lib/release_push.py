"""``release.py push-tag``: the decision before the tag push of Step 7 (unit P5). It never runs ``git push``.

The push stays one literal line in ``SKILL.md`` (BRIEF section 2, programme P4: outward commands are never moved behind a generic CLI), so
the release guard hook (``scripts/hooks/release_guard.py``) sees it. This call reads the run state and answers which line to run, or why none:

- ``status: "ok"`` with ``argv`` and ``line``: F1a. From a feature branch only the tag goes out (``git push origin refs/tags/vX``); on the
  trunk the trunk and exactly this tag go out together and all-or-nothing (``git push --atomic origin main refs/tags/vX``).
- ``status: "waiting_for_merge"`` (exit 1): F1b. A release from a feature branch pushes only once the PR is merged: a hand-invoked one
  (``mode: standalone``) and, since unit U6 (D113(7)), a driven one (``mode: pipeline``), which never merges its PR and ends its phase
  waiting until a person has merged it.
- ``status: "refused"`` (exit 1) with a ``reason``: no recorded release, no recorded event, a tag that names another commit, a trunk that moved
  by more than the event commit (the hook's rule, ``release_descent``), a PR closed without a merge, a merge state that could not be read,
  or a ``gh`` test seam that is set but unusable (``gh_unavailable``, U7: never read as "not merged yet").

A PR closed without a merge marks a driven run's state ``pr_closed_unmerged`` (U6); a later push-tag that finds the PR ``OPEN`` or
``MERGED`` again (a person reopened it) clears the mark (U7). Every ``detail`` is redacted like the commands (a URL's user:token).

After a merge commit the release commit is on the base and the tag stays on it, as before. After a squash or rebase merge it is not:
``release_publish`` then proves the PR's merge commit (D110 part 2, unit U3), writes the proof into the release record and moves the
local tag onto it, or stops with ``foreign_commits_on_base`` (D112) and writes nothing. **push-tag writes since unit U3**, only there.
A re-run gives the same answer: a tag already moved onto the proven merge commit is the release's.

The same ``release_verify.waits_for_merge`` answers "does this release wait" for the closing verify.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.append(str(Path(__file__).resolve().parents[1] / "hooks"))  # appended: never shadow a module of the caller
import release_descent  # noqa: E402  (stdlib-only, shared with the release guard hook)

import release_merge_proof  # noqa: E402

from . import release_commit, release_event, release_paths, release_publish, release_runstate, release_verify  # noqa: E402
from .release_runner import Recorder  # noqa: E402


def push_tag(rec: Recorder, plugin_root: Path, *, version: str) -> tuple[int, dict[str, Any]]:
    root, tag = rec.cwd, f"v{version}"
    state, record = release_runstate.stored(root, version) or {}, release_commit.read_state(root) or {}
    out: dict[str, Any] = {"version": version, "tag": tag}

    def answer(status: str, code: int, **more: Any) -> tuple[int, dict[str, Any]]:
        release_publish.redact(rec)  # the push URL on_base and publish read may carry a user and token: never in the answer
        if isinstance(more.get("detail"), str):  # a git error quoted in a detail can carry the same URL (U7)
            more["detail"] = release_publish.USERINFO.sub("***@", more["detail"])
        return code, {**out, **more, "status": status, "commands": rec.as_json()}

    def refuse(reason: str, **more: Any) -> tuple[int, dict[str, Any]]:
        return answer("refused", 1, reason=reason, **more)

    commit, branch = record.get("commit"), state.get("branch")
    if record.get("version") != version or not commit:  # no release was cut: there is no tag to push
        return refuse("release_not_committed")
    if not branch:  # record-event keeps the branch kind: a release whose event was never recorded would leave it out of the PR
        return refuse("event_not_recorded")
    if state.get("mode") not in ("pipeline", "standalone"):  # a rebuilt or damaged state must not read as a driven run (close-phase refuses it too)
        return refuse("run_state_missing")
    on_trunk = bool(state.get("on_trunk"))
    if on_trunk and branch not in release_event.trunks(state):  # read from disk: never put an unchecked name into a push line
        return refuse("branch_not_a_trunk")
    out.update(branch=branch, on_trunk=on_trunk)
    named = rec.run("push-tag-commit", ["git", "rev-parse", "--verify", "-q", f"refs/tags/{tag}^{{commit}}"]).stdout.strip()
    moved = not on_trunk and release_verify.waits_for_merge(state) and bool(named) and named == release_merge_proof.claimed(record)
    if named != commit and not moved:  # a tag moved since commit-and-tag publishes another commit (U3: unless it is the recorded merge commit)
        return refuse("tag_not_the_release_commit", tag_commit=named)
    if on_trunk:
        if rec.run("push-head", ["git", "rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip() != branch:  # the rule below reads HEAD, the push sends the branch
            return refuse("head_not_on_branch")

        def git(*args: str) -> tuple[int, str]:
            done = rec.run("push-git", ["git", *args])
            return done.exit, done.stdout

        if not release_descent.is_the_release(git, commit, rec.run("push-tip", ["git", "rev-parse", "HEAD"]).stdout.strip()):
            return refuse("head_moved_since_release")
        argv = ["git", "push", "--atomic", "origin", branch, f"refs/tags/{tag}"]
    else:
        argv = ["git", "push", "origin", f"refs/tags/{tag}"]
        if release_verify.waits_for_merge(state):
            reached, base, detail = release_verify.on_base(rec, state, commit)
            if reached is None:
                return refuse("merge_state_unknown", base=base, detail=detail)
            if reached and moved:  # the release commit reached the base after the tag was moved: no rule says which to tag
                return refuse("tag_not_the_release_commit", tag_commit=named)
            if not reached:
                try:
                    view = _pr_view(rec, plugin_root, state)
                except release_paths.GhUnavailable as exc:  # U7: an unusable seam is no "not merged yet"
                    return refuse("gh_unavailable", base=base, detail=f"{exc}; nothing is pushed")
                pr_state = str(view.get("state") or "")
                if pr_state in ("OPEN", "MERGED") and state.get("pr_closed_unmerged"):  # U7: reopened by a person: no longer abandoned
                    state = release_runstate.patch(root, version, pr_closed_unmerged=False)
                if pr_state == "MERGED":  # a squash or rebase merge: prove the merge commit, or stop (D110 part 2, D112)
                    reason, more = release_publish.publish(rec, record, tag=tag, base_branch=base, view=view)
                    if reason != "ok":
                        return refuse(reason, base=base, **more)
                    return answer("ok", 0, argv=argv, line=" ".join(argv), base=base, **more)
                if pr_state == "CLOSED":  # closed without a merge: it will not get merged by waiting
                    if state.get("mode") == "pipeline":  # U6: a driven prepare stops on it until a person cleans the release up
                        release_runstate.patch(root, version, waiting_for_merge=False, pr_closed_unmerged=True)
                    return refuse("pr_closed_unmerged", base=base, detail="the PR was closed without being merged; nothing is pushed. "
                                  f"To give up this release, {release_runstate.cleanup_steps(root, version, commit, branch)}, then start a new release")
                if not pr_state and state.get("mode") == "pipeline":  # U6: unread is not open; a wait would hold a merged release
                    return refuse("merge_state_unknown", base=base, detail="the PR state could not be read from the host: run push-tag again")
                _mark_waiting(root, version, state, True)  # U6: set before close-phase, so a pass that stops here still resumes
                return answer("waiting_for_merge", 1, reason="waiting_for_merge", base=base, detail="the PR is not merged yet; merge it while the branch is up to date with the base, then run this again")
    return answer("ok", 0, argv=argv, line=" ".join(argv))


def _mark_waiting(root: Path, version: str, state: dict[str, Any], waiting: bool) -> None:
    """A driven run's resume marker (``release_resume``): set while its PR is open."""
    if state.get("mode") == "pipeline" and bool(state.get("waiting_for_merge")) != waiting:
        release_runstate.patch(root, version, waiting_for_merge=waiting)


def _pr_view(rec: Recorder, plugin_root: Path, state: dict[str, Any]) -> dict[str, Any]:
    """``gh pr view``: the release PR's ``state`` (``MERGED`` in any way, ``CLOSED``, ``OPEN``), its head at the merge and its merge
    commit. Unknown, unreadable or no PR URL is ``{}``."""
    url = state.get("pr_url")
    argv = release_paths.gh(plugin_root, "pr", "view", url, "--json", "state,mergeCommit,headRefOid,baseRefName") if url else None
    if not argv:
        return {}
    done = rec.run("push-pr-view", argv)
    try:
        found = json.loads(done.stdout)
    except ValueError:
        return {}
    return found if done.exit == 0 and isinstance(found, dict) else {}
