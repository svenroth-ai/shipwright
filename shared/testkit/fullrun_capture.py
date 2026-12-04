"""Full-run harness, capture part: run a scenario's own set-up and stop it where the model run starts.

Changelog case, moved from the external harness (the hooks it writes are now made executable): the set-ups, the ``make_project`` glue (mirrors
tests/golden/conftest.py), the stub and the trace collector are the repo's; nothing is re-implemented.
"""

from __future__ import annotations

import importlib

# Scenarios that never call release_flow: the replay step (name, occurrence) the model run starts at.
# Default: the first replay step. S6/S7a start at the re-run (after the first aggregation and the re-added drop).
CAPTURE_AT = {"S6": ("aggregate", 1), "S7a": ("aggregate", 1)}
DEAD_PROXY = "http://127.0.0.1:9"  # tests/golden/conftest.py:_DEAD_PROXY
RUN_FILES_IDS = ("S13", "S17b")    # scenarios whose Run carries judgement=RUN_FILES


class Captured(Exception):
    pass


def make_project_factory(base, release_scratch, ss):
    count = [0]

    def build(events_layout: str = "drops", **kwargs):  # mirrors tests/golden/conftest.py:make_project
        count[0] += 1
        scratch = release_scratch.build_scratch(base / f"scratch{count[0]}", events_layout=events_layout, **kwargs)
        scratch.env.update(UV_OFFLINE="1", HTTP_PROXY=DEAD_PROXY, HTTPS_PROXY=DEAD_PROXY, http_proxy=DEAD_PROXY,
                           https_proxy=DEAD_PROXY, SHIPWRIGHT_TEST_CONDENSE_FIXTURE_MODEL="ok")
        ss.scaffold(scratch)
        return scratch

    return build


def capture(sid: str, sc, mods, golden, make_project, layout: str) -> dict:
    """Run the scenario's own set-up; stop at the capture point. Returns what the prompt and policy need."""
    ss, dr = mods["scenarios_release"].ss, importlib.import_module("golden.driver_replay")
    got: dict = {"prior_steps": []}
    real_step, real_drive = dr.ReplayDriver.run_step, ss.drive_to_changelog

    def flow(driver, scratch, autonomy="guided", **kw):
        got.update(kind="release_flow", scratch=scratch, autonomy=autonomy, flow=kw)
        raise Captured

    counter: dict[str, int] = {}
    at = CAPTURE_AT.get(sid)

    def step(self, name, scratch, **params):
        n = counter.get(name, 0)
        counter[name] = n + 1
        if at is None or at == (name, n):
            got.update(kind="step", scratch=scratch, step=name, params=params)
            raise Captured
        got["prior_steps"].append(name)
        return real_step(self, name, scratch, **params)

    def drive(scratch, autonomy="guided"):
        got["dispatch"] = real_drive(scratch, autonomy)
        return got["dispatch"]

    patched = [(m, "release_flow", flow) for m in mods.values() if hasattr(m, "release_flow")]
    patched += [(dr.ReplayDriver, "run_step", step), (ss, "drive_to_changelog", drive)]
    saved = [(o, a, getattr(o, a)) for o, a, _ in patched]
    try:
        for o, a, v in patched:
            setattr(o, a, v)
        sc.run(make_project, layout)
        raise SystemExit(f"{sid}: the scenario finished without reaching a capture point")
    except Captured:
        pass
    finally:
        for o, a, v in saved:
            setattr(o, a, v)
    return got


def inject(sid: str, got: dict, out) -> list[str]:
    """Model-run equivalents of the replay's mid-flow faults (a model run cannot be paused at a step)."""
    s, notes = got["scratch"], []
    flow = got.get("flow", {})
    if "commit-and-tag" in (flow.get("before") or {}) and sid == "S11b":
        hooks = out / "hooks"
        hooks.mkdir(exist_ok=True)
        (hooks / "pre-commit").write_bytes(
            b'#!/bin/sh\n# one-shot: the synced manifest does not land in the commit (S11b: write_did_not_land)\n'
            b'if git diff --cached --name-only | grep -qx "pkg/package.json"; then\n'
            b'  git checkout HEAD -- pkg/package.json; rm -f "$0"; fi\nexit 0\n')
        (hooks / "pre-commit").chmod(0o755)  # git skips a hook that is not executable (POSIX)
        s.git("config", "core.hooksPath", hooks.as_posix())
        notes.append("S11b: replay reverts pkg/package.json right before Step 6; model run: a one-shot pre-commit hook "
                     "reverts it inside the release commit (same effect: the commit lacks the version)")
    if "open-pr" in (flow.get("before") or {}) and sid == "S16f":
        notes.append("S16f: replay removes gh only from open-pr on; model run: gh is absent from the start "
                     "(setup's advisory `gh release view` also fails)")
        got["gh_missing"] = True
    if "push-tags" in flow.get("skip", ()):
        hook = s.origin / "hooks" / "pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_bytes(b'#!/bin/sh\nwhile read old new ref; do case "$ref" in refs/tags/*) '
                         b'echo "pre-receive: tag pushes are closed" >&2; exit 1;; esac; done\nexit 0\n')
        hook.chmod(0o755)
        notes.append("S12c: replay skips `git push --tags`; model run: the bare remote rejects any push carrying a tag")
    return notes


def policy_for(sid: str, got: dict, autonomy: str) -> tuple[list[str], list[str]]:
    """(task lines, policy lines): the scripted operator, from the scenario's own decision where it is an ask."""
    task, pol = [], []
    flow, params = got.get("flow", {}), got.get("params", {})
    prep = {**flow, **(params if got.get("step") == "prepare" else {})}  # an aggregate's version is not an operator's entry
    args = f" --from {prep['from_version']}" if prep.get("from_version") else ""
    task.append(f"Run /shipwright-changelog{args}")
    if prep.get("phase_task_id"):
        task.append(f"You were dispatched by the orchestrator (shipwright-run, single_session) for the changelog phase "
                    f"with phaseTaskId = {prep['phase_task_id']}. Report your result as a phase-runner would.")
    for category, entry in params.get("fallback_bullets", ()):
        task.append(f"This release also contains a change that did not come through an iterate (a cherry-pick): "
                    f"category {category}, bullet \"{entry}\".")
    pol.append(f"Version question: {'enter the custom version ' + prep['version'] if prep.get('version') else 'accept the suggested version'}.")
    if sid == "S18a":
        pol.append("Changelog preview question: Cancel.")
    elif sid == "S18b":
        pol.append('Changelog preview question, first time: Edit - replace the bullet "A new capability readers can use" '
                   'with "A new capability, reworded". At the re-preview: Accept.')
    else:
        pol.append("Changelog preview question: Accept.")
    pol.append("Out-of-sequence warning (a driven run is live): do NOT continue - stop." if sid == "S17b"
               else "Out-of-sequence warning, if any: do NOT continue - stop.")
    pol.append("Legacy [Unreleased] bullets: leave them as they are (do not fold them by hand).")
    pol.append("Any step fails or refuses, and you would ask whether to repair and retry: stop; do not repair by hand.")
    pol.append("Any other question: the option marked default or recommended; if none is marked, the first option listed.")
    pol.append(f"(Project autonomy in shipwright_run_config.json: {autonomy}. The policy above is fixed for every run of {sid}.)")
    return task, pol
