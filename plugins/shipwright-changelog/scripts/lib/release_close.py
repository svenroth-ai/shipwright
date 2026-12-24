"""``release.py close-phase``: the phase-complete block of Step 7 in one call (unit P4; A9, B4, operator decision F10).

**F10, narrowed by agent-docs C1: the release never commits ``session_handoff.md`` or the run-config bookkeeping, and the tree
is clean afterwards.** ``build_dashboard.md`` is the one exception: ``sync`` writes it, naming the release, before the release
commit, in both modes; this call never writes it. In a hand-invoked (standalone) release nothing is written here: no handover
note (C3), no ``phase_history`` entry, and every derived snapshot an earlier step rewrote is put back to ``HEAD``
(``derived_snapshots.restore_derived_to_head``, through ``checks/restore_derived.py``). In a dispatched (pipeline) run the phase's
canon records are the master's gate input and stay: C2 (the dashboard ``sync`` wrote), C3 with ``--canon-marker --phase changelog`` (FR-01.01) and the
``phase_history`` entry with the run id the gate (``orchestrator_pkg/gate_run_id.py``) looks for. ``single-session-apply``
completes the phase task and runs that gate; it never writes ``phase_history`` itself, so the entry stays with this call.
``orchestrator.py update-step`` is never called: the tag/CHANGELOG check it provided runs in ``commit-and-tag`` (F7).

**D113(7), unit U6: a driven release from a feature branch runs this call twice.** Its first pass (``--release-status waiting``)
writes the handover note but no ``phase_history`` entry (the phase is not done), accepts the tag off origin, and
on success returns ``waiting`` (``{reason: waiting_for_merge, pr_url}``, the block the phase-runner hands the master, U5) and marks
the run state ``waiting_for_merge``, which ``prepare`` reads when the phase is dispatched again (``release_resume``). The second
pass, after the merge, writes both records and requires the tag on origin; it clears the mark.

Then A9 (the closing summary and a one-line status, printed by code; the tag line says "pushed" only when the closing verify saw the
release's tag on origin, D113(1)) and B4 (``release_verify``: read-only; a failed check is exit 1).
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import release_commit, release_paths, release_runstate, release_verify
from .release_runner import Recorder, uv_script

RULE = "=" * 80
# A plain https link with a host, URL characters only, none of the Markdown link characters: the run plugin's PR_URL_RE
PR_LINK = re.compile(r"(?=.{9,508}$)https://[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*(?::[0-9]{1,5})?"
                     r"(?:[/?#][A-Za-z0-9._~:/?#@$&+,;=%-]*)?")
ADVISORY = ".shipwright/triage.jsonl"  # the release audit's advisory finding, untracked on some systems


def summary(version: str, state: dict[str, Any], checks: list[dict[str, Any]], release_status: str | None, release_url: str | None,
            release_note: str | None) -> str:
    remote = next((c for c in checks if c.get("name") == "tag_remote"), {})
    if remote.get("on_origin"):  # D113(1): what origin holds, not what the mode expects
        done = f"Tag + {state.get('branch') or 'main'} pushed to origin" if state.get("on_trunk") else "Tag pushed to origin"
        pushed = done if remote.get("ok") else f"Tag v{version} on origin names another commit than the release"
    elif remote.get("on_origin") is None:  # the lookup failed (or no tag check ran): unknown is not "waiting" and not "missing"
        pushed = f"Tag v{version}: origin could not be asked whether it holds the tag"
    elif release_verify.tag_may_be_pending(state, release_status):
        pushed = "Tag is pushed after the PR is merged"
    else:
        pushed = f"Tag v{version} is not on origin"
    pr = "skipped (on main)" if state.get("on_trunk") else state.get("pr_url") or "not opened"
    page = {"ok": release_url, "exists": release_url}.get((release_status or "").lower()) or f"{release_status or 'not reported'}: {release_note or ''}".rstrip(": ")
    return "\n".join([RULE, "SHIPWRIGHT-CHANGELOG COMPLETE", RULE, f"Version:    v{version}",
                      f"Commits:    {state.get('commits', '?')} categorized", "Changelog:  CHANGELOG.md updated",
                      f"Tag:        v{version} created", f"PR:         {pr}", f"Release:    {page}", "", pushed, RULE,
                      "Status:     " + " | ".join(f"{c['name']} {'ok' if c['ok'] else 'FAILED'}" for c in checks)])


def close_phase(rec: Recorder, plugin_root: Path, *, version: str, session_id: str = "", release_status: str | None = None,
                release_url: str | None = None, release_note: str | None = None,
                clock=lambda: datetime.now(timezone.utc)) -> tuple[int, dict[str, Any]]:
    shared, root = release_paths.shared_root(plugin_root), rec.cwd
    tools, state = shared / "scripts/tools", release_runstate.stored(root, version) or {}
    if not state.get("mode"):  # a missing state must not read as a hand-invoked release: the dashboard would be restored under a driven run
        return 1, {"version": version, "status": "failed", "reason": "run_state_missing", "commands": rec.as_json()}
    pipeline = state.get("mode") == "pipeline"
    waiting = pipeline and (release_status or "").lower() == "waiting"  # D113(7): the first of a driven release's two passes
    run_id = state.get("run_id") or os.environ.get("SHIPWRIGHT_RUN_ID") or f"changelog-v{version}-{clock():%Y%m%d-%H%M%S}"
    out: dict[str, Any] = {"version": version, "mode": state.get("mode", "standalone"), "run_id": run_id, "written": []}
    failed = None
    if pipeline:  # the master's gate reads these (and the dashboard `sync` wrote); a hand-invoked release writes neither
        ours = "SHIPWRIGHT_RUN_ID" not in os.environ
        os.environ.setdefault("SHIPWRIGHT_RUN_ID", run_id)
        try:
            steps = (("handoff", "generate_session_handoff.py", ["--canon-marker", "--phase", "changelog", "--reason", f"release v{version}"]),
                     ("phase-history", "append_phase_history.py", ["--phase", "changelog", "--run-id", run_id,
                                                                    "--entry-json", f'{{"version":"v{version}","outcome":"tagged"}}']))
            if waiting:  # the phase is not done: its completion record is written once, by the pass after the merge
                steps = steps[:1]
            for key, script, args in steps:
                done = rec.run(key, uv_script(tools / script, "--project-root", str(root), *args))
                if done.exit == 0:
                    out["written"].append(key)
                else:
                    failed = done
                    break  # a partial canon record is what the gate could misread: stop at the first failing writer
        finally:
            if ours:
                os.environ.pop("SHIPWRIGHT_RUN_ID", None)
    elif (release_commit.read_state(root) or {}).get("version") != version:  # no release was cut: restoring would drop uncommitted derived work
        return 1, {**out, "status": "failed", "reason": "release_not_committed", "commands": rec.as_json()}
    else:
        restored = rec.run("restore-derived", uv_script(plugin_root / "scripts/checks/restore_derived.py", "--shared-root", str(shared),
                                                        "--project-root", str(root)))
        failed = restored if restored.exit != 0 else None
    if failed:
        return failed.exit or 1, {**out, "status": "failed", "reason": f"{failed.key}_failed", "commands": rec.as_json()}
    checks = release_verify.verify(rec, plugin_root, version=version, state=state, release_status=release_status, release_note=release_note)
    status = rec.run("tree-status", ["git", "status", "--porcelain"])
    locks = release_paths.shared_module(shared, "lib", "release_locks")  # the release's own lock sidecars are not its dirt
    # What was already dirty when the release started is not the release's. A lock is not covered by that: the line of an
    # empty one (ignored anyway) reads the same after it gained content.
    before = {line for line in state.get("tree_before") or [] if not (line.startswith("?? ") and line.rstrip('"').endswith(locks.NAMES))}
    found = locks.strip(status.stdout, root, sep="\n").splitlines()
    dirty = "\n".join(line for line in found if line not in before and not line.rstrip().endswith(ADVISORY))
    if status.exit != 0:  # a status that failed is not a clean tree
        dirty = f"git status failed (exit {status.exit}): {status.stderr[:120]}"
    if not pipeline:  # F10: a hand-invoked release ends with a clean tree (the advisory audit finding is not the release's write)
        checks.append({"name": "tree_clean", "ok": not dirty, "detail": "clean" if not dirty else f"dirty: {dirty[:200]}"})
    if waiting:  # the link the master shows the operator: a plain https address only (the run plugin checks it again)
        link = str(state.get("pr_url") or "")
        checks.append({"name": "waiting_link", "ok": bool(PR_LINK.fullmatch(link)), "detail": link[:200] or "no PR recorded"})
    text = summary(version, state, checks, release_status, release_url, release_note)
    ok = all(c["ok"] for c in checks)
    if pipeline and ok:  # the resume marker `prepare` reads: set by a waiting pass, cleared by the pass that closes the release.
        # its owner is the state's run_id, stored by prepare from the dispatch context (release_resume): never changed here
        release_runstate.patch(root, version, waiting_for_merge=waiting)  # a failed pass keeps it: a recovered re-dispatch resumes
    if ok and not waiting:  # U9: a closed release is no running one; U7: and no abandoned one
        release_runstate.patch(root, version, release_ended="closed", **({"pr_closed_unmerged": False} if state.get("pr_closed_unmerged") else {}))
    more = {"waiting": {"reason": "waiting_for_merge", "pr_url": state["pr_url"]}} if waiting and ok else {}
    return (0 if ok else 1), {**out, "status": "ok" if ok else "verify_failed", "verify": checks, "tree_clean": not dirty,
                              "summary": text, "notices": [text], **more, "commands": rec.as_json()}
