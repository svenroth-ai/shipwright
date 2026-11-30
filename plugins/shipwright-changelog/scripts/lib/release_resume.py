"""A driven release dispatched again while it waits for its PR merge (unit U6, D113(7)): ``prepare`` answers ``resume``.

A driven (pipeline) release from a feature branch ends its first pass with ``close-phase --release-status waiting``, which marks the
run state ``waiting_for_merge`` (``release_close``). The master holds the phase until a person merges the PR and Resume dispatches it
again. That second dispatch starts at ``prepare`` like any other; on a marked state ``prepare`` answers ``resume`` before the setup
script runs, so no second version, PR or tag is made: the phase goes straight to ``push-tag``, which asks the host whether the PR is
merged (``waiting_for_merge`` again while it is open, ``pr_closed_unmerged`` when it was closed, the proof after a squash).

The marker is a resume-only state: when the release it names is not whole (no release record for its version, no local tag, no PR
or branch, or a trunk release) ``prepare`` stops with ``waiting_release_incomplete`` and names what is missing; it never falls
through to a fresh release. Only a dispatched run resumes; a hand-invoked ``prepare`` is not changed by the marker. The marker
belongs to the run that started the release: ``prepare`` stores the dispatch context's ``runId`` as the state's ``run_id`` from
the first pass on (the documented flow exports no run id for ``prepare``); a dispatch of another run stops with
``waiting_release_other_run`` and never adopts it (a run ended as failed while waiting leaves the release to a person).

A PR closed without a merge leaves ``pr_closed_unmerged`` on the state (``release_push``): the release commit, its CHANGELOG section
and the local tag are still there, so a driven ``prepare`` stops with ``abandoned_release_needs_cleanup`` and names them instead of
starting a new release on top of them; it starts again once a person deleted the tag, took the commit off and deleted the run state.
U7: the mark stands down when origin already holds ``v<version>`` on the release commit (or its proven merge commit): a person
reopened the PR, merged it and finished the release by hand. Asked at the push URL of ``origin``, without a prompt and with a timeout, and
only while the mark is set; a tag on another commit, or a lookup that fails, keeps the stop. push-tag (PR ``OPEN`` or ``MERGED``)
and a successful close-phase clear the mark too.

A driven dispatch that names no run (no ``runId`` in its context, no ``SHIPWRIGHT_RUN_ID``) cannot be checked against the owner of a
waiting release: it stops with ``waiting_release_owner_unknown`` instead of resuming (U7). The three stop messages name the same
hand cleanup (``release_runstate.cleanup_steps``).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

sys.path.append(str(Path(__file__).resolve().parents[1] / "hooks"))  # appended: never shadow a module of the caller
import release_descent  # noqa: E402  (stdlib-only: NO_PROMPT)
import release_merge_proof  # noqa: E402  (stdlib-only: the proven merge commit)

from . import release_commit, release_paths, release_publish, release_runstate, release_verify  # noqa: E402
from .release_runner import Recorder


def check(rec: Recorder, mode: str, plugin_root: Path, run_id: str | None = None) -> tuple[int, dict[str, Any]] | None:
    """``None``: no waiting driven release here, ``prepare`` goes on. Else the answer: ``resume`` (exit 0) or a stop (exit 1).
    ``run_id``: the dispatch context's ``runId``, the run asking."""
    root = rec.cwd
    state = release_runstate.load(root)
    if mode != "pipeline" or not state:
        return None
    version = state["version"]
    record = release_commit.read_state(root) or {}
    commit = record.get("commit") if record.get("version") == version else None
    cleanup = release_runstate.cleanup_steps(root, version, commit, state.get("branch"))
    if state.get("pr_closed_unmerged") and _released_on_origin(rec, version, record if commit else {}, state):
        state = release_runstate.patch(root, version, pr_closed_unmerged=False)  # finished by hand: no longer abandoned (U7)
    if state.get("pr_closed_unmerged"):  # the abandoned release is still in the checkout: never stack a new one on it
        return 1, {"status": "stop", "reason": "abandoned_release_needs_cleanup", "mode": mode, "version": version,
                   "pr_url": state.get("pr_url"), "message": f"the PR {state.get('pr_url')} of release v{version} was closed without "
                   f"a merge, and its release is still here. Nothing was started: {cleanup} to start a new release",
                   "commands": rec.as_json()}
    if not state.get("waiting_for_merge"):
        return None
    tag = rec.run("resume-tag", ["git", "rev-parse", "--verify", "-q", f"refs/tags/v{version}^{{commit}}"]).stdout.strip()
    missing = [name for name, ok in (("a driven run's state", state.get("mode") == "pipeline"),
                                     ("a feature branch", not state.get("on_trunk") and bool(state.get("branch"))),
                                     ("the PR link", bool(state.get("pr_url"))),
                                     ("the release record", record.get("version") == version and bool(record.get("commit"))),
                                     (f"the local tag v{version}", bool(tag))) if not ok]
    facts = {"mode": mode, "version": version, "branch": state.get("branch"), "pr_url": state.get("pr_url")}
    if missing:
        return 1, {"status": "stop", "reason": "waiting_release_incomplete", **facts, "missing": missing,
                   "message": f"the run state says release v{version} waits for its PR merge, but {', '.join(missing)} "
                              "is missing: nothing was started; reconcile the release by hand, or delete the run state "
                              f"{release_runstate.state_path(root).as_posix()} to start a new release", "commands": rec.as_json()}
    asking = run_id if run_id and release_runstate.SAFE_ID.fullmatch(run_id) else os.environ.get("SHIPWRIGHT_RUN_ID")
    # the context's runId, stored by `resolve` on the first pass; the variable only when a context names none
    if not (asking and release_runstate.SAFE_ID.fullmatch(asking)):  # U7: an unnamed dispatch cannot be checked against the owner
        return 1, {"status": "stop", "reason": "waiting_release_owner_unknown", **facts, "owner_run_id": state.get("run_id"),
                   "message": f"release v{version} of run {state.get('run_id')} waits for the merge of {state.get('pr_url')}, but this "
                              "dispatch names no run (no runId in its phase context, no SHIPWRIGHT_RUN_ID): resume the run that owns it, "
                              f"or end the release by hand (close the PR, {cleanup}); nothing was started", "commands": rec.as_json()}
    if asking != state.get("run_id"):
        return 1, {"status": "stop", "reason": "waiting_release_other_run", **facts, "owner_run_id": state.get("run_id"),
                   "message": f"release v{version} of run {state.get('run_id')} waits for the merge of {state.get('pr_url')}: "
                              f"resume that run, or end the release by hand (close the PR, {cleanup}); nothing was started",
                   "commands": rec.as_json()}
    notice = f"Release v{version} waits for the merge of {state['pr_url']}: resuming at push-tag (nothing before it runs again)"
    shared = release_paths.shared_root(plugin_root)
    return 0, {"status": "resume", "reason": "waits_for_merge", **facts, "tag": f"v{version}", "on_trunk": False,
               "trunk": state.get("trunk"), "notices": [notice],
               "release": {"date": state["release_date"], "run_id": state["run_id"], "reused": True,
                           "state_file": str(release_runstate.state_path(root))},
               "paths": {"plugin_root": str(plugin_root), "shared_root": str(shared),  # Step 7's release page needs them
                         "orchestrator": str(release_paths.orchestrator_path(plugin_root) or "")},
               "commands": rec.as_json()}


