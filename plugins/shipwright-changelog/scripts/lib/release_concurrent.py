"""A hand release does not start on top of an automatic one (unit U9, Q3).

``release.py prepare`` started by hand (``mode: standalone``) asks the stored run state first.
When that state belongs to a release a pipeline run or an autonomous run started and that release is still going, ``prepare`` stops
with ``automatic_release_in_progress`` (exit 1) and changes nothing: it names the version, branch, run, PR and start time. A person who
knows better (the other run is dead) passes ``--take-over-release``: ``prepare`` goes on and records ``took_over`` in the new run state.

Still going means: the state is not ended (``release_ended``: ``closed``, set by a ``close-phase`` that passed and did not wait, or
``cancelled``, set by ``cancel``), and either it waits for its PR merge (``waiting_for_merge``) or its PR was closed unmerged
(``pr_closed_unmerged``) at any age (a person ends those by hand), or it was started less than ``MAX_AGE_HOURS`` ago, the age after
which ``release_runstate.resolve`` calls an unfinished state abandoned. A hand release never blocks a hand re-run, and a driven dispatch
is not asked (it has ``release_resume``).
A standalone asker that passed ``--autonomous`` is let through only over a standalone state that is ITS OWN release: the same branch
(a detached checkout is on none), and the same version when the call names one (D151, D176). The flag is a per-call switch any caller can type, so it is no way past
another release: any other running release is refused, and only ``--take-over-release`` (recorded as ``took_over``) overrides it.
A pipeline release is never open to a standalone asker. The guard reads this checkout's run state and is no lock: best-effort,
same checkout only (D150).
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from . import release_runstate
from .release_runner import Recorder

OVERRIDE_FLAG = "--take-over-release"
CARRIED = ("consumed_drops", "tree_before", "evidence_pathspec", "manifest_pathspec", "events_pathspec", "routing_paths")  # facts about the working tree, not about who owns the release
AUTONOMOUS = ("autonomous", "unattended")  # the same two values release_gates / release_verify read


def carry(old: dict[str, Any] | None, new: dict[str, Any], *, version: str, tag_exists: bool, released: bool) -> None:
    """A take-over of the SAME unfinished version (no tag yet) starts a new release but keeps what the dead one already did to the
    working tree (the drops its aggregate consumed, the dirt it started from, the pathspecs sync kept) and, once the section is
    written, its date: re-running that version is the documented recovery, and losing them would leave deletions out of the commit."""
    if not old or old.get("version") != version or tag_exists:
        return
    new.update({k: old[k] for k in CARRIED if k in old})
    if released and old.get("release_date"):
        new["release_date"] = old["release_date"]


def automatic(state: dict[str, Any]) -> bool:
    """A pipeline run or an autonomous run started this release."""
    return state.get("mode") == "pipeline" or state.get("autonomy") in AUTONOMOUS


def in_progress(state: dict[str, Any], now: datetime) -> str | None:
    """Why ``state`` still counts as a running automatic release (``waiting_for_merge``, ``pr_closed_unmerged``, ``running``), else ``None``."""
    if not automatic(state) or state.get("release_ended"):
        return None
    if state.get("pr_closed_unmerged"):
        return "pr_closed_unmerged"
    if state.get("waiting_for_merge"):
        return "waiting_for_merge"
    return "running" if release_runstate.fresh(state, now) else None


def _describe(state: dict[str, Any], why: str, root: Path) -> str:
    who = "a pipeline run" if state.get("mode") == "pipeline" else "an autonomous run"
    pr = state.get("pr_url")
    where = f" on the branch {state.get('branch') or state.get('prepare_branch') or '(not recorded)'}" + (f", PR {pr}" if pr else "")
    phase = {"waiting_for_merge": "it waits for the merge of its PR",
             "pr_closed_unmerged": "its PR was closed without a merge, and the release is still in this checkout (if it was finished by hand, the mark is stale: delete the run state)",
             "running": "it has not finished"}[why]
    return (f"release v{state['version']} (run {state['run_id']}, started {state.get('created_at', 'at an unknown time')}) of {who}{where}: "
            f"{phase}. Nothing was started. Let that run finish, or end it by hand "
            f"(delete the run state {release_runstate.state_path(root).as_posix()}), or pass {OVERRIDE_FLAG} to start this hand release "
            "over it. That is an operator's decision, never an agent's: the other release's run state is replaced, so it will not resume "
            "and its tag will not be pushed by it (its PR stays as it is), and the take-over is recorded in the new state")


def _own_rerun(rec: Recorder, state: dict[str, Any], version: str | None) -> bool:
    """The asker re-runs ITS OWN standalone release: the run state is a standalone one on the branch this checkout is on, and the version
    the call names (if any) is the state's. A detached checkout is on no branch: git answers ``HEAD`` there, and commit-and-tag stores that
    same word, so ``HEAD`` (or no answer, or a failed call) never matches (D181)."""
    if state.get("mode") != "standalone" or (version and version != state.get("version")):
        return False
    ran = rec.run("branch-now", ["git", "rev-parse", "--abbrev-ref", "HEAD"])
    now = ran.stdout.strip()
    return ran.exit == 0 and now not in ("", "HEAD") and now == (state.get("branch") or state.get("prepare_branch"))


def check(rec: Recorder, mode: str, autonomy: str | None, override: bool,
          now: datetime, version: str | None = None) -> tuple[tuple[int, dict[str, Any]] | None, dict[str, Any] | None]:
    """``(stop, took_over)``: ``stop`` is the refusal ``prepare`` returns, else ``None``; ``took_over`` is the record to store when the
    override went past a running automatic release. Neither for a driven dispatch, no running release, or a call with its own ``--autonomous``
    that re-runs its own standalone release (``_own_rerun``: same branch, same version when named); every other running release is refused."""
    if mode != "standalone":
        return None, None
    root = rec.cwd
    state = release_runstate.load(root)
    why = in_progress(state, now) if state else None
    if not state or not why:
        return None, None
    if autonomy in AUTONOMOUS and _own_rerun(rec, state, version):  # an autonomous run re-running its own release (the call's own --autonomous)
        return None, None
    facts = {"mode": mode, "version": state["version"], "branch": state.get("branch") or state.get("prepare_branch"), "pr_url": state.get("pr_url"),
             "running_run_id": state["run_id"], "started_at": state.get("created_at"), "running": why, "override_flag": OVERRIDE_FLAG}
    if not override:
        return (1, {"status": "stop", "reason": "automatic_release_in_progress", **facts,
                    "message": "an automatic release is in progress: " + _describe(state, why, root), "commands": rec.as_json()}), None
    return None, {"version": state["version"], "run_id": state["run_id"], "running": why, "mode": state.get("mode"),
                  "started_at": state.get("created_at"), "at": now.isoformat(timespec="seconds"),
                  "branch": state.get("branch") or state.get("prepare_branch"), "pr_url": state.get("pr_url")}
