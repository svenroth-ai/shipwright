"""A driven release dispatched again while it waits for its PR merge (unit U6, D113(7)): ``prepare`` answers ``resume``.

A driven (pipeline) release from a feature branch ends its first pass with ``close-phase --release-status waiting``, which marks the
run state ``waiting_for_merge`` (``release_close``). The master holds the phase until a person merges the PR and Resume dispatches it
again. That second dispatch starts at ``prepare`` like any other; on a marked state ``prepare`` answers ``resume`` before the setup
script runs, so no second version, PR or tag is made: the phase goes straight to ``push-tag``, which asks the host whether the PR is
merged (``waiting_for_merge`` again while it is open, ``pr_closed_unmerged`` when it was closed, the proof after a squash).

The marker is a resume-only state: when the release it names is not whole (no release record for its version, no local tag, no PR
or branch, or a trunk release) ``prepare`` stops with ``waiting_release_incomplete`` and names what is missing; it never falls
through to a fresh release. Only a dispatched run resumes; a hand-invoked ``prepare`` is not changed by the marker. The marker
belongs to the run that started the release (its ``run_id``, the master's ``SHIPWRIGHT_RUN_ID``): a dispatch of another run stops
with ``waiting_release_other_run`` and never adopts it (a run ended as failed while waiting leaves the release to a person).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from . import release_commit, release_paths, release_runstate
from .release_runner import Recorder


def check(rec: Recorder, mode: str, plugin_root: Path) -> tuple[int, dict[str, Any]] | None:
    """``None``: no waiting driven release here, ``prepare`` goes on. Else the answer: ``resume`` (exit 0) or a stop (exit 1)."""
    root = rec.cwd
    state = release_runstate.load(root)
    if mode != "pipeline" or not state or not state.get("waiting_for_merge"):
        return None
    version = state["version"]
    record = release_commit.read_state(root) or {}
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
    env_id = os.environ.get("SHIPWRIGHT_RUN_ID")  # the master's run id; the waiting close-phase recorded the owner from it.
    # Unset (a prepare called without the export): the marker's owner cannot be compared and the release resumes.
    if env_id and release_runstate.SAFE_ID.fullmatch(env_id) and env_id != state.get("run_id"):  # the rule `resolve` stored it by
        return 1, {"status": "stop", "reason": "waiting_release_other_run", **facts, "owner_run_id": state.get("run_id"),
                   "message": f"release v{version} of run {state.get('run_id')} waits for the merge of {state.get('pr_url')}: "
                              "resume that run, or end the release by hand (close the PR, delete the local tag "
                              f"v{version} and the run state {release_runstate.state_path(root).as_posix()}); nothing was started",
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
