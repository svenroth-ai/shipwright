"""``release.py prepare``: the banner, the mode, setup and Steps 0-3 of ``SKILL.md`` in one call (second pass A1).

Every command is one the prose ran by hand, with the same flags, through the injected runner: ``get_phase_context.py``
(Step C), ``setup-changelog.py`` (Step D), ``resolve_gate_policy.py`` (A2: what each question asks), ``git_utils.py
parse-commits`` (Step 2). The code adds only what the prose left to the model: the answers to the questions
(``gates``, from the catalog), the upgrade-notes check (A3), and the facts later calls need (the run state: version, release
date, run id; A6 and F14). Exit codes are the tools' own where a tool refused (the mode check: 2, the setup script's usage
error), 0 for "nothing to release" (it is a result, not a failure).
"""

from __future__ import annotations

import json
from typing import Any

from pathlib import Path

from . import (release_cancel, release_concurrent, release_drift_sweep, release_event, release_gates, release_paths, release_resume, release_runstate,
               release_suite_gate, release_trunk_fresh, release_upgrade_notes, release_version)
from .release_runner import Recorder, uv_script

BANNER = """\
================================================================================
SHIPWRIGHT-CHANGELOG: Release Management
================================================================================
Analyzes git history, generates changelog, creates PR.

Usage: /shipwright-changelog | invoked by /shipwright-run (orchestrator)

Steps: analyze commits -> categorize -> generate entry -> confirm -> sync
manifests/evidence -> commit + tag -> publish GitHub Release -> optional PR
================================================================================"""
STANDALONE_NOTICE = "Running in standalone mode — pipeline state will not be updated."