def _released_on_origin(rec: Recorder, version: str, record: dict[str, Any], state: dict[str, Any]) -> bool:
    """``origin`` holds ``v<version>`` on the recorded release commit or its proven merge commit (asked at the push URL, where a tag
    push goes, as the closing verify asks; no prompt, a timeout, the URL's user:token redacted from the answer). Unknown (no record, a
    failed lookup, another commit) is ``False``: the stop stands. A tag on origin is not a merge (doubt review, U7): the tagged commit
    must also be on origin's base branch, fetched as the closing verify fetches it."""
    if not record.get("commit"):
        return False
    tag, start = f"refs/tags/v{version}", len(rec.results)
    url = rec.run("resume-origin-url", ["git", "remote", "get-url", "--push", "origin"]).stdout.strip() or "origin"
    try:
        return _tagged_and_merged(rec, url, tag, record, state)
    finally:
        release_publish.redact(rec, start)


def _tagged_and_merged(rec: Recorder, url: str, tag: str, record: dict[str, Any], state: dict[str, Any]) -> bool:
    done = rec.run("resume-origin-tag", ["git", "-c", "credential.interactive=never", "ls-remote", "--tags", "--end-of-options", url, tag,
                                         f"{tag}^{{}}"], env=release_descent.NO_PROMPT, timeout=30)
    shas = {line.split()[1]: line.split()[0] for line in done.stdout.splitlines() if len(line.split()) == 2} if done.exit == 0 else {}
    pushed = shas.get(f"{tag}^{{}}") or shas.get(tag)
    if not pushed:
        return False

    def git(*args: str) -> tuple[int, str]:
        found = rec.run("resume-proof", ["git", *args])
        return found.exit, found.stdout

    if not (pushed == record["commit"] or (pushed == release_merge_proof.claimed(record) and release_merge_proof.proven(git, record) == pushed)):
        return False
    if release_verify.fetch_base(rec, state, prefix="resume")[1].exit != 0:
        return False
    return rec.run("resume-merged", ["git", "merge-base", "--is-ancestor", pushed, "FETCH_HEAD"]).exit == 0
