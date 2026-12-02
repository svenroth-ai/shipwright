"""The trunk is current before a release is cut on it (unit U11, item 1, FINDINGS D170).

A release cut on the trunk releases the commits the local trunk holds. A local trunk that is behind its origin would release
only part of the range, and say nothing: a real session released 17 of 28 commits that way. ``prepare`` therefore fetches the
trunk first and stops, changing nothing in the work tree, when the local branch lacks commits origin already has.

Only a release cut ON the trunk is judged: a release branch carries its own history, and what landed on the base after it was cut
is the merge-time question ``push-tag`` and ``merge-ready`` answer (U3, U4). A fetch that cannot run (no origin, offline) is no
stop for a project with NO origin (a legitimate project; the answer is a notice, the range is then not verified). A project whose origin has no such branch gets a notice too (nothing it holds can be missing). A project that HAS an origin
and cannot reach it (offline, no login, timeout) stops too (``trunk_fetch_failed``; a comparison that fails after a good fetch: ``trunk_compare_failed``): proceeding there would bring the partial range back.
"""

from __future__ import annotations

from typing import Any

from . import release_event, release_publish
from .release_runner import Recorder

FETCH_TIMEOUT = 120  # seconds; a fetch that hangs stops the release like one that fails (trunk_fetch_failed)


def check(rec: Recorder, trunk: str) -> tuple[dict[str, Any] | None, list[str]]:
    """``(stop, notices)`` for a release cut on ``trunk`` (the branch the release is on: develop is judged against origin/develop, never against the default branch). ``stop`` is the facts of the refusal (``reason`` included), else ``None``."""
    has_origin = rec.run("trunk-remote", ["git", "remote", "get-url", "origin"])
    rec.scrub_last("", "")  # only the exit code is needed: the URL (credentials included) never reaches the JSON answer
    if has_origin.exit != 0:  # no origin configured: nothing to be behind
        return None, ["Notice: this project has no origin remote, so the release range was not checked against one"]
    start = len(rec.results)
    fetched = rec.run("trunk-fetch", ["git", "-c", "credential.interactive=never", "fetch", "--quiet", "--no-tags", "origin",
                                      f"+refs/heads/{trunk}:refs/remotes/origin/{trunk}"], env=release_event.LOOKUP_ENV, timeout=FETCH_TIMEOUT)
    release_publish.redact(rec, start)  # the remote's URL can carry a user and token: never in the answer
    if fetched.exit != 0:
        start = len(rec.results)
        listed = rec.run("trunk-on-origin", ["git", "-c", "credential.interactive=never", "ls-remote", "--exit-code", "--heads", "origin", f"refs/heads/{trunk}"],
                         env=release_event.LOOKUP_ENV, timeout=release_event.LOOKUP_TIMEOUT)
        rec.scrub_last("", "")
        release_publish.redact(rec, start)
        if listed.exit == 2:  # origin answers and has no such branch (a new remote, a local-only develop): nothing it holds can be missing
            return None, [f"Notice: origin has no {trunk} branch, so the release range was not checked against one"]
        advice = ("origin answered but the local fetch failed (see the fetch error), so fix the local repository" if listed.exit == 0
                  else "Make origin reachable")
        return {"trunk": trunk, "fetch_exit": fetched.exit, "reason": "trunk_fetch_failed",
                "message": f"origin/{trunk} could not be fetched (exit {fetched.exit}), so it is not known whether the local {trunk} holds every commit origin has: "
                           f"a release now could cover only part of the range. Nothing in the work tree or its branches was changed. {advice}, then run prepare again."}, []
    counts = rec.run("trunk-ahead-behind", ["git", "rev-list", "--left-right", "--count", f"HEAD...refs/remotes/origin/{trunk}"])
    words = counts.stdout.split()
    if counts.exit != 0 or len(words) != 2 or not all(w.isdigit() for w in words):
        return {"trunk": trunk, "reason": "trunk_compare_failed",
                "message": f"the local {trunk} could not be compared with origin/{trunk} after the fetch, so it is not known whether a release would cover the whole range. "
                           "Nothing in the work tree or its branches was changed. Check the repository (git status, git rev-list), then run prepare again."}, []
    ahead, behind = int(words[0]), int(words[1])
    if behind == 0:
        return None, []
    kind = "has diverged from" if ahead else "is behind"
    return {"trunk": trunk, "behind": behind, "ahead": ahead, "reason": "trunk_behind_origin",
            "message": f"the local {trunk} {kind} origin/{trunk}: origin has {behind} commit(s) it does not hold, so a release cut now would leave them out "
                       f"of the range. Nothing in the work tree or its branches was changed (origin/{trunk} was refreshed). "
                       + (f"Reconcile the branch with origin/{trunk} (rebase or merge it), then run prepare again."
                          if ahead else f"Bring it up to date (git pull --ff-only origin {trunk}), then run prepare again.")}, []