def _json(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
    except ValueError:
        return {}
    return value if isinstance(value, dict) else {}


def _json_list(text: str) -> list[Any]:
    try:
        value = json.loads(text)
    except ValueError:
        return []
    return value if isinstance(value, list) else []


def _autonomy(shared: Path, project_root: Path, mode: str, autonomous: bool) -> str:
    """Whose switch this release runs under (unit U11, item 3). Autonomy belongs to a change, never to the project: a hand-invoked release
    is ``autonomous`` only when this call says ``--autonomous`` (default ``guided``: it asks before it merges), and a driven release takes the
    switch of the pipeline run that dispatched it, the one value of that run's own config. The project's setting is read for no other release."""
    if mode != "pipeline":
        return "autonomous" if autonomous else "guided"
    try:
        value = _json(release_paths.run_config_path(shared, project_root).read_text(encoding="utf-8-sig")).get("autonomy")
    except OSError:
        return "guided"
    return value if isinstance(value, str) and value else "guided"


def _stop(rec: Recorder, code: int, reason: str, **fields: Any) -> tuple[int, dict[str, Any]]:
    return code, {"status": "stop", "reason": reason, **fields, "commands": rec.as_json()}


def _version_of_interrupted_breaking_release(rec: Recorder, root: Path) -> str | None:
    """Q9: a re-run keeps the version of an unfinished release whose section was written from a marked drop. The real ``aggregate``
    consumed the drop the suggestion was counted from, so the suggestion alone would now fall back to a patch and start a second
    release on top of the written section. A finished release (tag exists) or one without a marked drop is not affected."""
    stored = release_runstate.load(root) or {}
    version = stored.get("version")
    if not isinstance(version, str) or not any(str(p).endswith(".breaking.md") for p in stored.get("consumed_drops") or []):
        return None
    if not release_upgrade_notes.released(root, version):
        return None
    return None if rec.run("tag-check", ["git", "rev-parse", "-q", "--verify", f"refs/tags/v{version}"]).exit == 0 else version


def prepare(rec: Recorder, plugin_root: Path, *, phase_task_id: str | None = None, version: str | None = None,
            take_over: bool = False, autonomous: bool = False, skip_release_suite: str | None = None, clock: release_runstate.Clock = release_runstate.utc_now) -> tuple[int, dict[str, Any]]:
    shared = release_paths.shared_root(plugin_root)
    root = rec.cwd
    ctx_args = ["--phase-task-id", phase_task_id] if phase_task_id else []
    ctx = rec.run("context", uv_script(shared / "scripts/tools/get_phase_context.py", *ctx_args, "--phase", "changelog",
                                       "--project-root", str(root)))
    context = _json(ctx.stdout)
    mode = context.get("mode", "")
    if ctx.exit != 0:  # `error`: a dispatch token that does not resolve. STOP, never continue as standalone
        return _stop(rec, ctx.exit, "mode_error", mode=mode)
    run_id = context.get("runId") if mode == "pipeline" and isinstance(context.get("runId"), str) else None  # U6: the owner of a driven release, stored from the first pass
    resumed = release_resume.check(rec, mode, plugin_root, run_id)  # U6: a driven release dispatched again while it waits for its PR merge
    if resumed:
        return resumed
    autonomy = _autonomy(shared, root, mode, autonomous)
    refused, took_over = release_concurrent.check(rec, mode, autonomy, take_over, clock(), version)  # U9 (Q3): a hand release never starts over a running automatic one
    if refused:
        return refused
    setup = rec.run("setup", uv_script(plugin_root / "scripts/checks/setup-changelog.py", "--plugin-root", str(plugin_root)))
    info = _json(setup.stdout)
    if setup.exit != 0 and not info:  # the script refused to run (Q7/D9: the never-built `--from` is no longer offered)
        return _stop(rec, setup.exit, "setup_refused", mode=mode)
    facts = {"mode": mode, "last_tag": info.get("last_tag"), "branch": info.get("branch"),
             "commits_since_tag": info.get("commits_since_tag"), "previous_tag_has_release": info.get("previous_tag_has_release")}
    base, source = release_event.trunk(rec)  # F5: the default branch, from the remote
    fresh_notices: list[str] = []
    if setup.exit == 0 and facts["branch"] in release_event.trunks({"trunk": base, "trunk_source": source}):  # U11 (D170): a release cut on a trunk that is behind origin is a partial range
        refused, fresh_notices = release_trunk_fresh.check(rec, facts["branch"])
        if refused:
            return _stop(rec, 1, refused.pop("reason"), **facts, **refused)
    if setup.exit != 0 or not info.get("has_unreleased"):
        return _stop(rec, setup.exit, "no_unreleased_changes", **facts, message="No unreleased changes")
    gate_run = rec.run("gates", uv_script(shared / "scripts/tools/resolve_gate_policy.py", "--phase", "changelog", "--list",
                                          "--project-root", str(root)))
    rows = _json(gate_run.stdout).get("gates")
    if gate_run.exit != 0 or not isinstance(rows, list):  # no catalog, no answers: never guess them
        return _stop(rec, gate_run.exit or 2, "gate_catalog_unavailable", **facts)
    last_tag = info.get("last_tag")
    parsed = rec.run("parse-commits", uv_script(plugin_root / "scripts/lib/git_utils.py", "parse-commits",
                                                "--since", last_tag or "", "--format", "json"))  # no tag: an empty --since (finding D4)
    if parsed.exit != 0:
        return _stop(rec, parsed.exit, "parse_commits_failed", **facts)
    chosen = version or _version_of_interrupted_breaking_release(rec, root) or info.get("suggested_version")
    if not chosen:
        return _stop(rec, 2, "no_version", **facts)
    try:
        chosen = release_version.normalize(chosen)  # the CLI already did; a library caller or the setup script may not
    except ValueError as bad:
        return _stop(rec, 2, "invalid_version", **facts, message=str(bad))
    merged = rec.run("tags-merged", ["git", "tag", "--merged", "HEAD"])  # D100: only this branch's history counts
    on_branch, odd = release_version.last_release_tag(merged.stdout.split("\n")) if merged.exit == 0 else (None, [])
    if release_version.not_above(chosen, on_branch):  # Q8/D16: a release goes up, never sideways or down
        return _stop(rec, 2, "version_not_above_last_tag", **facts, version=chosen, release_tag=on_branch,
                     message=f"version {chosen} is not higher than the last release tag on this branch, {on_branch}: choose a higher SemVer version "
                             "(a release that stopped after its tag is finished at Step 7, references/rerunning-a-release.md)")
    tag_exists = rec.run("tag-check", ["git", "rev-parse", "-q", "--verify", f"refs/tags/v{chosen}"]).exit == 0
    suite = release_suite_gate.run(rec, shared, root, skip_release_suite)  # U8c: a GATE (not information), before anything is written; None for a project without the suite
    stopped = release_suite_gate.refusal(suite)
    if stopped:
        return _stop(rec, 1, "release_suite_red", **facts, version=chosen, release_suite=suite, message=stopped)
    if suite and suite["status"] != "skipped":  # the suite ran for minutes: look again, a release may have started meanwhile
        refused, late = release_concurrent.check(rec, mode, autonomy, take_over, clock(), version)
        if refused:
            return refused
        took_over = took_over or late  # an override that finds a release started during the suite is recorded like the first one
    old = release_runstate.load(root) if took_over else None
    state = release_runstate.resolve(root, chosen, tag_exists=tag_exists, clock=clock, use_env_run_id=mode == "pipeline",
                                     released=release_upgrade_notes.released(root, chosen), run_id=run_id, reuse=not took_over)
    release_concurrent.carry(old, state, version=chosen, tag_exists=tag_exists, released=release_upgrade_notes.released(root, chosen))
    gates = release_gates.answers(rows, mode=mode, autonomy=autonomy)
    asks = gates["version"] == "ask" or gates["preview"] == "ask" or (  # F2: a preview that can still be cancelled writes nothing yet
        bool(context.get("requires_out_of_sequence_warning")) and gates["out_of_sequence"] == "ask")
    notes = release_upgrade_notes.check(rec, shared, last_tag, chosen, write=not asks)  # a question that can still end the release is open: write nothing yet (D-P3 review 1)
    if notes["status"] in ("action_drop_failed", "query_failed"):
        return _stop(rec, 1, "upgrade_note_drop_failed" if notes["status"] == "action_drop_failed" else "upgrade_notes_query_failed",
                     **facts, upgrade_notes=notes)
    state.setdefault("tree_before", release_runstate.tree_snapshot(root))  # the baseline close-phase's clean-tree check compares against
    state["drops_before"] = release_cancel.snapshot(root)  # what Cancel puts back (D84): taken anew on every prepare, so a re-run keeps the drops as they are now
    if took_over:  # U9: the override is part of the record
        state["took_over"] = took_over
    if suite:  # U8c: what the gate said, and a skip with its reason
        state["release_suite"] = {k: suite[k] for k in ("status", "detail", "failed", "minutes", "reason", "head", "dirty", "unbound") if k in suite}
    state.update(mode=mode, autonomy=autonomy, autonomy_source="pipeline" if mode == "pipeline" else ("flag" if autonomous else "default"), prepare_branch=facts["branch"], commits=len(_json_list(parsed.stdout)), trunk=base, trunk_source=source)  # facts the later steps read (the close summary, the verify)
    on_trunk = facts["branch"] in release_event.trunks(state)  # Step 7 branches on this: no head push and no PR on a trunk
    state["upgrade_pending"] = notes.get("pending", [])  # `aggregate` files them once the questions are answered
    release_runstate.save(root, state)
    drift = release_drift_sweep.run(rec, shared, root)  # U6c: read-only and advisory, after everything that can stop the release; its fault never does
    notices = [BANNER] + ([STANDALONE_NOTICE] if mode == "standalone" else []) + (
        [f"Notice: {last_tag} has no GitHub Release — see release-workflow.md"] if info.get("previous_tag_has_release") is False else []) + (
        [f"Notice: the tag(s) {', '.join(odd)} are no SemVer version, so {chosen} was not compared with them"] if odd else []) + (
        ["Notice: the tags reachable from HEAD could not be listed, so the version was not compared"] if merged.exit != 0 else []) + fresh_notices + (
        [f"Notice: {release_concurrent.OVERRIDE_FLAG}: release v{took_over['version']} of run {took_over['run_id']} ({took_over['running']}) was running; "
         "this hand release took over, and the take-over is recorded in the run state"] if took_over else []) + release_suite_gate.notices(suite) + release_drift_sweep.notices(drift)
    return 0, {
        "status": "ok", "version": chosen, "suggested": info.get("suggested_version"), "version_reason": info.get("version_reason"),
        **facts, "trunk": base, "trunk_source": source, "on_trunk": on_trunk, "gates": gates,
        "out_of_sequence_warning": bool(context.get("requires_out_of_sequence_warning")),
        "active_phases": context.get("active_phases") or [], "skill_artifacts_to_read": context.get("skill_artifacts_to_read") or [],
        "release": {"date": state["release_date"], "run_id": state["run_id"], "reused": state["reused"], "state_file": str(release_runstate.state_path(root))},
        "upgrade_notes": notes, "release_suite": suite, "drift_sweep": drift, "notices": notices, "commits": _json_list(parsed.stdout),
        "paths": {"plugin_root": str(plugin_root), "shared_root": str(shared),
                  "orchestrator": str(release_paths.orchestrator_path(plugin_root) or "")},
        "commands": rec.as_json()}
